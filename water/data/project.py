"""A water project on disk: HOME/projects/<name>/ holds its files, HOME/output/<name>/ what it gives out.

    projects/<name>/project.json    schema "project" (core/schema.py)
                    drawing.kml     what the page drew (or the KML / KMZ opened)
                    network.json    schema "network" - the layout / the DXF's network
                    layout.json     the layout's population, named points, summary
Every file is written whole or not at all (core/store.py); every name goes through safe_name.
"""
import os
import re
import unicodedata

from water import HOME
from water.core import schema, store

_DEVICES = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(10)), *(f"LPT{i}" for i in range(10))}
OUTPUT_EXT = (".dxf", ".xlsx", ".kml", ".kmz", ".pdf", ".csv", ".png")       # what the Outputs list opens


def projects_root():
    return os.path.join(HOME, "projects")


def output_root():
    return os.path.join(HOME, "output")


def safe_name(name):
    """A project name usable as a folder name: letters (Hindi with its vowel signs too), digits, _ -; anything else
    a _; never a Windows device name (con, nul ...)."""
    s = "".join(c if c.isalnum() or c in "_-" or unicodedata.category(c).startswith("M") else " "
                for c in str(name or "").strip())
    s = re.sub(r"\s+", "_", s.strip())[:80] or "project"
    if s.split(".")[0].upper() in _DEVICES:
        s = "_" + s
    return s


def folder(name):
    return os.path.join(projects_root(), safe_name(name))


def path(name, part):
    """The file `part` (project.json, drawing.kml, network.json, layout.json) of the project."""
    if part not in ("project.json", "drawing.kml", "network.json", "layout.json", "netedit.json"):
        raise ValueError(f"no project file {part!r}")
    return os.path.join(folder(name), part)


def list_projects():
    root = projects_root()
    if not os.path.isdir(root):
        return []
    out = []
    for d in sorted(os.listdir(root), key=str.lower):
        p = os.path.join(root, d, "project.json")
        if os.path.isfile(p):
            try:
                doc = schema.load_project(p)
                out.append({"name": doc["name"], "source": (doc.get("inputs") or {}).get("source", "kml")})
            except (OSError, ValueError):
                continue
    return out


def load(name):
    """The project's document; None when there is none."""
    p = path(name, "project.json")
    return schema.load_project(p) if os.path.isfile(p) else None


def save(name, inputs=None, network_file=None):
    nm = safe_name(name)
    doc = load(nm) or schema.project_doc(nm)
    if inputs is not None:
        doc["inputs"] = dict(doc.get("inputs") or {}, **inputs)
    if network_file is not None:
        doc["network"] = network_file
    schema.save_project(path(nm, "project.json"), doc)
    return doc


def save_drawing(name, kml):
    store.write_text(path(name, "drawing.kml"), kml)
    return save(name, inputs={"source": "kml"})


def drawing(name):
    p = path(name, "drawing.kml")
    if not os.path.isfile(p):
        return None
    with open(p, encoding="utf-8") as fh:
        return fh.read()


# ---------------------------------------------------------------- the network and inputs zoning / design work on
STAGE_KEYS = ("base_year", "pop_initial", "pop_mid")
NETS = {}                       # project name -> netedit working state of a DXF network (kept in memory between edits)


def stage_inputs(req):
    """The stage-wise check of the page: base year and the total population of the base year and of +15 years; the
    design population is that of +30 years. Empty = no such stage."""
    out = {}
    for k in STAGE_KEYS:
        v = req.get(k)
        if v in (None, ""):
            continue
        v = float(v)
        if k == "base_year":
            if not 1900 <= v <= 2200:
                raise ValueError("आधार वर्ष 1900 से 2200 के बीच दें")
            out[k] = int(v)
        elif v <= 0:
            raise ValueError("stage की आबादी 0 से अधिक दें (या खाली छोड़ें)")
        else:
            out[k] = v
    return out


def out_root():
    return output_root()


def is_dxf(name):
    doc = load(name)
    return bool(doc) and (doc.get("inputs") or {}).get("source") == "dxf"


def net_state(name):
    """The working state of a DXF network (the page's corrections, `no_conn` of the pipes), one copy per project."""
    from water.net import netedit
    nm = safe_name(name)
    st = NETS.get(nm)
    if st is None:
        st = netedit.load(projects_root(), nm)
        if st is None:
            raise ValueError(f"'{nm}': DXF network नहीं मिला / no DXF network")
        NETS[nm] = st
    return st


def has_network(name):
    if is_dxf(name):
        try:
            net_state(name)
            return True
        except ValueError:
            return False
    return os.path.isfile(path(name, "network.json"))


def paths(name):
    """(output folder, -, -, population CSV) of the project - the shape the zoning / design code reads (the
    population of a layout's junctions, 2 decimals, as the layout keeps it). A DXF network has a file of its own
    (as the old app: {stem}_population.csv apart from the layout's): a layout made before under the same name left
    its population.csv, whose junctions are not the drawing's (found 27-Nov-2026: the total of the page was then not
    spread - every junction 0)."""
    nm = safe_name(name)
    own = "dxf_population.csv" if is_dxf(nm) else "population.csv"
    return (os.path.join(output_root(), nm), None, None, os.path.join(folder(nm), own))


def net_rev(name):
    """Which network a zoning / design was made from: the version of network.json (written with every change)."""
    p = path(name, "network.json")
    if not os.path.isfile(p):
        return ""
    st = os.stat(p)
    return f"net:{st.st_mtime_ns}:{st.st_size}"


def project_net(name):
    """The network zoning / design work on, points as tuples: a DXF network as it is now on the map (with the pipes
    marked without connections, no_conn), a layout from network.json."""
    if is_dxf(name):
        from water.net import netedit
        net = netedit._tuples(net_state(name)["net"])
        return {"nodes": {n: {"ground": v.get("ground"), "xy": v.get("xy"), "gl_source": str(v.get("gl_source") or "")}
                          for n, v in net["nodes"].items()},
                "conduits": [{"label": k["label"], "start_node": k["start_node"], "stop_node": k["stop_node"],
                              "length_m": k.get("length_m"), "vertices": k.get("vertices") or [],
                              "no_conn": bool(k.get("no_conn"))} for k in net["conduits"]],
                "outfalls": []}
    p = path(name, "network.json")
    if not os.path.isfile(p):
        raise ValueError("पहले Layout बनाएँ")
    net, _, _ = schema.load_network(p)
    nodes = {n: {"ground": v.get("ground"), "xy": tuple(v["xy"]) if v.get("xy") else None,
                 "gl_source": str(v.get("gl_source") or "")} for n, v in net["nodes"].items()}
    conds = [{"label": k["label"], "start_node": k["start_node"], "stop_node": k["stop_node"],
              "length_m": k.get("length_m"), "vertices": [tuple(q[:2]) for q in k.get("vertices") or []]}
             for k in net["conduits"]]
    return {"nodes": nodes, "conduits": conds, "outfalls": []}


def converters_for(name):
    """(to_ll([[x, y], ...]) -> [[lat, lon], ...], to_xy([[lat, lon], ...]) -> [[x, y], ...]) of the project."""
    from pyproj import Transformer
    if is_dxf(name):
        from water.net import netedit
        return netedit.converters(net_state(name))
    _, crs, _ = schema.load_network(path(name, "network.json"))
    epsg = crs.get("epsg")
    fwd = Transformer.from_crs(epsg, 4326, always_xy=True)
    inv = Transformer.from_crs(4326, epsg, always_xy=True)

    def to_ll(pts):
        if not pts:
            return []
        lon, lat = fwd.transform([p[0] for p in pts], [p[1] for p in pts])
        return [[round(a, 7), round(b, 7)] for a, b in zip(lat, lon)]

    def to_xy(pts):
        if not pts:
            return []
        x, y = inv.transform([p[1] for p in pts], [p[0] for p in pts])
        return [[round(a, 3), round(b, 3)] for a, b in zip(x, y)]
    return to_ll, to_xy


def to_latlng(name):
    """Function (x, y) in the project's metres -> [lat, lon]."""
    f = converters_for(name)[0]
    return lambda xy: f([xy])[0]


def drawing_path(name):
    return path(name, "drawing.kml")


def dxf_source(name):
    """The drawing a DXF network was imported from (None for a layout)."""
    return ((load(name) or {}).get("inputs") or {}).get("dxf")


def output_files(name):
    """The Outputs list: the files of the project's output folder (and its sub-folders) a user opens - drawings,
    workbooks, KML, PDF, CSV, maps - newest first: {ok, folder, files: [{file (relative, /), size, mtime, time}]}."""
    import time
    folder = os.path.join(output_root(), safe_name(name))
    files = []
    if os.path.isdir(folder):
        for root, _dirs, names in os.walk(folder):
            for f in names:
                if not f.lower().endswith(OUTPUT_EXT) or f.startswith("~$"):
                    continue
                p = os.path.join(root, f)
                try:
                    st = os.stat(p)
                except OSError:
                    continue
                files.append({"file": os.path.relpath(p, folder).replace(os.sep, "/"), "size": st.st_size,
                              "mtime": st.st_mtime, "time": time.strftime("%d-%m-%Y %H:%M", time.localtime(st.st_mtime))})
    files.sort(key=lambda x: (-x["mtime"], x["file"]))
    return {"ok": True, "folder": folder, "files": files}


def open_output(name, rel, folder=False):
    """A file of the project's output folder opened in its own program (Excel, AutoCAD ...), or its folder in Explorer
    with the file selected (folder=True; no file: the folder itself) - only within that folder and only of the kinds
    the outputs are (OUTPUT_EXT), never a program put there."""
    base = os.path.realpath(os.path.join(output_root(), safe_name(name)))
    p = os.path.realpath(os.path.join(base, str(rel or "")))
    if os.path.commonpath([base, p]) != base or not os.path.exists(p) or (not folder and not os.path.isfile(p)):
        raise ValueError("file नहीं मिली / file not found: " + str(rel or ""))
    if os.path.isfile(p) and not p.lower().endswith(OUTPUT_EXT):
        raise ValueError("यह file यहाँ से नहीं खुलती / this kind of file is not opened: " + str(rel))
    if not hasattr(os, "startfile"):
        raise ValueError("यहाँ file नहीं खुल सकती (Windows नहीं) / cannot open files here")
    if folder and os.path.isfile(p):
        import subprocess
        subprocess.Popen(["explorer", "/select,", p])
    else:
        os.startfile(p)
    return {"ok": True, "path": p}


# ---------------------------------------------------------------- what the page draws on the map, kept with the project
LIST_KINDS = ("ohts", "barriers", "loops", "crossings", "wards", "bulk", "prvs", "tws")
MAX_ITEMS = 5000
MAX_POINTS = 20000


def _plain(v, depth=0):  # noqa: C901
    """A value of a drawn feature as plain JSON: text (cut at 200), numbers, booleans, lists / dicts of them (points)."""
    if depth > 6:
        raise ValueError("too deep")
    if v is None or isinstance(v, (bool, int, float)):
        return v
    if isinstance(v, str):
        return v[:200]
    if isinstance(v, list):
        if len(v) > MAX_POINTS:
            raise ValueError("too many points")
        return [_plain(x, depth + 1) for x in v]
    if isinstance(v, dict):
        return {str(k)[:40]: _plain(x, depth + 1) for k, x in list(v.items())[:60]}
    raise ValueError("not plain data")


def save_lists(name, lists, use_prv=None, edits=None, page=None):
    """The page's drawing (OHTs, barriers, zone loops, crossings, wards, bulk consumers, PRVs, tube wells), its PRV
    choice and its table edits -> project.json inputs (only known kinds, plain data)."""
    if not load(name):
        raise ValueError(f"project '{safe_name(name)}' नहीं मिला / not found")
    keep = {}
    for k, items in (lists or {}).items():
        if k in LIST_KINDS and isinstance(items, list):
            keep[k] = [_plain(x) for x in items[:MAX_ITEMS] if isinstance(x, dict)]
    extra = {"lists": keep}
    if use_prv is not None:
        extra["use_prv"] = bool(use_prv)
    if isinstance(edits, dict):
        extra["edits"] = _plain(edits)
    if isinstance(page, dict):                   # the ward table, the census and the method of the projection
        extra["page"] = _plain(page)
    return save(name, inputs=extra)["inputs"]


def lists_of(name):
    """{lists, use_prv, edits} the page drew / chose for the project."""
    inp = (load(name) or {}).get("inputs") or {}
    return {"lists": inp.get("lists") or {}, "use_prv": bool(inp.get("use_prv")), "edits": inp.get("edits") or {},
            "page": inp.get("page") or {}}
