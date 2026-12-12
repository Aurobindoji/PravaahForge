"""Zoning and design of the same KML / drawing through the old app (its folder in PFR_OLD_APP) and this one - are they equal?

    python tools/compare_design.py sewer KML [STP] [spacing]
    python tools/compare_design.py sewer-dxf DXF PIPES MHS LEVELS EPSG STP      (layers a,b; Repair run first)

Both run the page's path: layout (or DXF import), zoning options, the design of the first option. Compared: each
option (zones, pumping stations, pipe / total cost, the zone of every sewer), and of the design the summary, every
sewer (size, slope, length, flow, velocity, depths, inverts) and every manhole (invert, depth) - to 1e-6.
"""
import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OLD = os.environ.get("PFR_OLD_APP") or ""         # the old app's folder: set PFR_OLD_APP
OLD_PY = os.path.join(OLD, ".venv", "Scripts", "python.exe")
REQ = {"joint": "ss", "sewage_lpcd": 108, "start_depth": 0.7}

PICK = r'''
def pick(z, d):
    opts = [{k: o.get(k) for k in ("option", "rank", "zones", "pumping", "pumping_for_depth", "max_depth", "pipe_lakh",
                                   "total_lakh", "cuts", "conduit_zone")} for o in z["options"]]
    sew = {s["label"]: {k: s.get(k) for k in ("D", "slope", "length", "q", "v", "depth_up", "depth_dn", "il_up", "il_dn",
                                               "from", "to", "dd")} for s in d.get("sewers") or []}
    mh = {m["label"]: {k: m.get(k) for k in ("invert", "depth", "gl")} for m in d.get("manholes") or []}
    summ = {k: v for k, v in (d.get("summary") or {}).items()}
    return {"options": opts, "summary": summ, "sewers": sew, "manholes": mh, "zlog_ok": z.get("ok"), "dok": d.get("ok"),
            "dlog": d.get("log") if not d.get("ok") else ""}
'''

OLD_RUN = r'''
import json, os, sys
sys.path.insert(0, r"%(old)s")
from sewer_app.web import server
from sewer_app.run import zoning_run, design_run
from sewer_app.web.server import catalogs
''' + PICK + r'''
import time
T, t0 = {}, time.perf_counter()
args = json.loads(sys.argv[1])
if args["kind"] == "kml":
    kml = open(args["path"], encoding="utf-8").read()
    r = server.run_layout("cmp", kml, gl_mode="spots", snap=1.0, spacing=args["spacing"])
else:
    r = server.net_import({"path": args["path"], "name": "cmp", "pipe_layers": args["pipes"], "mh_layers": args["mhs"],
                           "level_layers": args["levels"], "epsg": args["epsg"]})
    server.net_call("/api/net_repair", {"name": "cmp"}, {})          # the page's Repair before the zoning
T["layout" if args["kind"] == "kml" else "import"] = time.perf_counter() - t0; t0 = time.perf_counter()
req = dict(args["req"], name="cmp", catalog=catalogs()[0]["name"])
z = zoning_run.run_zoning("cmp", req)
T["zoning"] = time.perf_counter() - t0; t0 = time.perf_counter()
if not z.get("ok"):
    print("RESULT" + json.dumps({"error": z.get("log")})); sys.exit()
d = design_run.run_design("cmp", dict(req, option=z["options"][0]["option"]))
T["design"] = time.perf_counter() - t0
print("RESULT" + json.dumps(dict(pick(z, d), _t=T)))
'''


def old_run(args):
    home = tempfile.mkdtemp(prefix="old_sewer_")
    env = dict(os.environ, SEWER_APP_HOME=home, PYTHONIOENCODING="utf-8")
    out = subprocess.run([OLD_PY, "-c", OLD_RUN % {"old": OLD}, json.dumps(args)], env=env, capture_output=True,
                         text=True, encoding="utf-8", check=False)
    line = next((x for x in out.stdout.splitlines() if x.startswith("RESULT")), None)
    if not line:
        raise SystemExit("old app failed:\n" + out.stdout[-3000:] + out.stderr[-3000:])
    r = json.loads(line[6:])
    if "error" in r:
        raise SystemExit("old app: " + str(r["error"])[-2000:])
    return r


def new_run(args):
    os.environ["REBORN_SEWER_HOME"] = tempfile.mkdtemp(prefix="new_sewer_")
    sys.path.insert(0, ROOT)
    from sewer.data.inputs import catalogs
    from sewer.run import design_run, dxfnet, layout, zoning_run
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
    req = dict(args["req"], name="cmp", catalog=catalogs()[0]["name"])
    z = zoning_run.run_zoning("cmp", req)
    T["zoning"] = time.perf_counter() - t0
    t0 = time.perf_counter()
    if not z.get("ok"):
        raise SystemExit("new app: " + str(z.get("log"))[-2000:])
    d = design_run.run_design("cmp", dict(req, option=z["options"][0]["option"]))
    T["design"] = time.perf_counter() - t0
    return dict(json.loads(json.dumps(ns["pick"](z, d))), _t=T)


def walk(a, b, path, out):
    if len(out) >= 30:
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
        out.append(f"{path}: {str(a)[:80]} vs {str(b)[:80]}")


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
    # --req=FILE: the page's other inputs (barriers, loops, crossings, edits, mode, max_depth ...) as JSON, for both apps
    extra = {}
    for x in [x for x in sys.argv if x.startswith("--req=")]:
        sys.argv.remove(x)
        with open(x[6:], encoding="utf-8") as fh:
            extra = json.load(fh)
    if len(sys.argv) >= 3 and sys.argv[1] == "sewer":
        args = {"kind": "kml", "path": os.path.abspath(sys.argv[2]),
                "spacing": float(sys.argv[4]) if len(sys.argv) > 4 else 30.0,
                "req": dict(REQ, stp=sys.argv[3] if len(sys.argv) > 3 else "")}
    elif len(sys.argv) >= 8 and sys.argv[1] == "sewer-dxf":
        lay = lambda s: [x for x in s.split(",") if x]                       # noqa: E731
        args = {"kind": "dxf", "path": os.path.abspath(sys.argv[2]), "pipes": lay(sys.argv[3]), "mhs": lay(sys.argv[4]),
                "levels": lay(sys.argv[5]), "epsg": sys.argv[6], "req": dict(REQ, stp=sys.argv[7], pop_total=50000)}
    else:
        print(__doc__)
        sys.exit(2)
    args["req"].update(extra)
    o, n = old_run(args), new_run(args)
    show_times(o, n)
    diffs = []
    walk(o, n, "", diffs)
    for x in diffs:
        print(x)
    print(f"{len(o['options'])} options, {len(o['sewers'])} sewers, {len(o['manholes'])} manholes designed; "
          f"{len(diffs)} differences")
    sys.exit(1 if diffs else 0)
