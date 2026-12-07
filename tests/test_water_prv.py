"""Pressure reducing valves of the water design (engine/prv.py): on a steep network (the sample's roads on a 1 in 10
slope, tools/ward_sample_dxf.py) the design suggests a PRV where junctions are above 31 m; placed there on the map it
sits on that pipe, holds its setting (its own, or the one given) and brings its area to 31 m or less."""
import os
import sys

import pytest

from water.run import design_run, dxfnet, zoning_run

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
import ward_sample_dxf  # noqa: E402


@pytest.fixture(scope="module")
def steep(tmp_path_factory):
    p = str(tmp_path_factory.mktemp("steep") / "steep.dxf")
    ward_sample_dxf.write(p, 10.0)
    dxfnet.import_dxf("prv steep", p, ["PIPE"], [], ["GL"], "32644")
    dxfnet.repair("prv_steep")
    req = {"name": "prv_steep", "simulate": False, "pop_total": 60000, "ohts": [], "use_prv": "1"}
    assert zoning_run.run_zoning("prv_steep", req)["ok"]
    d = design_run.run_design("prv_steep", req)
    assert d["ok"], d.get("log")
    return req, d


def test_a_prv_suggested_where_the_heads_are_too_high(steep):
    _, d = steep
    assert d["prvs"] == [] and d["prv_suggest"]
    s = d["prv_suggest"][0]
    assert s["high_before"] >= 5 and s["high_after"] < s["high_before"] and s["max_after"] <= 31 + 1e-6
    assert s["setting_m"] >= 17 and s["setting_m"] * 2 == int(s["setting_m"] * 2)     # rounded up to 0.5 m


def test_the_suggested_prv_placed_sits_on_its_pipe(steep):
    req, d = steep
    s = d["prv_suggest"][0]
    lat, lng = s["latlng"]
    placed = design_run.run_design("prv_steep", dict(req, prvs=[{"name": "PRV-1", "lat": lat, "lng": lng}]))
    assert placed["ok"], placed.get("log")
    on = [p for p in placed["prvs"] if p.get("pipe")]
    assert len(on) == 1 and on[0]["pipe"] == s["pipe"] and on[0]["setting_m"] == s["setting_m"]
    assert all(x["pipe"] != s["pipe"] for x in placed["prv_suggest"])          # not suggested again

    given = design_run.run_design("prv_steep", dict(req, prvs=[{"name": "PRV-1", "lat": lat, "lng": lng,
                                                                "setting_m": 25.0}]))
    assert [p["setting_m"] for p in given["prvs"] if p.get("pipe")] == [25.0]   # the map's own setting kept


def test_a_prv_far_from_every_pipe_is_not_applied(steep):
    req, _ = steep
    far = design_run.run_design("prv_steep", dict(req, prvs=[{"name": "PRV-X", "lat": 25.5, "lng": 83.3}]))
    assert far["ok"]
    assert not any(p.get("pipe") for p in far["prvs"])
