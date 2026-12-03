"""The sewer layout from a KML (net/kml_layout.py) - the user's decisions S-LAY-1..4 (decisions/sewer.json). The same
KML gives the same network as the old app (tools/compare_old.py; 0 differences at 30 / 15 / 0 m on 26-Nov-2026)."""
import math

import pytest
from conftest import SAMPLE_KML

from sewer.net.kml_layout import LayoutError, layout_from_kml


@pytest.fixture(scope="module")
def kml():
    with open(SAMPLE_KML, encoding="utf-8") as fh:
        return fh.read()


def test_spacing_and_bends(kml):
    r30 = layout_from_kml(kml, spacing=30)
    assert (r30["summary"]["manholes"], r30["summary"]["sewers"]) == (154, 157)
    assert max(c["length_m"] for c in r30["network"]["conduits"]) <= 30.0 + 1e-6
    r0 = layout_from_kml(kml, spacing=0)
    assert (r0["summary"]["manholes"], r0["summary"]["sewers"]) == (31, 34)
    # a manhole at every bend: each sewer is straight (its two ends only)
    assert all(len(c["vertices"]) == 2 for c in r0["network"]["conduits"])
    assert r0["summary"]["length_m"] == r30["summary"]["length_m"]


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
    # an OHT of the water page is no spot level; fewer than 3 levels: refused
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


def test_the_pages_drawing_written_back_gives_the_same_layout():
    """User request 27-Nov-2026 (drawing on the map): the page writes its drawing as a KML of its own once changed -
    each Placemark with its name and ExtendedData, the boundary named Project boundary, a spot level with its gl. The
    sample written so (as drawkml.js does) gives the same layout as the sample itself."""
    import html as _h

    from sewer.core import geo
    from sewer.net.kml_layout import layout_from_kml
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
    """As the old sewer page: the layout's manholes / sewers named with the page's prefixes (MH- / CO- unless given;
    a prefix that is no name - a digit first, a space - falls back to the default)."""
    from sewer.run import layout
    r = layout.run("prefixed", kml, spacing=30, node_prefix="N-", pipe_prefix="S-")
    assert r["ok"] and all(n["name"].startswith("N-") for n in r["network"]["nodes"])
    assert all(c["name"].startswith("S-") for c in r["network"]["conduits"])
    r = layout.run("prefixed", kml, spacing=30, node_prefix="1 x", pipe_prefix="")
    assert all(n["name"].startswith("MH-") for n in r["network"]["nodes"])
    assert all(c["name"].startswith("CO-") for c in r["network"]["conduits"])


def test_the_layout_gives_its_drawing_and_the_map_boundary(kml):
    """As the old sewer app: "Make layout" writes <name>_layout.dxf (every manhole and sewer, by name) and
    <name>_boundary.kml (the named project boundary) in the project's output folder; a drawing without a polygon
    takes an old boundary file away."""
    import os
    import xml.etree.ElementTree as ET

    import ezdxf

    from sewer.core import geo
    from sewer.data import project
    from sewer.run import layout
    r = layout.run("outs", kml, spacing=30)
    assert r["files"] == ["outs_layout.dxf", "outs_boundary.kml"]
    folder = os.path.join(project.output_root(), "outs")
    texts = {e.dxf.text for e in ezdxf.readfile(os.path.join(folder, "outs_layout.dxf")).modelspace().query("TEXT")}
    assert {n["name"] for n in r["network"]["nodes"]} <= texts                  # a sewer's: "CO-1/-mm/- L=26.7"
    assert {c["name"] for c in r["network"]["conduits"]} <= {s.split("/")[0] for s in texts}
    b = geo.parse_kml(open(os.path.join(folder, "outs_boundary.kml"), encoding="utf-8").read())["polygons"]
    want = [f for f in geo.parse_kml(kml)["polygons"] if "boundary" in f["name"].lower()]
    assert len(b) == len(want) == 1 and b[0]["coords"][0][:2] == pytest.approx(want[0]["coords"][0][:2], abs=1e-6)
    # the same drawing without its polygons: no boundary, the old file gone
    root = ET.fromstring(kml)
    for parent in root.iter():
        for pm in [c for c in parent if c.tag.endswith("Placemark") and any(g.tag.endswith("Polygon") for g in c.iter())]:
            parent.remove(pm)
    r = layout.run("outs", ET.tostring(root, encoding="unicode"), gl_mode="flat", flat_gl=80, spacing=30)
    assert r["files"] == ["outs_layout.dxf"] and not os.path.isfile(os.path.join(folder, "outs_boundary.kml"))
