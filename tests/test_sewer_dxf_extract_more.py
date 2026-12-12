"""Sewer DXF extraction's less used paths (sewer/net/dxf_extract.py; coverage 12-Dec-2026): a drawing with a second
part, a loop, a line ending on another, a label used twice, a closed line on the pipe layer, IL texts above the GL and
shallow - each reported; the GL layer guessed when none is given; the IL layer offered; the CSV / Excel files and the
command line; the scale from the written lengths applied to every row."""
import csv
import os
import sys

import ezdxf
import openpyxl
import pytest

from sewer.net import dxf_extract

from test_sewer_dxf import GLS, MHS, make_dxf


def messy(path):
    make_dxf(path)
    doc = ezdxf.readfile(path)
    msp = doc.modelspace()
    doc.layers.add("IL")
    msp.add_line(MHS["MH-5"], MHS["MH-1"], dxfattribs={"layer": "PIPE"})                # a loop 1-2-3-4-5-1
    msp.add_line((15.0, 12.0), (15.0, 0.0), dxfattribs={"layer": "PIPE"})              # ends on the 1-2 line
    msp.add_line((200.0, 0.0), (230.0, 0.0), dxfattribs={"layer": "PIPE"})             # a second part ...
    for lab, x in (("MH-7", 200.0), ("MH-7", 230.0)):                                   # ... its label twice
        msp.add_circle((x, 0.0), 0.6, dxfattribs={"layer": "MH"})
        msp.add_text(lab, dxfattribs={"layer": "MH", "insert": (x + 1.0, 1.0), "height": 0.8})
        msp.add_text("84.90", dxfattribs={"layer": "GL", "insert": (x + 1.0, -1.5), "height": 0.8})
    msp.add_lwpolyline([(100, 100), (110, 100), (110, 110), (100, 110)], close=True, dxfattribs={"layer": "PIPE"})
    msp.add_text("IL 85.80", dxfattribs={"layer": "IL", "insert": (1.0, -3.0), "height": 0.8})       # above MH-1's GL
    msp.add_text("IL 84.70", dxfattribs={"layer": "IL", "insert": (31.0, 27.0), "height": 0.8})      # MH-3: 0.30 deep
    for (x, y), g in ((MHS["MH-2"], GLS["MH-2"]), (MHS["MH-6"], GLS["MH-6"]), (MHS["MH-4"], GLS["MH-4"])):
        msp.add_text(f"IL {g - 2.0:.2f}", dxfattribs={"layer": "IL", "insert": (x + 1.0, y - 3.0), "height": 0.8})
    doc.saveas(path)
    return path


@pytest.fixture
def ex(tmp_path):
    return dxf_extract.extract(messy(str(tmp_path / "messy.dxf")), ["PIPE"], ["MH"], [], il_layers=["IL"])


def test_the_drawings_faults_are_reported(ex):
    kinds = {p["Problem"].split(" (")[0] for p in ex["problems"]}
    assert any(k.endswith("separate parts") for k in kinds) and any("loop" in k for k in kinds)
    assert "line ends on another line without a node" in kinds
    assert "MH label used by more than one node" in kinds
    assert "IL not below the GL" in kinds and "IL shallow" in kinds
    assert ex["lvl_layers"] == ["GL"]                                    # guessed: no level layer given
    il = {r["Label"]: r["IL"] for r in ex["mh_rows"]}
    assert il["MH-2"] == pytest.approx(GLS["MH-2"] - 2.0) and il["MH-1"] is None
    assert not any(r["From"] == r["To"] for r in ex["co_rows"])          # the closed line is no sewer


def test_the_il_layer_is_offered(tmp_path):
    r = dxf_extract.gl_options(messy(str(tmp_path / "m.dxf")), ["PIPE"], ["MH"])
    assert r["ok"] and r["guess"] == ["GL"]
    assert [o["layer"] for o in r["il_options"]][:1] == ["IL"] and r["il_guess"] == ["IL"]


def test_files_and_command_line(tmp_path, ex, monkeypatch, capsys):
    f_mh, f_co, f_x = dxf_extract.write_outputs(ex, str(tmp_path / "out"), "m")
    with open(f_mh, encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == len(ex["mh_rows"]) and "IL" in rows[0]
    wb = openpyxl.load_workbook(f_x)
    assert wb.sheetnames == ["Manholes", "Conduits", "Problems"] and wb["Problems"].max_row == len(ex["problems"]) + 1
    p = messy(str(tmp_path / "cli.dxf"))
    monkeypatch.setattr(sys, "argv", ["dxf_extract", p, "--pipe-layers", "PIPE", "--mh-layers", "MH",
                                      "--out", str(tmp_path / "cli")])
    dxf_extract.main()
    out = capsys.readouterr().out
    assert "Written:" in out and os.path.isfile(tmp_path / "cli" / "cli_extract.xlsx")
    monkeypatch.setattr(sys, "argv", ["dxf_extract", p, "--pipe-layers", "NOPE"])
    with pytest.raises(SystemExit):
        dxf_extract.main()


def test_the_scale_from_the_lengths_reaches_every_row(tmp_path, monkeypatch):
    p = messy(str(tmp_path / "s.dxf"))
    plain = dxf_extract.extract(p, ["PIPE"], ["MH"], ["GL"])
    monkeypatch.setattr(dxf_extract, "edge_scale", lambda texts, edges: (2.0, 30))
    big = dxf_extract.extract(p, ["PIPE"], ["MH"], ["GL"])
    assert big["scale"] == 2.0 and plain["scale"] == 1.0
    a = {r["Label"]: r for r in plain["mh_rows"]}
    for r in big["mh_rows"]:
        assert r["X"] == pytest.approx(2 * a[r["Label"]]["X"]) and r["GL"] == a[r["Label"]]["GL"]
    assert sum(r["Length_m"] for r in big["co_rows"]) == pytest.approx(2 * sum(r["Length_m"] for r in plain["co_rows"]))
    assert any(s.startswith("Drawing     : not in metres - scaled x 2") for s in big["summary"])
