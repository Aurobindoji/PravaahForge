"""The page's "Save the drawing" (both programs, each its own server): the map's drawing kept without a layout, opened
back as a KML project; refused under a DXF network's name (it would turn the DXF
project into a KML one)."""
import pytest

from conftest import SAMPLE_KML


def _kml():
    with open(SAMPLE_KML, encoding="utf-8") as fh:
        return fh.read()


@pytest.mark.parametrize("prog", ["sewer", "water"])
def test_save_drawing(prog, tmp_path):
    import importlib
    server = importlib.import_module(f"{prog}.web.server")
    project = importlib.import_module(f"{prog}.data.project")
    dxfnet = importlib.import_module(f"{prog}.run.dxfnet")
    save = server.Handler._post_save                     # needs nothing of the handler itself
    r = save(None, {"name": "drawn only", "kml": _kml()})
    assert r["ok"] and r["name"] == "drawn_only"
    assert project.drawing("drawn_only") == _kml() and project.load("drawn_only")["inputs"]["source"] == "kml"
    test_dxf = importlib.import_module(f"test_{prog}_dxf")
    p = str(tmp_path / "small.dxf")
    test_dxf.make_dxf(p)
    dxfnet.import_dxf("net one", p, ["PIPE"], ["MH"], ["GL"], "local")
    r = save(None, {"name": "net one", "kml": _kml()})
    assert not r["ok"] and project.load("net_one")["inputs"]["source"] == "dxf"
