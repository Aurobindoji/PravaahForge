"""A layout made with GL "none" and its GLs given afterwards (both programs, each its own copy): every junction /
manhole starts without one; a GL given on the page is kept; "fill the rest" interpolates along the pipes / sewers from
the known ones (a part with none stays empty); a wrong value is refused; the sewer's layout drawing is written again."""
import os

import pytest

from conftest import SAMPLE_KML


@pytest.mark.parametrize("prog", ["sewer", "water"])
def test_layout_gl_none_then_given_and_filled(prog):
    import importlib
    layout = importlib.import_module(f"{prog}.run.layout")
    project = importlib.import_module(f"{prog}.data.project")
    schema = importlib.import_module(f"{prog}.core.schema")
    with open(SAMPLE_KML, encoding="utf-8") as fh:
        kml = fh.read()
    r = layout.run("gl later", kml, gl_mode="none", spacing=30)
    total = len(r["network"]["nodes"])
    assert r["ok"] and r["no_gl"] == total and all(n["gl"] is None for n in r["network"]["nodes"])
    first = r["network"]["nodes"][0]["name"]
    r = layout.set_gl("gl later", {first: "81.25", "no such": 70})
    assert r["ok"] and r["given"] == 1 and r["left"] == total - 1
    net, _, _ = schema.load_network(project.path("gl_later", "network.json"))
    assert net["nodes"][first]["ground"] == 81.25
    r = layout.set_gl("gl later", {}, fill=True)
    assert r["ok"] and r["filled"] > 0 and r["left"] == total - 1 - r["filled"] and r["no_gl"] == r["left"]
    net, _, _ = schema.load_network(project.path("gl_later", "network.json"))
    filled = [v["ground"] for n, v in net["nodes"].items() if n != first and v.get("ground") is not None]
    assert filled and all(g == pytest.approx(81.25) for g in filled)        # one known level: the same along its part
    assert not layout.set_gl("gl later", {first: "999999"})["ok"]
    assert not layout.set_gl("no layout here", {first: 80})["ok"]
    if prog == "sewer":
        assert os.path.isfile(os.path.join(project.output_root(), "gl_later", "gl_later_layout.dxf"))
