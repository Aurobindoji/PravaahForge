"""A water main network from a DXF drawing (run/dxfnet.py over the old app's netedit): read, kept as schema network v1,
corrected, undone, repaired - and only .dxf drawings read on the page's word. The same drawings give the same network
as the old app (tools/compare_old.py water-dxf: 0 differences on 26-Nov-2026 - a small drawing and two real ones of
2,869 and 12,486 junctions)."""
import json
import os
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import ezdxf
import pytest

from water.core import schema
from water.data import project
from water.run import dxfnet
from water.web import server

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
    r = dxfnet.repair("dxf_one")                  # a water main network keeps its loops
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


def test_junctions_only_where_pipes_join(drawing):
    """User request 14-Nov-2026: the junctions between two pipes taken out (MH-3, MH-4 on the polyline)."""
    d = dxfnet.import_dxf("dxf three", drawing, ["PIPE"], ["MH"], ["GL"], "local", joints_only=True)
    net, _, _ = schema.load_network(project.path("dxf_three", "network.json"))
    assert d["summary"]["manholes"] < 6 and "MH-3" not in net["nodes"] and "MH-4" not in net["nodes"]


def test_a_drawing_read_into_a_layouts_name(drawing):
    """Found 27-Nov-2026 (a drawing of the user read under the name of the sample layout open before): the
    layout's population.csv was taken for the drawing's network - none of its junctions there, the page's total not
    spread (every junction 0) - and the OHTs / barriers drawn for the layout's place stayed. Now a DXF network reads
    its own population file, and a layout replaced (the page asks first) loses its layout files and its map drawing;
    the page's population table stays."""
    import os

    from conftest import SAMPLE_KML

    from water.run import layout, zoning_run
    with open(SAMPLE_KML, encoding="utf-8") as fh:
        assert layout.run("both", fh.read(), spacing=30)["ok"]
    project.save_lists("both", {"ohts": [{"name": "OHT-X", "lat": 25.33, "lng": 82.99}]},
                       page={"census": [["2011", "200000"]]})
    assert os.path.isfile(project.paths("both")[3])
    dxfnet.import_dxf("both", drawing, ["PIPE"], ["MH"], ["GL"], "local")
    assert project.paths("both")[3].endswith("dxf_population.csv")
    assert not os.path.isfile(os.path.join(project.folder("both"), "population.csv"))
    kept = project.lists_of("both")
    # no OHTs - written as an empty list: the page takes the last zoning's OHTs only when the project has no list
    # (found 28-Nov-2026 on the user's sample_area: the layout's old zoning brought its OHTs back)
    assert kept["lists"] == {"ohts": []} and kept["page"]["census"] == [["2011", "200000"]]
    z = zoning_run.run_zoning("both", {"name": "both", "pop_total": 5000})
    assert z["ok"] and z["population"] == 5000


def test_a_tagged_level_beats_a_bare_depth_and_a_zone_label_is_kept(tmp_path):
    """W-DXF-2 (16-Nov-2026, held by this test 27-Nov-2026): each node written as "MH-3-441", "1.20 m" (its depth),
    "EL-77.87 m" on one layer - the GL is the tagged level, not the depth; the label keeps its zone number."""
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


def test_new_names_from_the_tanks_and_joints_after_the_import(drawing):
    """User requests 14 / 17-Nov-2026 (the page's buttons 28-Nov-2026): the app's own names J-1, 2 ... from the tank of
    the last zoning along its pipes (the table edits follow; none without a zoning of this network); junctions only
    at joints on a network already read, the one an OHT / tube well / bulk consumer stands on kept."""
    from water.run import zoning_run
    d = dxfnet.import_dxf("dxf names", drawing, ["PIPE"], ["MH"], ["GL"], "32644")
    with pytest.raises(ValueError):                                     # no zoning yet
        dxfnet.renumber("dxf_names")
    at = lambda n: {"lat": d["nodes"][n]["latlng"][0], "lng": d["nodes"][n]["latlng"][1]}   # noqa: E731
    oht = dict(at("MH-1"), name="OHT-1", existing="0")
    project.save_lists("dxf_names", {"ohts": [oht], "bulk": [dict(at("MH-3"), name="B", kld="5")]},
                       edits={"pipes": {}, "junctions": {"MH-4": {"gl": 84.9}}})
    assert zoning_run.run_zoning("dxf_names", {"name": "dxf_names", "pop_total": 3000, "ohts": [oht]})["ok"]
    r = dxfnet.renumber("dxf_names", "J-", "P-")
    assert r["tanks"] == 1 and r["renamed"]["nodes"]["MH-1"] == "J-1" and sorted(r["nodes"]) == [f"J-{i}" for i in range(1, 7)]
    assert r["nodes"]["J-1"]["old"] == "MH-1"
    assert project.lists_of("dxf_names")["edits"]["junctions"] == {r["renamed"]["nodes"]["MH-4"]: {"gl": 84.9}}
    with pytest.raises(ValueError):                                     # the zoning is of the network before
        dxfnet.renumber("dxf_names")
    mh3, mh4 = r["renamed"]["nodes"]["MH-3"], r["renamed"]["nodes"]["MH-4"]
    j = dxfnet.joints("dxf_names")
    net, _, _ = schema.load_network(project.path("dxf_names", "network.json"))
    assert j["removed"] == 1 and mh3 in net["nodes"] and mh4 not in net["nodes"]


def test_the_gl_layers_offered_and_a_kmz_opened(drawing, tmp_path):
    """The layers the GL could come from, offered before the network is read (the best one guessed); "(no GL layer)"
    reads none. A KMZ picked on the page: the KML inside, a zip that is no KMZ refused."""
    import base64
    import io
    import zipfile

    from water.run import layout
    g = dxfnet.gl_options(drawing, ["PIPE"], ["MH"])
    assert g["guess"] == ["GL"] and {o["layer"] for o in g["options"]} >= {"GL"}
    d = dxfnet.import_dxf("dxf nogl", drawing, ["PIPE"], ["MH"], ["(no GL layer)"], "local", z_mode="off")
    assert d["summary"]["no_gl"] == 6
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


def test_the_dxf_export_text_height_from_the_drawing_kept_and_its_parts(drawing):
    """The water drawing written from a DXF network: its texts 0.67 x the original drawing's (read once per drawing and
    kept in <stem>_dxf_text_height.json), shown on the page with the counts; the zoning alone, or the design (an error
    when there is none) - as the old page's two buttons."""
    from water.run import wdxf, zoning_run
    d = dxfnet.import_dxf("dxf xdxf", drawing, ["PIPE"], ["MH"], ["GL"], "32644")
    oht = {"name": "OHT-1", "lat": d["nodes"]["MH-1"]["latlng"][0], "lng": d["nodes"]["MH-1"]["latlng"][1], "existing": "0"}
    project.save_lists("dxf_xdxf", {"ohts": [oht]})
    assert zoning_run.run_zoning("dxf_xdxf", {"name": "dxf_xdxf", "pop_total": 3000, "ohts": [oht]})["ok"]
    path, n = wdxf.export("dxf_xdxf", what="zoning")
    assert "_zoning_" in os.path.basename(path) and os.path.isfile(path)
    assert n["text_height"] == round(0.8 * 0.67, 3) and "original drawing" in n["text_height_from"]
    kept = os.path.join(os.path.dirname(path), "dxf_xdxf_dxf_text_height.json")
    assert os.path.isfile(kept)
    with pytest.raises(ValueError):                         # no design of this zoning yet
        wdxf.export("dxf_xdxf", what="design")
    doc = ezdxf.readfile(path)
    hs = {round(e.dxf.height, 3) for e in doc.modelspace().query("TEXT")}
    assert round(0.8 * 0.67, 3) in hs
