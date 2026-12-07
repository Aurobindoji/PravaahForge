"""The gravity sewer design engine on its own (sewer/engine/design.py), on a small made-up network: the order of the
network, a size / slope / invert the user gave, the depth flags, a lift station, a fixed outfall level met by
enlarging a stretch, the cost optimisation after it, and flushing (CPHEEO 3.29, Table 3.16)."""
import copy

import pytest

from sewer import DesignError
from sewer.core.criteria import Rules, load_catalog, load_criteria
from sewer.data.inputs import catalogs
from sewer.engine import design as dz

CRIT = load_criteria()
SIZES = load_catalog(catalogs()[0]["name"], "ss")[2]
SPAN = 60.0


def rules(**kw):
    R = Rules(CRIT)
    for k, v in kw.items():
        setattr(R, k, v)
    return R


def network(n=10, q0=4.0, dq=3.0, fall=0.0):
    """A main N0 -> N1 -> ... -> Nn (the outfall) along x, a branch B -> N5 from the side; ground 100 m falling by
    `fall` per span. -> (data, ground, xy)."""
    conds, ground, xy = [], {}, {}
    for i in range(n + 1):
        ground[f"N{i}"] = 100.0 - fall * i
        xy[f"N{i}"] = (i * SPAN, 0.0)
    for i in range(n):
        conds.append({"label": f"P{i}", "start_node": f"N{i}", "stop_node": f"N{i + 1}", "length_m": SPAN,
                      "flow_lps": q0 + dq * i + (6.0 if i >= 5 else 0.0), "n": 0.013, "to_outfall": True,
                      "up_invert_m": None, "dn_invert_m": None})
    ground["B"], xy["B"] = 100.0, (5 * SPAN, SPAN)
    conds.append({"label": "PB", "start_node": "B", "stop_node": "N5", "length_m": SPAN, "flow_lps": 6.0, "n": 0.013,
                  "to_outfall": True, "up_invert_m": None, "dn_invert_m": None})
    return {"conduits": conds}, ground, xy


def outfall_invert(out, o="N10"):
    return out[2][o]["invert"]


# ---------------------------------------------------------------- order
def test_orient_follows_the_outfall_then_the_flow_then_the_inverts():
    k = {"start_node": "a", "stop_node": "b", "flow_lps": 5.0}
    assert dz.orient(dict(k, to_outfall=True)) == ("a", "b", False)
    assert dz.orient(dict(k, to_outfall=False)) == ("b", "a", True)
    assert dz.orient(dict(k, flow_lps=-2.0)) == ("b", "a", True)
    assert dz.orient(dict(k, flow_lps=0.0, up_invert_m=97.0, dn_invert_m=98.0)) == ("b", "a", True)
    assert dz.orient(dict(k, flow_lps=0.0, up_invert_m=98.0, dn_invert_m=97.0)) == ("a", "b", False)


def test_a_loop_is_refused_by_name():
    conds = [{"_from": a, "_to": b} for a, b in (("X", "Y"), ("Y", "Z"), ("Z", "X"), ("H", "X"))]
    with pytest.raises(DesignError, match="loop.*X, Y, Z"):
        dz.topo_order(conds)


def test_the_downstream_nodes_of_a_branch():
    data, _, _ = network()
    plan = dz.Plan(data)
    assert plan.downstream_nodes("B") == ["B"] + [f"N{i}" for i in range(5, 11)]
    assert plan.order.index("N0") < plan.order.index("N5") < plan.order.index("N10")


def test_the_deflection_at_a_node():
    xy = {"a": (0, 0), "b": (10, 0), "c": (10, 10), "d": (20, 0)}
    assert dz.deflection_deg(xy, "a", "b", "c") == pytest.approx(90.0)
    assert dz.deflection_deg(xy, "a", "b", "d") == pytest.approx(0.0)
    assert dz.deflection_deg(xy, "a", "b", "zz") is None
    assert dz.deflection_deg(dict(xy, c=(10, 0)), "a", "b", "c") is None       # zero-length leg
    assert dz.deflection_deg(None, "a", "b", "c") is None


# ---------------------------------------------------------------- the design
def test_the_free_design_keeps_cover_size_order_and_crown_matching():
    data, ground, xy = network(fall=0.5)
    R = rules()
    res, inv, info = dz.design_network(copy.deepcopy(data), ground, R, SIZES, xy=xy)
    assert set(res) == {f"P{i}" for i in range(10)} | {"PB"}
    for d in res.values():
        assert d["D"] >= R.dmin
        assert d["up"] <= d["g_up"] - R.cover - d["D"] / 1000 + 1e-9
    for i in range(9):                                            # no smaller pipe below a larger one
        assert res[f"P{i + 1}"]["D"] >= res[f"P{i}"]["D"]
    assert info["N10"]["outfall"] and not info["N0"]["outfall"]
    assert inv["N10"] == min(d["dn"] for d in res.values() if d["to"] == "N10")


def test_a_given_diameter_slope_and_invert_are_kept_and_flagged():
    data, ground, xy = network()
    k = data["conduits"]
    k[0]["force_D"] = 150                                       # below the minimum: kept, flagged
    k[1]["force_D"], k[1]["force_slope"] = 300, 1 / 2000           # flatter than Table 3.13: kept, flagged
    k[2]["force_slope"] = 1 / 150                                  # slope only: the smallest size that carries it
    k[3]["force_D"], k[3]["force_slope"] = 200, 0.002
    k[3]["flow_lps"] = 60.0                                        # over-full at the given size / slope
    k[4]["force_D"], k[4]["force_slope"], k[4]["flow_lps"] = 400, 1 / 300, 0.0
    R = rules(fixed_inv={"N6": 120.0})                             # above the ground: an impossible invert
    res, _, _ = dz.design_network(data, ground, R, SIZES, xy=xy)
    assert res["P0"]["D"] == 150 and any("smaller than 200" in f for f in res["P0"]["flags"])
    assert res["P0"]["gov"].startswith("given diameter")
    assert res["P1"]["D"] == 300 and res["P1"]["slope"] == pytest.approx(1 / 2000)
    assert any("flatter than Table 3.13" in f for f in res["P1"]["flags"])
    assert any("velocity" in f for f in res["P1"]["flags"])
    assert res["P2"]["slope"] == pytest.approx(1 / 150) and res["P2"]["D"] >= 200
    assert any("d/D" in f for f in res["P3"]["flags"])
    assert "no flow" in res["P4"]["flags"]
    assert res["P6"]["up"] == 120.0 and any("given invert 120.000 m is above" in f for f in res["P6"]["flags"])


def test_a_given_slope_steepened_for_the_cover_on_falling_ground():
    data, ground, xy = network(fall=3.0)
    data["conduits"][0]["force_D"], data["conduits"][0]["force_slope"] = 200, 1 / 1000
    res, _, _ = dz.design_network(data, ground, rules(), SIZES, xy=xy)
    assert res["P0"]["slope"] > 1 / 1000 and "steepened" in res["P0"]["gov"]


def test_no_catalog_size_large_enough():
    data, ground, xy = network()
    res, _, _ = dz.design_network(data, ground, rules(), SIZES[:3], {"P2": 2000}, xy=xy)
    assert any("no catalog size >= 2000 mm" in f for f in res["P2"]["flags"])


def test_a_node_without_ground_or_inflow_is_refused():
    data, ground, xy = network()
    del ground["N0"]
    with pytest.raises(DesignError, match="Node N0"):
        dz.design_network(data, ground, rules(), SIZES, xy=xy)


def test_the_depth_flags_by_the_project_decision():
    d = {"g_up": 100.0, "up": 92.0, "g_dn": 100.0, "dn": 88.0, "flags": []}
    dz._depth_flags(d, rules(max_depth=6.0, lifts_allowed=False, max_depth_project=10.0))
    assert d["depth_up"] == 8.0 and d["depth_dn"] == 12.0
    assert "accepted up to 10 m" in d["flags"][0] and "own zone + pumping station" in d["flags"][1]
    d["flags"] = []
    dz._depth_flags(d, rules(max_depth=6.0, lifts_allowed=True))
    assert all("lift station needed" in f for f in d["flags"]) and len(d["flags"]) == 2
    d = {"g_up": None, "up": 92.0, "g_dn": None, "dn": 88.0, "flags": []}
    dz._depth_flags(d, rules())
    assert d["depth_up"] is None and not d["flags"]


def test_a_lift_station_restarts_the_sewer_at_minimum_cover():
    data, ground, xy = network()
    R = rules()
    free = dz.design_network(copy.deepcopy(data), ground, R, SIZES, xy=xy)
    lift = dz.design_network(copy.deepcopy(data), ground, R, SIZES, xy=xy, lifts={"N7"})
    d = lift[0]["P7"]
    assert d["up"] == pytest.approx(ground["N7"] - R.cover - d["D"] / 1000)
    assert d["up"] > free[0]["P7"]["up"]
    assert lift[0]["P3"] == free[0]["P3"]                          # above the lift: the same


def test_a_redesign_below_one_sewer_is_the_whole_redesign():
    data, ground, xy = network()
    R, plan = rules(), dz.Plan(data)
    start = dz.design_network(data, ground, R, SIZES, xy=xy, plan=plan)
    mm = {"P4": 400}
    part = dz.redesign_below(start, "P4", plan, ground, R, SIZES, mm, xy)
    whole = dz.design_network(data, ground, R, SIZES, mm, xy, plan=plan)
    assert part == whole
    assert start[0]["P4"]["D"] < 400                               # the start not changed


def test_the_critical_path_goes_up_the_main():
    data, ground, xy = network()
    R, plan = rules(), dz.Plan(data)
    res = dz.design_network(data, ground, R, SIZES, xy=xy, plan=plan)[0]
    path = dz.critical_path("N10", res, plan, ground, R)
    assert path[0] == "P9" and path == [f"P{i}" for i in range(9, 9 - len(path), -1)]


# ---------------------------------------------------------------- fixed outfalls and cost
def test_a_fixed_outfall_level_reached_by_a_larger_stretch_then_economised():
    data, ground, xy = network(n=14, q0=2.0, dq=1.0)
    R = rules()
    free = dz.design_network(copy.deepcopy(data), ground, R, SIZES, xy=xy)
    f = outfall_invert(free, "N14") + 0.05
    logs = []
    mm, cur, lines = dz.raise_to_fixed_outfalls(data, ground, R, SIZES, {"N14": f}, logs.append, xy)
    assert lines and "needs enlargement" in lines[0] and len(logs) == len(lines)
    assert outfall_invert(cur, "N14") >= outfall_invert(free, "N14")
    reached = outfall_invert(cur, "N14") >= f - 0.001
    assert ("after enlargement" in lines[-1]) == reached and mm
    assert all(cur[0][lab]["D"] >= d for lab, d in mm.items())
    mm2, cur2, l2 = dz.economise_sizes(data, ground, R, SIZES, {"N14": f} if reached else {}, mm, cur, logs.append, xy)
    assert "cost optimisation" in l2[0]
    assert dz.pipe_cost(cur2[0], SIZES) <= dz.pipe_cost(cur[0], SIZES)
    if reached:
        assert outfall_invert(cur2, "N14") >= f - 0.001


def test_a_fixed_outfall_out_of_reach_or_already_met():
    data, ground, xy = network(n=4)
    lines = dz.raise_to_fixed_outfalls(data, ground, rules(), SIZES, {"N4": 99.9, "N0": 50.0, "ZZ": 1.0},
                                       lambda s: None, xy, max_steps=20)[2]
    text = "\n".join(lines)
    assert "N0: designed" in text and "OK as designed" in text      # a head: its invert well above 50 m
    assert "N4: NOT reachable by gravity" in text and "pumping is needed" in text
    assert "ZZ: no sewer reaches this outfall" in text


def test_the_costs_and_rate_references():
    sz = [{"id_mm": 200.0, "rate_rs_per_m": 650, "nominal": "200 mm"}, {"id_mm": 300.0}]
    res = {"a": {"D": 200.0, "length": 10.0, "size": sz[0]}, "b": {"D": 300.0, "length": 2.0, "size": sz[1]}}
    assert dz.pipe_cost(res, sz) == 10 * 650 + 2 * 300                # no rate: the ID stands in
    assert dz.priced_cost(res) == (6500.0, ["300 mm"])
    assert dz.rate_ref({"sor_item": "12.3", "code": "x"}) == "12.3" and dz.rate_ref({}) == ""
    assert dz.max_depth({"a": {"depth_up": 2.0, "depth_dn": None}, "b": {"depth_up": 3.5, "depth_dn": 1}}) == 3.5
    assert dz.max_depth({}) == 0.0


# ---------------------------------------------------------------- flushing
TABLE = CRIT["sewer"]["flushing_water_l"]["value"]


def test_the_water_for_one_flush_from_table_3_16():
    assert dz.flush_water(TABLE, 200, 1 / 100)[:3] == (1300.0, 200.0, 100.0)
    assert dz.flush_water(TABLE, 194, 1 / 120)[:3] == (1500.0, 200.0, 130.0)   # internal ID, next flatter row
    lit, col, _, note, outside = dz.flush_water(TABLE, 150, 1 / 50)
    assert col == 200 and outside and "below Table 3.16" in note
    lit, _, _, note, outside = dz.flush_water(TABLE, 600, 1 / 50)
    assert lit is None and outside and "above Table 3.16" in note
    lit, _, row, note, outside = dz.flush_water(TABLE, 250, 1 / 400, "flattest_row")
    assert (lit, row, outside) == (2500.0, 200.0, False) and "project decision" in note
    assert dz.flush_water(TABLE, 250, 1 / 400)[4] is True
    assert dz.flush_water({}, 200, 0.01)[0] is None and dz.flush_water(TABLE, 200, 0)[4]


def test_flushing_manholes_at_the_head_of_each_slow_run():
    def d(frm, to, q, v, L=30.0, **kw):
        return dict({"from": frm, "to": to, "q": q, "v": v, "D": 200.0, "slope": 1 / 100, "length": L}, **kw)
    res = {"a": d("A", "C", 0.0, None), "b": d("B", "C", 2.0, 0.5), "c": d("C", "E", 3.0, 0.6),
           "e": d("E", "F", 9.0, 0.95), "g": d("G", "F", 5.0, 0.9, q_init=1.0, v_init=0.4),
           "h": d("H", "F", 5.0, 0.9, q_init=0.0, v_init=None)}
    info = {"A": {"ground": 100.0, "invert": 98.8, "depth": 1.2}}
    R = rules()
    rows = dz.plan_flushing(res, info, R, CRIT)
    by = {r["manhole"]: r for r in rows}
    assert set(by) == {"A", "B", "G", "H"}                          # C is below A and B, E is fast
    assert by["A"]["reason"] == "no flow" and by["A"]["run"] == ["a", "c"] and by["A"]["run_len"] == 60.0
    assert "velocity 0.50 < 0.8" in by["B"]["reason"] and by["A"]["head_of_sewer"]
    assert "initial peak velocity 0.40" in by["G"]["reason"] and "no flow at the initial" in by["H"]["reason"]
    assert by["A"]["litres"] == 1300.0 and info["B"]["flushing"]
    assert dz.slow_length(rows, res) == (150.0, 5)
    total, tank, trips, freq = dz.flushing_totals(rows, CRIT)
    assert total == 4 * 1300.0 and trips == -(-total // tank) and freq
    assert dz.plan_flushing(res, {}, rules(vmin=None), CRIT) == []
