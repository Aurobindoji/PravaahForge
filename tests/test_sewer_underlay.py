"""A PDF page under the map (sewer/run/underlay.py, user request 7-Dec-2026): a PDF sent by the page, a page of it made a
picture, the picture fitted to points matched on the map (two: a similarity; three or more: an affine) and laid
north-up with its white see-through, kept with the project and given back; only PDFs the page sent are read."""
import json
import math
import os
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest
from PIL import Image, ImageDraw

from sewer.run import underlay as U
from sewer.web import server

LAT0, LNG0 = 26.80, 82.95


@pytest.fixture(scope="module")
def pdf():
    """A 1000 x 700 px sheet at 100 dpi: a black cross, a red square, white paper - as the page would send it."""
    im = Image.new("RGB", (1000, 700), "white")
    d = ImageDraw.Draw(im)
    d.line([(100, 350), (900, 350)], fill="black", width=5)
    d.line([(500, 100), (500, 600)], fill="black", width=5)
    d.rectangle([(700, 150), (760, 210)], fill="red")
    os.makedirs(U.drawings_dir(), exist_ok=True)
    p = os.path.join(U.drawings_dir(), "ul_sheet.pdf")
    im.save(p, "PDF", resolution=100)
    return p


def place(u, v, ang=30.0, m=2.0):
    """Where the sheet's pixel (u, v) is on the ground: the cross's centre at (LAT0, LNG0), 1 px = m metres, the sheet
    turned ang degrees."""
    X0, Y0 = U.to_3857(LAT0, LNG0)
    k = 1 / math.cos(math.radians(LAT0))
    du, dv = (u - 500) * m * k, -(v - 350) * m * k
    a = math.radians(ang)
    return U.from_3857(X0 + du * math.cos(a) - dv * math.sin(a), Y0 + du * math.sin(a) + dv * math.cos(a))


def pairs(points, sx, **kw):
    return [{"px": u * sx, "py": v * sx, "lat": place(u, v, **kw)[0], "lng": place(u, v, **kw)[1]} for u, v in points]


def test_the_pages_and_their_picture(pdf):
    i = U.info(pdf)
    assert i["pages"] == [[720.0, 504.0]]
    png, (w, h) = U.render(pdf, 0)
    assert (w, h) == (2000, 1400) and png[:4] == b"\x89PNG"
    with pytest.raises(ValueError):
        U.render(pdf, 3)


@pytest.mark.parametrize("n", [2, 3, 4])
def test_the_page_fitted_to_the_points(pdf, n):
    pts = [(100, 350), (900, 350), (500, 100), (730, 180)][:n]
    r = U.align("ul fit", pdf, 0, pairs(pts, 2.0))
    assert max(r["miss_m"]) < 0.01 and r["m_per_px"] == pytest.approx(1.0, rel=1e-3)
    (s, w), (nn, e) = r["bounds"]
    for u, v in ((0, 0), (1000, 0), (0, 700), (1000, 700)):         # every corner of the sheet inside the bounds
        la, lo = place(u, v)
        assert s - 1e-6 <= la <= nn + 1e-6 and w - 1e-6 <= lo <= e + 1e-6
    # the picture laid north-up: the cross's centre where its place is, the paper see-through, the lines not
    img = Image.open(os.path.join(U.project.folder("ul fit"), "underlay.png"))
    W, H = img.size

    def at(lat, lng):
        X, Y = U.to_3857(lat, lng)
        (x0, y0), (x1, y1) = U.to_3857(s, w), U.to_3857(nn, e)
        return int((X - x0) / (x1 - x0) * W), int((y1 - Y) / (y1 - y0) * H)
    assert img.getpixel(at(*place(500, 350)))[3] == 255                       # black line kept
    assert img.getpixel(at(*place(300, 500)))[3] == 0                         # white paper: see-through
    assert img.getpixel(at(*place(730, 180)))[:3][0] > 200                    # the red square in its place


def test_a_scan_stretched_one_way_needs_three_points(pdf):
    """Two points keep the sheet's shape (no stretch); three or more set right a sheet scanned not quite square."""
    pts = [(100, 350), (900, 350), (500, 100), (730, 180)]
    two = U.fit([(u, v, *U.to_3857(*place(u, v))) for u, v in pts[:2]])[0]
    assert two[0] == pytest.approx(-two[4]) and two[1] == pytest.approx(two[3])   # a similarity (y down)
    with pytest.raises(ValueError):
        U.fit([(1, 1, 0, 0)])
    with pytest.raises(ValueError):
        U.fit([(1, 1, 0, 0), (1, 1, 5, 5)])                              # the same picture point twice


def test_kept_with_the_project_and_cleared(pdf):
    U.align("ul keep", pdf, 0, pairs([(100, 350), (900, 350), (500, 100)], 2.0), white=False)
    r = U.load("ul keep")
    assert r["ok"] and r["png"] and r["pdf"] == "ul_sheet.pdf" and len(r["pairs"]) == 3 and r["white"] is False
    assert U.clear("ul keep") == {"ok": True} and U.load("ul keep") == {"ok": True, "none": True}
    with pytest.raises(ValueError):
        U.align("", pdf, 0, pairs([(100, 350), (900, 350)], 2.0))       # no project name


def test_only_a_pdf_the_page_sent_is_read(pdf, tmp_path):
    other = tmp_path / "x.pdf"
    other.write_bytes(open(pdf, "rb").read())
    for p in (str(other), pdf[:-4] + ".dxf", os.path.join(U.drawings_dir(), "..", "x.pdf"), "", None):
        with pytest.raises(ValueError):
            U.info(p)


@pytest.fixture(scope="module")
def url():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()
    srv.server_close()


def send(url, data, token=server.TOKEN):
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/octet-stream",
                                                          server.TOKEN_HEADER: token})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def test_the_page_sends_a_pdf_and_gets_its_page(url, pdf):
    data = open(pdf, "rb").read()
    code, r = send(url + "/api/pdf_upload?file=" + urllib.request.quote("site plan.pdf"), data)
    assert code == 200 and r["ok"] and r["pages"] == [[720.0, 504.0]] and r["path"].endswith("site_plan.pdf")
    assert send(url + "/api/pdf_upload?file=plan.dxf", data)[0] == 400
    assert send(url + "/api/pdf_upload?file=plan.pdf", data, token="wrong")[0] == 403
    body = json.dumps({"path": r["path"], "page": 0}).encode()
    req = urllib.request.Request(url + "/api/pdf_page", data=body, headers={"Content-Type": "application/json",
                                                                             server.TOKEN_HEADER: server.TOKEN})
    with urllib.request.urlopen(req, timeout=30) as resp:
        page = json.loads(resp.read())
    assert page["ok"] and page["w"] == 2000 and page["png"]
    body = json.dumps({"path": __file__, "page": 0}).encode()                     # not a PDF the page sent
    req = urllib.request.Request(url + "/api/pdf_page", data=body, headers={"Content-Type": "application/json",
                                                                             server.TOKEN_HEADER: server.TOKEN})
    with urllib.request.urlopen(req, timeout=30) as resp:
        assert json.loads(resp.read())["ok"] is False
