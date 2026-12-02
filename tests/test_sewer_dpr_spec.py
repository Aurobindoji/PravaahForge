"""The sewer DPR's sheets from their specs (sewer/out/dpr/spec.py, rules/dpr_sheets/*.json): placeholders, looks,
repeated rows - and every spec file a sheet of the DPR. The workbook itself stays the same as before the move
(tools/dpr_golden.py sewer check: every cell's value, format, fill, font, border, alignment, merges, widths, heights,
page setup - 0 differences on 1-Dec-2026 for the sample at 30 / 0 m, with and without pumping stations)."""
import glob
import json
import os
import re
from types import SimpleNamespace

import pytest
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

from sewer.out.dpr import spec


def builder():
    wb = Workbook()
    wb.remove(wb.active)
    thin = Side(style="thin")

    def sheet(name, heading, ncols):
        ws = wb.create_sheet(name)
        ws.cell(1, 1, "=Project!$C$4")
        ws.cell(2, 1, heading)
        return ws

    def header(ws, r, names, widths=None):
        for c, h in enumerate(names, 1):
            ws.cell(r, c, h).font = Font(bold=True)
    return SimpleNamespace(wb=wb, sheet=sheet, header=header, yellow=PatternFill("solid", fgColor="FFF2CC"),
                           head=PatternFill("solid", fgColor="D9E1F2"), bold=Font(bold=True), big=Font(bold=True, size=12),
                           italic=Font(italic=True), red=Font(italic=True, color="C00000"),
                           box=Border(left=thin, right=thin, top=thin, bottom=thin), wrap=Alignment(wrap_text=True),
                           center=Alignment(horizontal="center"), hcenter=Alignment(horizontal="center"))


def test_a_sheet_from_its_spec():
    B = builder()
    sp = {"name": "T", "sheet": ["Heading of {town}", 3], "widths": {"B": 40}, "header": [4, ["No", "{what}"]],
          "cells": [["A5", "{n}"], ["B5", "={PR[title]}&\" - {{x}}\"", {"fmt": "0.00", "fill": "yellow"}],
                    ["C5", "{n} nos", {"font": "italic", "border": "box"}]],
          "repeat": [{"items": "rows", "row": 7, "cells": [["A", "{item[0]}"], ["B", "=C{r}*2", {"fmt": "#,##0"}]]}],
          "merge": ["A9:C9"], "heights": {"9": 30}, "box": ["A7:B8"]}
    ws = spec.write(B, sp, {"town": "Springfield", "what": "Item", "n": 12, "PR": {"title": "Project!$C$4"},
                            "rows": [(1, "a"), (2.5, "b")]})
    assert ws["A2"].value == "Heading of Springfield" and ws["B4"].value == "Item" and ws.column_dimensions["B"].width == 40
    assert ws["A5"].value == 12                                    # one placeholder: the value itself
    assert ws["B5"].value == '=Project!$C$4&" - {x}"' and ws["B5"].number_format == "0.00"
    assert ws["B5"].fill.fgColor.rgb.endswith("FFF2CC") and ws["C5"].value == "12 nos" and ws["C5"].font.i
    assert [ws["A7"].value, ws["A8"].value, ws["B8"].value] == [1, 2.5, "=C8*2"]
    assert ws["A8"].border.left.style == "thin" and "A9:C9" in ws.merged_cells and ws.row_dimensions[9].height == 30
    with pytest.raises(ValueError):                                # only the builder's looks
        spec.write(B, {"name": "U", "cells": [["A1", 1, {"fill": "pink"}]]})


def test_every_spec_is_a_sheet_of_the_dpr():
    files = glob.glob(os.path.join(spec.SPEC_DIR, "*.json"))
    assert files
    for f in files:
        with open(f, encoding="utf-8") as fh:
            sp = json.load(fh)
        name = re.sub(r"\{[^{}]*\}", "", sp["name"])         # "EM TS {tag}": a sheet per station
        assert os.path.basename(f) == spec.file_name(name)
        assert spec.load(name) == sp
        for c in sp.get("cells") or []:
            assert len(c) in (2, 3) and isinstance(c[0], str)


def test_the_project_sheets_labels_are_those_an_earlier_dpr_is_read_by():
    """front._previous finds the texts typed in an earlier DPR by their labels (TEXTS / COVER): the spec writes the same."""
    from sewer.out.dpr import front
    labels = [c[1] for it in spec.load("Project")["flow"]["items"] for c in it.get("cells") or [] if c[0] == "B"]
    for _, label, _ in front.TEXTS + front.COVER:
        assert label in labels


def test_a_flow_keeps_its_rows_and_cells():
    B = builder()
    sp = {"name": "F", "flow": {"row": 3, "ref_sheet": "F", "items": [
        {"key": "a", "ref": "C", "cells": [["B", "a"], ["C", "{v}"]]}, {"skip": 1},
        {"each": "xs", "key": "x", "min": 1, "cells": [["B", "{item[y]}"], ["C", "=C{p}+1", {"when": "item[z]"}]]},
        {"key": "s", "cells": [["C", "=SUM(C{row[x_first]}:C{row[x_last]})+{at[a]}"]]},
        {"when": "!xs", "cells": [["B", "none"]]}]}}
    ctx = {"v": 5, "xs": [{"y": 1}, {"y": 2, "z": True}]}
    ws = spec.write(B, sp, ctx)
    assert ctx["refs"]["a"] == "F!$C$3" and ctx["refs"]["x"] == (5, 6) and ctx["row"]["s"] == 7 and ctx["end"] == 8
    assert ws["C5"].value is None and ws["C6"].value == "=C5+1" and ws["C7"].value == "=SUM(C5:C6)+$C$3"
    ctx = {"v": 5, "xs": []}
    ws = spec.write(B, dict(sp, name="G"), ctx)
    assert ctx["refs"]["x"] == (5, 4) and ctx["row"]["s"] == 6 and ws["B7"].value == "none"   # an empty list: "min" rows
