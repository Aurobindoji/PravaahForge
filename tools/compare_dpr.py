"""The DPR workbook of the same KML / drawing from the old app (its folder in PFR_OLD_APP) and this one - cell by cell.

    python tools/compare_dpr.py sewer KML [STP] [spacing]
    python tools/compare_dpr.py sewer-dxf DXF PIPES MHS LEVELS EPSG STP
    python tools/compare_dpr.py water KML [spacing] [pop_total] [ohts.json]
    python tools/compare_dpr.py water-dxf DXF PIPES MHS LEVELS EPSG [pop_total] [ohts.json]

Both run the page's path (layout or DXF import + Repair, zoning, design; the water DPR on its Export DPR button) and
the two workbooks are compared: the sheets, and in every sheet every cell's value or formula, its number format and
its fill. Texts holding a date / time or a file path are left out.
"""
import json
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OLD = os.environ.get("PFR_OLD_APP") or ""         # the old app's folder: set PFR_OLD_APP
OLD_PY = os.path.join(OLD, ".venv", "Scripts", "python.exe")
SEWER_REQ = {"joint": "ss", "sewage_lpcd": 108, "start_depth": 0.7}

OLD_RUN = r'''
import json, os, sys
sys.path.insert(0, r"%(old)s")
args = json.loads(sys.argv[1])
if args["mod"] == "sewer":
    from sewer_app.web import server
    from sewer_app.run import zoning_run, design_run
    from sewer_app.web.server import catalogs
else:
    from water_app.web import server
    from water_app.run import zoning_run, design_run, results
if args["kind"] == "kml":
    r = server.run_layout("cmp", open(args["path"], encoding="utf-8").read(), gl_mode="spots", snap=1.0,
                          spacing=args["spacing"])
else:
    server.net_import({"path": args["path"], "name": "cmp", "pipe_layers": args["pipes"], "mh_layers": args["mhs"],
                       "level_layers": args["levels"], "epsg": args["epsg"]})
    server.net_call("/api/net_repair", {"name": "cmp"}, {})
req = dict(args["req"], name="cmp")
if args["mod"] == "sewer":
    req["catalog"] = catalogs()[0]["name"]
    z = zoning_run.run_zoning("cmp", req)
    d = design_run.run_design("cmp", dict(req, option=z["options"][0]["option"]))
    path = (d.get("files") or {}).get("dpr")
else:
    zoning_run.run_zoning("cmp", req)
    d = design_run.run_design("cmp", req)
    path = results.dpr_file("cmp", open_it=False)["path"] if d.get("ok") else None
print("RESULT" + json.dumps({"path": path, "log": d.get("log") if not d.get("ok") else ""}))
'''


def old_run(args):
    home = tempfile.mkdtemp(prefix="old_dpr_")
    env = dict(os.environ, SEWER_APP_HOME=home, WATER_APP_HOME=home, PYTHONIOENCODING="utf-8")
    out = subprocess.run([OLD_PY, "-c", OLD_RUN % {"old": OLD}, json.dumps(args)], env=env, capture_output=True,
                         text=True, encoding="utf-8", check=False)
    line = next((x for x in out.stdout.splitlines() if x.startswith("RESULT")), None)
    if not line:
        raise SystemExit("old app failed:\n" + out.stdout[-3000:] + out.stderr[-3000:])
    r = json.loads(line[6:])
    if not r["path"]:
        raise SystemExit("old app: no DPR\n" + str(r["log"])[-2000:])
    return r["path"]


def new_run(args):
    home = tempfile.mkdtemp(prefix="new_dpr_")
    os.environ["REBORN_SEWER_HOME"] = os.environ["REBORN_WATER_HOME"] = home
    sys.path.insert(0, ROOT)
    req = dict(args["req"], name="cmp")
    if args["mod"] == "sewer":
        from sewer.data.inputs import catalogs
        from sewer.run import design_run, dxfnet, layout, zoning_run
    else:
        from water.run import design_run, dxfnet, layout, results, zoning_run
    for c in args.get("cities") or []:             # a town's list of wards kept in this home (water: DPR Town Wards)
        from water.data import city_wards
        city_wards.save(c)
    if args["kind"] == "kml":
        assert layout.run("cmp", open(args["path"], encoding="utf-8").read(), spacing=args["spacing"])["ok"]
    else:
        dxfnet.import_dxf("cmp", args["path"], args["pipes"], args["mhs"], args["levels"], args["epsg"])
        dxfnet.repair("cmp")
    if args["mod"] == "sewer":
        req["catalog"] = catalogs()[0]["name"]
        z = zoning_run.run_zoning("cmp", req)
        opts = z["options"]                         # "opt": a zoning option by its name (else the first)
        o = next((x for x in opts if x["option"] == args.get("opt")), opts[0])
        d = design_run.run_design("cmp", dict(req, option=o["option"]))
        path = (d.get("files") or {}).get("dpr")
    else:
        zoning_run.run_zoning("cmp", req)
        d = design_run.run_design("cmp", req)
        path = results.dpr_file("cmp", open_it=False)["path"] if d.get("ok") else None
    if not path:
        raise SystemExit("new app: no DPR\n" + str(d.get("log"))[-2000:])
    return path


# only the date / time / path inside a text is masked - the rest of the text is still compared
VOLATILE = re.compile(r"(?<![\d.])\d{1,2}[-/.]\d{1,2}[-/.]\d{4}(?![\d.])|(?<![\d.:])\d{1,2}:\d{2}(?::\d{2})?(?![\d.:])"
                      r"|[A-Za-z]:[\\/][^\s'\"]*|\d{8}_\d{4,6}")


def cells(path):
    import openpyxl
    wb = openpyxl.load_workbook(path)
    out = {}
    for ws in wb.worksheets:
        rows = {}
        for row in ws.iter_rows():
            for c in row:
                v = c.value
                fill = c.fill.fgColor.rgb if c.fill and c.fill.fill_type else None
                if v is None and fill is None:
                    continue
                if isinstance(v, str) and not v.startswith("="):
                    v = VOLATILE.sub("<v>", v)
                elif hasattr(v, "isoformat"):
                    v = "<date>"
                rows[c.coordinate] = (v, c.number_format, str(fill))
        out[ws.title] = rows
    return out


def compare(a, b, limit=40):
    diffs = []
    if list(a) != list(b):
        diffs.append(f"sheets: {list(a)} vs {list(b)}")
    for s in a:
        if s not in b:
            continue
        for k in sorted(set(a[s]) | set(b[s])):
            x, y = a[s].get(k), b[s].get(k)
            if x == y:
                continue
            if x and y and isinstance(x[0], float) and isinstance(y[0], float) and abs(x[0] - y[0]) <= 1e-9 \
                    and x[1:] == y[1:]:
                continue
            diffs.append(f"{s}!{k}: {str(x)[:90]} vs {str(y)[:90]}")
            if len(diffs) >= limit:
                return diffs
    return diffs


def _ohts(path):
    if not path:
        return []
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


if __name__ == "__main__":
    a = sys.argv
    lay = lambda s: [x for x in s.split(",") if x]                           # noqa: E731
    if len(a) >= 3 and a[1] == "sewer":
        args = {"mod": "sewer", "kind": "kml", "path": os.path.abspath(a[2]),
                "spacing": float(a[4]) if len(a) > 4 else 30.0, "req": dict(SEWER_REQ, stp=a[3] if len(a) > 3 else "")}
    elif len(a) >= 8 and a[1] == "sewer-dxf":
        args = {"mod": "sewer", "kind": "dxf", "path": os.path.abspath(a[2]), "pipes": lay(a[3]), "mhs": lay(a[4]),
                "levels": lay(a[5]), "epsg": a[6], "req": dict(SEWER_REQ, stp=a[7], pop_total=50000)}
    elif len(a) >= 3 and a[1] == "water":
        args = {"mod": "water", "kind": "kml", "path": os.path.abspath(a[2]),
                "spacing": float(a[3]) if len(a) > 3 else 0.0,
                "req": {"simulate": True, "pop_total": float(a[4]) if len(a) > 4 else 20000,
                        "ohts": _ohts(a[5] if len(a) > 5 else "")}}
    elif len(a) >= 7 and a[1] == "water-dxf":
        args = {"mod": "water", "kind": "dxf", "path": os.path.abspath(a[2]), "pipes": lay(a[3]), "mhs": lay(a[4]),
                "levels": lay(a[5]), "epsg": a[6],
                "req": {"simulate": True, "pop_total": float(a[7]) if len(a) > 7 else 50000,
                        "ohts": _ohts(a[8] if len(a) > 8 else "")}}
    else:
        print(__doc__)
        sys.exit(2)
    po, pn = old_run(args), new_run(args)
    o, n = cells(po), cells(pn)
    diffs = compare(o, n)
    for x in diffs:
        print(x)
    print(f"{len(o)} sheets, {sum(len(v) for v in o.values()):,} cells; {len(diffs)} differences\nold: {po}\nnew: {pn}")
    sys.exit(1 if diffs else 0)
