"""The corrections the sewer page makes on a network read from a DXF (netedit's operations): each one changes the
network kept for the next steps (network.json) as it says, and Undo takes them back one by one to the network read."""
import pytest

from sewer.core import schema
from sewer.data import project
from sewer.run import dxfnet
from test_sewer_speed_guards import small_dxf          # a line of four manholes MH-1 .. MH-4, three sewers


def kept(name):
    net, _, _ = schema.load_network(project.path(name, "network.json"))
    return net


@pytest.fixture
def line4(tmp_path):
    p = str(tmp_path / "line4.dxf")
    small_dxf(p)
    d = dxfnet.import_dxf("sedits", p, ["PIPE"], ["MH"], ["GL"], "local")
    assert (len(d["nodes"]), len(d["conduits"])) == (4, 3)
    return d


def sewer_id(d, a, b):
    return next(k["id"] for k in d["conduits"] if {k["from"], k["to"]} == {a, b})


def test_each_correction_kept_and_undone(line4):
    d = line4
    first = kept("sedits")
    ll = {n: v["latlng"] for n, v in d["nodes"].items()}
    mid = [(ll["MH-2"][0] + ll["MH-3"][0]) / 2, (ll["MH-2"][1] + ll["MH-3"][1]) / 2]
    steps = []

    def do(op, check):
        dxfnet.edit("sedits", [op])
        net = kept("sedits")
        check(net)
        steps.append(net)

    do({"op": "move", "mh": "MH-1", "latlng": [ll["MH-1"][0] + 0.00002, ll["MH-1"][1]]},
       lambda n: n["nodes"]["MH-1"]["xy"] != first["nodes"]["MH-1"]["xy"])
    do({"op": "split", "id": sewer_id(d, "MH-2", "MH-3"), "latlng": mid},
       lambda n: (len(n["nodes"]), len(n["conduits"])) == (5, 4))
    new = (set(kept("sedits")["nodes"]) - set(first["nodes"])).pop()
    do({"op": "connect", "a": "MH-1", "b": "MH-4"}, lambda n: len(n["conduits"]) == 5)
    page = dxfnet.page("sedits")
    do({"op": "delete_conduit", "id": sewer_id(page, "MH-1", "MH-4")}, lambda n: len(n["conduits"]) == 4)
    do({"op": "merge", "keep": "MH-2", "drop": new},
       lambda n: new not in n["nodes"] and all(new not in (k["start_node"], k["stop_node"]) for k in n["conduits"]))
    do({"op": "outfall", "mh": "MH-4", "on": True}, lambda n: n["outfalls"] == ["MH-4"])
    do({"op": "rename", "mh": "MH-3", "to": "MH-30"}, lambda n: "MH-30" in n["nodes"] and "MH-3" not in n["nodes"])
    do({"op": "rename_prefix", "from": "MH-", "to": "N-", "kind": "node"},
       lambda n: all(x.startswith("N-") for x in n["nodes"]) and n["outfalls"] == ["N-4"])
    do({"op": "set_gl", "mh": "N-2", "gl": 81.25}, lambda n: n["nodes"]["N-2"]["ground"] == 81.25)
    do({"op": "delete_mh", "mh": "N-1"},
       lambda n: "N-1" not in n["nodes"] and all("N-1" not in (k["start_node"], k["stop_node"]) for k in n["conduits"]))
    for _ in steps:
        dxfnet.undo("sedits")
    back = kept("sedits")
    assert back["nodes"] == first["nodes"] and back["outfalls"] == first["outfalls"]
    assert [(k["label"], k["start_node"], k["stop_node"]) for k in back["conduits"]] == \
        [(k["label"], k["start_node"], k["stop_node"]) for k in first["conduits"]]


def test_an_unknown_operation_is_refused(line4):
    with pytest.raises(Exception):
        dxfnet.edit("sedits", [{"op": "no_such_thing"}])
