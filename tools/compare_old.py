"""The same input through the old app (its folder in PFR_OLD_APP, its page's path) and this one: are the results equal?

    python tools/compare_old.py sewer-layout|water-layout KML [gl_mode] [spacing]
    python tools/compare_old.py sewer-dxf|water-dxf DXF PIPE_LAYERS [MH_LAYERS] [LEVEL_LAYERS] [EPSG|local]  (a,b)

The old app runs in its own process with a temporary data folder; its network is read back from the CSV files its
layout writes. Nodes, sewers (ends, length, vertices), ground levels, population and the named points are compared
to 1 mm / 0.001 m.
"""
import csv
import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OLD = os.environ.get("PFR_OLD_APP") or ""         # the old app's folder: set PFR_OLD_APP
OLD_PY = os.path.join(OLD, ".venv", "Scripts", "python.exe")

OLD_LAYOUT = r'''
import json, os, sys
sys.path.insert(0, r"%(old)s")
from %(oldpkg)s.web import server
kml = open(sys.argv[1], encoding="utf-8").read()
r = server.run_layout("cmp", kml, gl_mode=sys.argv[2], snap=1.0, spacing=float(sys.argv[3]))
print("RESULT" + json.dumps({"ok": r.get("ok"), "log": r.get("log"), "marks": r.get("marks")}))
'''


def _old(mod):
    return ("sewer_app", "SEWER_APP_HOME") if mod == "sewer" else ("water_app", "WATER_APP_HOME")


def old_layout(kml_path, gl_mode, spacing, mod="sewer"):
    home = tempfile.mkdtemp(prefix=f"old_{mod}_")
    pkg, var = _old(mod)
    env = dict(os.environ, PYTHONIOENCODING="utf-8", **{var: home})
    code = OLD_LAYOUT % {"old": OLD, "oldpkg": pkg}
    out = subprocess.run([OLD_PY, "-c", code, kml_path, gl_mode, str(spacing)], env=env, capture_output=True,
                         text=True, encoding="utf-8", check=False)
    line = next((x for x in out.stdout.splitlines() if x.startswith("RESULT")), None)
    if not line:
        raise SystemExit("old app failed:\n" + out.stdout[-2000:] + out.stderr[-2000:])
    res = json.loads(line[6:])
    folder = os.path.join(home, "output", "cmp")
    nodes, conds, pop = {}, [], {}
    with open(os.path.join(folder, "cmp_layout_manholes.csv"), encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            nodes[r["Label"]] = {"xy": [float(r["X"]), float(r["Y"])], "ground": float(r["GL"]) if r["GL"] else None}
    with open(os.path.join(folder, "cmp_layout_conduits.csv"), encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            vs = [[float(a) for a in p.split()] for p in r["Vertices"].split(";") if p.strip()]
            conds.append({"label": r["Label"], "start_node": r["From"], "stop_node": r["To"],
                          "length_m": float(r["Length_m"]), "vertices": vs})
    pf = os.path.join(folder, "cmp_layout_population.csv")
    if os.path.isfile(pf):
        with open(pf, encoding="utf-8") as fh:
            pop = {r["Manhole"]: float(r["Population"]) for r in csv.DictReader(fh)}
    return {"nodes": nodes, "conduits": conds}, pop, res.get("marks") or []


def new_layout(kml_path, gl_mode, spacing, mod="sewer"):
    sys.path.insert(0, ROOT)
    import importlib
    layout_from_kml = importlib.import_module(f"{mod}.net.kml_layout").layout_from_kml
    r = layout_from_kml(open(kml_path, encoding="utf-8").read(), gl_mode=gl_mode, spacing=spacing)
    return r["network"], r["population"], r["marks"]


OLD_DXF = r"""
import json, os, sys
sys.path.insert(0, r"%(old)s")
from %(oldpkg)s.web import server
from %(oldpkg)s.net import netedit
from %(oldpkg)s.data import project
import time
lay = lambda s: [x for x in s.split(",") if x]
_t0 = time.perf_counter()
r = server.net_import({"path": sys.argv[1], "name": "cmpd", "pipe_layers": lay(sys.argv[2]), "mh_layers": lay(sys.argv[3]),
                       "level_layers": lay(sys.argv[4]), "epsg": sys.argv[5]})
if not r.get("ok", True) and "summary" not in r:
    print("RESULT" + json.dumps({"error": r.get("log")})); sys.exit()
_t = time.perf_counter() - _t0
net = netedit._tuples(project.net_state("cmpd")["net"])
print("RESULT" + json.dumps({"_t": _t, "nodes": {n: {"xy": v["xy"], "ground": v.get("ground")} for n, v in net["nodes"].items()},
                             "conduits": [{"label": k["label"], "start_node": k["start_node"], "stop_node": k["stop_node"],
                                           "length_m": k["length_m"], "vertices": k.get("vertices") or []} for k in net["conduits"]],
                             "outfalls": net["outfalls"]}))
"""


def old_dxf(path, pipes, mhs, levels, epsg, mod="sewer"):
    home = tempfile.mkdtemp(prefix=f"old_{mod}_")
    pkg, var = _old(mod)
    env = dict(os.environ, PYTHONIOENCODING="utf-8", **{var: home})
    out = subprocess.run([OLD_PY, "-c", OLD_DXF % {"old": OLD, "oldpkg": pkg}, path, pipes, mhs, levels, epsg], env=env,
                         capture_output=True, text=True, encoding="utf-8", check=False)
    line = next((x for x in out.stdout.splitlines() if x.startswith("RESULT")), None)
    if not line:
        raise SystemExit("old app failed:\n" + out.stdout[-2000:] + out.stderr[-2000:])
    r = json.loads(line[6:])
    if "error" in r:
        raise SystemExit("old app: " + str(r["error"]))
    return r


def new_dxf(path, pipes, mhs, levels, epsg, mod="sewer"):
    os.environ[f"REBORN_{mod.upper()}_HOME"] = tempfile.mkdtemp(prefix=f"new_{mod}_")
    sys.path.insert(0, ROOT)
    import importlib
    schema = importlib.import_module(f"{mod}.core.schema")
    project = importlib.import_module(f"{mod}.data.project")
    dxfnet = importlib.import_module(f"{mod}.run.dxfnet")
    import time
    lay = lambda s: [x for x in s.split(",") if x]                          # noqa: E731
    t0 = time.perf_counter()
    dxfnet.import_dxf("cmpd", path, lay(pipes), lay(mhs), lay(levels), epsg)
    net, _, _ = schema.load_network(project.path("cmpd", "network.json"))
    net["_t"] = time.perf_counter() - t0
    return net


def r3(v):
    return None if v is None else round(float(v), 3)


def compare(a, b):
    diffs = []
    if set(a["nodes"]) != set(b["nodes"]):
        diffs.append(f"node labels differ: old only {sorted(set(a['nodes']) - set(b['nodes']))[:5]}, "
                     f"new only {sorted(set(b['nodes']) - set(a['nodes']))[:5]}")
    for n in set(a["nodes"]) & set(b["nodes"]):
        x, y = a["nodes"][n], b["nodes"][n]
        if [r3(v) for v in x["xy"]] != [r3(v) for v in y["xy"]] or r3(x["ground"]) != r3(y["ground"]):
            diffs.append(f"node {n}: {x} != {y}")
    ca = {c["label"]: c for c in a["conduits"]}
    cb = {c["label"]: c for c in b["conduits"]}
    if set(ca) != set(cb):
        diffs.append(f"sewer labels differ: {len(ca)} vs {len(cb)}")
    for k in set(ca) & set(cb):
        x, y = ca[k], cb[k]
        same = (x["start_node"], x["stop_node"]) == (y["start_node"], y["stop_node"]) and r3(x["length_m"]) == r3(y["length_m"]) \
            and [[r3(v) for v in p[:2]] for p in x["vertices"]] == [[r3(v) for v in p[:2]] for p in y["vertices"]]
        if not same:
            diffs.append(f"sewer {k}: {x} != {y}")
    return diffs


if __name__ == "__main__" and len(sys.argv) >= 4 and sys.argv[1] in ("sewer-dxf", "water-dxf"):
    m = sys.argv[1].split("-")[0]
    dxf = os.path.abspath(sys.argv[2])
    a = sys.argv[3:] + [""] * 3
    on = old_dxf(dxf, a[0], a[1], a[2], a[3] or "local", m)
    nn = new_dxf(dxf, a[0], a[1], a[2], a[3] or "local", m)
    to, tn = on.pop("_t", 0.0), nn.pop("_t", 0.0)
    print(f"import: old {to:.2f} s, new {tn:.2f} s ({tn / to if to else 0:.2f} of the old)")
    d = compare(on, nn)
    if sorted(on["outfalls"]) != sorted(nn["outfalls"]):
        d.append(f"outfalls {on['outfalls']} vs {nn['outfalls']}")
    for x in d[:20]:
        print(x)
    print(f"{len(on['nodes'])} manholes, {len(on['conduits'])} sewers; {len(d)} differences")
    sys.exit(1 if d else 0)

if __name__ == "__main__":
    if len(sys.argv) < 3 or sys.argv[1] not in ("sewer-layout", "water-layout"):
        print(__doc__)
        sys.exit(2)
    m = sys.argv[1].split("-")[0]
    kml = os.path.abspath(sys.argv[2])
    gl = sys.argv[3] if len(sys.argv) > 3 else "spots"
    sp = float(sys.argv[4]) if len(sys.argv) > 4 else 30.0
    on, op, om = old_layout(kml, gl, sp, m)
    nn, np_, nm = new_layout(kml, gl, sp, m)
    d = compare(on, nn)
    pd = [f"population {k}: {op.get(k)} vs {np_.get(k)}" for k in set(op) | set(np_)
          if round(op.get(k) or 0, 2) != round(np_.get(k) or 0, 2)]   # the old CSV keeps 2 decimals
    md = [] if [(m["name"], m["manhole"]) for m in om] == [(m["name"], m["manhole"]) for m in nm] else [f"marks {om} vs {nm}"]
    for x in (d + pd + md)[:20]:
        print(x)
    print(f"{len(on['nodes'])} manholes, {len(on['conduits'])} sewers; {len(d) + len(pd) + len(md)} differences")
    sys.exit(1 if d or pd or md else 0)
