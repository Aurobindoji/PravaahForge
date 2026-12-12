"""dxf_inspect, SEWER (the water module's twin, its own copy): a vector PDF read as a drawing (user request
7-Dec-2026, parked; made 12-Dec-2026: "the PDF itself,
not first a DXF made from it"). One page's stroked paths become polylines and its text objects TEXT entities of an
in-memory ezdxf drawing, everything on layer "0" in its colour (the nearest AutoCAD colour number) - so the rest of
the reading takes it as it takes a DXF made from a PDF: a layer per colour, the scale from the written lengths, the
layer table, both imports, the drawing under the map.

    doc(path, page=None) -> ezdxf Document   (page None: the page with the most stroked paths)

Kept as the PDF has it: coordinates in PDF points (y up), lines as drawn (a sewer's two strokes stay two - the
manholes-first import is made for that). A text drawn as outlines (an SHX font plotted to PDF) is no text here: such a
PDF gives lines only."""
import ctypes
import math

MAX_PAGES_LOOKED = 20            # pages looked at for the one with the drawing
BEZIER_STEPS = 4                 # a curve's points (symbols, arcs: their shape matters little)


def _aci_table():
    from ezdxf.colors import DXF_DEFAULT_COLORS, int2rgb
    return [(i, int2rgb(DXF_DEFAULT_COLORS[i])) for i in range(1, 256)]


_ACI = None


def nearest_aci(rgb):
    """The AutoCAD colour number (1-255) nearest to an RGB colour."""
    global _ACI
    if _ACI is None:
        _ACI = _aci_table()
    r, g, b = rgb
    if max(r, g, b) <= 40 or min(r, g, b) >= 235:     # black on paper (white on the screen): AutoCAD's colour 7
        return 7
    return min(_ACI, key=lambda it: (it[1][0] - r) ** 2 + (it[1][1] - g) ** 2 + (it[1][2] - b) ** 2)[0]


def _mul(m, n):
    """m after n (PDF matrices [a b c d e f]: x' = a x + c y + e, y' = b x + d y + f)."""
    a, b, c, d, e, f = n
    A, B, C, D, E, F = m
    return (a * A + b * C, a * B + b * D, c * A + d * C, c * B + d * D, e * A + f * C + E, e * B + f * D + F)


def _apply(m, x, y):
    a, b, c, d, e, f = m
    return a * x + c * y + e, b * x + d * y + f


def _matrix(raw, obj):
    fm = raw.FS_MATRIX()
    if not raw.FPDFPageObj_GetMatrix(obj, ctypes.byref(fm)):
        return (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
    return (fm.a, fm.b, fm.c, fm.d, fm.e, fm.f)


def _colour(raw, obj, stroke=True):
    r, g, b, a = (ctypes.c_uint() for _ in range(4))
    get = raw.FPDFPageObj_GetStrokeColor if stroke else raw.FPDFPageObj_GetFillColor
    if not get(obj, ctypes.byref(r), ctypes.byref(g), ctypes.byref(b), ctypes.byref(a)):
        return (0, 0, 0)
    return (r.value, g.value, b.value)


def _path_lines(raw, obj, m):
    """The stroked path's polylines [(points, closed)] in page coordinates."""
    fill, stroke = ctypes.c_int(), ctypes.c_int()
    if not raw.FPDFPath_GetDrawMode(obj, ctypes.byref(fill), ctypes.byref(stroke)) or not stroke.value:
        return []
    out, cur, closed = [], [], False
    x, y = ctypes.c_float(), ctypes.c_float()
    pend = []                                       # a curve's control points, until its end point
    for i in range(raw.FPDFPath_CountSegments(obj)):
        seg = raw.FPDFPath_GetPathSegment(obj, i)
        if not raw.FPDFPathSegment_GetPoint(seg, ctypes.byref(x), ctypes.byref(y)):
            continue
        p = _apply(m, x.value, y.value)
        kind = raw.FPDFPathSegment_GetType(seg)
        if kind == raw.FPDF_SEGMENT_MOVETO:
            if len(cur) >= 2:
                out.append((cur, closed))
            cur, closed, pend = [p], False, []
        elif kind == raw.FPDF_SEGMENT_BEZIERTO:
            pend.append(p)
            if len(pend) == 3 and cur:              # two control points and the end point
                p0, (c1, c2, p3) = cur[-1], pend
                for k in range(1, BEZIER_STEPS + 1):
                    t = k / BEZIER_STEPS
                    u = 1 - t
                    cur.append((u ** 3 * p0[0] + 3 * u * u * t * c1[0] + 3 * u * t * t * c2[0] + t ** 3 * p3[0],
                                u ** 3 * p0[1] + 3 * u * u * t * c1[1] + 3 * u * t * t * c2[1] + t ** 3 * p3[1]))
                pend = []
        else:                                       # a line to
            cur.append(p)
            pend = []
        if raw.FPDFPathSegment_GetClose(seg):
            closed = True
    if len(cur) >= 2:
        out.append((cur, closed))
    return out


def _text(raw, obj, tpage, m):
    """(text, x, y, height, rotation degrees) of a text object, or None."""
    n = raw.FPDFTextObj_GetText(obj, tpage, None, 0)
    if n <= 2:
        return None
    buf = ctypes.create_string_buffer(n)
    raw.FPDFTextObj_GetText(obj, tpage, ctypes.cast(buf, ctypes.POINTER(raw.FPDF_WCHAR)), n)
    s = buf.raw[:n].decode("utf-16-le", errors="ignore").rstrip("\x00").strip()
    if not s:
        return None
    size = ctypes.c_float()
    if not raw.FPDFTextObj_GetFontSize(obj, ctypes.byref(size)):
        size.value = 0.0
    a, b, c, d, e, f = m
    k = math.sqrt(abs(a * d - b * c)) or 1.0
    return s, e, f, size.value * k, math.degrees(math.atan2(b, a))


def _walk(raw, obj, tpage, parent, sink):
    m = _mul(parent, _matrix(raw, obj))
    kind = raw.FPDFPageObj_GetType(obj)
    if kind == raw.FPDF_PAGEOBJ_FORM:
        for i in range(raw.FPDFFormObj_CountObjects(obj)):
            _walk(raw, raw.FPDFFormObj_GetObject(obj, i), tpage, m, sink)
    elif kind == raw.FPDF_PAGEOBJ_PATH:
        col = _colour(raw, obj, stroke=True)
        for pts, closed in _path_lines(raw, obj, m):
            sink["lines"].append((pts, closed, col))
    elif kind == raw.FPDF_PAGEOBJ_TEXT:
        t = _text(raw, obj, tpage, m)
        if t:
            sink["texts"].append(t + (_colour(raw, obj, stroke=False),))


def read_page(path, page=None):
    """{"lines": [(points, closed, rgb)], "texts": [(text, x, y, height, rotation, rgb)], "page", "pages"}."""
    import pypdfium2 as pdfium
    import pypdfium2.raw as raw
    try:
        pdf = pdfium.PdfDocument(path)
    except Exception:
        raise ValueError("यह PDF पढ़ी नहीं गई (ख़राब या password वाली?) / this PDF could not be read "
                         "(damaged, or with a password?)") from None
    try:
        n = len(pdf)
        if not n:
            raise ValueError("PDF में कोई पन्ना नहीं / the PDF has no page")
        if page is None:                            # the page with the most drawn paths: the drawing, not a cover
            best = (-1, 0)
            for i in range(min(n, MAX_PAGES_LOOKED)):
                pg = pdf[i]
                cnt = sum(1 for o in pg.get_objects(max_depth=15) if o.type == raw.FPDF_PAGEOBJ_PATH)
                best = max(best, (cnt, -i))
            page = -best[1]
        pg = pdf[int(page)]
        tpage = raw.FPDFText_LoadPage(pg.raw)
        sink = {"lines": [], "texts": []}
        try:
            ident = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
            for i in range(raw.FPDFPage_CountObjects(pg.raw)):
                _walk(raw, raw.FPDFPage_GetObject(pg.raw, i), tpage, ident, sink)
        finally:
            raw.FPDFText_ClosePage(tpage)
        return dict(sink, page=int(page), pages=n)
    finally:
        pdf.close()


def doc(path, page=None):
    """The page as an in-memory ezdxf drawing (see the module's text)."""
    import ezdxf
    got = read_page(path, page)
    if not got["lines"]:
        raise ValueError("इस PDF में रेखाएँ नहीं मिलीं (scan / चित्र है?) - इसे 'PDF पृष्ठभूमि' में नक्शे के नीचे लगाएँ / no "
                         "drawn lines in this PDF (a scan / picture?) - lay it under the map as 'A PDF under the map'")
    d = ezdxf.new()
    d.pdf_source = True                             # the reading splits it by colour, whatever its size (layers.py)
    msp = d.modelspace()
    aci = {}
    for pts, closed, rgb in got["lines"]:
        c = aci.setdefault(rgb, nearest_aci(rgb))
        msp.add_lwpolyline(pts, close=closed, dxfattribs={"layer": "0", "color": c})
    for s, x, y, h, rot, rgb in got["texts"]:
        c = aci.setdefault(rgb, nearest_aci(rgb))
        msp.add_text(s, dxfattribs={"layer": "0", "color": c, "insert": (x, y), "height": h or 1.0, "rotation": rot})
    return d
