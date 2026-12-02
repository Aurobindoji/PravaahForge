"""Sewer zoning and design on a project (the old app's engine, on this program's files). The same inputs give the same
options and design as the old app (tools/compare_design.py: 0 differences on 26-Nov-2026 - the sample at 30 m with
and without an STP, at 0 m spacing). Here: what the decisions hold."""
import os

import pytest
from conftest import SAMPLE_KML

from sewer.core import criteria
from sewer.data.inputs import catalogs
from sewer.engine import population
from sewer.run import design_run, layout, zoning_run


@pytest.fixture(scope="module")
def designed():
    with open(SAMPLE_KML, encoding="utf-8") as fh:
        assert layout.run("design one", fh.read(), spacing=30)["ok"]
    req = {"name": "design_one", "stp": "MH-17", "catalog": catalogs()[0]["name"], "joint": "ss", "sewage_lpcd": 108,
           "start_depth": 0.7}
    z = zoning_run.run_zoning("design_one", req)
    assert z["ok"], z.get("log")
    d = design_run.run_design("design_one", dict(req, option=z["options"][0]["option"]))
    assert d["ok"], d.get("log")
    return req, z, d


def test_zoning_options_ranked_with_their_costs(designed):
    _, z, _ = designed
    assert [o["option"] for o in z["options"]][:1] == ["CURRENT"]
    assert all(o["pipe_lakh"] > 0 for o in z["options"])
    assert [o["rank"] for o in z["options"]] == sorted(o["rank"] for o in z["options"])


def test_every_sewer_meets_the_rules_or_says_why(designed):
    _, _, d = designed
    R = d["rules"]
    assert d["summary"]["sewers"] == len(d["sewers"]) == 157
    for s in d["sewers"]:
        assert s["D"] >= 150 and s["slope"] > 0
        # a sewer short of a rule carries it in its checks (shown on the page), never silently
        if s["q"] and s["v"] is not None and s["v"] < R["vmin"] - 1e-9:
            assert any(c.startswith("v <") for c in s["checks"])
    assert all(os.path.isfile(f) for f in d["files"].values())
    assert set(d["files"]) == {"report", "dpr", "plan_dxf", "lsection_dxf"}


def test_population_forecast_and_floating_share():
    """User decisions 22-Oct / 11-Nov-2026: the +15 / +30 years population geometrically (default decadal rate) with a
    floating population of 10 % by default."""
    f = population.forecast(2027, 10000, None, None, sewage_lpcd=108, floating_share=population.floating_share_of(None))
    assert f["design"]["init"] > 10000 and f["design"]["mid"] > f["design"]["init"] and f["design"]["ult"] > f["design"]["mid"]
    assert population.floating_share_of(None) is None                  # empty on the page: the rules' default ...
    import json
    with open(os.path.join(criteria.DATA_DIR, "dpr_sewer.json"), encoding="utf-8") as fh:
        assert json.load(fh)["forecast"]["value"]["floating_share"] == pytest.approx(0.10)   # ... which is 10 %
    assert population.floating_share_of("12") == pytest.approx(0.12)


def test_the_design_criteria_are_data():
    c = criteria.load_criteria()
    assert c["sewer"]["max_manhole_spacing_m"]["value"] == 30
    assert "min_cover_m" in c["sewer"] or "min_cover_m" in str(c)


def test_dpr_with_every_design_and_outputs_open_only_inside_their_folder(designed):
    """User request 22-Oct-2026: the sewer DPR workbook comes with the design; the page opens it - only files of the
    project's output folder of the output kinds."""
    from sewer.data import project
    _, _, d = designed
    import openpyxl
    assert len(openpyxl.load_workbook(d["files"]["dpr"]).sheetnames) > 10
    folder = project.paths("design_one")[0]
    with open(os.path.join(folder, "x.bat"), "w") as fh:
        fh.write("echo")
    for bad in ("x.bat", "../../projects/design_one/project.json", "nothing.xlsx"):
        with pytest.raises(ValueError):
            project.open_output("design_one", bad)
        with pytest.raises(ValueError):                # nor its folder shown outside the output folder
            project.open_output("design_one", bad if bad != "x.bat" else "../..", folder=True)
    # the Outputs list (28-Nov-2026): the output kinds only, newest first, paths inside the folder
    lst = project.output_files("design_one")
    names = [f["file"] for f in lst["files"]]
    assert names and "x.bat" not in names and all(not n.startswith(("/", "..")) for n in names)
    assert all(n.lower().endswith(project.OUTPUT_EXT) for n in names)
    assert [f["mtime"] for f in lst["files"]] == sorted((f["mtime"] for f in lst["files"]), reverse=True)


BARRIER = {"name": "NH", "type": "highway", "gap_m": "1", "latlngs": [[25.3348918, 82.9931688], [25.3296942, 82.9931688]]}


def test_the_pages_tools_kept_and_used(designed, tmp_path):
    """S-TOOL-1 (27-Nov-2026): the barrier lines, zone loops and crossings drawn on the page, the design's table edits
    and the page's inputs are kept with the project (only known kinds, plain data) and sent with the zoning / design
    in the old app's shape; a DXF read into a layout's name clears what was drawn for the layout."""
    from sewer.data import project
    req, _, _ = designed
    project.save_lists("design_one", {"barriers": [BARRIER], "ohts": [{"name": "not a sewer list"}]},
                       {"conduits": {"CO-64": {"D": 300}}, "manholes": {}, "trunk": ["CO-64"]}, {"mode": "auto"})
    kept = project.lists_of("design_one")
    assert list(kept["lists"]) == ["barriers"] and kept["lists"]["barriers"][0]["name"] == "NH"
    assert kept["page"] == {"mode": "auto"} and kept["edits"]["trunk"] == ["CO-64"]
    r = dict(req, barriers=kept["lists"]["barriers"], edits=kept["edits"])
    z = zoning_run.run_zoning("design_one", r)
    assert z["ok"], z.get("log")
    d = design_run.run_design("design_one", dict(r, option=z["options"][0]["option"]))
    assert d["ok"], d.get("log")
    assert d["cuts"] and all(c["barrier"] == "NH" for c in d["cuts"])
    co = next(s for s in d["sewers"] if s["label"] == "CO-64")
    assert (co["D"], co["edited"], co["trunk"]) == (300, True, True)
    # a DXF read into this layout's name: the layout's drawing and edits go
    from test_sewer_dxf import make_dxf
    from sewer.run import dxfnet
    p = str(tmp_path / "small.dxf")
    make_dxf(p)
    dxfnet.import_dxf("design_one", p, ["PIPE"], ["MH"], ["GL"], "local")
    assert project.lists_of("design_one")["lists"] == {} and project.lists_of("design_one")["edits"] == {}
