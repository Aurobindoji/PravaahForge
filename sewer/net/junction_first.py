"""Junctions first, SEWER (the water module's twin, user request 7-Dec-2026 - "app में बनाएँ" for both): the network of a
drawing whose sewers are not clean centrelines - a PDF made a DXF, each sewer two strokes with arrows, not broken at its
manholes - built from the manholes' labels, not from the line ends. The manhole labels (MH-1 ...) are the junctions;
the pipe strokes, widened into one strip, say which junctions a pipe joins: each junction floods the strip, two
floods that meet are the two ends of a pipe. Each pipe then checked by the drawing's own words: its pipe label (CO-12)
and its written length (L:104M) found along the strip.
A pipe with neither is kept but listed to check (nothing is joined by force); two clear misfits - a meeting far wider
than a pipe, a way round far longer than the straight line - left out. The scale (drawing units -> metres) from the
written lengths, when the drawing is not in metres.

    extract(inv, pipe_layers, label_layers, level_layers, ...) -> the dict dxf_extract.extract gives
    (mh_rows with IL, co_rows, problems, summary, lvl_layers, path), so the rest of the import is the same.
The sizes (grid, widening, reach) follow the junction labels' text height: the same rules at any drawing scale."""
import collections
import math
import re
import statistics
from collections import deque

from sewer.net import dxf_inspect as di
from sewer.net.dxf_inspect.layers import LENGTH_TEXT

# letters of an "id" text that are a sewer's size or material (RCC-600, SW-250, DWC-300), not a manhole
NOT_JUNCTION = {"DI", "HD", "HDPE", "CI", "PVC", "UPVC", "MS", "GI", "AC", "RCC", "PSC", "SW", "MDPE", "DIA", "D", "L", "P",
                "PIPE", "CO", "C", "DWC", "NP", "NP2", "NP3", "NP4", "SEWER"}
PIPE_ID = re.compile(r"^\s*(?:P|PIPE|CO|C)\s*[-_ /]\s*(\d+[A-Za-z]?)\s*$", re.I)
MAX_CELLS = 30_000_000          # the grid's size limit (cells); a larger drawing gets coarser cells
WIDE = 10.0                     # a meeting wider than this many text heights: two strips side by side, not a pipe
WINDING = 1.8                   # a way along the strip this many times the straight line: around something, not a pipe
LEN_OK = 0.2                    # a written length within this share of the measured one confirms the pipe


def _rdp(pts, tol):
    """Ramer-Douglas-Peucker: the corners of a path of cells."""
    if len(pts) < 3:
        return list(pts)
    (x1, y1), (x2, y2) = pts[0], pts[-1]
    L = math.hypot(x2 - x1, y2 - y1) or 1e-12
    dmax, k = -1.0, 0
    for i in range(1, len(pts) - 1):
        d = abs((x2 - x1) * (y1 - pts[i][1]) - (x1 - pts[i][0]) * (y2 - y1)) / L
        if d > dmax:
            dmax, k = d, i
    if dmax <= tol:
        return [pts[0], pts[-1]]
    return _rdp(pts[:k + 1], tol)[:-1] + _rdp(pts[k:], tol)


def junction_labels(texts, label_layers):
    """The junction labels on the chosen layers: id texts (J-12) of the most common letters that are no pipe size /
    material / pipe label. -> ([text dicts], letters, {letters: count} left out)."""
    lay = set(label_layers)
    ids = []
    for t in texts:
        if lay and t["layer"] not in lay:
            continue
        for kind, v in di.classify(t["text"]):
            if kind == "id":
                ids.append((t, v.split("-")[0]))
                break
    cnt = collections.Counter(p for _, p in ids if p not in NOT_JUNCTION)
    if not cnt:
        return [], None, dict(collections.Counter(p for _, p in ids))
    pre = cnt.most_common(1)[0][0]
    out = [t for t, p in ids if p == pre]
    left = collections.Counter(p for _, p in ids if p != pre)
    return out, pre, dict(left)


def build(lines, texts, label_texts, h):
    """The network of the strip: (junctions {label: (x, y)}, pipes [{a, b, path [(x, y)], len, P [labels], L [values],
    width, straight}], lost labels, scale or None, scale samples, the labels' offset from their junctions). h: the
    junction labels' text height."""
    import numpy as np
    from scipy import ndimage
    from scipy.spatial import cKDTree
    widen, seed_r, snap_r = 1.33 * h, 1.67 * h, 6.7 * h
    pts = [p for ln in lines for p in ln["pts"]]
    if not pts or not label_texts:
        return {}, [], [t["text"] for t in label_texts], None, 0, (0.0, 0.0)
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    pad = snap_r + widen
    x0, y0, x1, y1 = min(xs) - pad, min(ys) - pad, max(xs) + pad, max(ys) + pad
    res = h / 3.0
    while ((x1 - x0) / res) * ((y1 - y0) / res) > MAX_CELLS:
        res *= 1.25
    W, H = int((x1 - x0) / res) + 2, int((y1 - y0) / res) + 2
    # the strip: every stroke drawn into the grid, widened - a pipe's two strokes one strip
    grid = np.zeros((H, W), bool)
    for ln in lines:
        for a, b in zip(ln["pts"], ln["pts"][1:]):
            n = max(1, int(math.dist(a[:2], b[:2]) / (res / 2)))
            t = np.linspace(0.0, 1.0, n + 1)
            grid[np.round((a[1] + (b[1] - a[1]) * t - y0) / res).astype(int),
                 np.round((a[0] + (b[0] - a[0]) * t - x0) / res).astype(int)] = True
    k = max(1, int(round(widen / res)))
    yy, xx = np.mgrid[-k:k + 1, -k:k + 1]
    strip = ndimage.binary_dilation(grid, structure=(xx ** 2 + yy ** 2) <= k * k)
    cells = np.argwhere(strip)
    ctr = cKDTree(cells * res)
    flat = strip.ravel()
    steps = (1, -1, W, -W)

    def nbrs(f):
        c = f % W
        for st in steps:
            g = f + st
            if 0 <= g < H * W and not (st == 1 and c == W - 1) and not (st == -1 and c == 0):
                yield g

    def place(off):
        """Each label, less the offset, on the strip cell nearest to it -> ({label: (row, col)}, lost labels)."""
        anch, lost = {}, []
        for t in label_texts:
            nm = t["text"].strip()
            d, i = ctr.query([t["y"] - off[1] - y0, t["x"] - off[0] - x0])
            if d > snap_r or nm in anch:
                lost.append(nm)
                continue
            anch[nm] = tuple(int(v) for v in cells[i])
        return anch, lost

    def flood(anch):
        """Each junction floods the strip from its cell: (owner, steps from it, the cell each came from, meetings
        {(u, v): [(cell of u, cell of v)]}) - junction numbers from 1 in anch's order."""
        own = np.zeros(H * W, np.int32)
        dist = np.full(H * W, -1, np.int32)
        par = np.full(H * W, -1, np.int64)
        q = deque()
        s_ = max(1, int(round(seed_r / res)))
        for j, nm in enumerate(anch, 1):
            r, c = anch[nm]
            for dr in range(-s_, s_ + 1):
                for dc in range(-s_, s_ + 1):
                    r2, c2 = r + dr, c + dc
                    if dr * dr + dc * dc <= s_ * s_ and 0 <= r2 < H and 0 <= c2 < W:
                        f = r2 * W + c2
                        if flat[f] and own[f] == 0:
                            own[f], dist[f], par[f] = j, 0, r * W + c
                            q.append(f)
        while q:
            f = q.popleft()
            o, d1 = own[f], dist[f] + 1
            for g in nbrs(f):
                if flat[g] and own[g] == 0:
                    own[g], dist[g], par[g] = o, d1, f
                    q.append(g)
        own2 = own.reshape(H, W)
        meet = collections.defaultdict(list)
        for a_, b_, st in ((own2[:, :-1], own2[:, 1:], 1), (own2[:-1, :], own2[1:, :], W)):
            m = (a_ != b_) & (a_ > 0) & (b_ > 0)
            for (r, c) in np.argwhere(m):
                f = r * W + c
                g = f + st
                u, v = own[f], own[g]
                meet[(min(u, v), max(u, v))].append((f, g) if u < v else (g, f))
        return own, dist, par, {e: fs for e, fs in meet.items() if len(fs) >= 3}

    # pass 1: each label on the strip nearest to it; the junctions at the end of one pipe show where a label is written
    # from its junction - the strip's tip (farthest from the pipe's meeting) less the label: that offset learnt (in a
    # drawing the labels stand the same way from their junctions) and every label moved by it in pass 2
    anch, lost = place((0.0, 0.0))
    own, dist, par, meet = flood(anch)
    names = list(anch)
    deg = collections.Counter(u for e in meet for u in e)
    lab_xy = {t["text"].strip(): (t["x"], t["y"]) for t in label_texts}
    offs = []
    for (u, v), fs in meet.items():
        for j, side in ((u, 0), (v, 1)):
            if deg[j] != 1:
                continue
            seen = {p[side] for p in fs}
            qq, far = deque(seen), None
            while qq:                                     # inside its own flood, away from the meeting
                f = qq.popleft()
                far = f
                for g in nbrs(f):
                    if g not in seen and own[g] == j:
                        seen.add(g)
                        qq.append(g)
            tx, ty = x0 + (far % W) * res, y0 + (far // W) * res
            lx, ly = lab_xy[names[j - 1]]
            if math.hypot(lx - tx, ly - ty) <= snap_r:
                offs.append((lx - tx, ly - ty))
    off = (0.0, 0.0)
    if len(offs) >= 8:
        mx = statistics.median(o[0] for o in offs)
        my = statistics.median(o[1] for o in offs)
        near = sum(1 for o in offs if math.hypot(o[0] - mx, o[1] - my) <= 2 * h)
        if near >= 0.5 * len(offs) and math.hypot(mx, my) > 0.5 * h:
            off = (mx, my)
            anch, lost = place(off)
            own, dist, par, meet = flood(anch)
            names = list(anch)
    xy = lambda f: (x0 + (f % W) * res, y0 + (f // W) * res)

    def back(f):
        out = [f]
        while dist[out[-1]] > 0:
            out.append(int(par[out[-1]]))
        out.append(int(par[out[-1]]))             # the junction itself
        return out
    def seen_(a, b):
        """The straight line between two cells inside the strip all the way."""
        n = max(2, int(abs(a[0] - b[0]) + abs(a[1] - b[1])) * 2)
        t = np.linspace(0.0, 1.0, n)
        return bool(strip[np.round(a[0] + (b[0] - a[0]) * t).astype(int),
                          np.round(a[1] + (b[1] - a[1]) * t).astype(int)].all())

    def pull(way):
        """The cell path (a staircase: the flood steps four ways) pulled straight inside the strip - from each corner
        the farthest cell still seen in a straight line - so a slanting pipe is measured along its line, not along
        its steps."""
        rc = [(f // W, f % W) for f in way]
        out, i, n = [rc[0]], 0, len(rc)
        while i < n - 1:
            lo, st = i + 1, 1
            while lo + st < n and seen_(rc[i], rc[lo + st]):    # gallop, then halve back
                lo += st
                st *= 2
            hi = min(n - 1, lo + st)
            while hi - lo > 1:
                mid = (lo + hi) // 2
                if seen_(rc[i], rc[mid]):
                    lo = mid
                else:
                    hi = mid
            if hi != lo and seen_(rc[i], rc[hi]):
                lo = hi
            out.append(rc[lo])
            i = lo
        return [(x0 + c * res, y0 + r * res) for r, c in out]
    pipes, bcell = [], {}
    for (u, v), fs in meet.items():
        fu, fv = min(fs, key=lambda p: dist[p[0]] + dist[p[1]])
        way = back(fu)[::-1] + back(fv)
        path = _rdp(pull(way), 2 * res)
        ln = sum(math.dist(p, q_) for p, q_ in zip(path, path[1:]))
        a, b = names[u - 1], names[v - 1]
        pipes.append({"a": a, "b": b, "path": path, "len": ln, "P": [], "L": [], "width": len(fs) * res,
                      "straight": math.dist(xy(anch[a][0] * W + anch[a][1]), xy(anch[b][0] * W + anch[b][1])),
                      "mid": xy(fu)})
        for f, g in fs:
            bcell[f] = bcell[g] = len(pipes) - 1

    def pipe_at(x, y, reach):
        """The pipe a label stands by: from the strip cell nearest it, the first meeting reached inside its flood."""
        d, i = ctr.query([y - y0, x - x0])
        if d > reach:
            return None
        f0 = int(cells[i][0]) * W + int(cells[i][1])
        o = own[f0]
        if o == 0:
            return None
        seen, qq = {f0}, deque([f0])
        while qq:
            f = qq.popleft()
            if f in bcell:
                return bcell[f]
            c = f % W
            for st in steps:
                g = f + st
                if g < 0 or g >= H * W or (st == 1 and c == W - 1) or (st == -1 and c == 0) or g in seen:
                    continue
                if flat[g] and (own[g] == o or g in bcell):
                    seen.add(g)
                    qq.append(g)
        return None
    for t in texts:
        txt = (t["text"] or "").strip()
        m = PIPE_ID.match(txt)
        if m:
            i = pipe_at(t["x"], t["y"], 10 * h)
            if i is not None:
                pipes[i]["P"].append(txt.upper().replace(" ", ""))
            continue
        m = LENGTH_TEXT.match(txt)
        if m and float(m.group(1)) > 0:
            i = pipe_at(t["x"], t["y"], 10 * h)
            if i is not None:
                pipes[i]["L"].append(float(m.group(1)))
    rat = [p["L"][0] / p["len"] for p in pipes if len(p["L"]) == 1 and p["len"] > 2 * h]
    scale = statistics.median(rat) if len(rat) >= 20 else None
    if scale is not None and sum(1 for r in rat if abs(r / scale - 1) <= LEN_OK) < 0.4 * len(rat):
        scale = None                               # the written lengths do not agree on one ratio
    junctions = {nm: xy(anch[nm][0] * W + anch[nm][1]) for nm in names}
    return junctions, pipes, lost, scale, len(rat), off


def extract(inv, pipe_layers, label_layers, level_layers=(), level_radius=10.0, z_mode="auto", pipe_prefix=None,
            path="", il_layers=()):
    """The import's dict (as dxf_extract.extract) by junctions first. inv: dxf_inspect's reading ((layers, lines,
    texts, inserts, points), info)."""
    (layers, lines, texts, inserts, points), info = inv
    pipe_layers = [s.strip() for s in pipe_layers if s.strip()]
    missing = [ly for ly in pipe_layers if ly not in layers]
    if missing:
        raise ValueError(f"Layer(s) not in the drawing: {', '.join(missing)}. Layers: {', '.join(sorted(layers))}")
    pl = [ln for ln in lines if ln["layer"] in pipe_layers]
    if not pl:
        raise ValueError("No lines on the pipe layers.")
    labs, pre, left = junction_labels(texts, [s.strip() for s in label_layers if s.strip()])
    if len(labs) < 2:
        raise ValueError("manhole के label नहीं मिले (जैसे MH-12) - MH label की layer चुनें / no manhole labels "
                         "(like MH-12) found - choose the manhole label layer")
    h = statistics.median([t.get("h") or 0.0 for t in labs]) or 1.0
    junctions, pipes, lost, scale, n_rat, off = build(pl, texts, labs, h)
    s = scale if scale and abs(scale - 1) > 0.1 else 1.0
    # the two clear misfits left out; the rest kept, those with no label of their own listed to check
    keep, dropped = [], 0
    for p in pipes:
        sure = bool(p["P"] or p["L"])
        if not sure and (p["width"] > WIDE * h or p["len"] > WINDING * max(p["straight"], 1e-9)):
            dropped += 1
            continue
        keep.append(p)
    # ground levels: the drawing's level texts near each junction's label (dxf_inspect.node_levels, as the import)
    deg = collections.Counter()
    for p in keep:
        deg[p["a"]] += 1
        deg[p["b"]] += 1
    nodes, nid = [], {}
    for i, (nm, (x, y)) in enumerate(junctions.items()):
        nid[nm] = i
        nodes.append({"id": i, "x": x, "y": y, "z": [0.0], "deg": deg[nm] or 1, "edges": []})
    lab_at = {nid[t["text"].strip()]: (t["x"], t["y"], t.get("h") or h) for t in labs if t["text"].strip() in nid}
    lvl = [ly.strip() for ly in level_layers if ly.strip()]
    gl_texts = [t for t in texts if not LENGTH_TEXT.match((t["text"] or "").strip())]
    lres, per_node, _ = di.node_levels(nodes, gl_texts, inserts, lvl, level_radius * (1.0 / s), z_mode=z_mode,
                                       anchors=lab_at, points=points)
    # invert levels (sewer): from il_layers, below the GL (dxf_inspect.node_inverts, as the import)
    il_lay = [ly.strip() for ly in il_layers if ly.strip()]
    il_of, il_bad = (di.node_inverts(nodes, gl_texts, il_lay, lvl, level_radius * (1.0 / s),
                                     {k: v[1] for k, v in per_node.items()}) if il_lay else ({}, []))
    mh_rows = []
    for nm, (x, y) in junctions.items():
        src, gl = per_node.get(nid[nm], (None, None))
        il = il_of.get(nid[nm])
        mh_rows.append({"Label": nm, "X": round(x * s, 3), "Y": round(y * s, 3),
                        "GL": round(gl, 3) if gl is not None else None, "GL_source": src or "",
                        "IL": round(il, 3) if il is not None else None, "IL_source": "text" if il is not None else ""})
    ppre = pipe_prefix or "CO-"
    taken = {p["P"][0] for p in keep if len(p["P"]) == 1}
    co_rows, prob, gen, given = [], [], 0, set()
    n_p = n_l = n_chk = n_two = 0
    for p in keep:
        twice = len(p["P"]) == 1 and p["P"][0] in given          # the drawing writes one pipe label twice
        if len(p["P"]) == 1 and not twice:
            lab = p["P"][0]
            given.add(lab)
            n_p += 1
        else:
            gen += 1
            while f"{ppre}{gen}" in taken:
                gen += 1
            lab = f"{ppre}{gen}"
            taken.add(lab)
        meas = p["len"] * s
        written = p["L"][0] if len(p["L"]) == 1 else None
        if written and abs(written / meas - 1) <= LEN_OK:
            length = written
            n_l += 1
        else:
            length = meas
        mx, my = p["mid"]
        if not p["P"] and not p["L"]:
            n_chk += 1
            prob.append({"Problem": "joined along the drawing, no sewer label - CHECK", "Item": f"{p['a']} - {p['b']}",
                         "X": round(mx * s, 3), "Y": round(my * s, 3), "Detail": f"{lab}, {meas:.1f} m"})
        if twice:
            prob.append({"Problem": "joined along the drawing, no sewer label - CHECK", "Item": f"{p['a']} - {p['b']}",
                         "X": round(mx * s, 3), "Y": round(my * s, 3),
                         "Detail": f"{lab}: the drawing's {p['P'][0]} is on another pipe too"})
            n_chk += 1
        if len(p["P"]) > 1:
            n_two += 1
            prob.append({"Problem": "two sewer labels on one sewer (a manhole missing?) - CHECK",
                         "Item": f"{p['a']} - {p['b']}", "X": round(mx * s, 3), "Y": round(my * s, 3),
                         "Detail": ", ".join(p["P"])})
        co_rows.append({"Label": lab, "From": p["a"], "To": p["b"], "Length_m": round(length, 3),
                        "Vertices": ";".join(f"{x * s:.3f} {y * s:.3f}" for x, y in p["path"])})
    for nm in lost:
        prob.append({"Problem": "manhole label not on a sewer - left out", "Item": nm, "X": None, "Y": None,
                     "Detail": ""})
    for r in mh_rows:
        if r["GL"] is None:
            prob.append({"Problem": "no GL", "Item": r["Label"], "X": r["X"], "Y": r["Y"], "Detail": ""})
    # parts
    par = {nm: nm for nm in junctions}

    def f(x):
        while par[x] != x:
            par[x] = par[par[x]]
            x = par[x]
        return x
    for p in keep:
        par[f(p["a"])] = f(p["b"])
    parts = collections.Counter(f(nm) for nm in junctions)
    sizes = sorted(parts.values(), reverse=True)
    if len(parts) > 1:
        prob.append({"Problem": f"{len(parts)} separate parts", "Item": "", "X": None, "Y": None,
                     "Detail": f"manholes per part {sizes[:10]} - join them, or each part needs its own outfall"})
    gl_n = sum(1 for r in mh_rows if r["GL"] is not None)
    total = sum(r["Length_m"] for r in co_rows)
    summ = [f"Sewer layers: {', '.join(pipe_layers)} - {len(co_rows)} sewers, {total:,.1f} m (manholes first)",
            f"Manholes    : {len(mh_rows)} from the drawing's labels {pre}-.. on {', '.join(label_layers) or 'all layers'}"
            + (f"; each written {math.hypot(*off) * s:.1f} m from its manhole (learnt from the sewers' ends)"
               if off != (0.0, 0.0) else "")
            + (f"; {len(lost)} label(s) not on a sewer left out" if lost else "")
            + (f"; not manholes: {', '.join(f'{k} {v}' for k, v in sorted(left.items(), key=lambda kv: -kv[1])[:5])}"
               if left else ""),
            f"Sewers      : {len(keep)} - sewer label {n_p}, written length used {n_l}; to check (no label of their own) "
            f"{n_chk}; two sewer labels on one {n_two}; left out {dropped} (a meeting wider than a sewer / a way round)",
            f"GL          : {gl_n} of {len(mh_rows)} - texts of {', '.join(lvl) or '-'} {lres.get('text', 0)}, survey "
            f"points {lres.get('point', 0)}; missing {len(mh_rows) - gl_n}",
            f"Network     : {len(parts)} part(s), largest {sizes[0] if sizes else 0} manholes"]
    if il_lay:
        il_n = sum(1 for r in mh_rows if r["IL"] is not None)
        summ.append(f"IL          : {il_n} of {len(mh_rows)} from {', '.join(il_lay)}"
                    + (f"; {len(il_bad)} not taken - not {di.IL_MIN_DEPTH_M:g}-{di.IL_MAX_DEPTH_M:g} m below the GL"
                       if il_bad else ""))
    if s != 1.0:
        summ.append(f"Drawing     : not in metres - scaled x {s:.4g} to metres (the median of {n_rat} written lengths "
                    f"over the sewers' drawn lengths); check a known length")
    elif info.get("scale"):
        summ.append(f"Drawing     : scaled x {info['scale'][0]:.4g} to metres when read")
    summ.append(f"Problems    : {len(prob)} (sheet Problems)")
    return {"mh_rows": mh_rows, "co_rows": co_rows, "problems": prob, "summary": summ, "lvl_layers": lvl,
            "path": path, "scale": s}
