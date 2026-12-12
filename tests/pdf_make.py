"""A small vector PDF for the tests (pypdfium2 only: the app's own dependency): stroked lines in colours and real text
objects - as a CAD program prints a drawing to PDF."""
import ctypes


def make_pdf(path, lines, texts, size=(842.0, 595.0)):
    """lines [((x, y), ... , rgb)], texts [(text, x, y, size, rgb)] in PDF points -> path."""
    import pypdfium2 as pdfium
    import pypdfium2.raw as raw
    pdf = pdfium.PdfDocument.new()
    page = pdf.new_page(*size)
    for *pts, rgb in lines:
        obj = raw.FPDFPageObj_CreateNewPath(float(pts[0][0]), float(pts[0][1]))
        for x, y in pts[1:]:
            raw.FPDFPath_LineTo(obj, float(x), float(y))
        raw.FPDFPageObj_SetStrokeColor(obj, *rgb, 255)
        raw.FPDFPageObj_SetStrokeWidth(obj, 0.3)
        raw.FPDFPath_SetDrawMode(obj, 0, True)
        raw.FPDFPage_InsertObject(page.raw, obj)
    font = raw.FPDFText_LoadStandardFont(pdf.raw, b"Helvetica")
    for s, x, y, h, rgb in texts:
        obj = raw.FPDFPageObj_NewTextObj(pdf.raw, b"Helvetica", float(h))
        w = (s + "\x00").encode("utf-16-le")
        buf = ctypes.create_string_buffer(w, len(w))
        raw.FPDFText_SetText(obj, ctypes.cast(buf, ctypes.POINTER(raw.FPDF_WCHAR)))
        raw.FPDFPageObj_SetFillColor(obj, *rgb, 255)
        raw.FPDFPageObj_Transform(obj, 1, 0, 0, 1, float(x), float(y))
        raw.FPDFPage_InsertObject(page.raw, obj)
    raw.FPDFFont_Close(font)
    raw.FPDFPage_GenerateContent(page.raw)
    pdf.save(path)
    pdf.close()
    return path
