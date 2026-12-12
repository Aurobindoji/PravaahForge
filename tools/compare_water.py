"""Water zoning and design of the same KML / drawing through the old app (its folder in PFR_OLD_APP) and this one - are they equal?

    python tools/compare_water.py water KML [spacing] [pop_total] [ohts.json] [lists.json]
    python tools/compare_water.py water-dxf DXF PIPES MHS LEVELS EPSG [pop_total] [ohts.json]   (layers a,b; Repair first)

Both run the page's path: layout (or DXF import + Repair), zoning, design (with the simulation's load cases and 24 h
run). Compared: the zoning (zones, DMAs, the OZ / DMA of every junction, flags) and the design (summary, checks, every
pipe and junction, outlets, stages, rising mains, simulation) - to 1e-6; times, file paths and logs left out.
ohts.json: the page's OHT rows ([{name, lat, lng, capacity_kl, staging_m, existing, tubewells}]); lists.json: more of the
page's request merged in - what its tools draw (barriers, loops, crossings, wards, bulk, prvs, tws, use_prv, edits).
"""
import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OLD = os.environ.get("PFR_OLD_APP") or ""         # the old app's folder: set PFR_OLD_APP
OLD_PY = os.path.join(OLD, ".venv", "Scripts", "python.exe")
REQ = {"simulate": True}

PICK = r'''
SKIP = {"time", "files", "log", "net_rev", "req", "folder", "path", "elapsed_s", "seconds"}
def clean(x):
    if isinstance(x, dict):
        return {k: clean(v) for k, v in x.items() if k not in SKIP}
    if isinstance(x, (list, tuple)):
        return [clean(v) for v in x]
    return x
def pick(z, d):
    return {"zoning": clean(z), "design": clean(d)}
def safe(fn, *a):
    try:
        return fn(*a)
    except ValueError as e:                     # a message for the user: compared as it is
        return {"ok": False, "error": str(e)}
'''

OLD_RUN = r'''
import json, os, sys
sys.path.insert(0, r"%(old)s")
from water_app.web import server
from water_app.run import zoning_run, design_run
''' + PICK + r'''
import time
T, t0 = {}, time.perf_counter()
args = json.loads(sys.argv[1])
if args["kind"] == "kml":
    kml = open(args["path"], encoding="utf-8").read()
    r = server.run_layout("cmp", kml, gl_mode="spots", snap=1.0, spacing=args["spacing"])
    assert r.get("ok"), r
else:
    r = server.net_import({"path": args["path"], "name": "cmp", "pipe_layers": args["pipes"], "mh_layers": args["mhs"],
                           "level_layers": args["levels"], "epsg": args["epsg"]})
    server.net_call("/api/net_repair", {"name": "cmp"}, {})          # the page's Repair before the zoning
T["layout" if args["kind"] == "kml" else "import"] = time.perf_counter() - t0; t0 = time.perf_counter()
req = dict(args["req"], name="cmp")
z = safe(zoning_run.run_zoning, "cmp", req)
T["zoning"] = time.perf_counter() - t0; t0 = time.perf_counter()
d = safe(design_run.run_design, "cmp", req)
T["design"] = time.perf_counter() - t0
print("RESULT" + json.dumps(dict(pick(z, d), _t=T)))
'''


def old_run(args):
    home = tempfile.mkdtemp(prefix="old_water_")
    env = dict(os.environ, WATER_APP_HOME=home, PYTHONIOENCODING="utf-8")
    out = subprocess.run([OLD_PY, "-c", OLD_RUN % {"old": OLD}, json.dumps(args)], env=env, capture_output=True,
                         text=True, encoding="utf-8", check=False)
    line = next((x for x in out.stdout.splitlines() if x.startswith("RESULT")), None)
    if not line:
        raise SystemExit("old app failed:\n" + out.stdout[-3000:] + out.stderr[-3000:])
    return json.loads(line[6:])


def new_run(args):
    os.environ["REBORN_WATER_HOME"] = tempfile.mkdtemp(prefix="new_water_")
    sys.path.insert(0, ROOT)
    from water.run import design_run, dxfnet, layout, zoning_run
    import time
    ns = {}
    exec(PICK, ns)
    T, t0 = {}, time.perf_counter()
    if args["kind"] == "kml":
        r = layout.run("cmp", open(args["path"], encoding="utf-8").read(), spacing=args["spacing"])
        assert r["ok"], r
    else:
        dxfnet.import_dxf("cmp", args["path"], args["pipes"], args["mhs"], args["levels"], args["epsg"])
        dxfnet.repair("cmp")                                         # the page's Repair before the zoning
    T["layout" if args["kind"] == "kml" else "import"] = time.perf_counter() - t0
    t0 = time.perf_counter()
    req = dict(args["req"], name="cmp")
    z = ns["safe"](zoning_run.run_zoning, "cmp", req)
    T["zoning"] = time.perf_counter() - t0
    t0 = time.perf_counter()
    d = ns["safe"](design_run.run_design, "cmp", req)
    T["design"] = time.perf_counter() - t0
    return dict(json.loads(json.dumps(ns["pick"](z, d))), _t=T)


def walk(a, b, path, out):
    if len(out) >= 40:
        return
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b), key=str):
            if k not in a or k not in b:
                out.append(f"{path}/{k}: only {'new' if k not in a else 'old'}")
            else:
                walk(a[k], b[k], f"{path}/{k}", out)
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            out.append(f"{path}: {len(a)} items vs {len(b)}")
        for i, (x, y) in enumerate(zip(a, b)):
            walk(x, y, f"{path}[{i}]", out)
    elif isinstance(a, float) or isinstance(b, float):
        if a is None or b is None or abs(float(a) - float(b)) > 1e-6:
            out.append(f"{path}: {a} vs {b}")
    elif a != b:
        out.append(f"{path}: {str(a)[:100]} vs {str(b)[:100]}")


def _ohts(path):
    if not path:
        return []
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def show_times(o, n):
    """Each step's seconds in the old app and this one (12-Dec-2026: old vs new timing), and the share."""
    to, tn = o.pop("_t", {}), n.pop("_t", {})
    print(f"{'step':10s} {'old s':>8s} {'new s':>8s} {'new/old':>8s}")
    for k in ("layout", "import", "zoning", "design"):
        if k in to or k in tn:
            a, b = to.get(k, 0.0), tn.get(k, 0.0)
            print(f"{k:10s} {a:8.2f} {b:8.2f} {b / a if a else 0:8.2f}")
    a, b = sum(to.values()), sum(tn.values())
    print(f"{'total':10s} {a:8.2f} {b:8.2f} {b / a if a else 0:8.2f}")


if __name__ == "__main__":
    a = sys.argv
    if len(a) >= 3 and a[1] == "water":
        args = {"kind": "kml", "path": os.path.abspath(a[2]), "spacing": float(a[3]) if len(a) > 3 else 0.0,
                "req": {**dict(REQ, pop_total=float(a[4]) if len(a) > 4 else 20000, ohts=_ohts(a[5] if len(a) > 5 else "")),
                        **(_ohts(a[6]) if len(a) > 6 else {})}}
    elif len(a) >= 7 and a[1] == "water-dxf":
        lay = lambda s: [x for x in s.split(",") if x]                       # noqa: E731
        args = {"kind": "dxf", "path": os.path.abspath(a[2]), "pipes": lay(a[3]), "mhs": lay(a[4]), "levels": lay(a[5]),
                "epsg": a[6], "req": dict(REQ, pop_total=float(a[7]) if len(a) > 7 else 50000,
                                          ohts=_ohts(a[8] if len(a) > 8 else ""))}
    else:
        print(__doc__)
        sys.exit(2)
    o, n = old_run(args), new_run(args)
    show_times(o, n)
    diffs = []
    walk(o, n, "", diffs)
    for x in diffs:
        print(x)
    d = o["design"]
    print(f"zoning ok={o['zoning'].get('ok')} zones={len(o['zoning'].get('zones') or [])}; design ok={d.get('ok')} "
          f"pipes={len(d.get('pipes') or [])} nodes={len(d.get('nodes') or [])}{' (' + d['error'] + ')' if d.get('error') else ''}; "
          f"{len(diffs)} differences")
    sys.exit(1 if diffs else 0)
