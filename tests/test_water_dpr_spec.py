"""The water DPR's sheets from their specs (water/out/dpr/spec.py - the water program's own copy, rules/dpr_sheets/*.json):
every spec file a sheet (or part) of the DPR, the spec's own looks, a framed page. The workbook itself stays the same as
before the move (tools/dpr_golden.py water check: every cell's value, format, fill, font, border, alignment, merges,
widths, heights, page setup - 0 differences, 1-Dec-2026)."""
import glob
import json
import os
import re
from types import SimpleNamespace

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

from water.out.dpr import spec


def builder():
    wb = Workbook()
    wb.remove(wb.active)
    thin = Side(style="thin")
    return SimpleNamespace(wb=wb, sheet=lambda n, h, c: wb.create_sheet(n), header=lambda ws, r, names: None,
                           yellow=PatternFill("solid", fgColor="FFF2CC"), head=PatternFill("solid", fgColor="D9E1F2"),
                           bold=Font(bold=True), big=Font(bold=True, size=12), italic=Font(italic=True),
                           red=Font(color="C00000"), box=Border(left=thin, right=thin, top=thin, bottom=thin),
                           wrap=Alignment(wrap_text=True), center=Alignment(horizontal="center"),
                           hcenter=Alignment(horizontal="center"))


def test_every_spec_is_a_sheet_of_the_dpr():
    files = glob.glob(os.path.join(spec.SPEC_DIR, "*.json"))
    assert files
    for f in files:
        with open(f, encoding="utf-8") as fh:
            sp = json.load(fh)
        name = re.sub(r"\{[^{}]*\}", "", sp["name"]).strip()   # "{name}": one spec, several sheets
        if name:
            assert os.path.basename(f) == spec.file_name(name) and spec.load(name) == sp
        else:                                    # one spec for several sheets: loaded by its file's name
            assert spec.load(os.path.basename(f)[:-5].replace("_", " ")) == sp


def test_a_framed_page_with_its_own_looks():
    B = builder()
    sp = {"name": "{name}", "fonts": {"t36": {"name": "Times New Roman", "size": 36, "bold": True}},
          "aligns": {"mc": {"horizontal": "center", "vertical": "center", "wrap_text": True}},
          "borders": {"dbl": {"bottom": "double"}}, "frame": ["A3:C6", "thick"], "row_heights": [[1, 8, 15]],
          "cells": [["A4", "{text}", {"font": "t36", "align": "mc"}], ["B8", "x", {"border": "dbl"}]],
          "merge": ["A4:C4"], "heights": {"4": 90}}
    ws = spec.write(B, sp, {"name": "Title", "text": "INDEX"})
    assert ws.title == "Title" and ws["A4"].value == "INDEX" and ws["A4"].font.sz == 36 and ws["A4"].font.name == "Times New Roman"
    assert ws["A3"].border.left.style == "thick" and ws["A3"].border.top.style == "thick" and ws["B5"].border.left is None
    assert ws["C6"].border.right.style == "thick" and ws["C6"].border.bottom.style == "thick"
    assert ws["B8"].border.bottom.style == "double" and ws.row_dimensions[2].height == 15 and ws.row_dimensions[4].height == 90


def test_the_dma_demand_rows_of_junctions_in_no_dma():
    """DMA Demand's row of an OZ's junctions in no DMA (none of the golden cases has it: the zoning puts every junction
    in a DMA): the OZ's population of T1 less its DMAs', or the whole OZ - the formulas the code wrote (1-Dec-2026)."""
    from openpyxl.utils import get_column_letter
    B = builder()
    PR = {k: f"Project!$C${i}" for i, k in enumerate(("floating", "lpcd", "losses", "floating_lpcd", "ppc", "pop_base",
                                                      "pop_mid", "pop_design"), 1)}
    part = {"no": "-", "share": "-", "ult": 100, "own": False, "init": None, "mid": None}
    ctx = {"PR": PR, "T1": {"fire_col": "J"}, "years": ["a", "b", "c"],
           "nums": [[get_column_letter(c), c] for c in range(1, 26)],
           "zones": [{"name": "Z1", "x2": 7, "dmas": [{"name": "D1", "parts": [part]}], "rest": "Not in a DMA", "less": True},
                     {"name": "Z2", "x2": 8, "dmas": [], "rest": "Whole zone (no DMA)", "less": False}]}
    ws = spec.write(B, spec.load("DMA Demand"), ctx)
    assert ws["A10"].value == "D1" and ws["A11"].value == "Not in a DMA" and ws["B11"].value == "-"
    assert ws["D11"].value == "=T1!D7-SUM(D10:D10)" and ws["F11"].value == "=T1!F7-SUM(F10:F10)"
    assert ws["S11"].value == "=IFERROR(T1!$J$7*F11/T1!$F$7,0)" and ws["D12"].value == "=SUM(D10:D11)"
    assert ws["A16"].value == "Whole zone (no DMA)" and ws["D16"].value == "=T1!D8" and ws["D17"].value == "=SUM(D16:D16)"
    assert ctx["row"]["rest_1"] == 11 and ctx["row"]["rest_2"] == 16 and ctx["row"]["tot_2"] == 17


def test_a_rising_main_whose_surge_its_class_cannot_take():
    """RM Design: a main whose head + surge exceeds even K9's MOP is marked in red (no golden case reaches it: the
    importer takes no more than +- 50 m of ground) - as the code wrote it."""
    B = builder()
    vals = [1, "TW-1", "OZ-1", "map", 500.0, 20.0, 90.0, "DI 200 K9", 1.5, 5.0, 95.0, 30.0, 1100.0, 170.0, 265.0, 200.0,
            "class / protection"]
    ctx = {"X": {k: 0.1 for k in ("interest", "pump_life", "pump_rs_per_kw", "standby", "efficiency", "minor", "specials",
                                  "energy_rs_per_kwh")}, "hrs": 20,
           "mains": [{"v": [[chr(64 + c), v, isinstance(v, float)] for c, v in enumerate(vals, 1)], "ok": False}],
           "tws": [{"name": "TW-1", "src": 18, "na": 0, "alts": [{"label": "DI 200 K9", "id": 200, "C": 140, "rate": 5000.0,
                                                                  "design": "design"}]}]}
    ws = spec.write(B, spec.load("RM Design"), ctx)
    assert ws["Q18"].value == "class / protection" and ws["Q18"].font.color.rgb.endswith("C00000")
    assert ws["H18"].value == "DI 200 K9" and ws["E18"].number_format == "#,##0.00" and ws["A18"].number_format == "General"
    assert ws["C22"].value == "DI 200 K9" and ws["O22"].value == '=IF(N22=MIN($N$22:$N$22),"least","")'
