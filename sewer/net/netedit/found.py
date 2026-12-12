"""netedit, SEWER (the water module's twin, its own copy): the drawing under the map and what the import found in it
(user request 7-Dec-2026: "the original drawing
always under the map, the app's network over it, and what the import found / missed shown, so I compare and complete
by hand").

    dxf_underlay(st, all_layers=False) -> {"png" base64, "bounds" [[s, w], [n, e]], ...}: the drawing's pipe layers
        (or all its layers) drawn into one see-through picture in the map's own projection (Web Mercator, EPSG 3857,
        where Leaflet lays a picture by its corners exactly) by the same drawing -> map conversion the network uses
        (its EPSG or local origin, its shift, and the junctions-first scale). Kept with the project; drawn again
        when the network was moved or the layers changed.
    load_underlay(st) -> the kept picture, or {"none": True}
    statuses(st, texts) -> for each drawing text near the network: "u" used by the network (its manhole / sewer
        name, a GL or an IL a manhole near it has, a written length a sewer near it has), "l" left over (a manhole /
        sewer label, an IL or a written length nothing took), "g" a level nothing took (the page offers it as a manhole's GL; on a level layer a whole number too -
        "79" - which the import does not take for a level), "" anything else.
"""
import base64
import json
import math
import os
import re

from sewer.net import dxf_inspect as di
from sewer.net.dxf_inspect.layers import LENGTH_TEXT
from .common import SUGGEST_RADIUS_M
from .coords import converters

MAX_OUT = 9000                     # the picture's long side, pixels
MIN_RES = 0.15                     # metres (3857) a pixel at least: a small network is not drawn finer than this
PIPE_RGBA = (55, 55, 55, 255)      # the pipe layers: dark, as on the sheet
OTHER_RGBA = (150, 150, 150, 255)  # the other layers (all_layers): light, under the pipes
R = 6378137.0
SCALED = re.compile(r"not in metres - scaled x ([0-9.eE+-]+)")
WHOLE = re.compile(r"^\s*(\d{1,4})\s*(?:m)?\s*$", re.I)   # a level written without decimals ("79") on a level layer


def scale_of(st):
    """The factor the network was scaled by from drawing units to metres (manholes first, a drawing made from a PDF):
    kept at the import (st["scale"]); a project imported before it was kept: read from the import's summary."""
    if st.get("scale"):
        return float(st["scale"])
    for ln in st.get("summary") or []:
        m = SCALED.search(str(ln))
        if m:
            try:
                return float(m.group(1))
            except ValueError:
                pass
    return 1.0


def _files(st):
    d = os.path.join(st["_root"], st["stem"])
    return d, os.path.join(d, "dxf_underlay.png"), os.path.join(d, "dxf_underlay.json")


def _key(st, all_layers):
    """What the picture depends on: drawn again when any of it changed."""
    p = st.get("dxf") or ""
    try:
        mt = os.path.getmtime(p)
    except OSError:
        mt = None
    return {"dxf": p, "mtime": mt, "all": bool(all_layers), "layers": list(st.get("pipe_layers") or []),
            "epsg": st.get("epsg"), "origin": st.get("origin"), "shift": st.get("shift"), "scale": scale_of(st)}


def _to_3857(lat, lng):
    import numpy as np
    lat = np.clip(np.asarray(lat, float), -85.0, 85.0)
    return R * np.radians(np.asarray(lng, float)), R * np.log(np.tan(np.pi / 4 + np.radians(lat) / 2))


def _from_3857(x, y):
    return math.degrees(2 * math.atan(math.exp(y / R)) - math.pi / 2), math.degrees(x / R)


def dxf_underlay(st, all_layers=False):
    """The drawing as a picture under the map, kept with the project (see the module's text)."""
    import numpy as np
    from PIL import Image, ImageDraw
    from .drawing import drawing
    path = st.get("dxf") or ""
    if not os.path.isfile(path):
        raise ValueError("drawing (DXF) अपनी जगह नहीं मिली - फिर से import करें / the drawing (DXF) is not where it was "
                         "- import it again")
    (layers, lines, _texts, _ins, _pts), _info = drawing(path)
    pipe = set(st.get("pipe_layers") or [])
    sel = [ln for ln in lines if (all_layers or ln["layer"] in pipe) and len(ln["pts"]) >= 2]
    if not sel:
        raise ValueError("drawing में इन layers की कोई रेखा नहीं / no lines on these layers in the drawing")
    sel.sort(key=lambda ln: ln["layer"] in pipe)                 # the pipe layers drawn last, over the others
    s = scale_of(st)
    flat = [(p[0] * s, p[1] * s) for ln in sel for p in ln["pts"]]
    ll = converters(st)[0](flat)
    X, Y = _to_3857([q[0] for q in ll], [q[1] for q in ll])
    x0, x1, y0, y1 = float(X.min()), float(X.max()), float(Y.min()), float(Y.max())
    res = max((x1 - x0) / MAX_OUT, (y1 - y0) / MAX_OUT, MIN_RES)
    pad = 4 * res
    x0, y0, x1, y1 = x0 - pad, y0 - pad, x1 + pad, y1 + pad
    W, H = int(math.ceil((x1 - x0) / res)) + 1, int(math.ceil((y1 - y0) / res)) + 1
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dr = ImageDraw.Draw(img)
    u = (X - x0) / res
    v = (y1 - Y) / res
    width = 2 if res > 0.5 else 3
    i = 0
    for ln in sel:
        n = len(ln["pts"])
        pts = list(zip(u[i:i + n].tolist(), v[i:i + n].tolist()))
        i += n
        if ln.get("closed"):
            pts.append(pts[0])
        dr.line(pts, fill=PIPE_RGBA if ln["layer"] in pipe else OTHER_RGBA, width=width)
    s_, w_ = _from_3857(x0, y1 - H * res)
    n_, e_ = _from_3857(x0 + W * res, y1)
    d, png, js = _files(st)
    os.makedirs(d, exist_ok=True)
    img.save(png + ".part", "PNG")
    os.replace(png + ".part", png)
    meta = {"bounds": [[s_, w_], [n_, e_]], "lines": len(sel), "m_per_px": round(res * math.cos(math.radians((s_ + n_) / 2)), 3),
            "key": _key(st, all_layers), "all": bool(all_layers)}
    with open(js + ".part", "w", encoding="utf-8") as fh:
        json.dump(meta, fh, ensure_ascii=False, indent=1)
    os.replace(js + ".part", js)
    return dict(meta, ok=True, png=_b64(png))


def _b64(png):
    with open(png, "rb") as fh:
        return base64.b64encode(fh.read()).decode("ascii")


def load_underlay(st):
    """The kept picture - drawn again first when what it depends on changed (the network moved, the file changed);
    {"ok": True, "none": True} when there is none."""
    _, png, js = _files(st)
    if not (os.path.isfile(png) and os.path.isfile(js)):
        return {"ok": True, "none": True}
    with open(js, encoding="utf-8") as fh:
        meta = json.load(fh)
    if meta.get("key") != _key(st, meta.get("all")):
        try:
            return dxf_underlay(st, meta.get("all"))
        except ValueError as e:
            return {"ok": True, "none": True, "log": str(e)}
    return dict(meta, ok=True, png=_b64(png))


def clear_underlay(st):
    _, png, js = _files(st)
    for p in (png, js):
        if os.path.isfile(p):
            os.remove(p)
    return {"ok": True}


# ---------------------------------------------------------------- what the import found / left
def _prefix(name):
    m = re.match(r"^\s*([A-Za-z]+)\s*[-_ /]?\s*\d", str(name))
    return m.group(1).upper() if m else None


def _seg_d(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / L2))
    return math.hypot(px - ax - t * dx, py - ay - t * dy)


def _near_pipe(k, nodes, x, y, r):
    pts = [tuple(p[:2]) for p in k.get("vertices") or []]
    if len(pts) < 2:
        a, b = nodes.get(k["start_node"], {}).get("xy"), nodes.get(k["stop_node"], {}).get("xy")
        pts = [tuple(a), tuple(b)] if a and b else []
    return any(_seg_d(x, y, *p, *q) <= r for p, q in zip(pts, pts[1:]))


def statuses(st, texts):
    """texts [[x, y, text, layer]] (the network's own coordinates) -> [(status, value)] (see the module's text)."""
    net = st["net"]
    nodes = net["nodes"]
    names = {str(n).upper() for n in nodes}
    pipes = {str(k["label"]).upper() for k in net["conduits"]}
    npre = {p for p in map(_prefix, nodes) if p}
    ppre = {p for p in (_prefix(k["label"]) for k in net["conduits"]) if p}
    lvl = set(st.get("level_layers") or [])
    r = SUGGEST_RADIUS_M
    xs = [t[0] for t in texts] or [0.0]
    ys = [t[1] for t in texts] or [0.0]
    box = (min(xs) - 2 * r, min(ys) - 2 * r, max(xs) + 2 * r, max(ys) + 2 * r)
    near_nodes = [(v["xy"], v.get("ground"), v.get("invert_drawing")) for v in nodes.values() if v.get("xy")
                  and box[0] <= v["xy"][0] <= box[2] and box[1] <= v["xy"][1] <= box[3]]
    out = []
    for x, y, txt, layer in texts:
        s = str(txt).strip()
        m = LENGTH_TEXT.match(s)
        if m and float(m.group(1)) > 0:
            v = float(m.group(1))
            hit = any(abs((k.get("length_m") or 0.0) - v) <= max(0.05, 0.002 * v) and _near_pipe(k, nodes, x, y, 2 * r)
                      for k in net["conduits"])
            out.append(("u" if hit else "l", v))
            continue
        kinds = di.classify(s)
        idv = next((v for kd, v in kinds if kd == "id"), None)
        if s.upper() in names or s.upper() in pipes or (idv and (idv in names or idv in pipes)):
            out.append(("u", None))
            continue
        if idv:
            p = idv.split("-")[0]
            out.append(("l" if p in npre or p in ppre else "", None))
            continue
        il = next((v for kd, v in kinds if kd == "invert"), None)
        if il is not None:                                       # an IL text: used when a manhole near it has it
            hit = any(i_ is not None and abs(i_ - il) < 0.005 and math.hypot(xy[0] - x, xy[1] - y) <= r
                      for xy, _g, i_ in near_nodes)
            out.append(("u" if hit else "l", il))
            continue
        lv = next((v for kd, v in kinds if kd == "level"), None)
        if lv is None and lvl and layer in lvl and WHOLE.match(s):
            lv = float(WHOLE.match(s).group(1))
        if lv is not None and (not lvl or layer in lvl):
            hit = any(g is not None and abs(g - lv) < 0.005 and math.hypot(xy[0] - x, xy[1] - y) <= r
                      for xy, g, _i in near_nodes)
            out.append(("u" if hit else "g", lv))
            continue
        out.append(("", None))
    return out
