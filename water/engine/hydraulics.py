"""Steady-state hydraulics of a water distribution network - the app's own solver (no WaterGEMS / EPANET).

Global gradient method (Todini & Pilati 1988, the method EPANET uses): the heads of all junctions and the flows of
all pipes are found together by Newton iterations on
    energy      H_a - H_b = h(Q)            for every pipe a -> b
    continuity  inflow - outflow = demand   at every junction
with the head loss of CPHEEO eq 6.4 (p393, Hazen-Williams)
    h = 10.68 (Q / C)^1.852 L / D^4.87          Q m3/s, L and D m
and the minor losses as a longer pipe (CPHEEO 6.6(vi) p400: +10 %).

    net = {"nodes": {id: {"elev": m, "demand": L/s, "head": None | m}},     head given = OHT / reservoir
           "pipes": {id: {"a": node, "b": node, "length": m, "d_mm": internal mm, "C": 140}}}
    r = solve(net)
    r["head"][n], r["pressure"][n] (m), r["flow"][p] (L/s, + from a to b), r["velocity"][p] (m/s),
    r["hl_per_km"][p] (m/km), r["unsupplied"] (junctions with no path to a fixed head)

A node with a fixed head is an OHT / ESR (its lowest water level = ground + staging) or a reservoir. A closed pipe
("closed": True) carries nothing. A junction cut off from every fixed head gets no result and is listed.
"""
import collections
import math

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spl

N_HW = 1.852
K_HW = 10.68          # CPHEEO eq 6.4 (EPANET uses 10.67)
E_D = 4.87


class Model:
    """The network's structure, built once: which junctions are fed, the matrix pattern, lengths. set_pipe() changes
    a pipe's diameter / C, set_head() a fixed head; solve() runs Newton from the last flows (warm start)."""

    def __init__(self, net, minor_loss=1.10, demand_factor=1.0):
        nodes, pipes = net["nodes"], net["pipes"]
        self.nodes, self.pipes, self.minor = nodes, pipes, minor_loss
        fixed = {n for n, v in nodes.items() if v.get("head") is not None}
        adj = collections.defaultdict(list)                   # junctions with a path to a fixed head
        for pid, p in pipes.items():
            if not p.get("closed"):
                adj[p["a"]].append(p["b"])
                adj[p["b"]].append(p["a"])
        seen, stack = set(fixed), list(fixed)
        while stack:
            u = stack.pop()
            for v in adj[u]:
                if v not in seen:
                    seen.add(v)
                    stack.append(v)
        self.fixed = fixed
        self.junc = [n for n in nodes if n not in fixed and n in seen]
        self.unsupplied = sorted((n for n in nodes if n not in fixed and n not in seen), key=str)
        self.jx = {n: i for i, n in enumerate(self.junc)}
        self.live = [pid for pid, p in pipes.items() if not p.get("closed") and p["a"] in seen and p["b"] in seen]
        self.pk = {pid: k for k, pid in enumerate(self.live)}
        self.dead = [pid for pid in pipes if pid not in self.pk]       # closed / cut off: no flow (listed once)
        live = self.live
        self.L = np.array([max(pipes[p]["length"], 0.1) for p in live])
        self.d = np.array([max(pipes[p]["d_mm"], 1.0) for p in live])
        self.C = np.array([float(pipes[p].get("C", 140)) for p in live])
        self.ia = np.array([self.jx.get(pipes[p]["a"], -1) for p in live], dtype=int)
        self.ib = np.array([self.jx.get(pipes[p]["b"], -1) for p in live], dtype=int)
        self.ha = np.array([nodes[pipes[p]["a"]]["head"] if pipes[p]["a"] in fixed else 0.0 for p in live])
        self.hb = np.array([nodes[pipes[p]["b"]]["head"] if pipes[p]["b"] in fixed else 0.0 for p in live])
        self.dem = np.array([float(nodes[n].get("demand") or 0.0) * demand_factor / 1000.0 for n in self.junc])
        self.elev = np.array([float(nodes[n].get("elev") or 0.0) for n in self.junc])
        ia, ib = self.ia, self.ib
        self.ma, self.mb = ia >= 0, ib >= 0
        self.mab, self.ma_only, self.mb_only = self.ma & self.mb, self.ma & ~self.mb, self.mb & ~self.ma
        rows = np.concatenate([ia[self.ma], ib[self.mb], ia[self.mab], ib[self.mab]])
        cols = np.concatenate([ia[self.ma], ib[self.mb], ib[self.mab], ia[self.mab]])
        # the matrix pattern never changes: its CSC structure built once, each entry's slot in it (17-Nov-2026 - the
        # COO -> CSC conversion of every Newton step was a tenth of a large design's time)
        nj = len(self.junc)
        # the junctions taken in an order that keeps the elimination narrow (reverse Cuthill-McKee of the pattern,
        # found once; 12-Dec-2026: a water network is nearly a tree - each solve 1.3 -> 0.8 ms on 2,869 junctions, the
        # heads the same to 1e-10 m): the matrix is built in that order and factorised without re-ordering
        self.order = self.where = None
        if nj > 1:
            from scipy.sparse.csgraph import reverse_cuthill_mckee
            pat = sp.csr_matrix((np.ones(len(rows)), (rows, cols)), shape=(nj, nj))
            self.order = reverse_cuthill_mckee(pat, symmetric_mode=True).astype(np.int64)
            self.where = np.empty(nj, dtype=np.int64)
            self.where[self.order] = np.arange(nj)
            rows, cols = self.where[rows], self.where[cols]
        key, self.slot = np.unique(cols.astype(np.int64) * max(nj, 1) + rows, return_inverse=True)
        self.indices = (key % max(nj, 1)).astype(np.int32)
        self.indptr = np.searchsorted(key // max(nj, 1), np.arange(nj + 1)).astype(np.int32)
        # right-hand side: demand first, then what each pipe brings (np.bincount sums in this order, as np.add.at did)
        self.fidx = np.concatenate([np.arange(nj), ia[self.ma], ib[self.mb], ia[self.ma_only], ib[self.mb_only]])
        self._r()
        self.q = None

    def _r(self):
        self.r = K_HW * self.L * self.minor / (self.C ** N_HW * (self.d / 1000.0) ** E_D)
        self.area = np.pi * (self.d / 1000.0) ** 2 / 4

    def _lin(self, A, F):
        """A H = F, A (symmetric, positive definite) built in the junctions' narrow order: H in the junctions' own
        order. Factorised without re-ordering, pivots on the diagonal; should that fail, the general solver."""
        if self.order is None:
            return np.atleast_1d(spl.spsolve(A, F, permc_spec="MMD_AT_PLUS_A"))
        Fo = F[self.order]
        try:
            y = spl.splu(A, permc_spec="NATURAL", diag_pivot_thresh=0.0, options={"SymmetricMode": True}).solve(Fo)
        except RuntimeError:                                  # (a zero pivot: never with a fed network)
            y = np.atleast_1d(spl.spsolve(A, Fo, permc_spec="MMD_AT_PLUS_A"))
        return y[self.where]

    def set_pipe(self, pid, d_mm, c):
        k = self.pk.get(pid)
        if k is None:
            return
        self.d[k], self.C[k] = max(d_mm, 1.0), float(c)
        self.r[k] = K_HW * self.L[k] * self.minor / (self.C[k] ** N_HW * (self.d[k] / 1000.0) ** E_D)
        self.area[k] = math.pi * (self.d[k] / 1000.0) ** 2 / 4

    def set_head(self, node, h):
        self.nodes[node]["head"] = h
        for k, pid in enumerate(self.live):
            p = self.pipes[pid]
            if p["a"] == node:
                self.ha[k] = h
            if p["b"] == node:
                self.hb[k] = h

    def solve(self, tol=1e-7, max_iter=200, start=None):
        nodes, pipes, live = self.nodes, self.pipes, self.live
        ia, ib, ha, hb, r = self.ia, self.ib, self.ha, self.hb, self.r
        m, nj = len(live), len(self.junc)
        if start:
            q = np.array([start[p] / 1000.0 if p in start and abs(start[p]) > 1e-9 else 0.3 * self.area[k]
                          for k, p in enumerate(live)])
        elif self.q is not None:
            q = self.q.copy()
        else:
            q = 0.3 * self.area                                       # start: 0.3 m/s everywhere
        H = np.zeros(nj)
        ma, mb, mab, ma_only, mb_only = self.ma, self.mb, self.mab, self.ma_only, self.mb_only
        it, dq = 0, 0.0
        for it in range(1, max_iter + 1):
            aq = np.maximum(np.abs(q), 1e-8)
            g = N_HW * r * aq ** (N_HW - 1)                           # dh/dQ
            g = np.maximum(g, 1e-6)
            pinv = 1.0 / g
            y = q - r * aq ** (N_HW - 1) * q / g                      # = q (1 - 1/n)
            vals = np.concatenate([pinv[ma], pinv[mb], -pinv[mab], -pinv[mab]])
            F = np.bincount(self.fidx, minlength=nj, weights=np.concatenate([
                -self.dem,
                -y[ma],                                               # pipe leaves a
                y[mb],                                                # pipe enters b
                pinv[ma_only] * hb[ma_only],                          # b a fixed head
                pinv[mb_only] * ha[mb_only]]))                        # a a fixed head
            if nj:
                data = np.bincount(self.slot, weights=vals, minlength=len(self.indices))
                A = sp.csc_matrix((data, self.indices, self.indptr), shape=(nj, nj))
                H = self._lin(A, F)
            Ha = np.where(ma, H[np.maximum(ia, 0)] if nj else 0.0, ha)
            Hb = np.where(mb, H[np.maximum(ib, 0)] if nj else 0.0, hb)
            qn = y + pinv * (Ha - Hb)
            dq = np.abs(qn - q).max() if m else 0.0
            q = qn
            if dq < tol:
                break
        self.q = q
        head = {n: float(nodes[n]["head"]) for n in self.fixed}
        head.update(zip(self.junc, H.tolist()))
        qa = np.abs(q)
        flow = dict(zip(live, (q * 1000.0).tolist()))
        vel = dict(zip(live, (qa / self.area).tolist()))
        hlk = dict(zip(live, (r * qa ** N_HW / self.L * 1000.0).tolist()))
        for pid in self.dead:
            flow[pid], vel[pid], hlk[pid] = 0.0, 0.0, 0.0
        pressure = {n: head[n] - float(nodes[n].get("elev") or 0.0) for n in self.fixed}
        pressure.update(zip(self.junc, (H - self.elev).tolist()))
        return {"head": head, "pressure": pressure, "flow": flow, "velocity": vel, "hl_per_km": hlk,
                "iterations": it, "converged": (dq < tol) if m else True, "unsupplied": self.unsupplied}


def solve(net, minor_loss=1.10, demand_factor=1.0, tol=1e-7, max_iter=200, start=None):
    """start = the "flow" of an earlier result of (nearly) the same network: Newton starts from it (fewer
    iterations when a design changes a few pipes and runs again)."""
    return Model(net, minor_loss, demand_factor).solve(tol=tol, max_iter=max_iter, start=start)


FIRE_VERIFY = 12        # fire scan: the junctions of each group solved in full after the screening


def fire_scan(net, fire_lps, minor_loss=1.10, group_of=None, verify=FIRE_VERIFY):
    """The residual head at each junction when a fire flow (fire_lps L/s) is drawn there alone, on top of the
    network's demand as given (user request 1-Dec-2026, the Zone-14 check: the weakest junction at the peak is not
    always the weakest in a fire - a dead end on a small pipe can be).
    Every junction is screened at once: the network linearised about its own flows, each pipe's head loss taken over
    its flow + the fire flow (a secant), the head a fire costs at a junction = the fire flow x the diagonal of the
    inverse of that matrix (the junction's resistance to the fixed heads). In each group (group_of {node: group},
    e.g. the OZ; None = one group) the `verify` lowest of the screening are then solved in full.
    Returns {"est": {node: m}, "checked": {node: m}, "weakest": {group: node}} - residual heads with the fire."""
    m = Model(net, minor_loss, 1.0)
    r0 = m.solve()
    nj = len(m.junc)
    out = {"est": {}, "checked": {}, "weakest": {}}
    if not nj or not fire_lps or fire_lps <= 0:
        return out
    q0 = m.q.copy()
    p0 = np.array([r0["pressure"][n] for n in m.junc])
    F = fire_lps / 1000.0
    qa = np.abs(q0)
    dh = m.r * ((qa + F) ** N_HW - qa ** N_HW)
    c = F / np.maximum(dh, 1e-12)
    vals = np.concatenate([c[m.ma], c[m.mb], -c[m.mab], -c[m.mab]])
    data = np.bincount(m.slot, weights=vals, minlength=len(m.indices))
    A = sp.csc_matrix((data, m.indices, m.indptr), shape=(nj, nj))
    lu = spl.splu(A, permc_spec="MMD_AT_PLUS_A")
    diag = np.empty(nj)
    for s in range(0, nj, 256):                              # the inverse's diagonal, 256 columns at a time
        e = min(nj, s + 256)
        E = np.zeros((nj, e - s))
        E[np.arange(s, e), np.arange(e - s)] = 1.0
        diag[s:e] = lu.solve(E)[np.arange(s, e), np.arange(e - s)]
    if m.where is not None:                                  # the matrix is in the junctions' narrow order (Model)
        diag = diag[m.where]
    est = p0 - F * diag
    out["est"] = dict(zip(m.junc, est.tolist()))
    groups = collections.defaultdict(list)
    for i, n in enumerate(m.junc):
        groups[(group_of or {}).get(n)].append(i)
    for g, ix in groups.items():
        for i in sorted(ix, key=lambda k: est[k])[:verify]:
            m.q = q0.copy()
            m.dem[i] += F
            r = m.solve()
            m.dem[i] -= F
            out["checked"][m.junc[i]] = r["pressure"][m.junc[i]]
        out["weakest"][g] = min((m.junc[i] for i in ix if m.junc[i] in out["checked"]), key=out["checked"].get)
    m.q = q0
    return out
