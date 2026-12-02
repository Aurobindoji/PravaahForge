"""A sewer network from a DXF drawing (run/dxfnet.py over the old app's netedit): read, kept as schema network v1,
corrected, undone, repaired - and only .dxf drawings read on the page's word. The same drawings give the same network
as the old app (tools/compare_old.py sewer-dxf: 0 differences on 26-Nov-2026 - a small drawing and two real ones of
2,869 and 12,486 manholes)."""
import json
import os
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import ezdxf
import pytest

from sewer.core import schema
from sewer.data import project
from sewer.run import dxfnet
from sewer.web import server

MHS = {"MH-1": (0.0, 0.0), "MH-2": (30.0, 0.0), "MH-3": (30.0, 30.0), "MH-4": (30.0, 60.0), "MH-5": (0.0, 60.0),
       "MH-6": (60.0, 0.0)}
GLS = {"MH-1": 85.50, "MH-2": 85.20, "MH-3": 85.00, "MH-4": 84.80, "MH-5": 84.60, "MH-6": 85.70}


def make_dxf(path):
    """Five sewers, six manholes (MH-3 / MH-4 on a polyline), a GL text by each."""
    doc = ezdxf.new()
    msp = doc.modelspace()
    for lay in ("PIPE", "MH", "GL"):
        doc.layers.add(lay)
    msp.add_line(MHS["MH-1"], MHS["MH-2"], dxfattribs={"layer": "PIPE"})
    msp.add_line(MHS["MH-6"], MHS["MH-2"], dxfattribs={"layer": "PIPE"})
    msp.add_lwpolyline([MHS["MH-2"], MHS["MH-3"], MHS["MH-4"], MHS["MH-5"]], dxfattribs={"layer": "PIPE"})
    for lab, (x, y) in MHS.items():
        msp.add_circle((x, y), 0.6, dxfattribs={"layer": "MH"})
        msp.add_text(lab, dxfattribs={"layer": "MH", "insert": (x + 1.0, y + 1.0), "height": 0.8})
        msp.add_text(f"{GLS[lab]:.2f}", dxfattribs={"layer": "GL", "insert": (x + 1.0, y - 1.5), "height": 0.8})
    doc.saveas(path)


@pytest.fixture
def drawing(tmp_path):
    p = str(tmp_path / "small.dxf")
    make_dxf(p)
    return p


def test_read_kept_corrected_undone(drawing):
    d = dxfnet.import_dxf("dxf one", drawing, ["PIPE"], ["MH"], ["GL"], "local")
    assert (d["summary"]["manholes"], d["summary"]["conduits"]) == (6, 5)
    net, crs, meta = schema.load_network(project.path("dxf_one", "network.json"))
    assert crs == {"local": True} and meta["source"] == "dxf"
    assert {n: v["ground"] for n, v in net["nodes"].items()} == GLS
    dxfnet.edit("dxf_one", [{"op": "outfall", "mh": "MH-5", "on": True}, {"op": "set_gl", "mh": "MH-3", "gl": 85.05}])
    net, _, _ = schema.load_network(project.path("dxf_one", "network.json"))      # kept with every change
    assert net["outfalls"] == ["MH-5"] and net["nodes"]["MH-3"]["ground"] == 85.05
    dxfnet.undo("dxf_one")
    net, _, _ = schema.load_network(project.path("dxf_one", "network.json"))
    assert net["outfalls"] == [] and net["nodes"]["MH-3"]["ground"] == 85.00
    r = dxfnet.repair("dxf_one")
    assert r["summary"]["manholes"] == 6 and "repaired" in r["log"]
    assert project.load("dxf_one")["inputs"]["source"] == "dxf"


def test_only_a_dxf_is_read(tmp_path):
    other = tmp_path / "secret.txt"
    other.write_text("x", encoding="utf-8")
    for bad in (str(other), str(tmp_path / "none.dxf")):
        with pytest.raises(ValueError):
            dxfnet.layers(bad)


def test_the_page_reads_a_drawing_through_the_server(drawing):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{srv.server_address[1]}"

    def post(path, body, ctype="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode("utf-8")
        req = urllib.request.Request(url + path, data=data, headers={"Content-Type": ctype, server.TOKEN_HEADER: server.TOKEN})
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read())
    try:
        with open(drawing, "rb") as fh:
            up = post("/api/dxf_upload?file=small.dxf", fh.read(), "application/octet-stream")
        assert up["ok"] and os.path.isfile(up["path"])
        lay = post("/api/dxf_layers", {"path": up["path"]})
        assert lay["guess"]["pipe"] == ["PIPE"]
        r = post("/api/dxf_import", {"name": "dxf two", "path": up["path"], "pipe_layers": ["PIPE"],
                                     "mh_layers": ["MH"], "level_layers": ["GL"], "epsg": "local"})
        assert r["summary"]["manholes"] == 6
        with urllib.request.urlopen(url + "/api/project?name=dxf_two", timeout=30) as resp:
            pr = json.loads(resp.read())
        assert pr["kind"] == "dxf" and pr["net"]["summary"]["conduits"] == 5
        req = urllib.request.Request(url + "/api/dxf_upload?file=run.exe", data=b"MZ",
                                     headers={"Content-Type": "application/octet-stream", server.TOKEN_HEADER: server.TOKEN})
        with pytest.raises(urllib.error.HTTPError):                    # only a drawing is taken
            urllib.request.urlopen(req, timeout=30)
    finally:
        srv.shutdown()
        srv.server_close()


def test_a_drawing_read_into_a_layouts_name(drawing):
    """The water program's fix of 27-Nov-2026 in the sewer's own copy (asked by the user): a DXF network reads its own
    population file - the layout's of the same name (its manholes not the drawing's) is not taken - and a layout
    replaced (the page asks first) loses its layout files."""
    import os

    from conftest import SAMPLE_KML

    from sewer.run import layout
    with open(SAMPLE_KML, encoding="utf-8") as fh:
        assert layout.run("both", fh.read(), spacing=30)["ok"]
    assert os.path.isfile(project.paths("both")[3])
    dxfnet.import_dxf("both", drawing, ["PIPE"], ["MH"], ["GL"], "local")
    assert project.paths("both")[3].endswith("dxf_population.csv")
    assert not os.path.isfile(os.path.join(project.folder("both"), "population.csv"))


def test_a_tagged_level_beats_a_bare_depth_and_a_zone_label_is_kept(tmp_path):
    """S-DXF-2 (user report 27-Nov-2026): each manhole written as "MH-3-441", "1.20 m" (its depth), "EL-77.87 m" on
    one layer - the GL is the tagged level, not the depth; the label keeps its zone number."""
    doc = ezdxf.new()
    msp = doc.modelspace()
    for lay in ("PIPE", "NODE"):
        doc.layers.add(lay)
    pts = [(0.0, 0.0), (30.0, 0.0), (60.0, 0.0), (90.0, 0.0), (120.0, 0.0), (150.0, 0.0)]
    msp.add_lwpolyline(pts, dxfattribs={"layer": "PIPE"})
    for k, (x, y) in enumerate(pts):
        msp.add_circle((x, y), 0.6, dxfattribs={"layer": "NODE"})
        msp.add_text(f"MH-3-{441 + k}", dxfattribs={"layer": "NODE", "insert": (x + 1.0, y + 3.0), "height": 0.8})
        msp.add_text(f"{1.2 + 0.1 * k:.2f} m", dxfattribs={"layer": "NODE", "insert": (x + 1.0, y - 1.0), "height": 0.8})
        msp.add_text(f"EL-{77.87 - 0.1 * k:.2f} m", dxfattribs={"layer": "NODE", "insert": (x + 1.0, y + 1.0),
                                                                "height": 0.8})
    p = str(tmp_path / "tagged.dxf")
    doc.saveas(p)
    d = dxfnet.import_dxf("tagged", p, ["PIPE"], ["NODE"], ["NODE"], "local")
    assert d["summary"]["manholes"] == 6
    net, _, _ = schema.load_network(project.path("tagged", "network.json"))
    assert {n: v["ground"] for n, v in net["nodes"].items()} == {f"MH-3-{441 + k}": round(77.87 - 0.1 * k, 2)
                                                                for k in range(6)}


def test_water_rules_of_16_nov_in_the_sewer_copy(tmp_path):
    """S-DXF-3 (water 16-Nov-2026, sewer 27-Nov-2026): an "E-77.31 m" level is read; a level far from the others
    (777.08 among 77s) is not used but listed; a manhole without a usable level text takes the nearest survey POINT's
    height; a pipe line drawn twice is one pipe."""
    from sewer.net import dxf_extract
    doc = ezdxf.new()
    msp = doc.modelspace()
    for lay in ("PIPE", "NODE", "SURVEY"):
        doc.layers.add(lay)
    pts = [(0.0, 0.0), (30.0, 0.0), (60.0, 0.0), (90.0, 0.0), (120.0, 0.0), (150.0, 0.0)]
    for a, b in zip(pts, pts[1:]):
        msp.add_line(a, b, dxfattribs={"layer": "PIPE"})
    msp.add_line(pts[1], pts[0], dxfattribs={"layer": "PIPE"})                    # the first pipe drawn twice (reversed)
    gls = [77.31, 77.21, 77.11, 77.01, 76.91]
    for k, (x, y) in enumerate(pts):
        msp.add_circle((x, y), 0.6, dxfattribs={"layer": "NODE"})
        txt = f"E-{gls[k]:.2f} m" if k < 5 else "E-777.08 m"                        # the last: a typing error
        msp.add_text(txt, dxfattribs={"layer": "NODE", "insert": (x + 1.0, y + 1.0), "height": 0.8})
        msp.add_point((x + 0.5, y + 0.5, 76.5 + 0.1 * k), dxfattribs={"layer": "SURVEY"})
    p = str(tmp_path / "rules.dxf")
    doc.saveas(p)
    r = dxf_extract.extract(p, ["PIPE"], ["NODE"], ["NODE"])
    by_x = {round(m["X"]): m for m in r["mh_rows"]}
    assert [by_x[round(x)]["GL"] for x, _ in pts[:5]] == gls
    assert (by_x[150]["GL"], by_x[150]["GL_source"]) == (77.0, "survey point")
    assert len(r["co_rows"]) == 5
    probs = [q["Problem"] for q in r["problems"]]
    assert any(q.startswith("level far") for q in probs) and any("drawn twice" in q for q in probs)


def test_the_gl_layers_offered_a_kmz_opened_and_the_names_prefixes(drawing, tmp_path):
    """As the old sewer page (and the water copy, 28-Nov-2026): the layers the GL could come from offered before the
    network is read ("(no GL layer)" reads none); the import's own prefixes and a prefix changed at once (numbers kept,
    one undo); a KMZ picked on the page gives the KML inside, a file that is no zip refused."""
    import base64
    import io
    import zipfile

    from sewer.run import layout
    g = dxfnet.gl_options(drawing, ["PIPE"], ["MH"])
    assert g["guess"] == ["GL"] and "GL" in {o["layer"] for o in g["options"]}
    d = dxfnet.import_dxf("dxf nogl", drawing, ["PIPE"], ["MH"], ["(no GL layer)"], "local", z_mode="off")
    assert d["summary"]["no_gl"] == 6
    d = dxfnet.import_dxf("dxf pre", drawing, ["PIPE"], ["MH"], ["GL"], "local", node_prefix="N-", pipe_prefix="S-")
    # the drawing's own manhole names stay (S-DXF-2); the names the import makes take the page's prefix
    assert sorted(d["nodes"]) == sorted(MHS) and all(c["label"].startswith("S-") for c in d["conduits"])
    dxfnet.edit("dxf_pre", [{"op": "rename_prefix", "kind": "node", "from": "MH-", "to": "N-"}])
    net, _, _ = schema.load_network(project.path("dxf_pre", "network.json"))
    assert sorted(net["nodes"]) == sorted("N-" + n[3:] for n in d["nodes"])
    dxfnet.undo("dxf_pre")
    net, _, _ = schema.load_network(project.path("dxf_pre", "network.json"))
    assert sorted(net["nodes"]) == sorted(d["nodes"])
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("files/x.png", b"\x89PNG")
        z.writestr("doc.kml", "<kml>ok</kml>")
    assert layout.kmz_text(buf.getvalue()) == "<kml>ok</kml>"
    srv = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{srv.server_address[1]}"

    def post(path, body):
        req = urllib.request.Request(url + path, data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json", server.TOKEN_HEADER: server.TOKEN})
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read())
    try:
        assert post("/api/kmz", {"b64": base64.b64encode(buf.getvalue()).decode()})["kml"] == "<kml>ok</kml>"
        assert not post("/api/kmz", {"b64": base64.b64encode(b"not a zip").decode()})["ok"]
        assert not post("/api/kmz", {"b64": "%%%"})["ok"]
        assert post("/api/dxf_gl_options", {"path": drawing, "pipe_layers": ["PIPE"], "mh_layers": ["MH"]})["guess"] == ["GL"]
        assert not post("/api/dxf_gl_options", {"path": str(tmp_path / "x.txt"), "pipe_layers": ["PIPE"]})["ok"]
    finally:
        srv.shutdown()
        srv.server_close()
