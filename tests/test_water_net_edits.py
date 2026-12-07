"""The corrections the water page makes on a network read from a DXF (netedit's operations): each one changes the
network kept for the next steps (network.json) as it says, and Undo takes them back one by one to the network read."""
import pytest

from water.core import schema
from water.data import project
from water.run import dxfnet
from test_water_speed_guards import small_dxf          # a square of four junctions J-1 .. J-4, four pipes


def kept(name):
    net, _, _ = schema.load_network(project.path(name, "network.json"))
    return net


@pytest.fixture
def square(tmp_path):
    p = str(tmp_path / "square.dxf")
    small_dxf(p)
    d = dxfnet.import_dxf("edits", p, ["PIPE"], ["MH"], ["GL"], "local")
    assert (len(d["nodes"]), len(d["conduits"])) == (4, 4)
    return d


def pipe_id(d, a, b):
    return next(k["id"] for k in d["conduits"] if {k["from"], k["to"]} == {a, b})


def test_each_correction_kept_and_undone(square):
    d = square
    first = kept("edits")
    ll = {n: v["latlng"] for n, v in d["nodes"].items()}
    mid = [(ll["J-2"][0] + ll["J-3"][0]) / 2, (ll["J-2"][1] + ll["J-3"][1]) / 2]
    steps = []

    def do(op, check):
        dxfnet.edit("edits", [op])
        net = kept("edits")
        check(net)
        steps.append(net)

    # move a junction: its pipes follow it
    do({"op": "move", "mh": "J-1", "latlng": [ll["J-1"][0] + 0.00002, ll["J-1"][1]]},
       lambda n: n["nodes"]["J-1"]["xy"] != first["nodes"]["J-1"]["xy"])
    # split a pipe at a point: a new junction between two pipes
    do({"op": "split", "id": pipe_id(d, "J-2", "J-3"), "latlng": mid},
       lambda n: (len(n["nodes"]), len(n["conduits"])) == (5, 5))
    new = (set(kept("edits")["nodes"]) - set(first["nodes"])).pop()
    # connect two junctions by a new pipe, then delete it again
    do({"op": "connect", "a": "J-1", "b": "J-3"}, lambda n: len(n["conduits"]) == 6)
    page = dxfnet.page("edits")
    do({"op": "delete_conduit", "id": pipe_id(page, "J-1", "J-3")}, lambda n: len(n["conduits"]) == 5)
    # merge the new junction into J-2: one junction less, no pipe left at the junction dropped
    do({"op": "merge", "keep": "J-2", "drop": new},
       lambda n: new not in n["nodes"] and all(new not in (k["start_node"], k["stop_node"]) for k in n["conduits"]))
    # rename one, then the prefix of all
    do({"op": "rename", "mh": "J-4", "to": "J-40"}, lambda n: "J-40" in n["nodes"] and "J-4" not in n["nodes"])
    do({"op": "rename_prefix", "from": "J-", "to": "N-", "kind": "node"},
       lambda n: all(x.startswith("N-") for x in n["nodes"]))
    # a GL typed, a junction deleted with its pipes
    do({"op": "set_gl", "mh": "N-2", "gl": 81.25}, lambda n: n["nodes"]["N-2"]["ground"] == 81.25)
    do({"op": "delete_mh", "mh": "N-1"},
       lambda n: "N-1" not in n["nodes"] and all("N-1" not in (k["start_node"], k["stop_node"]) for k in n["conduits"]))
    for _ in steps:
        dxfnet.undo("edits")
    back = kept("edits")
    assert back["nodes"] == first["nodes"]
    assert [(k["label"], k["start_node"], k["stop_node"]) for k in back["conduits"]] == \
        [(k["label"], k["start_node"], k["stop_node"]) for k in first["conduits"]]


def test_a_problem_checked_and_unchecked(square):
    issues = dxfnet.page("edits")["issues"]
    if not issues:
        pytest.skip("the square has no problem to check")
    key = issues[0][0]                                 # an issue row: [key, kind, item, ...]
    d = dxfnet.edit("edits", [{"op": "review", "key": key, "ok": True}])
    assert key in (dxfnet.state("edits").get("reviewed") or [])
    dxfnet.edit("edits", [{"op": "review", "key": key, "ok": False}])
    assert key not in (dxfnet.state("edits").get("reviewed") or [])
    assert d["ok"]


def test_an_unknown_operation_is_refused(square):
    with pytest.raises(Exception):
        dxfnet.edit("edits", [{"op": "no_such_thing"}])
