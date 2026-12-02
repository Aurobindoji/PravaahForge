"""The files of a water project, written down (BLUEPRINT.md 2.1): each a JSON with its kind ("schema") and version,
checked when read, and an older version brought up to the current one (migrate) - never pickle.

Network (schema "network", version 1) - the one form every source (KML layout, DXF drawing, drawn on the map) is
turned into; its keys are those the network code works with:

    nodes     {label: {"xy": [x, y] (m, the project's projected system), "ground": m or null, "gl_source": text}}
    conduits  [{"label", "start_node", "stop_node", "length_m", "vertices": [[x, y], ...]}]   (as drawn)
    outfalls  [labels] (a water network has none: its tanks come with the zoning)
    crs       {"epsg": n} or {"local": true} (a drawing in its own coordinates)
    meta      {"source": "kml" | "dxf" | "drawn", ...}

Project (schema "project", version 1): its name, the module, the network file, the inputs of the page.
"""
from water.core import store

NETWORK_VERSION = 1
PROJECT_VERSION = 1


class SchemaError(ValueError):
    """A file that is not what it says it is."""


def _num(v, what):
    if v is None:
        return None
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise SchemaError(f"{what}: not a number ({v!r})")
    return float(v)


def _xy(v, what):
    if not (isinstance(v, (list, tuple)) and len(v) >= 2):
        raise SchemaError(f"{what}: not a point ({v!r})")
    return [_num(v[0], what), _num(v[1], what)]


def check_network(net):
    """A network as schema "network" v1, checked: every conduit joins two of its nodes, every outfall is a node, the
    numbers are numbers. Returns the same dict (points as lists), or raises SchemaError naming the first fault."""
    if not isinstance(net, dict):
        raise SchemaError("network: not an object")
    nodes, conds = net.get("nodes"), net.get("conduits")
    if not isinstance(nodes, dict) or not isinstance(conds, list):
        raise SchemaError("network: nodes {} and conduits [] needed")
    for lab, n in nodes.items():
        if not isinstance(lab, str) or not lab.strip():
            raise SchemaError(f"node label {lab!r}")
        if n.get("xy") is not None:
            n["xy"] = _xy(n["xy"], f"node {lab} xy")
        n["ground"] = _num(n.get("ground"), f"node {lab} ground")
    seen = set()
    for k in conds:
        lab = k.get("label")
        if not isinstance(lab, str) or not lab.strip():
            raise SchemaError(f"conduit label {lab!r}")
        if lab in seen:
            raise SchemaError(f"conduit {lab} twice")
        seen.add(lab)
        for end in ("start_node", "stop_node"):
            if k.get(end) not in nodes:
                raise SchemaError(f"conduit {lab}: {end} {k.get(end)!r} is no node")
        k["length_m"] = _num(k.get("length_m"), f"conduit {lab} length_m")
        k["vertices"] = [_xy(p, f"conduit {lab} vertex") for p in k.get("vertices") or []]
    for o in net.get("outfalls") or []:
        if o not in nodes:
            raise SchemaError(f"outfall {o!r} is no node")
    return net


def network_doc(net, crs=None, meta=None):
    """The network as the file holds it."""
    return {"schema": "network", "version": NETWORK_VERSION, "crs": crs or {}, "meta": meta or {},
            "nodes": net["nodes"], "conduits": net["conduits"], "outfalls": list(net.get("outfalls") or [])}


def migrate(doc):
    """An older file brought up to the current version (none older than version 1 yet); a newer one refused."""
    kind = doc.get("schema")
    cur = {"network": NETWORK_VERSION, "project": PROJECT_VERSION}.get(kind)
    if cur is None:
        raise SchemaError(f"unknown file kind {kind!r}")
    v = doc.get("version")
    if not isinstance(v, int) or v < 1:
        raise SchemaError(f"{kind}: version {v!r}")
    if v > cur:
        raise SchemaError(f"{kind} version {v} is newer than this program reads ({cur}) - update the program")
    return doc


def save_network(path, net, crs=None, meta=None):
    store.write_json(path, network_doc(check_network(net), crs, meta))


def load_network(path):
    """(network, crs, meta) of a network file, checked."""
    doc = migrate(store.read_json(path))
    if doc["schema"] != "network":
        raise SchemaError(f"{path}: not a network file")
    net = check_network({"nodes": doc["nodes"], "conduits": doc["conduits"], "outfalls": doc.get("outfalls") or []})
    return net, doc.get("crs") or {}, doc.get("meta") or {}


def project_doc(name, network_file=None, inputs=None):
    return {"schema": "project", "version": PROJECT_VERSION, "module": "water", "name": name,
            "network": network_file, "inputs": inputs or {}}


def save_project(path, doc):
    if doc.get("schema") != "project" or doc.get("module") != "water":
        raise SchemaError("not a water project")
    store.write_json(path, doc)


def load_project(path):
    doc = migrate(store.read_json(path))
    if doc["schema"] != "project" or doc.get("module") != "water":
        raise SchemaError(f"{path}: not a water project")
    return doc
