"""A drawing converted from a PDF (S-DXF-4 sewer 28-Nov-2026, W-DXF-3 water 17-Nov-2026 - each program's own rules):
everything on layer 0 told apart by colour, at half scale (the length texts say so), each pipe stroked twice a
little apart and stopping short of its junctions, tiny symbol strokes - read as the network it shows."""
import ezdxf
import pytest

N = 24                       # pipes along a line, junctions every 15 units (30 m)


def make(path):
    doc = ezdxf.new()
    msp = doc.modelspace()
    red, white, blue = {"layer": "0", "color": 1}, {"layer": "0", "color": 7}, {"layer": "0", "color": 5}
    for k in range(N):
        x0 = 15.0 * k
        a, b = (x0 + 1.0, 0.0), (x0 + 14.0, 0.0)                 # 13 units = 26 m drawn, 1 unit short at both ends
        msp.add_line(a, b, dxfattribs=red)
        msp.add_line((a[0], 0.2), (b[0], 0.2), dxfattribs=red)   # the second stroke, 0.2 unit apart
        msp.add_text(f"P-{k + 1}", dxfattribs={"layer": "0", "insert": (x0 + 6.0, 1.0), "height": 0.8})
        msp.add_text("26 m", dxfattribs={"layer": "0", "insert": (x0 + 6.0, -1.5), "height": 0.8})
    for k in range(N + 1):
        x = 15.0 * k
        msp.add_line((x - 0.05, 0.0), (x + 0.05, 0.0), dxfattribs=red)  # a symbol's stroke, 0.2 m
    for k in range(70):                                           # buildings and roads in their own colours
        msp.add_line((5.0 * k, 20.0), (5.0 * k + 3.0, 20.0), dxfattribs=white)
        msp.add_line((5.0 * k, -20.0), (5.0 * k + 4.0, -20.0), dxfattribs=blue)
    doc.saveas(path)


@pytest.mark.parametrize("prog", ["sewer", "water"])
def test_a_drawing_from_a_pdf(prog, tmp_path):
    import importlib
    di = importlib.import_module(f"{prog}.net.dxf_inspect")
    dxf_extract = importlib.import_module(f"{prog}.net.dxf_extract")
    p = str(tmp_path / "pdf.dxf")
    make(p)
    layers = di.inventory(ezdxf.readfile(p).modelspace())[0]
    assert di.inventory.info["split"] == "0" and di.inventory.info["scale"][0] == pytest.approx(2.0)
    assert {"0 colour 1", "0 colour 5", "0 colour 7"} <= set(layers)
    r = dxf_extract.extract(p, ["0 colour 1"])
    assert (len(r["mh_rows"]), len(r["co_rows"])) == (N + 1, N)          # no twins, no symbol strokes
    lengths = sorted(round(c["Length_m"], 2) for c in r["co_rows"])
    assert lengths[2:] == [30.0] * (N - 2) and lengths[:2] == [28.0, 28.0]   # joined at the junctions; free ends stay
