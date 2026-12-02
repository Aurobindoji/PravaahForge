"""The Intze OHTs of the same water design from the old app (its folder in PFR_OLD_APP) and this one - are they equal?

    python tools/compare_intze.py KML [spacing] [pop_total] [ohts.json] [intze.json]
    python tools/compare_intze.py matrix          (tanks of 100 - 3000 KL, staging 12 - 30 m, other inputs; no network)

Both run the page's path (layout, zoning, design) and then the Intze button of every new OHT (DXF, PDF, the design
report and the design xlsx). Compared: the page's rows of each tank (sizes, quantities, warnings), its design report
line by line, every entity of its DXF (kind, layer, points, text) and every cell of its design xlsx. Texts holding a
date / time or a path are masked; the PDFs are pictures of the same DXF / report and are only checked to exist.
intze.json: the page's Intze inputs ({zone, sbc, soil, vb, fck, fckf, fy, depth, per}).
"""
import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OLD = os.environ.get("PFR_OLD_APP") or ""         # the old app's folder: set PFR_OLD_APP
OLD_PY = os.path.join(OLD, ".venv", "Scripts", "python.exe")

COMMON = r'''
import json, os, re
VOLATILE = re.compile(r"(?<![\d.])\d{1,2}[-/.]\d{1,2}[-/.]\d{4}(?![\d.])|(?<![\d.:])\d{1,2}:\d{2}(?::\d{2})?(?![\d.:])"
                      r"|[A-Za-z]:[\\/][^\s'\"]*|\d{8}_\d{4,6}")
def mask(v):
    return VOLATILE.sub("<v>", v) if isinstance(v, str) else v
def rnd(v):
    if isinstance(v, float):
        return round(v, 6)
    if isinstance(v, (list, tuple)):
        return [rnd(x) for x in v]
    if hasattr(v, "x") and hasattr(v, "y"):
        return [round(v.x, 6), round(v.y, 6), round(getattr(v, "z", 0.0), 6)]
    return mask(v)
def dxf_rows(path):
    import ezdxf
    doc = ezdxf.readfile(path)
    rows = []
    for e in doc.modelspace():
        a = e.dxfattribs()
        for k in ("handle", "owner"):
            a.pop(k, None)
        row = [e.dxftype(), {k: rnd(v) for k, v in sorted(a.items())}]
        if e.dxftype() == "LWPOLYLINE":
            row.append(rnd([list(p) for p in e.get_points()]))
        elif e.dxftype() == "MTEXT":
            row.append(mask(e.text))
        elif e.dxftype() == "HATCH":
            row.append(len(e.paths))
        rows.append(row)
    return rows
def xlsx_rows(path):
    import openpyxl
    wb = openpyxl.load_workbook(path)
    return {ws.title: [[mask(c.value) if not hasattr(c.value, "isoformat") else "<date>" for c in r]
                       for r in ws.iter_rows()] for ws in wb.worksheets}
def pack(r, design_of, report_of):
    out = {"log": r.get("log"), "tanks": []}
    for t in r["ohts"]:
        f = {k: os.path.join(r["folder"], v) for k, v in t["files"].items()}
        out["tanks"].append({"row": {k: v for k, v in t.items() if k != "files"},
                             "files": sorted(f), "exist": all(os.path.isfile(p) for p in f.values()),
                             "dxf": dxf_rows(f["dxf"]), "xlsx": xlsx_rows(f["xlsx"]) if "xlsx" in f else None,
                             "report": [[k, mask(x)] for k, x in report_of(t)]})
    return out
'''

OLD_RUN = r'''
import sys
sys.path.insert(0, r"%(old)s")
''' + COMMON + r'''
from water_app.web import server
from water_app.run import zoning_run, design_run
from water_app.intze import api, calc
from water_app.intze import design as intze
args = json.loads(sys.argv[1])
assert server.run_layout("cmp", open(args["path"], encoding="utf-8").read(), gl_mode="spots", snap=1.0,
                         spacing=args["spacing"]).get("ok")
req = dict(args["req"], name="cmp")
zoning_run.run_zoning("cmp", req)
d = design_run.run_design("cmp", req)
r = api.export_all("cmp", req)
opts, per = api.settings(req)
def report_of(t):
    o = dict(opts, **({"sbc_kn_m2": per[t["name"]]} if t["name"] in per else {}))
    return calc.report(intze.design(t["capacity_kl"], t["staging_m"], api.swd_of(t["capacity_kl"]), o))
print("RESULT" + json.dumps(pack(r, None, report_of), default=str))
'''


MATRIX = [(100, 12, {}), (250, 15, {"zone": "II"}), (500, 18, {"zone": "IV", "sbc_kn_m2": 80}),
          (750, 20, {"soil_type": "III", "fck": 35}), (1000, 22, {"zone": "V", "wind_vb": 50}), (1200, 22, {"zone": "V", "wind_vb": 50, "sbc_kn_m2": 300}),
          (1500, 25, {"sbc_kn_m2": 200, "founding_depth_m": 3.0}), (2000, 28, {"fy": 415, "fck_found": 30}),
          (3000, 30, {"zone": "III", "soil_type": "I"})]

OLD_MATRIX = r'''
import sys, tempfile
sys.path.insert(0, r"%(old)s")
''' + COMMON + r'''
from water_app.intze import api, calc, drawing
from water_app.intze import design as intze
out = []
for cap, stg, o in json.loads(sys.argv[1]):
    try:
        res = intze.design(cap, stg, api.swd_of(cap), o)
    except ValueError as e:
        out.append({"cap": cap, "error": str(e), "dxf": [], "report": []})
        continue
    p = drawing.export(res, tempfile.mkdtemp(), "t", {"name": f"T{cap}", "scheme": ""}, pdf=False)
    out.append({"cap": cap, "warnings": res["warnings"], "q": intze.quantities(res), "dxf": dxf_rows(p["dxf"]),
                "xlsx": xlsx_rows(p["xlsx"]), "report": [[k, mask(x)] for k, x in calc.report(res)]})
print("RESULT" + json.dumps(out, default=str))
'''


def matrix():
    out = subprocess.run([OLD_PY, "-c", OLD_MATRIX % {"old": OLD}, json.dumps(MATRIX)], capture_output=True, text=True,
                         encoding="utf-8", check=False, env=dict(os.environ, PYTHONIOENCODING="utf-8"))
    line = next((x for x in out.stdout.splitlines() if x.startswith("RESULT")), None)
    if not line:
        raise SystemExit("old app failed:\n" + out.stdout[-3000:] + out.stderr[-3000:])
    old = json.loads(line[6:])
    sys.path.insert(0, ROOT)
    from water.intze import calc, drawing
    from water.intze import design as intze
    from water.run import intze_run
    ns = {}
    exec(COMMON, ns)
    new = []
    for cap, stg, o in MATRIX:
        try:
            res = intze.design(cap, stg, intze_run.swd_of(cap), o)
        except ValueError as e:
            new.append({"cap": cap, "error": str(e), "dxf": [], "report": []})
            continue
        p = drawing.export(res, tempfile.mkdtemp(), "t", {"name": f"T{cap}", "scheme": ""}, pdf=False)
        new.append({"cap": cap, "warnings": res["warnings"], "q": intze.quantities(res), "dxf": ns["dxf_rows"](p["dxf"]),
                    "xlsx": ns["xlsx_rows"](p["xlsx"]), "report": [[k, ns["mask"](x)] for k, x in calc.report(res)]})
    return old, json.loads(json.dumps(new, default=str))


def old_run(args):
    home = tempfile.mkdtemp(prefix="old_intze_")
    env = dict(os.environ, WATER_APP_HOME=home, PYTHONIOENCODING="utf-8")
    out = subprocess.run([OLD_PY, "-c", OLD_RUN % {"old": OLD}, json.dumps(args)], env=env, capture_output=True,
                         text=True, encoding="utf-8", check=False)
    line = next((x for x in out.stdout.splitlines() if x.startswith("RESULT")), None)
    if not line:
        raise SystemExit("old app failed:\n" + out.stdout[-3000:] + out.stderr[-3000:])
    return json.loads(line[6:])


def new_run(args):
    os.environ["REBORN_WATER_HOME"] = tempfile.mkdtemp(prefix="new_intze_")
    sys.path.insert(0, ROOT)
    from water.intze import calc
    from water.intze import design as intze
    from water.run import design_run, intze_run, layout, zoning_run
    ns = {}
    exec(COMMON, ns)
    assert layout.run("cmp", open(args["path"], encoding="utf-8").read(), spacing=args["spacing"])["ok"]
    req = dict(args["req"], name="cmp")
    zoning_run.run_zoning("cmp", req)
    design_run.run_design("cmp", req)
    r = intze_run.export_all("cmp", req)
    opts, per = intze_run.settings(req)

    def report_of(t):
        o = dict(opts, **({"sbc_kn_m2": per[t["name"]]} if t["name"] in per else {}))
        return calc.report(intze.design(t["capacity_kl"], t["staging_m"], intze_run.swd_of(t["capacity_kl"]), o))
    return json.loads(json.dumps(ns["pack"](r, None, report_of), default=str))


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


def _json(path, default):
    if not path:
        return default
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


if __name__ == "__main__":
    a = sys.argv
    if len(a) == 2 and a[1] == "matrix":
        o, n = matrix()
        diffs = []
        walk(o, n, "", diffs)
        for x in diffs:
            print(x)
        print(f"{len(o)} tanks ({', '.join(str(t['cap']) + (' refused' if 'error' in t else '') for t in o)} KL), {sum(len(t['dxf']) for t in o):,} DXF "
              f"entities, {sum(len(t['report']) for t in o):,} report lines; {len(diffs)} differences")
        sys.exit(1 if diffs else 0)
    if len(a) < 2:
        print(__doc__)
        sys.exit(2)
    args = {"path": os.path.abspath(a[1]), "spacing": float(a[2]) if len(a) > 2 else 30.0,
            "req": {"pop_total": float(a[3]) if len(a) > 3 else 20000, "ohts": _json(a[4] if len(a) > 4 else "", []),
                    "intze": _json(a[5] if len(a) > 5 else "", {})}}
    o, n = old_run(args), new_run(args)
    diffs = []
    walk(o, n, "", diffs)
    for x in diffs:
        print(x)
    ents = sum(len(t["dxf"]) for t in o["tanks"])
    print(f"{len(o['tanks'])} tanks ({', '.join(t['row']['name'] + ' ' + str(t['row']['capacity_kl']) + ' KL' for t in o['tanks'])}), "
          f"{ents:,} DXF entities, files {'all there' if all(t['exist'] for t in n['tanks']) else 'MISSING'}; "
          f"{len(diffs)} differences")
    sys.exit(1 if diffs or not o["tanks"] else 0)
