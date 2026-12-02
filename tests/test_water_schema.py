"""The water project's files: written down, checked when kept and read, versions brought up or refused."""
import json

import pytest

from water.core import schema


def _net():
    return {"nodes": {"MH-1": {"xy": [0, 0], "ground": 81.5}, "MH-2": {"xy": (30, 0), "ground": None}},
            "conduits": [{"label": "CO-1", "start_node": "MH-1", "stop_node": "MH-2", "length_m": 30,
                          "vertices": [(0, 0), (30, 0)]}],
            "outfalls": ["MH-2"]}


def test_a_network_is_checked_when_kept(tmp_path):
    p = str(tmp_path / "network.json")
    schema.save_network(p, _net(), {"epsg": 32644}, {"source": "kml"})
    net, crs, meta = schema.load_network(p)
    assert crs == {"epsg": 32644} and meta["source"] == "kml"
    assert net["nodes"]["MH-2"]["xy"] == [30.0, 0.0] and net["conduits"][0]["vertices"][1] == [30.0, 0.0]
    with open(p, encoding="utf-8") as fh:
        doc = json.load(fh)
    assert doc["schema"] == "network" and doc["version"] == schema.NETWORK_VERSION


@pytest.mark.parametrize("spoil, says", [
    (lambda n: n["conduits"][0].update(stop_node="MH-9"), "no node"),
    (lambda n: n["outfalls"].append("X"), "outfall"),
    (lambda n: n["nodes"]["MH-1"].update(ground="81"), "not a number"),
    (lambda n: n["conduits"].append(dict(n["conduits"][0])), "twice"),
])
def test_a_faulty_network_is_refused(spoil, says):
    n = _net()
    spoil(n)
    with pytest.raises(schema.SchemaError, match=says):
        schema.check_network(n)


def test_versions(tmp_path):
    with pytest.raises(schema.SchemaError, match="newer"):
        schema.migrate({"schema": "network", "version": schema.NETWORK_VERSION + 1})
    with pytest.raises(schema.SchemaError, match="unknown"):
        schema.migrate({"schema": "pickle", "version": 1})
    p = str(tmp_path / "project.json")
    schema.save_project(p, schema.project_doc("A"))
    assert schema.load_project(p)["name"] == "A"
    with pytest.raises(schema.SchemaError):
        schema.save_project(p, dict(schema.project_doc("A"), module="sewer"))
