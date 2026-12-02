"""The DPR workbook of this app against its own earlier output, in every detail - the guard while the DPR writers move
onto sheet specs (BLUEPRINT 7, milestone 4: "from the sheets' spec"; user 1-Dec-2026: sheet by sheet, 0 differences).

    python tools/dpr_golden.py sewer save      the DPRs of the cases below written now -> build/golden_dpr/<case>.json
    python tools/dpr_golden.py sewer check     written again and compared with the saved ones

Where compare_dpr.py (old app vs this one) looks at a cell's value / formula, number format and fill, this also
compares its font, border, alignment and protection, the merged ranges, column widths, row heights, the sheet order and
each sheet's page setup / print titles. Texts with a date / time / path are masked as in compare_dpr.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import compare_dpr  # noqa: E402

ROOT = os.path.dirname(HERE)
GOLDEN = os.environ.get("PFR_GOLDEN") or os.path.join(ROOT, "build", "golden_dpr")
SAMPLE = os.path.join(ROOT, "samples", "sample_area.kml")
# a real drawing of the user: read only, never changed, never in the repo; its case by hand (a few minutes)
WARD_DXF = os.path.join(ROOT, "build", "ward_sample.dxf")    # made by tools/ward_sample_dxf.py when not there
STEEP_DXF = os.path.join(ROOT, "build", "steep_10.dxf")
REAL = os.environ.get("PFR_REAL_DXF") or ""    # the drawing's path: set PFR_REAL_DXF (never in the repository)
CASES = {
    "sewer": {
        "sample_30": {"mod": "sewer", "kind": "kml", "path": SAMPLE, "spacing": 30.0, "req": dict(compare_dpr.SEWER_REQ, stp="")},
        "sample_30_stp": {"mod": "sewer", "kind": "kml", "path": SAMPLE, "spacing": 30.0,
                          "req": dict(compare_dpr.SEWER_REQ, stp="MH-19")},
        "sample_30_stp_T2": {"mod": "sewer", "kind": "kml", "path": SAMPLE, "spacing": 30.0, "opt": "T2",
                             "req": dict(compare_dpr.SEWER_REQ, stp="MH-19")},
        "sample_30_census3": {"mod": "sewer", "kind": "kml", "path": SAMPLE, "spacing": 30.0,
                              "req": dict(compare_dpr.SEWER_REQ, stp="", pop_initial=40000, floating_pct=5,
                                          census=[[2001, 150000], [2011, 180000], [2021, 215000]])},
        "sample_30_census2": {"mod": "sewer", "kind": "kml", "path": SAMPLE, "spacing": 30.0,
                              "req": dict(compare_dpr.SEWER_REQ, stp="", pop_initial=40000, pop_method="arithmetical",
                                          census=[[2001, 150000], [2011, 180000]])},
        "sample_0": {"mod": "sewer", "kind": "kml", "path": SAMPLE, "spacing": 0.0, "req": dict(compare_dpr.SEWER_REQ, stp="")},
    },
    "water": {
        "sample_0": {"mod": "water", "kind": "kml", "path": SAMPLE, "spacing": 0.0,
                     "req": {"simulate": True, "pop_total": 20000, "ohts": []}},
        "sample_0_ohts": {"mod": "water", "kind": "kml", "path": SAMPLE, "spacing": 0.0,
                          "req": {"simulate": True, "pop_total": 60000, "ohts": [
                              {"name": "OHT-A", "lat": 25.3322, "lng": 82.9905, "capacity_kl": 300, "staging_m": 18,
                               "existing": "1"}]}},
    },
    "water-bulk": {                 # a bulk consumer (T1's bulk column and list) - python tools/dpr_golden.py water-bulk
        "sample_0_bulk": {"mod": "water", "kind": "kml", "path": SAMPLE, "spacing": 0.0,
                          "req": {"simulate": True, "pop_total": 30000, "ohts": [],
                                  "bulk": [{"name": "Hospital", "lat": 25.3322, "lng": 82.9905, "kld": "120", "peak": "2.5"}]}},
    },
    "water-wards": {                # the page's ward table, wards on the map, the town's list (sheets Wards, Town Wards,
        "sample_0_wards": {         # Ward Proj) - python tools/dpr_golden.py water-wards
            "mod": "water", "kind": "kml", "path": SAMPLE, "spacing": 0.0,
            "cities": [{"city": "Mocktown", "year": 2025, "census": [[2011, 1636569]], "rows": [
                {"no": "1", "name": "W1", "pop": 4000, "hh": 800, "area": 5, "census": 3500, "char": "Saturated (Core)"},
                {"no": "2", "name": "W2", "pop": 3000, "hh": 600, "area": 12, "census": 2700, "char": ""},
                {"no": "3", "name": "W3", "pop": 2500, "hh": 450, "area": 60, "census": 2000, "char": ""}]}],
            "req": {"simulate": True, "ohts": [], "base_year": "2027",
                    "ward_table": {"year": "2025", "citylist": "Mocktown", "rows": [
                        {"no": "1", "name": "W1", "pop": "4000", "hh": "800", "area": "5", "census": "3500",
                         "char": "Saturated (Core)"},
                        {"no": "2", "name": "W2", "pop": "3000", "hh": "600", "cov": "80", "area": "12", "census": "2700",
                         "char": ""}]},
                    "projection": {"base_pop": "", "census": "1991 1139236, 2001 1374963, 2011 1636569",
                                   "method": "arithmetical"},
                    "wards": [{"ward_no": "1", "name": "W1", "latlngs": [[25.3299, 82.9897], [25.3299, 82.9935],
                                                                          [25.3347, 82.9935], [25.3347, 82.9897]]},
                              {"ward_no": "2", "name": "W2", "latlngs": [[25.3299, 82.9935], [25.3299, 82.9972],
                                                                          [25.3347, 82.9972], [25.3347, 82.9935]]}]}},
        "sample_0_wards_geo": {"base": "sample_0_wards"},     # geometrical: Far-open balanced (sheet Wards A)
        "dxf_wards": {"base": "sample_0_wards", "mod": "water", "kind": "dxf", "path": WARD_DXF, "make": "ward_sample_dxf", "pipes": ["PIPE"],
                      "mhs": [], "levels": ["GL"], "epsg": "32644"},
    },
    "water-cwr": {                  # three OZs, one with a CWR (the sample's DXF, 60,000 spread by pipe length)
        "dxf_60000": {"mod": "water", "kind": "dxf", "path": WARD_DXF, "make": "ward_sample_dxf", "pipes": ["PIPE"],
                      "mhs": [], "levels": ["GL"], "epsg": "32644", "req": {"simulate": True, "pop_total": 60000, "ohts": []}},
    },
    "water-steep": {                # the sample's DXF on a 1 in 10 slope (70 m): K9 rising mains; a PRV given on the
        "dxf10_prv": {"mod": "water", "kind": "dxf", "path": STEEP_DXF, "make": "ward_sample_dxf", "make_args": [10.0],
                      "pipes": ["PIPE"], "mhs": [], "levels": ["GL"], "epsg": "32644",       # page (its suggested place)
                      "req": {"simulate": True, "pop_total": 60000, "ohts": [], "use_prv": "1",
                              "prvs": [{"name": "PRV-1", "lat": 25.3343302, "lng": 82.9931804, "setting_m": 23.5}]}},
    },
    "water-census": {               # the town's census and the project's base-year population, no ward table (sheet T)
        "sample_0_census": {"mod": "water", "kind": "kml", "path": SAMPLE, "spacing": 0.0,
                            "req": {"simulate": True, "ohts": [], "base_year": "2027",
                                    "projection": {"base_pop": "25000", "method": "geometrical",
                                                   "census": "1991 1139236, 2001 1374963, 2011 1636569"}}},
    },
    "water-real": {                 # the user's drawing as a water network - python tools/dpr_golden.py water-real save|check
        "drawing": {"mod": "water", "kind": "dxf", "path": REAL, "pipes": ["PIPE"], "mhs": ["NODE"], "levels": ["NODE"],
                     "epsg": "32644", "req": {"simulate": True, "pop_total": 50000, "ohts": []}},
    },
    "sewer-real": {                 # python tools/dpr_golden.py sewer-real save|check
        "drawing": {"mod": "sewer", "kind": "dxf", "path": REAL, "pipes": ["PIPE"], "mhs": ["NODE"], "levels": ["NODE"],
                     "epsg": "32644", "req": dict(compare_dpr.SEWER_REQ, stp="", pop_total=50000)},
    },
}


def _side(s):
    return None if s is None or not s.style else [s.style, s.color.rgb if s.color is not None and s.color.type == "rgb" else None]


def dump(path):
    import openpyxl
    from openpyxl.utils import get_column_letter
    wb = openpyxl.load_workbook(path)
    out = {"order": wb.sheetnames, "sheets": {}}
    for ws in wb.worksheets:
        cells = {}
        for row in ws.iter_rows():
            for c in row:
                if c.value is None and not c.has_style:
                    continue
                v = c.value
                if isinstance(v, str) and not v.startswith("="):
                    v = compare_dpr.VOLATILE.sub("<v>", v)
                elif hasattr(v, "isoformat"):
                    v = "<date>"
                f, a, b = c.font, c.alignment, c.border
                cells[c.coordinate] = [
                    v, c.number_format,
                    [c.fill.fill_type, c.fill.fgColor.rgb if c.fill.fgColor is not None else None] if c.fill and c.fill.fill_type else None,
                    [f.name, f.sz, bool(f.b), bool(f.i), f.u, f.color.rgb if f.color is not None and f.color.type == "rgb" else None],
                    [a.horizontal, a.vertical, bool(a.wrap_text), a.indent, a.text_rotation],
                    [_side(b.left), _side(b.right), _side(b.top), _side(b.bottom)],
                ]
        ps = ws.page_setup
        out["sheets"][ws.title] = {
            "cells": cells,
            "merged": sorted(str(r) for r in ws.merged_cells.ranges),
            "widths": {k: [d.width, bool(d.hidden)] for k, d in ws.column_dimensions.items() if d.width or d.hidden},
            "heights": {str(k): d.height for k, d in ws.row_dimensions.items() if d.height},
            "page": [ps.paperSize, ps.orientation, ps.fitToWidth, ps.fitToHeight, ps.blackAndWhite,
                     str(ws.print_area), str(ws.print_title_rows), ws.freeze_panes],
            "max": [ws.max_row, ws.max_column, get_column_letter(ws.max_column)],
        }
    return out


def diff(a, b, limit=40):
    out = []
    if a["order"] != b["order"]:
        out.append(f"order: {a['order']} vs {b['order']}")
    for s in a["sheets"]:
        if s not in b["sheets"]:
            out.append(f"{s}: missing")
            continue
        x, y = a["sheets"][s], b["sheets"][s]
        for k in ("merged", "widths", "heights", "page", "max"):
            if x[k] != y[k]:
                out.append(f"{s} {k}: {str(x[k])[:160]} vs {str(y[k])[:160]}")
        for c in sorted(set(x["cells"]) | set(y["cells"])):
            if x["cells"].get(c) != y["cells"].get(c):
                out.append(f"{s}!{c}: {str(x['cells'].get(c))[:140]} vs {str(y['cells'].get(c))[:140]}")
                if len(out) >= limit:
                    return out
    return out


def make(case):
    if case.get("make") and not os.path.isfile(case["path"]):
        __import__(case["make"]).write(case["path"], *case.get("make_args", ()))
    path = compare_dpr.new_run(case)
    # new_run imports the program once: the next case of the same process reuses it (its own temporary home)
    return json.loads(json.dumps(dump(path), default=str))


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in CASES or sys.argv[2] not in ("save", "check"):
        print(__doc__)
        sys.exit(2)
    mod, act = sys.argv[1], sys.argv[2]
    if mod.endswith("-real") and not os.path.isfile(REAL):
        sys.exit("set PFR_REAL_DXF to the drawing's path (a drawing of the user: read only, never in the repository)")
    for m in CASES:                               # a case of another's data: {"base": its name} + its own keys
        for name, case in CASES[m].items():
            if case.get("base"):
                CASES[m][name] = dict(CASES[m][case["base"]], **{k: v for k, v in case.items() if k != "base"})
    geo = CASES.get("water-wards", {}).get("sample_0_wards_geo")
    if geo:
        geo["req"] = dict(geo["req"], projection=dict(geo["req"]["projection"], method="geometrical"))
    os.makedirs(GOLDEN, exist_ok=True)
    bad = 0
    for name, case in CASES[mod].items():
        d = make(case)
        f = os.path.join(GOLDEN, f"{mod}_{name}.json")
        n = sum(len(s["cells"]) for s in d["sheets"].values())
        if act == "save":
            with open(f, "w", encoding="utf-8") as fh:
                json.dump(d, fh, ensure_ascii=False, default=str)
            print(f"{name}: saved {len(d['order'])} sheets, {n:,} cells")
            continue
        with open(f, encoding="utf-8") as fh:
            g = json.load(fh)
        ds = diff(g, d)
        bad += bool(ds)
        for x in ds:
            print("  " + x)
        print(f"{name}: {len(d['order'])} sheets, {n:,} cells; {len(ds)} differences")
    sys.exit(1 if bad else 0)
