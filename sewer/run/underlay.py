"""A PDF page under the map (user request 7-Dec-2026: "draw the network straight from a PDF" - any PDF, a CAD print or
a scan): the page made a picture (pypdfium2), the user marks two or more points on it and the same places on the map,
the picture is fitted to them (a similarity for two points, an affine for three or more - least squares, the miss of
each point in metres given back) and turned north-up into the map's own projection (Web Mercator, EPSG 3857, where
Leaflet lays a picture by its corners exactly), white made see-through. Kept with the project (underlay.png +
underlay.json) and shown again on opening; the network is then drawn on it with the page's own tools. The sewer program's own copy (water/run/underlay.py its twin).

    info(path)                                   -> {"pages": [[w, h] in points], ...}
    render(path, page)                           -> PNG bytes of the page (at most MAX_SIDE pixels on its long side)
    fit(pairs)                                   -> (pixel -> 3857 affine, misses m)
    align(name, path, page, pairs, white=True)   -> {"png": base64, "bounds": [[s, w], [n, e]], ...} and kept
    load(name) / clear(name)
"""
import base64
import io
import json
import math
import os

from sewer.data import project

MAX_PDF = 300 * 1024 * 1024        # a PDF picked on the page
MAX_SIDE = 7000                    # the page picture's long side, pixels (an A0 sheet at ~150 dpi)
DPI = 200                          # below MAX_SIDE: this many dots an inch
MAX_OUT = 9000                     # the fitted picture's long side, pixels
WHITE = 235                        # a pixel this light in all three colours: see-through (the map shows there)
R = 6378137.0                      # Web Mercator's sphere


def drawings_dir():
    return os.path.join(project.projects_root(), "_drawings")


def _checked(path):
    """A PDF the page uploaded (projects/_drawings/*.pdf) - no other file is read through the page."""
    p = os.path.realpath(str(path or ""))
    root = os.path.realpath(drawings_dir())
    if not p.lower().endswith(".pdf") or os.path.dirname(p) != root or not os.path.isfile(p):
        raise ValueError("PDF file नहीं मिली / the PDF was not found")
    return p


def _doc(path):
    import pypdfium2 as pdfium
    path = _checked(path)
    try:
        return pdfium.PdfDocument(path)
    except Exception:
        raise ValueError("यह PDF पढ़ी नहीं गई (ख़राब या password वाली?) / this PDF could not be read "
                         "(damaged, or with a password?)") from None


def info(path):
    """The PDF's pages and their sizes (points, 1/72 inch)."""
    doc = _doc(path)
    try:
        pages = [[round(p.get_width(), 1), round(p.get_height(), 1)] for p in doc]
    finally:
        doc.close()
    if not pages:
        raise ValueError("PDF में कोई पन्ना नहीं / the PDF has no page")
    return {"ok": True, "path": path, "pages": pages}


def _page_image(path, page):
    doc = _doc(path)
    try:
        n = len(doc)
        page = int(page or 0)
        if not 0 <= page < n:
            raise ValueError(f"पन्ना {page + 1} नहीं - PDF में {n} पन्ने / page {page + 1} is not in the PDF ({n} pages)")
        pg = doc[page]
        w, h = pg.get_width(), pg.get_height()
        scale = min(DPI / 72.0, MAX_SIDE / max(w, h, 1.0))
        img = pg.render(scale=scale).to_pil().convert("RGB")
    finally:
        doc.close()
    return img


def render(path, page):
    """The page as a PNG (for the page to show while the points are marked) and its size in pixels."""
    img = _page_image(path, page)
    buf = io.BytesIO()
    img.save(buf, "PNG", optimize=False)
    return buf.getvalue(), img.size


def to_3857(lat, lng):
    lat = max(min(float(lat), 85.0), -85.0)
    return R * math.radians(float(lng)), R * math.log(math.tan(math.pi / 4 + math.radians(lat) / 2))


def from_3857(x, y):
    return math.degrees(2 * math.atan(math.exp(y / R)) - math.pi / 2), math.degrees(x / R)


def fit(pairs):
    """pairs [(u, v, X, Y)]: picture pixels (v down) and the map's 3857 metres. -> ((a, b, c, d, e, f) with
    X = a u + b v + c, Y = d u + e v + f; [miss of each pair, ground metres]). Two pairs: a similarity (scale, turn,
    shift - the picture is not stretched); three or more: an affine by least squares (a scan drawn not quite square
    is set right too)."""
    import numpy as np
    if len(pairs) < 2:
        raise ValueError("कम से कम 2 बिंदु मिलाएँ (3 बेहतर) / match at least 2 points (3 is better)")
    P = np.array(pairs, dtype=float)
    u, v, X, Y = P[:, 0], P[:, 1], P[:, 2], P[:, 3]
    spread = lambda a_, b_: max(math.hypot(a_[i] - a_[j], b_[i] - b_[j]) for i in range(len(a_)) for j in range(i))
    if spread(u, v) < 10 or spread(X, Y) < 1:              # pixels / metres: points so close fix nothing
        raise ValueError("बिंदु एक ही जगह हैं - दूर-दूर के बिंदु चुनें / the points are at one place - choose points "
                         "far apart")
    if len(pairs) == 2 or np.linalg.matrix_rank(np.column_stack([u, v, np.ones_like(u)])) < 3:
        # X = p u + q v + c, Y = q u - p v + f (v points down: the picture's y flipped) - 4 unknowns
        A = np.zeros((2 * len(u), 4))
        A[0::2] = np.column_stack([u, v, np.ones_like(u), np.zeros_like(u)])
        A[1::2] = np.column_stack([-v, u, np.zeros_like(u), np.ones_like(u)])
        bvec = np.empty(2 * len(u))
        bvec[0::2], bvec[1::2] = X, Y
        (p, q, c, f), *_ = np.linalg.lstsq(A, bvec, rcond=None)
        T = (p, q, c, q, -p, f)
    else:
        M = np.column_stack([u, v, np.ones_like(u)])
        (a, b, c), *_ = np.linalg.lstsq(M, X, rcond=None)
        (d, e, f), *_ = np.linalg.lstsq(M, Y, rcond=None)
        T = (a, b, c, d, e, f)
    a, b, c, d, e, f = T
    if abs(a * e - b * d) < 1e-12:
        raise ValueError("बिंदु एक ही जगह / एक सीध में हैं - दूर-दूर के बिंदु चुनें / the points are at one place or in "
                         "one line - choose points far apart")
    k = [math.cos(math.radians(from_3857(x, y)[0])) for x, y in zip(X, Y)]     # 3857 metres -> ground metres
    miss = [round(math.hypot(a * uu + b * vv + c - x, d * uu + e * vv + f - y) * kk, 2)
            for uu, vv, x, y, kk in zip(u, v, X, Y, k)]
    return tuple(float(t) for t in T), miss


def _warp(img, T, white=True):
    """The picture north-up in 3857: (RGBA picture, (x0, y0, x1, y1) its 3857 box)."""
    from PIL import Image
    a, b, c, d, e, f = T
    w, h = img.size
    xs, ys = zip(*[(a * u + b * v + c, d * u + e * v + f) for u, v in ((0, 0), (w, 0), (0, h), (w, h))])
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    res = math.sqrt(abs(a * e - b * d))                       # 3857 metres of one source pixel
    W, H = (x1 - x0) / res, (y1 - y0) / res
    k = max(W, H) / MAX_OUT
    if k > 1:
        res *= k
    W, H = max(1, int(math.ceil((x1 - x0) / res))), max(1, int(math.ceil((y1 - y0) / res)))
    # output pixel (i, j) -> 3857 (x0 + i res, y1 - j res) -> source pixel by the inverse of T
    det = a * e - b * d
    ia, ib, id_, ie = e / det, -b / det, -d / det, a / det

    def src(X, Y):
        dx, dy = X - c, Y - f
        return ia * dx + ib * dy, id_ * dx + ie * dy
    u0, v0 = src(x0, y1)
    ui, vi = ia * res, id_ * res                              # one step right (X + res)
    uj, vj = -ib * res, -ie * res                             # one step down (Y - res)
    rgba = img.convert("RGBA")
    if white:                                                 # the paper see-through: the map shows under the lines
        import numpy as np
        arr = np.array(rgba)
        arr[..., 3] = np.where((arr[..., :3] >= WHITE).all(axis=-1), 0, 255)
        rgba = Image.fromarray(arr, "RGBA")
    out = rgba.transform((W, H), Image.AFFINE, (ui, uj, u0, vi, vj, v0), resample=Image.BILINEAR,
                         fillcolor=(0, 0, 0, 0))
    return out, (x0, y1 - H * res, x0 + W * res, y1)


def _files(name):
    d = project.folder(name)
    return d, os.path.join(d, "underlay.png"), os.path.join(d, "underlay.json")


def align(name, path, page, pairs, white=True):
    """The page fitted to the pairs [{"px", "py" (picture pixels), "lat", "lng"}], kept with the project."""
    if not str(name or "").strip():
        raise ValueError("पहले project का नाम लिखें / give the project a name first")
    pp = []
    for q in pairs or []:
        try:
            X, Y = to_3857(q["lat"], q["lng"])
            pp.append((float(q["px"]), float(q["py"]), X, Y))
        except (KeyError, TypeError, ValueError):
            raise ValueError("बिंदु ठीक नहीं / a point is not right") from None
    T, miss = fit(pp)
    img = _page_image(path, page)
    out, (x0, y0, x1, y1) = _warp(img, T, white)
    s, w = from_3857(x0, y0)
    n, e = from_3857(x1, y1)
    d, png, js = _files(name)
    os.makedirs(d, exist_ok=True)
    out.save(png + ".part", "PNG")
    os.replace(png + ".part", png)
    m_per_px = math.sqrt(abs(T[0] * T[4] - T[1] * T[3])) * math.cos(math.radians((s + n) / 2))
    meta = {"pdf": os.path.basename(path), "path": path, "page": int(page or 0), "white": bool(white),
            "pairs": [{"px": u, "py": v, "lat": q["lat"], "lng": q["lng"]} for (u, v, _, _), q in zip(pp, pairs)],
            "bounds": [[s, w], [n, e]], "miss_m": miss, "m_per_px": round(m_per_px, 4), "size": list(img.size)}
    with open(js + ".part", "w", encoding="utf-8") as fh:
        json.dump(meta, fh, ensure_ascii=False, indent=1)
    os.replace(js + ".part", js)
    return dict(meta, ok=True, png=_b64(png))


def _b64(png):
    with open(png, "rb") as fh:
        return base64.b64encode(fh.read()).decode("ascii")


def load(name):
    """The project's underlay (as align gave it), or {"ok": True, "none": True}."""
    _, png, js = _files(name)
    if not (os.path.isfile(png) and os.path.isfile(js)):
        return {"ok": True, "none": True}
    with open(js, encoding="utf-8") as fh:
        meta = json.load(fh)
    return dict(meta, ok=True, png=_b64(png))


def clear(name):
    _, png, js = _files(name)
    for p in (png, js):
        if os.path.isfile(p):
            os.remove(p)
    return {"ok": True}
