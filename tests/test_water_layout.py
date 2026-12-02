"""The water main layout from a KML (net/kml_layout.py) - the user's decisions W-LAY-1..4 (decisions/water.json). The same
KML gives the same network as the old app (tools/compare_old.py; 0 differences at 30 / 15 / 0 m on 26-Nov-2026)."""
import math

import pytest
from conftest import SAMPLE_KML

from water.net.kml_layout import LayoutError, layout_from_kml


@pytest.fixture(scope="module")
def kml():
    with open(SAMPLE_KML, encoding="utf-8") as fh:
        return fh.read()


def test_spacing_and_no_bend_junctions(kml):
    r30 = layout_from_kml(kml, spacing=30)
    assert (r30["summary"]["junctions"], r30["summary"]["pipes"]) == (150, 153)
    assert max(c["length_m"] for c in r30["network"]["conduits"]) <= 30.0 + 1e-6
    r0 = layout_from_kml(kml, spacing=0)
    assert (r0["summary"]["junctions"], r0["summary"]["pipes"]) == (26, 29)
    # no junction at a bend: a main follows the road (the curved road is one pipe of several vertices)
    assert any(len(c["vertices"]) > 2 for c in r0["network"]["conduits"])
    assert all(n.startswith("J-") for n in r0["network"]["nodes"])
    assert all(c["label"].startswith("P-") for c in r0["network"]["conduits"])


def test_the_boundary_is_the_named_polygon_else_the_wards(kml):
    assert layout_from_kml(kml)["summary"]["boundary"] == "named"
    unnamed = kml.replace("<name>Project boundary</name>", "<name>Area</name>")
    assert layout_from_kml(unnamed)["summary"]["boundary"] == "wards"


def test_ground_levels_from_spots_or_flat(kml):
    r = layout_from_kml(kml)
    assert all(n["ground"] is not None for n in r["network"]["nodes"].values())
    assert r["summary"]["gl"] == "16 spot levels (TIN)"
    flat = layout_from_kml(kml, gl_mode="flat", flat_gl=80.5)
    assert {n["ground"] for n in flat["network"]["nodes"].values()} == {80.5}
    with pytest.raises(LayoutError):
        layout_from_kml(kml, gl_mode="flat")
    # an OHT, a bulk consumer, a PRV, a tube well of the page is no spot level; fewer than 3 levels: refused
    few = kml
    for v in ("80.76", "81.21", "81.61", "82.08", "81.10", "81.47", "81.88", "82.41", "81.39", "81.81", "82.31",
              "82.70", "81.77", "82.16"):
        few = few.replace(f"<name>GL {v}</name>", "<name>OHT 1</name>", 1)
    with pytest.raises(LayoutError, match="at least 3"):
        layout_from_kml(few)


def test_named_points_find_their_manhole(kml):
    r = layout_from_kml(kml)
    (m,) = r["marks"]
    assert m["name"] == "STP" and m["manhole"] in r["network"]["nodes"] and m["dist"] == 0


def test_population_shared_to_the_manholes_in_the_wards(kml):
    r = layout_from_kml(kml)
    assert math.isclose(sum(r["population"].values()), 5200 + 3800, rel_tol=1e-9)


def test_no_road_no_layout():
    with pytest.raises(LayoutError, match="no road"):
        layout_from_kml('<?xml version="1.0"?><kml xmlns="http://www.opengis.net/kml/2.2"><Document/></kml>')


def test_bulk_consumers_prvs_and_tube_wells_are_no_levels(kml):
    """User 30 / 31-Oct-2026: the page's points in these folders carry no ground level and are no STP."""
    marked = kml.replace("<name>GL 80.76</name>", "<name>GL 80.76</name><ExtendedData><Data name=\"kind\"><value>bulk</value></Data></ExtendedData>", 1)
    assert layout_from_kml(marked)["summary"]["gl"] == "15 spot levels (TIN)"
    stp_tw = kml.replace("<name>STP</name>", "<name>STP</name><ExtendedData><Data name=\"kind\"><value>tw</value></Data></ExtendedData>", 1)
    assert layout_from_kml(stp_tw)["marks"] == []


def test_the_pages_drawing_written_back_gives_the_same_layout():
    """User request 27-Nov-2026 (drawing on the map): the page writes its drawing as a KML of its own once changed -
    each Placemark with its name and ExtendedData, the boundary named Project boundary, a spot level with its gl. The
    sample written so (as drawkml.js does) gives the same layout as the sample itself."""
    import html as _h

    from water.core import geo
    from water.net.kml_layout import layout_from_kml
    with open(SAMPLE_KML, encoding="utf-8") as fh:
        kml = fh.read()
    k = geo.parse_kml(kml)
    cs = lambda pts, z=0: " ".join(f"{p[0]:.7f},{p[1]:.7f},{z}" for p in pts)            # noqa: E731
    ed = lambda d: ("<ExtendedData>" + "".join(f'<Data name="{_h.escape(a)}"><value>{_h.escape(str(b))}</value></Data>'
                                               for a, b in d.items()) + "</ExtendedData>") if d else ""   # noqa: E731
    items = [f"<Placemark><name>{_h.escape(f['name'] or '')}</name>{ed(f['data'])}<LineString><coordinates>"
             f"{cs(f['coords'])}</coordinates></LineString></Placemark>" for f in k["lines"]]
    for f in k["polygons"]:
        ring = f["coords"] + [f["coords"][0]] if f["coords"][0] != f["coords"][-1] else f["coords"]
        items.append(f"<Placemark><name>{_h.escape(f['name'] or '')}</name>{ed(f['data'])}<Polygon><outerBoundaryIs>"
                     f"<LinearRing><coordinates>{cs(ring)}</coordinates></LinearRing></outerBoundaryIs></Polygon></Placemark>")
    for f in k["points"]:
        items.append(f"<Placemark><name>{_h.escape(f['name'] or '')}</name>{ed(f['data'])}<Point><coordinates>"
                     f"{cs(f['coords'][:1])}</coordinates></Point></Placemark>")
    again = ('<?xml version="1.0" encoding="UTF-8"?><kml xmlns="http://www.opengis.net/kml/2.2"><Document>'
             + "".join(items) + "</Document></kml>")
    a, b = layout_from_kml(kml, spacing=30), layout_from_kml(again, spacing=30)
    assert a["summary"] == b["summary"] and a["population"] == b["population"] and a["marks"] == b["marks"]
    assert {n: v["ground"] for n, v in a["network"]["nodes"].items()} == {n: v["ground"] for n, v in b["network"]["nodes"].items()}


def test_the_layouts_own_name_prefixes(kml):
    """As the old water page: the layout's junctions / pipes named with the page's prefixes (J- / P- unless given;
    a prefix that is no name - a digit first, a space - falls back to the default)."""
    from water.run import layout
    r = layout.run("prefixed", kml, spacing=30, node_prefix="N-", pipe_prefix="WP-")
    assert r["ok"] and all(n["name"].startswith("N-") for n in r["network"]["nodes"])
    assert all(c["name"].startswith("WP-") for c in r["network"]["conduits"])
    r = layout.run("prefixed", kml, spacing=30, node_prefix="1 x", pipe_prefix="")
    assert all(n["name"].startswith("J-") for n in r["network"]["nodes"])
    assert all(c["name"].startswith("P-") for c in r["network"]["conduits"])
