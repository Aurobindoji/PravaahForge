"""SEWER twin (sewer/net/netedit/found.py): the drawing under the map and what the import found in it (user request
7-Dec-2026): the
drawing's pipe layers drawn into a picture at the network's place, kept with the project and drawn again when the
network is moved; each drawing text near the network marked used / left over, a left-over level offered as a GL; the
texts of a manholes-first import in the network's metres; an IL text used when its manhole has that IL."""
import base64
import io

import ezdxf
import pytest
from PIL import Image

from sewer.net import netedit
from sewer.run import dxfnet

from test_sewer_dxf import MHS, make_dxf


@pytest.fixture
def imported(tmp_path):
    p = str(tmp_path / "found.dxf")
    make_dxf(p)
    doc = ezdxf.readfile(p)
    msp = doc.modelspace()
    msp.add_text("MH-9", dxfattribs={"layer": "MH", "insert": (61.0, 31.0), "height": 0.8})     # a label nothing took
    msp.add_text("83.10", dxfattribs={"layer": "GL", "insert": (45.0, 45.0), "height": 0.8})    # a level nothing took
    msp.add_text("HD-110", dxfattribs={"layer": "MH", "insert": (15.0, 1.0), "height": 0.8})    # a size: neither
    msp.add_text("79", dxfattribs={"layer": "GL", "insert": (45.0, 10.0), "height": 0.8})       # a level without decimals
    msp.add_text("IL 83.60", dxfattribs={"layer": "IL", "insert": (1.0, -2.5), "height": 0.8})   # MH-1's IL
    msp.add_text("IL 70.00", dxfattribs={"layer": "IL", "insert": (45.0, 20.0), "height": 0.8})  # an IL nothing took
    msp.add_line((100.0, 100.0), (120.0, 100.0), dxfattribs={"layer": "ROAD"})
    doc.saveas(p)
    dxfnet.import_dxf("found one", p, ["PIPE"], ["MH"], ["GL"], "local", il_layers=["IL"])
    return "found_one"


def test_each_text_marked_used_or_left_over(imported):
    st = dxfnet.state(imported)
    tx = {t[2]: t for t in netedit._texts(st)}
    keys = ("MH-1", "85.50", "MH-9", "83.10", "HD-110", "79", "IL 83.60", "IL 70.00")
    got = dict(zip(keys, netedit.statuses(st, [tx[k] for k in keys])))
    assert got["MH-1"] == ("u", None) and got["85.50"] == ("u", 85.5)         # its name, its GL
    assert got["MH-9"] == ("l", None)                                          # a junction label nothing took
    assert got["83.10"] == ("g", 83.1)                                         # offered as a GL
    assert got["HD-110"] == ("", None)
    assert got["79"] == ("g", 79.0)                                            # on a level layer: a whole number too
    assert got["IL 83.60"] == ("u", 83.6) and got["IL 70.00"] == ("l", 70.0)  # an IL: its manhole's, or left over
    # once a junction has that level, the text is used
    dxfnet.edit(imported, [{"op": "set_gl", "mh": "MH-3", "gl": 83.1}])
    assert netedit.statuses(st, [tx["83.10"]]) == [("u", 83.1)]
    # the page's texts carry the status
    r = dxfnet.texts(imported, [-1, -1, 1, 1])
    assert r["ok"] and all(len(t) == 6 for t in r["texts"]) and any(t[4] == "u" for t in r["texts"])


def test_the_drawing_under_the_map_kept_and_moved_with_the_network(imported):
    r = dxfnet.dxf_underlay(imported)
    assert r["ok"] and r["lines"] == 3                                         # the sewer layer only
    img = Image.open(io.BytesIO(base64.b64decode(r["png"])))
    assert img.mode == "RGBA" and img.getpixel((0, 0))[3] == 0                 # see-through where nothing is drawn
    (s, w), (n, e) = r["bounds"]
    st = dxfnet.state(imported)
    for lat, lon in netedit.converters(st)[0]([list(xy) for xy in MHS.values()]):
        assert s <= lat <= n and w <= lon <= e                                 # every junction on the picture
    again = dxfnet.dxf_underlay_load(imported)
    assert again["bounds"] == r["bounds"] and not again.get("none")
    full = dxfnet.dxf_underlay(imported, all_layers=True)
    assert full["lines"] == 4                                                  # the road too
    st["epsg"], st["shift"] = 32644, [0.0, 50.0]                               # the network placed on the map
    moved = dxfnet.dxf_underlay_load(imported)
    assert moved["bounds"] != full["bounds"] and moved["all"] is True          # drawn again where it is now
    dxfnet.dxf_underlay_clear(imported)
    assert dxfnet.dxf_underlay_load(imported).get("none")


def test_texts_of_a_scaled_import_in_metres(imported):
    st = dxfnet.state(imported)
    before = {t[2]: t[:2] for t in netedit._texts(st)}
    st.pop("texts_scaled", None)                                               # a project kept before 0.1.40
    st.pop("scale", None)
    st["summary"] = list(st["summary"]) + ["Drawing     : not in metres - scaled x 4 to metres (the median ...)"]
    netedit._TEXTS.pop(st["stem"], None)
    after = {t[2]: t[:2] for t in netedit._texts(st)}
    assert after["MH-1"] == [pytest.approx(before["MH-1"][0] * 4), pytest.approx(before["MH-1"][1] * 4)]
    assert netedit.scale_of(st) == 4.0
    netedit._TEXTS.pop(st["stem"], None)


def test_a_level_written_without_decimals_is_taken(tmp_path):
    """12-Dec-2026: a drawing made from a PDF writes "85" for 85.000 at some junctions - on a level layer the import
    takes it, when the layer's decimal levels span it; a size "110" on that layer is no level."""
    p = str(tmp_path / "whole.dxf")
    make_dxf(p)
    doc = ezdxf.readfile(p)
    msp = doc.modelspace()
    for e in list(msp.query("TEXT")):
        if e.dxf.text == "85.00":                                              # MH-3's GL
            e.dxf.text = "85"
        if e.dxf.text == "84.60":                                              # MH-5's GL
            e.dxf.text = "110"
    doc.saveas(p)
    dxfnet.import_dxf("whole one", p, ["PIPE"], ["MH"], ["GL"], "local")
    st = dxfnet.state("whole_one")
    gl = {n: v.get("ground") for n, v in st["net"]["nodes"].items()}
    assert gl["MH-3"] == 85.0 and gl["MH-5"] != 110.0


def test_the_page_gets_what_the_import_said(imported):
    d = dxfnet.page(imported)
    assert d["import_lines"] and any(s.startswith("GL") for s in d["import_lines"])
