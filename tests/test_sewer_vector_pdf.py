"""A vector PDF read as a drawing (sewer/net/dxf_inspect/pdf.py, 12-Dec-2026): its page's stroked paths and texts become
a drawing on layer 0 in colours - the reading splits it by colour, the labels-first import reads its network, the scale
from the written lengths; the page takes a .pdf in the DXF box."""
import pytest

from sewer.net import dxf_inspect as di
from sewer.net import junction_first as jf
from sewer.net.dxf_inspect import pdf
from sewer.run import dxfnet

from pdf_make import make_pdf

RED, BLUE, GREEN, BLACK = (255, 0, 0), (0, 0, 255), (0, 255, 0), (0, 0, 0)
SCALE = 4.0                                     # metres per PDF point: the sheet at a scale


def drawing(path):
    """A main MH-1 (100, 100) - MH-2 (300, 100) - MH-3 (500, 100) drawn as two red strokes not broken at MH-2, a
    branch MH-2 - MH-4 (300, 300); blue labels, green written lengths, black GLs; a fan of 20 labelled spokes."""
    import math
    lines = [((100, 100), (500, 100), RED), ((100, 102), (500, 102), RED),
             ((300, 102), (300, 300), RED), ((302, 102), (302, 300), RED)]
    texts = [("MH-1", 92, 106, 3, BLUE), ("MH-2", 306, 108, 3, BLUE), ("MH-3", 504, 106, 3, BLUE),
             ("MH-4", 306, 304, 3, BLUE), ("CO-1", 200, 108, 3, BLUE), ("L:800M", 200, 92, 3, GREEN),
             ("80.25", 92, 96, 3, BLACK), ("80.50", 306, 96, 3, BLACK)]
    cx, cy = 650.0, 400.0
    texts.append(("MH-6", cx + 6, cy + 6, 3, BLUE))
    for k in range(20):
        a = 2 * math.pi * k / 20
        ex, ey = cx + 100 * math.cos(a), cy + 100 * math.sin(a)
        lines.append(((cx, cy), (ex, ey), RED))
        texts += [(f"MH-{10 + k}", ex + 5, ey + 5, 3, BLUE),
                  (f"L:{100 * SCALE:.0f}M", (cx + ex) / 2 + 5, (cy + ey) / 2 + 5, 3, GREEN)]
    return make_pdf(path, lines, texts)


def test_the_page_read_as_a_drawing_in_colours(tmp_path):
    p = drawing(str(tmp_path / "net.pdf"))
    got = pdf.read_page(p)
    assert len(got["lines"]) == 24 and any(t[0] == "MH-4" for t in got["texts"])
    doc, _ = di.load(p)
    layers, lines, texts, _, _ = di.inventory(doc.modelspace())
    red = f"0 colour {pdf.nearest_aci(RED)}"
    blue = f"0 colour {pdf.nearest_aci(BLUE)}"
    assert di.inventory.info["split"] == "0" and red in layers
    assert {t["text"] for t in texts if t["layer"] == blue} >= {"MH-1", "MH-2", "MH-6"}
    assert pdf.nearest_aci(BLACK) == 7


def test_the_labels_first_network_from_a_pdf(tmp_path):
    p = drawing(str(tmp_path / "net.pdf"))
    doc, _ = di.load(p)
    inv = (di.inventory(doc.modelspace()), dict(di.inventory.info))
    red = f"0 colour {pdf.nearest_aci(RED)}"
    blue = f"0 colour {pdf.nearest_aci(BLUE)}"
    ex = jf.extract(inv, [red], [blue], [], path=p)
    pipes = {frozenset((r["From"], r["To"])) for r in ex["co_rows"]}
    assert {frozenset(("MH-1", "MH-2")), frozenset(("MH-2", "MH-3")), frozenset(("MH-2", "MH-4"))} <= pipes
    # in metres - scaled when read (the written lengths beside single strokes) or by the labels-first import
    s = (inv[1].get("scale") or (1.0,))[0] * ex["scale"]
    assert s == pytest.approx(SCALE, rel=0.05)
    spokes = [r["Length_m"] for r in ex["co_rows"] if "6" in (r["From"].split("-")[1], r["To"].split("-")[1])]
    assert len(spokes) == 20 and all(abs(v - 100 * SCALE) < 0.1 * 100 * SCALE for v in spokes)


def test_the_page_takes_a_pdf_in_the_drawing_box(tmp_path):
    p = drawing(str(tmp_path / "net.pdf"))
    assert dxfnet.dxf_path(p) == p
    with pytest.raises(ValueError):
        dxfnet.dxf_path(str(tmp_path / "net.txt"))


def test_a_pdf_without_lines_is_said(tmp_path):
    p = make_pdf(str(tmp_path / "scan.pdf"), [], [("only a title", 100, 100, 12, BLACK)])
    with pytest.raises(ValueError):
        pdf.doc(p)


# ---------------------------------------------------------------- the layer guess of a PDF-made drawing (12-Dec-2026)
def pdfmade_dxf(path):
    """All on layer 0 in colours, as a PDF makes it: colour 3 every pipe labelled; colour 6 some pipes labelled and
    short unlabelled pieces of others; black some pipes labelled and many buildings; colour 5 a canal with a few stray
    labels."""
    import ezdxf
    doc = ezdxf.new()
    msp = doc.modelspace()
    k = [0]

    def pipe(x, y, colour, label=True, length=20.0):
        msp.add_line((x, y), (x + length, y), dxfattribs={"layer": "0", "color": colour})
        if label:
            k[0] += 1
            msp.add_text(f"P-{k[0]}", dxfattribs={"layer": "0", "color": 1, "insert": (x + length / 2, y + 1.5),
                                                  "height": 1.0})
    for i in range(40):
        pipe(0, 50 * i, 3)
    for i in range(15):
        pipe(200, 50 * i, 7)
    for i in range(60):
        x, y = 400 + 30 * (i % 10), 50 * (i // 10)
        msp.add_line((x, y), (x + 10, y), dxfattribs={"layer": "0", "color": 7})
    for i in range(60):
        pipe(800 + 20 * i, -100, 5, label=(i % 12 == 0))
    for i in range(12):
        pipe(1000, 50 * i, 6)
    for i in range(20):
        pipe(1100, 50 * i, 6, label=False, length=5.0)
    doc.saveas(path)


def test_a_pdf_made_drawing_ticks_its_pipe_colours_as_a_whole(tmp_path):
    p = str(tmp_path / "pdfmade.dxf")
    pdfmade_dxf(p)
    r = dxfnet.layers(p)
    pipe = set(r["guess"]["pipe"])
    assert {"0 colour 3", "0 colour 6", "0 colour 6 labelled", "0 colour 7 labelled"} <= pipe
    assert "0 colour 5 labelled" not in pipe and "0 colour 5" not in pipe      # the canal's stray labels
    assert "0 colour 7" not in pipe                                           # black: its buildings too
    assert r["guess"]["pipe_jf"] == ["0 colour 7"]                            # ... but with the junction labels


def test_a_drawing_not_split_by_colour_has_no_labels_first_extra(tmp_path):
    import ezdxf
    p = str(tmp_path / "plain.dxf")
    doc = ezdxf.new()
    doc.layers.add("PIPE")
    for i in range(5):
        doc.modelspace().add_line((0, 30 * i), (25, 30 * i), dxfattribs={"layer": "PIPE"})
    doc.saveas(p)
    r = dxfnet.layers(p)
    assert r["guess"]["pipe"] == ["PIPE"] and r["guess"]["pipe_jf"] == []
