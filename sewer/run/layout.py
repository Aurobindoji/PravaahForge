"""The page's "Make layout": the project's KML -> its sewer layout, kept in the project's files; the network back in
latitude / longitude for the map."""
import os

from sewer.core import geo, schema, store
from sewer.data import project
from sewer.net.kml_layout import LayoutError, layout_from_kml


MAX_KML = 100 * 1024 * 1024                  # a KML unpacked from a KMZ: no bigger (a zip can unpack to far more)
PREFIX_OK = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_/-"


def kmz_text(data):
    """The first .kml inside a KMZ (a zip) as text - a KMZ opened on the page for the drawing."""
    import io
    import zipfile
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        raise ValueError("KMZ नहीं पढ़ी गई (zip नहीं) / the KMZ could not be read (not a zip)") from None
    with z:
        info = next((i for i in z.infolist() if i.filename.lower().endswith(".kml")), None)
        if info is None:
            raise ValueError("KMZ के अंदर कोई .kml नहीं / no .kml inside the KMZ")
        if info.file_size > MAX_KML:
            raise ValueError(f"KMZ के अंदर की KML बहुत बड़ी / the KML inside is too large ({info.file_size // 1048576} MB)")
        with z.open(info) as fh:
            raw = fh.read(MAX_KML + 1)
    if len(raw) > MAX_KML:
        raise ValueError("KMZ के अंदर की KML बहुत बड़ी / the KML inside is too large")
    return raw.decode("utf-8", errors="replace")


def prefix(v, default):
    """A name prefix chosen on the page (MH-, N-, CO- ...): a letter, then up to 7 letters / digits / - _ /."""
    v = str(v or "").strip()
    ok = 1 <= len(v) <= 8 and v[0].isalpha() and v.isascii() and all(c in PREFIX_OK for c in v)
    return v if ok else default


def run(name, kml, gl_mode="spots", flat_gl=None, snap=1.0, spacing=30.0, node_prefix=None, pipe_prefix=None):
    """{ok, network (for the map), summary, marks, log} - or {ok: False, log} with the user's message. The manholes /
    sewers are named <prefix>1, 2 ... (MH- / CO- unless the page gives others)."""
    nm = project.safe_name(name)
    project.save_drawing(nm, kml)
    np_, pp_ = prefix(node_prefix, "MH-"), prefix(pipe_prefix, "CO-")
    try:
        r = layout_from_kml(kml, gl_mode=gl_mode, flat_gl=flat_gl, snap=snap, spacing=spacing,
                            node_prefix=np_, pipe_prefix=pp_)
    except LayoutError as e:
        return {"ok": False, "log": str(e)}
    schema.save_network(project.path(nm, "network.json"), _mm(r["network"]), r["crs"], {"source": "kml"})
    # the manholes' population (2 decimals) - what the zoning / design share the design population by
    rows = "Manhole,Population\n" + "".join(f"{n},{round(v, 2)}\n" for n, v in r["population"].items())
    store.write_text(project.paths(nm)[3], rows)
    store.write_json(project.path(nm, "layout.json"), {"population": r["population"], "marks": r["marks"],
                                                       "summary": r["summary"],
                                                       "inputs": {"gl_mode": gl_mode, "flat_gl": flat_gl,
                                                                  "snap": snap, "spacing": spacing,
                                                                  "node_prefix": np_, "pipe_prefix": pp_}})
    project.save(nm, network_file="network.json")
    files = outputs(nm, r)
    return dict(result(nm), ok=True, files=files)


def _layout_dxf(nm, net):
    """<name>_layout.dxf: the layout's manholes and sewers with their names and GLs; its file name back."""
    from sewer.out import cad
    folder = os.path.join(project.output_root(), nm)
    os.makedirs(folder, exist_ok=True)
    dnodes = {n: {"xy": v["xy"], "gl": v.get("ground"), "il": None, "outfall": False} for n, v in net["nodes"].items()}
    dconds = [{"label": k["label"], "pts": k["vertices"], "D": None, "slope": None, "length": k["length_m"],
               "start": k["start_node"], "stop": k["stop_node"], "dir": None} for k in net["conduits"]]
    f_dxf = os.path.join(folder, f"{nm}_layout.dxf")
    cad.write_dxf(f_dxf, dnodes, dconds, cad.default_text_height(net))
    return os.path.basename(f_dxf)


def outputs(nm, r):
    """The layout's two outputs in the project's output folder (as the old app): <name>_layout.dxf - the manholes and
    sewers with their names and GLs - and <name>_boundary.kml - the project boundary (the wards when none is named;
    an old one taken away when the drawing has none). Their file names back; a failure here never undoes the layout."""
    from sewer.out import cad
    folder = os.path.join(project.output_root(), nm)
    os.makedirs(folder, exist_ok=True)
    out = []
    net = r["network"]
    try:
        out.append(_layout_dxf(nm, net))
    except Exception as e:                                       # noqa: BLE001 - told, the layout stays
        out.append(f"layout DXF: {type(e).__name__}: {e}")
    f_b = os.path.join(folder, f"{nm}_boundary.kml")
    polys = [p for p in r.get("boundary_ll") or [] if len(p) >= 3]
    if polys:
        ring = lambda p: " ".join(f"{x:.7f},{y:.7f},0" for x, y in (p + [p[0]] if p[0] != p[-1] else p))  # noqa: E731
        store.write_text(f_b, '<?xml version="1.0" encoding="UTF-8"?>\n<kml xmlns="http://www.opengis.net/kml/2.2"><Document>'
                         + "".join("<Placemark><name>Project boundary</name><Polygon><outerBoundaryIs><LinearRing><coordinates>"
                                   + ring(p) + "</coordinates></LinearRing></outerBoundaryIs></Polygon></Placemark>" for p in polys)
                         + "</Document></kml>\n")
        out.append(os.path.basename(f_b))
    elif os.path.isfile(f_b):
        os.remove(f_b)
    return out


def set_gl(name, gls=None, fill=False):
    """A layout's ground levels after it is made (a layout made with GL "none", or a level to correct): the manholes'
    GLs given on the page ({manhole: m}; empty = none) and / or the missing ones filled along the sewers between known
    levels (repair.fill_gl - a manhole of a part with no level at all stays empty). Kept in network.json, so the next
    zoning / design reads them. -> the layout as result() gives it, with log (how many filled / left)."""
    from sewer.net import repair
    nm = project.safe_name(name)
    p = project.path(nm, "network.json")
    if not os.path.isfile(p):
        return {"ok": False, "log": "पहले Layout बनाएँ / make the layout first"}
    net, crs, meta = schema.load_network(p)
    given = 0
    for n, v in (gls or {}).items():
        if n not in net["nodes"]:
            continue
        if v in (None, ""):
            net["nodes"][n].update(ground=None, gl_source="")
        else:
            g = float(v)
            if not -500 < g < 9000:
                return {"ok": False, "log": f"{n}: GL {g:g} m ठीक नहीं / not a ground level"}
            net["nodes"][n].update(ground=round(g, 3), gl_source="given on the page")
        given += 1
    log = []
    if fill:
        repair.fill_gl(net, log)
    schema.save_network(p, net, crs, meta)
    _layout_dxf(nm, net)                                         # its drawing shows the GLs: written again
    filled = sum(1 for r in log if r["repair"].startswith("ground level interpolated"))
    left = sum(1 for v in net["nodes"].values() if v.get("ground") is None)
    return dict(result(nm), ok=True, given=given, filled=filled, left=left)


def _mm(net):
    """The layout to the millimetre (as the old app kept it, so that a design from it is the same)."""
    r3 = lambda v: None if v is None else round(float(v), 3)                 # noqa: E731
    return {"nodes": {n: {"xy": [r3(v["xy"][0]), r3(v["xy"][1])] if v.get("xy") else None, "ground": r3(v.get("ground")),
                          "gl_source": str(v.get("gl_source") or "")} for n, v in net["nodes"].items()},
            "conduits": [{"label": k["label"], "start_node": k["start_node"], "stop_node": k["stop_node"],
                          "length_m": r3(k["length_m"] or 0.0), "vertices": [[r3(p[0]), r3(p[1])] for p in k.get("vertices") or []]}
                         for k in net["conduits"]],
            "outfalls": list(net.get("outfalls") or [])}


def result(name):
    """The project's layout for the map: {name, network {nodes [{name, latlng, gl}], conduits [{name, from, to,
    length_m, latlngs}]}, summary, marks}; {} when the project has none."""
    nm = project.safe_name(name)
    p = project.path(nm, "network.json")
    if not os.path.isfile(p):
        return {}
    net, crs, _ = schema.load_network(p)
    lay = store.read_json(project.path(nm, "layout.json")) if os.path.isfile(project.path(nm, "layout.json")) else {}
    epsg = crs.get("epsg")
    labels = list(net["nodes"])
    pts = [net["nodes"][n]["xy"] for n in labels] + [p for k in net["conduits"] for p in k["vertices"]]
    ll = geo.to_latlon(pts, epsg) if epsg else [None] * len(pts)          # all points at once: one transformer
    nodes = [{"name": n, "latlng": ll[i], "gl": net["nodes"][n].get("ground")} for i, n in enumerate(labels)]
    conds, i = [], len(labels)
    for k in net["conduits"]:
        j = i + len(k["vertices"])
        conds.append({"name": k["label"], "from": k["start_node"], "to": k["stop_node"], "length_m": k["length_m"],
                      "latlngs": ll[i:j] if epsg else []})
        i = j
    return {"name": nm, "network": {"nodes": nodes, "conduits": conds}, "summary": lay.get("summary"),
            "marks": lay.get("marks") or [], "population": lay.get("population") or {},
            "no_gl": sum(1 for v in net["nodes"].values() if v.get("ground") is None)}
