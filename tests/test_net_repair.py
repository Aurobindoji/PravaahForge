"""The network check and its automatic repairs (sewer/net/repair.py and water/net/repair.py - each program's own
copy, tested here side by side): duplicate labels, near-miss gaps, T-joints, loops, missing ground levels, and the
problems reported only. The two differ where they should: a water main network keeps its loops and has no outfalls
(check gravity=False by default), and its new pipes are named P-, the sewer's CO-."""
import pytest

from sewer.net import repair as srep
from water.net import repair as wrep

MODS = pytest.mark.parametrize("rp", [srep, wrep], ids=["sewer", "water"])


def net_of(nodes, conds, outfalls=()):
    """nodes {name: (x, y, ground | None)}, conds [(label, a, b)] or [(label, a, b, vertices)]: straight pipes."""
    import math
    N = {n: {"xy": (x, y), "ground": g} for n, (x, y, g) in nodes.items()}
    C = []
    for c in conds:
        lab, a, b = c[:3]
        v = c[3] if len(c) > 3 else [N[a]["xy"], N[b]["xy"]]
        L = sum(math.dist(p, q) for p, q in zip(v, v[1:]))
        C.append({"label": lab, "start_node": a, "stop_node": b, "length_m": L, "vertices": v})
    return {"nodes": N, "conduits": C, "outfalls": list(outfalls)}


@MODS
def test_duplicate_labels_renamed_past_the_free_names(rp):
    net = net_of({"a": (0, 0, 1), "b": (10, 0, 1), "c": (20, 0, 1), "d": (30, 0, 1)},
                 [("X", "a", "b"), ("X", "b", "c"), ("X", "c", "d"), ("X-D1", "a", "d")])
    log = []
    rp.rename_duplicates(net, log)
    assert [k["label"] for k in net["conduits"]] == ["X", "X-D2", "X-D3", "X-D1"]
    assert [r["item"] for r in log] == ["X -> X-D2", "X -> X-D3"]


@MODS
def test_a_near_miss_gap_joined_into_the_labelled_manhole(rp):
    gen = "MH-G7" if rp is srep else "J-G7"
    net = net_of({"M1": (0, 0, 100), gen: (50, 0, None), "M2": (50.4, 0, 99), "M3": (100, 0, 98), "far": (300, 0, 1)},
                 [("C1", "M1", gen), ("C2", "M2", "M3"), ("C3", gen, "M2")], outfalls=[gen])
    ex = {"problems": [{"Problem": "near-miss gap (not joined)", "Item": f"{gen} - M2", "Detail": "0.40 m apart"},
                       {"Problem": "near-miss gap (not joined)", "Item": "M3 - far", "Detail": "200 m"},
                       {"Problem": "near-miss gap (not joined)", "Item": "M1 - M3", "Detail": "?"},
                       {"Problem": "near-miss gap (not joined)", "Item": "M1 - nowhere", "Detail": "0.1 m"}]}
    out, log = rp.repair(net, ex, tjoint_m=0, loops=False, gl=False)
    assert gen not in out["nodes"] and "far" in out["nodes"] and gen in net["nodes"]      # the input not changed
    assert [(k["label"], k["start_node"], k["stop_node"]) for k in out["conduits"]] == [("C1", "M1", "M2"),
                                                                                        ("C2", "M2", "M3")]
    assert out["conduits"][0]["vertices"][-1] == (50.4, 0)                                # the end moved to M2
    assert out["outfalls"] == ["M2"]
    assert [r["repair"] for r in log] == ["near-miss gap joined"] and log[0]["detail"] == "0.40 m apart"


@MODS
def test_a_line_ending_on_another_is_split_there(rp):
    net = net_of({"A": (0, 0, 10), "B": (100, 0, 9), "T": (40, 0.3, 11), "U": (40, 30, 12), "E": (99.6, 0.2, 9),
                  "F": (99.6, 20, 9)},
                 [("L1", "A", "B"), ("L2", "U", "T"), ("L3", "F", "E")])
    for k in net["conduits"]:
        k["vertices"] = []                                   # no vertices: the manholes' places
    out, log = rp.repair(net, None, tjoint_m=0.5, loops=False, gl=False)
    labs = {k["label"]: (k["start_node"], k["stop_node"], round(k["length_m"], 3)) for k in out["conduits"]}
    new = [lab for lab in labs if lab not in ("L1", "L2", "L3")]
    assert labs["L1"] == ("A", "T", 40.0) and len(new) == 1 and labs[new[0]] == ("T", "B", 60.0)
    assert new[0].startswith("L")                            # the network's own naming style (L4)
    assert [r["item"] for r in log] == ["L1 at T"]           # E lies at L1's end: a gap, not a T-joint


@MODS
def test_a_loop_cut_at_its_higher_end_and_a_part_without_an_outfall(rp):
    nodes = {"O": (0, 0, 90), "A": (10, 0, 95), "B": (10, 10, 96), "C": (0, 10, 97), "C-C1": (0, 10, 97),
             "P": (100, 0, 80), "Q": (110, 0, 81), "R": (110, 10, 85)}
    net = net_of(nodes, [("1", "A", "O"), ("2", "B", "A"), ("3", "C", "B"), ("4", "C", "O"),
                         ("5", "Q", "P"), ("6", "R", "Q"), ("7", "R", "P")], outfalls=["O"])
    out, log = rp.repair(net, None, outfalls=["O"], tjoint_m=0, gl=False)
    cuts = [r for r in log if r["repair"].startswith("loop")]
    assert [r["item"] for r in cuts] == ["3 from C -> C-C2", "6 from R -> R-C1"]          # -C1 already taken
    assert out["nodes"]["C-C2"]["cut_of"] == "C"
    issues = rp.check(net, None, ["O"], gravity=True)
    kinds = {i["type"] for i in issues}
    assert {"loop", "part without an outfall"} <= kinds
    part = next(i for i in issues if i["type"] == "part without an outfall")
    assert part["item"] == "part 2 (3 MH, 34 m)" and "lowest P (GL 80)" in part["detail"]
    assert "part 1: P - " in part["detail"]
    rows = rp.parts_report(net, ["O"])
    assert [r["outfalls"] for r in rows] == ["O", "NONE"] and rows[0]["nearest other parts"] == ""
    assert rp.parts_report(net, ["O"], per_part=0)[1]["nearest other parts"] == "none within 200 m"


@MODS
def test_the_missing_ground_levels_along_the_pipes(rp):
    net = net_of({"a": (0, 0, 100.0), "b": (10, 0, None), "c": (30, 0, None), "d": (40, 0, 96.0),
                  "x": (500, 0, None), "y": (510, 0, None)},
                 [("1", "a", "b"), ("2", "b", "c"), ("3", "c", "d"), ("4", "x", "y")])
    log = []
    rp.fill_gl(net, log)
    assert net["nodes"]["b"]["ground"] == pytest.approx(99.0, abs=1e-3)
    assert net["nodes"]["c"]["ground"] == pytest.approx(97.0, abs=1e-3)
    assert net["nodes"]["b"]["gl_source"] == rp.INTERP_SRC
    assert sorted(r["item"] for r in log if r["repair"].startswith("NOT filled")) == ["x", "y"]
    n = len(log)
    rp.fill_gl(net_of({"a": (0, 0, 1), "b": (1, 0, 2)}, [("1", "a", "b")]), log)
    assert len(log) == n                                     # nothing unknown: nothing done


@MODS
def test_the_problems_reported_only(rp):
    net = net_of({"a": (0, 0, 100.0), "b": (10, 0, 104.0), "c": (20, 0, 100.0), "d": (20.2, 0, 100.0),
                  "d-C1": (20.6, 0, 100.0), "e": (40, 0, None)},
                 [("1", "a", "b"), ("1", "b", "c"), ("2", "c", "d"), ("3", "c", "e")])
    issues = rp.check(net, None, [], gravity=False)
    by = {}
    for i in issues:
        by.setdefault(i["type"], []).append(i)
    assert by["no ground level"][0]["item"] == "e"
    assert by["conduit label used twice"][0]["detail"] == "2 conduits"
    assert {i["item"] for i in by["GL spike (> 2 m from all neighbours)"]} == {"a", "b"}   # a: its one neighbour
    assert by["very short conduit"][0]["item"] == "2"
    ov = by[rp.OVERLAP]
    assert {o["item"] for o in ov} == {"d - d-C1", "c - d-C1"}
    assert "d-C1 is a loop cut head" in next(o for o in ov if o["item"] == "d - d-C1")["detail"]
    assert "loop" not in by


@MODS
def test_the_drawing_problems_by_their_kind(rp):
    names = ["no GL at MH", "no MH label in the drawing", "label matched in pass 2 - number fits",
             "label matched in pass 2 (nearest free text)", "GL matched in pass 2 - within 1 m",
             "GL matched in pass 2 (nearest free text)", "manhole on a continuous line - line cut there (check in CAD)",
             "near-miss gap (not joined)", "line ends on another line without a node",
             "MH label used by more than one node", "something else"]
    ex = {"problems": [{"Problem": p, "Item": f"i{j}", "X": 1.0 * j if j % 2 else None, "Y": 2.0, "Detail": None}
                       for j, p in enumerate(names)]}
    issues = rp.check(net_of({}, []), ex, [])
    assert [i["type"] for i in issues] == [
        "no ground level", "no drawing label (name generated)", "label matched in pass 2 - low risk",
        "label matched in pass 2 - CHECK", "GL matched in pass 2 - low risk", "GL matched in pass 2 - CHECK",
        "manhole on a continuous line - check", "near-miss gap", "T-joint", "label used twice in the drawing"]
    assert issues[1]["x"] == 1.0 and issues[0]["x"] is None and issues[0]["detail"] == ""


def test_the_water_check_keeps_loops_and_the_sewer_check_cuts_them():
    nodes = {"a": (0, 0, 1), "b": (10, 0, 1), "c": (10, 10, 1)}
    conds = [("1", "a", "b"), ("2", "b", "c"), ("3", "c", "a")]
    assert not any(i["type"] == "loop" for i in wrep.check(net_of(nodes, conds), None, []))
    assert any(i["type"] == "loop" for i in srep.check(net_of(nodes, conds), None, []))
    ex = {"problems": [{"Problem": "junction label used by more than one junction", "Item": "J1", "X": 0, "Y": 0},
                       {"Problem": "IL shallow at MH", "Item": "M1", "X": 0, "Y": 0}]}
    assert [i["type"] for i in wrep.check(net_of({}, []), ex)] == ["label used twice in the drawing"]
    assert [i["type"] for i in srep.check(net_of({}, []), ex)] == ["IL shallow - CHECK"]


def test_new_pipes_named_in_each_programs_style():
    for rp, pre in ((srep, "CO-"), (wrep, "P-")):
        net = net_of({"A": (0, 0, 1), "B": (100, 0, 1), "T": (50, 0.2, 1), "U": (50, 40, 1)},
                     [("main", "A", "B"), ("side", "U", "T")])
        out, _ = rp.repair(net, None, loops=False, gl=False)
        assert sorted(k["label"] for k in out["conduits"])[0].startswith(pre)
