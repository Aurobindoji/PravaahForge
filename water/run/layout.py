"""The page's "Make layout": the project's KML -> its water main layout, kept in the project's files; the network back in
latitude / longitude for the map."""
import os

from water.core import geo, schema, store
from water.data import project
from water.net.kml_layout import LayoutError, layout_from_kml


MAX_KML = 100 * 1024 * 1024                  # a KML unpacked from a KMZ: no bigger (a zip can unpack to far more)


def kmz_text(data):
    """The first .kml inside a KMZ (a zip) as text - a KMZ opened on the page for the drawing / the wards."""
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


PREFIX_OK = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_/-"


def prefix(v, default):
    """A name prefix chosen on the page (J-, N-, P- ...): a letter, then up to 7 letters / digits / - _ /."""
    v = str(v or "").strip()
    ok = 1 <= len(v) <= 8 and v[0].isalpha() and v.isascii() and all(c in PREFIX_OK for c in v)
    return v if ok else default


def run(name, kml, gl_mode="spots", flat_gl=None, snap=1.0, spacing=30.0, node_prefix=None, pipe_prefix=None):
    """{ok, network (for the map), summary, marks, log} - or {ok: False, log} with the user's message."""
    nm = project.safe_name(name)
    project.save_drawing(nm, kml)
    np_, pp_ = prefix(node_prefix, "J-"), prefix(pipe_prefix, "P-")      # the junctions / pipes <prefix>1, 2 ...
    try:
        r = layout_from_kml(kml, gl_mode=gl_mode, flat_gl=flat_gl, snap=snap, spacing=spacing, node_prefix=np_,
                            pipe_prefix=pp_)
    except LayoutError as e:
        return {"ok": False, "log": str(e)}
    schema.save_network(project.path(nm, "network.json"), _mm(r["network"]), r["crs"], {"source": "kml"})
    # the junctions' population (2 decimals) - what the zoning / design share the design population by
    rows = "Manhole,Population\n" + "".join(f"{n},{round(v, 2)}\n" for n, v in r["population"].items())
    store.write_text(project.paths(nm)[3], rows)
    store.write_json(project.path(nm, "layout.json"), {"population": r["population"], "marks": r["marks"],
                                                       "summary": r["summary"],
                                                       "inputs": {"gl_mode": gl_mode, "flat_gl": flat_gl,
                                                                  "snap": snap, "spacing": spacing,
                                                                  "node_prefix": np_, "pipe_prefix": pp_}})
    project.save(nm, network_file="network.json")
    return dict(result(nm), ok=True)


def set_gl(name, gls=None, fill=False):
    """A layout's ground levels after it is made (a layout made with GL "none", or a level to correct): the junctions'
    GLs given on the page ({junction: m}; empty = none) and / or the missing ones filled along the pipes between known
    levels (repair.fill_gl - a junction of a part with no level at all stays empty). Kept in network.json, so the next
    zoning / design reads them. -> the layout as result() gives it, with log (how many filled / left)."""
    from water.net import repair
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
