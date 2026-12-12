"""Water zoning's plan (water/engine/zoning.py; coverage 12-Dec-2026): an area with no OHT given gets new OHTs, each
OZ at most the population limit and joined along its own pipes (_bisect: the piece cut along its longest way into
parts of about equal population); removed OHTs are not proposed; an OHT given takes what it has room for."""
import math

from water.engine import design as wd
from water.engine import zoning

CRIT = wd.load_criteria()
MAX_POP = min(CRIT["oz_max_population"]["value"],
              CRIT["oz_max_connections"]["value"] * CRIT["persons_per_connection"]["value"])


def grid(nx, ny, pop, step=100.0):
    """nx x ny junctions joined to their neighbours; each with `pop` people; ground falling to the east."""
    nodes, pipes = {}, {}
    for i in range(nx):
        for j in range(ny):
            nodes[f"N{i}_{j}"] = {"xy": (i * step, j * step), "pop": pop, "elev": 80.0 - 0.01 * i}
    for i in range(nx):
        for j in range(ny):
            for di_, dj in ((1, 0), (0, 1)):
                if i + di_ < nx and j + dj < ny:
                    pipes[f"P{i}_{j}_{di_}{dj}"] = {"a": f"N{i}_{j}", "b": f"N{i + di_}_{j + dj}", "length": step}
    return {"nodes": nodes, "pipes": pipes}


def connected(members, net):
    members = set(members)
    adj = {n: [] for n in members}
    for p in net["pipes"].values():
        if p["a"] in members and p["b"] in members:
            adj[p["a"]].append(p["b"])
            adj[p["b"]].append(p["a"])
    start = next(iter(members))
    seen, st = {start}, [start]
    while st:
        u = st.pop()
        for v in adj[u]:
            if v not in seen:
                seen.add(v)
                st.append(v)
    return seen == members


def test_an_area_without_oht_gets_new_ones_each_within_the_limit():
    net = grid(12, 10, 1500.0)                           # 120 junctions, 180,000 people
    z = zoning.plan(net, [], CRIT)
    names = [p["name"] for p in z["proposed"]]
    assert len(names) >= math.ceil(180000 / MAX_POP) and all(n.startswith("Prop-OHT-") for n in names)
    by = {}
    for n, k in z["oz"].items():
        by.setdefault(k, []).append(n)
    assert set(by) == set(names) and sum(len(v) for v in by.values()) == 120
    for k, mem in by.items():
        assert sum(net["nodes"][n]["pop"] for n in mem) <= MAX_POP + 1e-6       # every OZ within the limit
        assert connected(mem, net)                                               # joined along its own pipes
    assert all(z["why"][k]["kind"] == "proposed" for k in names)


def test_bisect_parts_are_about_equal_and_joined():
    net = grid(9, 6, 1000.0)
    adj = {n: [] for n in net["nodes"]}
    for p in net["pipes"].values():
        adj[p["a"]].append((p["b"], p["length"]))
        adj[p["b"]].append((p["a"], p["length"]))
    pop = {n: v["pop"] for n, v in net["nodes"].items()}
    parts = zoning._bisect(sorted(net["nodes"]), pop, adj, 3)
    assert len(parts) == 3 and sorted(n for p in parts for n in p) == sorted(net["nodes"])
    sizes = [sum(pop[n] for n in p) for p in parts]
    assert max(sizes) - min(sizes) <= 0.25 * sum(sizes) / 3
    assert all(connected(p, net) for p in parts)
    assert zoning._bisect(["N0_0"], pop, adj, 2) == [["N0_0"]]               # one node: nothing to cut


def test_removed_proposals_are_not_made_and_a_given_oht_serves():
    net = grid(12, 10, 1500.0)
    z = zoning.plan(net, [], CRIT, removed=True)
    assert z["proposed"] == []
    oht = [{"name": "OHT-1", "node": "N0_0", "capacity_kl": None, "staging_m": None, "tubewells": 0}]
    z = zoning.plan(net, oht, CRIT)
    mine = [n for n, k in z["oz"].items() if k == "OHT-1"]
    assert "N0_0" in mine and sum(net["nodes"][n]["pop"] for n in mine) <= MAX_POP + 1e-6
    assert z["why"]["OHT-1"]["kind"] == "given" and z["proposed"]              # the rest to new OHTs
