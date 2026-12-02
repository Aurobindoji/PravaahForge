"""A DXF of the sample area (samples/sample_area.kml's roads as pipes, in UTM 44N - EPSG 32644) for the golden case
water-wards-dxf (tools/dpr_golden.py): a drawing with no population, so the wards drawn on the map give it (sheet
Wards B / C, Zone Pop by ward).

    python tools/ward_sample_dxf.py <out.dxf>
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KML = os.path.join(ROOT, "samples", "sample_area.kml")


def write(path, fall=200.0, base=80.0):
    """fall: metres east for 1 m of ground level down (smaller: steeper); base: the level at the west end."""
    import ezdxf
    from pyproj import Transformer
    to = Transformer.from_crs(4326, 32644, always_xy=True)
    s = open(KML, encoding="utf-8").read()
    doc = ezdxf.new()
    msp = doc.modelspace()
    doc.layers.add("PIPE")
    doc.layers.add("GL")
    done = set()
    for pm in re.findall(r"<Placemark>(.*?)</Placemark>", s, re.S):
        m = re.search(r"<LineString>.*?<coordinates>(.*?)</coordinates>", pm, re.S)
        if not m:
            continue
        pts = [to.transform(float(t.split(",")[0]), float(t.split(",")[1])) for t in m.group(1).split()]
        if len(pts) >= 2:
            pts = [(round(x, 3), round(y, 3)) for x, y in pts]
            msp.add_lwpolyline(pts, dxfattribs={"layer": "PIPE"})
            for x, y in pts:                     # a ground level by every vertex, falling to the east
                if (x, y) not in done:
                    done.add((x, y))
                    gl = base - (x - 700500.0) / fall
                    msp.add_text(f"{gl:.2f}", dxfattribs={"layer": "GL", "insert": (x + 0.5, y + 0.5), "height": 0.8})
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    doc.saveas(path)
    return path


if __name__ == "__main__":
    print(write(sys.argv[1], *(float(a) for a in sys.argv[2:4])))
