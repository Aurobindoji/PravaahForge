"""dxf_inspect: lines joined into a network, its parts and its checks (gaps, T-joints, loops)."""
import collections
from .reading import seg_len
from .spatial import Grid, point_seg_dist, seg_cross


def build_network(lines, tol):
    """Join line ends within tol -> nodes; each polyline = one edge between its end nodes; interior
    vertices kept for T-joint / crossing checks."""
    grid, nodes = Grid(max(tol, 0.01) * 2), []

    def node_at(x, y, z):
        hit = grid.near(x, y, tol)
        if hit:
            return hit[0][3]
        nid = len(nodes)
        nodes.append({"id": nid, "x": x, "y": y, "z": [z], "deg": 0, "edges": []})
        grid.add(x, y, nid)
        return nid

    edges = []
    for ln in lines:
        p = ln["pts"]
        if ln["closed"]:
            continue
        a = node_at(p[0][0], p[0][1], p[0][2])
        b = node_at(p[-1][0], p[-1][1], p[-1][2])
        nodes[b]["z"].append(p[-1][2])
        e = {"id": len(edges), "a": a, "b": b, "len": ln["len"], "pts": p, "layer": ln["layer"],
             "handle": ln["handle"]}
        edges.append(e)
        for n in (a, b):
            nodes[n]["deg"] += 1
            nodes[n]["edges"].append(e["id"])
    return nodes, edges, grid


def components(nodes, edges):
    parent = list(range(len(nodes)))

    def f(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for e in edges:
        ra, rb = f(e["a"]), f(e["b"])
        if ra != rb:
            parent[ra] = rb
    comp = collections.Counter(f(n["id"]) for n in nodes if n["deg"] > 0)
    return comp, f


def _crossings(segs, chunk=2000):
    """How many pairs of segments of different edges cross (seg_cross) - a pair (k, j), k < j, tried when the
    midpoint of j lies within len(k) / 2 + 50 of the midpoint of k. The same count and the same arithmetic as one
    seg_cross call per pair (7-Dec-2026, numpy: a dense layer of 20,000 segments, 8.4 crore pairs, took minutes).
    Two segments that cross have their midpoints within (len(k) + len(j)) / 2, so within the longer one's length:
    each segment looks for the others only that far (a little more, for the rounding), the pair then checked as
    before."""
    import numpy as np
    from scipy.spatial import cKDTree
    n = len(segs)
    if n < 2:
        return 0
    E = np.array([s[0] for s in segs])
    A = np.array([(s[1][0], s[1][1]) for s in segs], dtype=float)
    B = np.array([(s[2][0], s[2][1]) for s in segs], dtype=float)
    M = (A + B) / 2
    L = np.array([seg_len(a, b) for _, a, b in segs])
    R = L / 2 + 50
    tree = cKDTree(M)

    def orient(p, q, r):
        return (q[:, 0] - p[:, 0]) * (r[:, 1] - p[:, 1]) - (q[:, 1] - p[:, 1]) * (r[:, 0] - p[:, 0])
    total = 0
    for s in range(0, n, chunk):
        ks = np.arange(s, min(n, s + chunk))
        hits = tree.query_ball_point(M[ks], np.minimum(L[ks], R[ks]) * (1 + 1e-9) + 1e-6)
        k = np.repeat(ks, [len(h) for h in hits])
        if not len(k):
            continue
        j = np.concatenate([np.asarray(h, dtype=np.int64) for h in hits])
        # a pair found from either end, once: (smaller, larger) - from the larger end only when the smaller's own
        # look did not reach it
        # (the line between the two 5e-7 inside the look: a pair at it is surely found from the smaller end)
        lo, hi = np.minimum(k, j), np.maximum(k, j)
        d = np.hypot(M[hi, 0] - M[lo, 0], M[hi, 1] - M[lo, 1])
        own = np.minimum(L[lo], R[lo]) * (1 + 1e-9) + 5e-7
        keep = (lo != hi) & np.where(k == lo, d <= own, d > own)
        k, j, d = lo[keep], hi[keep], d[keep]
        # the old rule, as Grid.near measures it (math.hypot <= r), and two different lines
        keep = (d <= R[k]) & (E[j] != E[k])
        k, j = k[keep], j[keep]
        a, b, c, d = A[k], B[k], A[j], B[j]
        total += int(np.count_nonzero((orient(a, b, c) * orient(a, b, d) < 0) & (orient(c, d, a) * orient(c, d, b) < 0)))
    return total


def network_checks(nodes, edges, tol, gap_factor=10.0, spacing=30.0):
    comp, find = components(nodes, edges)
    used = [n for n in nodes if n["deg"] > 0]
    loops = len([e for e in edges if e["a"] != e["b"]]) - len(used) + len(comp)
    self_loops = sum(1 for e in edges if e["a"] == e["b"])
    dead = [n for n in used if n["deg"] == 1]
    # near-miss gaps: dead ends that almost touch another node (tol < d <= gap_factor*tol) in another part
    g = Grid(tol * gap_factor)
    for n in used:
        g.add(n["x"], n["y"], n["id"])
    gaps, seen_pairs = [], set()
    for n in dead:
        for dd, _, _, other in g.near(n["x"], n["y"], tol * gap_factor):
            if other != n["id"] and dd > tol and find(other) != find(n["id"]):
                pair = frozenset((n["id"], other))
                if pair not in seen_pairs:            # one gap seen from both ends counts once
                    seen_pairs.add(pair)
                    gaps.append((n["id"], other, dd))
                break
    # T-joints: a dead end lying on the interior of another edge (no node there)
    sg = Grid(25.0)
    for e in edges:
        p = e["pts"]
        for i in range(len(p) - 1):
            mx, my = (p[i][0] + p[i + 1][0]) / 2, (p[i][1] + p[i + 1][1]) / 2
            sg.add(mx, my, (e["id"], i))
    # the long segments (over 50, not in the grid's reach) listed once, in the order of the edges and their points,
    # each with its box grown by tol: a dead end outside the box cannot be within tol of it (3-Dec-2026: this loop
    # took 24 of the 26 s of a 12,500-junction drawing; the first segment found is the same as before)
    pad = tol + 1e-6
    long_list = []
    for e in edges:
        p = e["pts"]
        for i in range(len(p) - 1):
            a, b = p[i], p[i + 1]
            if seg_len(a, b) > 50:
                long_list.append((e["a"], e["b"], e["id"], a, b, min(a[0], b[0]) - pad, max(a[0], b[0]) + pad,
                                  min(a[1], b[1]) - pad, max(a[1], b[1]) + pad))
    tjoints = []
    for n in dead:
        best = None
        for _, _, _, (eid, i) in sg.near(n["x"], n["y"], 25.0 + 1e6 * 0):
            e = edges[eid]
            if n["id"] in (e["a"], e["b"]):
                continue
            a, b = e["pts"][i], e["pts"][i + 1]
            if seg_len(a, b) > 50:      # long segments: check directly below
                continue
            d, t = point_seg_dist((n["x"], n["y"]), a, b)
            if d <= tol and 0.0 < t < 1.0:
                best = (n["id"], e["id"], d)
                break
        if best is None:
            nid, x, y = n["id"], n["x"], n["y"]
            for ea, eb, eid, a, b, x0, x1, y0, y1 in long_list:
                if x < x0 or x > x1 or y < y0 or y > y1 or nid == ea or nid == eb:
                    continue
                d, t = point_seg_dist((x, y), a, b)
                if d <= tol and 0.0 < t < 1.0:
                    best = (nid, eid, d)
                    break
        if best:
            tjoints.append(best)
    # crossings without a node (same set of pipe layers)
    segs = []
    for e in edges:
        p = e["pts"]
        for i in range(len(p) - 1):
            segs.append((e["id"], p[i], p[i + 1]))
    crossings = _crossings(segs) if len(segs) <= 60000 else None
    long_segs = []
    for e in edges:
        # straight run between vertices longer than the spacing: a manhole is needed in between anyway
        if e["len"] > spacing + 0.5:
            long_segs.append(e["id"])
    return {"parts": len(comp), "part_sizes": sorted(comp.values(), reverse=True)[:10], "loops": max(loops, 0),
            "self_loops": self_loops, "nodes": len(used), "edges": len(edges), "dead_ends": len(dead),
            "junctions": sum(1 for n in used if n["deg"] >= 3), "gaps": gaps, "tjoints": tjoints,
            "crossings": crossings, "long": long_segs,
            "length": sum(e["len"] for e in edges)}
