"""What the water page gives the zoning besides the network (water/run/zoning_run.py, water/data/wards.py): the wards
drawn on the map and their population, a zone loop, the joins planned for the separate pieces of a drawing, the tube
wells' standby table - on the sample's roads as a DXF network (tools/ward_sample_dxf.py: separate pieces in it)."""
import os
import sys

import pytest

from water.run import dxfnet, zoning_run

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
import ward_sample_dxf  # noqa: E402

BASE = {"name": "zin", "pop_total": 20000, "ohts": []}


@pytest.fixture(scope="module")
def net(tmp_path_factory):
    p = str(tmp_path_factory.mktemp("zin") / "zin.dxf")
    ward_sample_dxf.write(p, 200.0)
    d = dxfnet.import_dxf("zin", p, ["PIPE"], [], ["GL"], "32644")
    lat = [v["latlng"][0] for v in d["nodes"].values()]
    lng = [v["latlng"][1] for v in d["nodes"].values()]
    return d, (min(lat), max(lat), min(lng), max(lng))


def box(la0, la1, ln0, ln1):
    return [[la0, ln0], [la1, ln0], [la1, ln1], [la0, ln1]]


def wards_of(ext):
    la0, la1, ln0, ln1 = ext
    mid, e = (ln0 + ln1) / 2, 1e-4
    west = box(la0 - e, la1 + e, ln0 - e, mid)
    east = box(la0 - e, la1 + e, mid, mid + (ln1 - mid) / 2)               # the east end left in no ward
    far = box(la0 - 0.02, la0 - 0.019, ln0 - 0.02, ln0 - 0.019)
    return [{"name": "W", "population": 12000, "latlngs": west}, {"name": "E", "population": "8,000", "latlngs": east},
            {"name": "Far", "population": 500, "latlngs": far}, {"name": "Zero", "population": "", "latlngs": east},
            {"name": "Line", "population": 900, "latlngs": west[:2]}]                     # two points: not a ward


def flag(z, start):
    return next((f for f in z["flags"] if f["text"].startswith(start)), None)


@pytest.mark.parametrize("by", ["length", "area", "equal"])
def test_the_wards_population_on_their_junctions(net, by):
    _, ext = net
    z = zoning_run.run_zoning("zin", dict(BASE, wards=wards_of(ext), load_by=by))
    assert z["ok"]
    f = flag(z, "population from 4 ward(s) drawn on the map: 20,000 on ")     # W + E; Far has no junction, Zero no people
    assert f and f["hi"] and by.split()[0] in ("length", "area", "equal")
    assert flag(z, "ward(s) with no junction inside") and "Far" in flag(z, "ward(s) with no junction inside")["text"]
    assert flag(z, "ward(s) without population") and "Zero" in flag(z, "ward(s) without population")["text"]
    assert "lie in no ward" in " ".join(x["text"] for x in z["flags"]) and z["ward_out_pts"]


def test_a_wrong_way_of_spreading_is_refused(net):
    with pytest.raises(ValueError):
        zoning_run.run_zoning("zin", dict(BASE, load_by="by magic"))


def test_a_zone_loop_drawn_is_one_zone(net):
    _, ext = net
    la0, la1, ln0, ln1 = ext
    ring = box(la0 - 1e-4, la1 + 1e-4, ln0 - 1e-4, (ln0 + ln1) / 2)
    z = zoning_run.run_zoning("zin", dict(BASE, loops=[{"name": "L1", "latlngs": ring, "on_limit": "keep"},
                                                       {"name": "short", "latlngs": ring[:2]}]))
    assert z["ok"] and [lp["name"] for lp in z["loops"]] == ["L1"]
    assert any(f["text"].startswith("zone loop L1") for f in z["flags"])


def test_the_separate_pieces_joined_by_the_shortest_pipes(net):
    z = zoning_run.run_zoning("zin", BASE)
    assert z["unserved"] and any("gap(s) of 50 m or less" in f["text"] for f in z["flags"])
    jp = zoning_run.join_plan("zin", BASE)
    assert jp["joins"] and all(j["dist_m"] <= jp["max_m"] and j["nodes"] >= 1 for j in jp["joins"])
    assert len({j["a"] for j in jp["joins"]}) == len(jp["joins"])        # each piece joined once (a joined one serves on)
    tight = zoning_run.join_plan("zin", dict(BASE, join_max_m=10))
    assert not tight["joins"] and tight["left"] and all(x["near_m"] > 10 for x in tight["left"])


def test_the_standby_table_checked_and_used(net):
    assert zoning_run.standby_table([[2, 1], ["5", "2"], [10, 3]]) == [[2, 1], [5, 2], [10, 3]]
    for bad in ([], [[2, 1], [2, 2]], [[2, -1]], [[1.5, 1]], [["x", 1]], [[2, 21]]):
        with pytest.raises(ValueError):
            zoning_run.standby_table(bad)
    for rows, want in (([[100, 7]], 7), ([[2, 1], [5, 2], [10, 3]], 1)):    # the new tube wells' standby, per table
        z = zoning_run.run_zoning("zin", dict(BASE, tw_standby={"on": "1", "rows": rows}))
        assert z["ok"] and any(1 <= (x["tubewells_new"] or 0) <= 2 for x in z["zones"])
        assert all(x["tubewells_standby"] == want for x in z["zones"] if 1 <= (x["tubewells_new"] or 0) <= 2)
