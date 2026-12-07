"""WATER MODULE COPY of sewer_app/out/cad.py (isolation of sewer and water, user request 21-Oct-2026): changes here do not
reach the sewer module, nor the reverse.

What the water program's DXF export (run/wdxf.py) takes from it: the pipe text along a pipe (pipe_text - one line when
it fits between the junctions, else two, made smaller only then; widths with ezdxf's metrics of the TXT font), a point
along a polyline, the longest segment, a text angle never upside down, numbers as text, the default text height, and
the texts' height of the original drawing (source_text_height - remembered per file version, also in a small file).
The sewer's own design drawing (write_dxf, design_drawing ...) is not in this copy: water never drew it (removed
4-Dec-2026).
"""
import functools
import math
import os
import re
import statistics

MH_TEXT_RE = re.compile(r"^\s*MH\s*[-_ ]?\s*[A-Za-z]?\d+[A-Za-z]?\s*$", re.I)

PIPE_TEXT_MIN = 0.5             # a pipe text is made at most this much smaller to fit between its manholes
MH_CLEAR = 1.6                  # x the manhole symbol's radius: kept free of pipe text at both ends


@functools.lru_cache(maxsize=1)
def _txt_font():
    from ezdxf.fonts import fonts
    return fonts.make_font("txt", 1.0)


def text_width(s, h):
    """Width (drawing units) of s at height h in the TXT font (Standard style of ezdxf.new(setup=True))."""
    return _txt_font().text_width(s) * h


def point_along(pts, frac):
    """The point at this fraction of the polyline's length."""
    segs = [math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]
    goal, run = sum(segs) * frac, 0.0
    for i, L in enumerate(segs):
        if run + L >= goal and L > 0:
            t = (goal - run) / L
            return (pts[i][0] + t * (pts[i + 1][0] - pts[i][0]), pts[i][1] + t * (pts[i + 1][1] - pts[i][1]))
        run += L
    return tuple(pts[-1])


def pipe_text(label, D, s, length, chord, h, r_mh):
    """[(text, side)] and the text height for a pipe: side +1 above the pipe, -1 below. One line if it fits
    between the manholes (chord - their symbols), else two lines, made smaller only if those do not fit either."""
    st = f"1:{round(1 / s)}" if s and s > 0 else ("FLAT" if s == 0 else ("ADVERSE" if s is not None else "-"))
    top, bottom = f"{label}/{('%g' % round(D)) if D else '-'}mm", f"{st} L={fmt(length, 1)}"
    room = chord - 2 * MH_CLEAR * r_mh
    one = f"{top}/{bottom}"
    if text_width(one, h) <= room:
        return [(one, 1)], h
    two = max(text_width(top, 1.0), text_width(bottom, 1.0))
    return [(top, 1), (bottom, -1)], max(PIPE_TEXT_MIN * h, min(h, room / two if room > 0 else 0.0))


# The texts' height of an original drawing, remembered for each version of the file (rewrite stage 7, 26-Nov-2026: the
# DXF export read the whole drawing again for it every time - 3/4 of its time on a large drawing): in memory, and in
# a small file when the caller gives one (it outlives the server). The reading of the network fills it from the
# drawing it has open.
_TEXT_H = {}


def _version(path):
    st = os.stat(path)
    return [os.path.abspath(path), st.st_size, st.st_mtime_ns]


def remember_text_height(path, doc):
    """The height of the drawing at path, from its document already read (the network's reading)."""
    try:
        _TEXT_H[tuple(_version(path))] = text_height_of(doc, path)
    except (OSError, ValueError):
        pass


def source_text_height(path, cache_file=None):
    """Median height of the manhole-label texts of the original drawing (all texts if none match).
    Returns (height, how many texts it is based on, what). DXF, or DWG through the ODA File Converter. Read once per
    version of the file (cache_file: a JSON kept for it between runs)."""
    import json
    ver = _version(path)
    kept = None
    if cache_file:
        try:
            with open(cache_file, encoding="utf-8") as fh:
                kept = json.load(fh)
            if kept.get("version") == ver:
                _TEXT_H[tuple(ver)] = tuple(kept["height"])
                return _TEXT_H[tuple(ver)]
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            pass
    out = _TEXT_H.get(tuple(ver))
    if out is None:                     # not remembered from the network's reading: the drawing read for it
        from water.net.dxf_inspect import load
        doc, _ = load(path)
        out = text_height_of(doc, path)
        _TEXT_H[tuple(ver)] = out
    if cache_file:                      # kept in the file too (it outlives the server), also when it came from memory
        from water.core import store
        try:
            store.write_json(cache_file, {"version": ver, "height": list(out)})
        except OSError:
            pass
    return out


def text_height_of(doc, path=""):
    """source_text_height of a drawing already read."""
    mh, allh = [], []
    for e in doc.modelspace().query("TEXT MTEXT"):
        try:
            if e.dxftype() == "TEXT":
                txt, h = e.dxf.text, e.dxf.height
            else:
                txt, h = e.plain_text(), e.dxf.char_height
        except Exception:
            continue
        if not h or h <= 0:
            continue
        allh.append(h)
        if MH_TEXT_RE.match(txt or ""):
            mh.append(h)
    if mh:
        return statistics.median(mh), len(mh), "manhole labels (MH-...)"
    if allh:
        return statistics.median(allh), len(allh), "all texts (no MH-... label found)"
    raise ValueError(f"no text found in {path} - give the text height instead")


def readable_angle(dx, dy):
    """Text angle along a segment, turned so that the text is never upside down."""
    a = math.degrees(math.atan2(dy, dx))
    if a > 90:
        a -= 180
    elif a <= -90:
        a += 180
    return a


def longest_segment(pts):
    best, k = -1.0, 0
    for i in range(len(pts) - 1):
        L = math.dist(pts[i], pts[i + 1])
        if L > best:
            best, k = L, i
    return pts[k], pts[k + 1]


def fmt(v, nd=3):
    return "-" if v is None else f"{v:.{nd}f}"


def default_text_height(net):
    """Text height when there is no source drawing: median conduit length / 25, within 0.5 - 3 m (as zoning)."""
    Ls = sorted(k["length_m"] for k in net["conduits"] if k.get("length_m"))
    return min(3.0, max(0.5, round(Ls[len(Ls) // 2] / 25, 2))) if Ls else 1.0

