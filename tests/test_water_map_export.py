"""The water page's map for Google Earth (as the old app): the parts ticked on the page, KML or KMZ; unknown parts
dropped, none left refused."""
import zipfile

from conftest import SAMPLE_KML


def test_map_export_parts_and_kmz():
    from water.run import layout
    from water.web import server
    with open(SAMPLE_KML, encoding="utf-8") as fh:
        layout.run("map parts", fh.read(), spacing=30)
    export = server.Handler._post_export_kml                    # needs nothing of the handler itself
    assert not export(None, {"name": "map parts", "parts": ["nothing such"]})["ok"]
    r = export(None, {"name": "map parts", "parts": ["network", "junctions", "nothing such"], "fmt": "kmz"})
    assert r["ok"] and r["path"].endswith(".kmz")
    text = zipfile.ZipFile(r["path"]).read("doc.kml").decode("utf-8")
    assert "<name>Junctions (" in text and "<name>Pipes" in text and "<name>Tanks" not in text
    r = export(None, {"name": "map parts", "parts": ["network"], "fmt": "kml"})
    assert r["ok"] and r["path"].endswith(".kml")
