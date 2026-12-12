"""Normal DXF import checks (water, 12-Dec-2026, parked items of 7-Dec): a pipe-size label (HD-110) never names a junction;
a drawing not in metres scaled by the written lengths beside its pipes between junctions; coordinates that cannot be
in the chosen EPSG said."""
import ezdxf

from water.net import dxf_extract
from water.net.netedit.coords import epsg_warning
from water.run import dxfnet

from test_water_dxf import MHS, make_dxf


def test_a_size_label_never_names_a_junction(tmp_path):
    p = str(tmp_path / "size.dxf")
    make_dxf(p)
    doc = ezdxf.readfile(p)
    for e in list(doc.modelspace().query("TEXT")):
        if e.dxf.text == "MH-6":
            e.dxf.text = "HD-110"                                  # a size where MH-6's label was
    doc.saveas(p)
    d = dxfnet.import_dxf("size one", p, ["PIPE"], ["MH"], ["GL"], "local")
    names = set(dxfnet.state("size_one")["net"]["nodes"])
    assert d["summary"]["manholes"] == 6 and "HD-110" not in names and {"MH-1", "MH-5"} <= names


def _edge(a, b, x0, y0, L):
    return {"a": a, "b": b, "len": L, "pts": [(x0, y0, 0.0), (x0 + L, y0, 0.0)]}


def test_the_scale_from_the_written_lengths_beside_the_pipes():
    edges = [_edge(2 * i, 2 * i + 1, 0.0, 10.0 * i, 20.0) for i in range(25)]
    texts = [{"text": "L:80M", "x": 10.0, "y": 10.0 * i + 0.8, "h": 0.6, "layer": "PL"} for i in range(25)]
    s, n = dxf_extract.edge_scale(texts, edges)
    assert n == 25 and abs(s - 4.0) < 1e-9
    same = [dict(t, text="L:20M") for t in texts]                  # a drawing in metres: no scale
    assert dxf_extract.edge_scale(same, edges)[0] is None
    assert dxf_extract.edge_scale(texts[:10], edges)[0] is None    # too few to tell


def test_coordinates_outside_the_epsg_are_said():
    assert epsg_warning(32644, [(-2222.0, 1493.0)]).startswith("Coordinates")      # local units read as UTM 44N
    assert epsg_warning(32644, [(500000.0, 2800000.0)]) is None                    # inside the zone
    assert epsg_warning(None, [(-2222.0, 1493.0)]) is None                          # local: nothing to check
