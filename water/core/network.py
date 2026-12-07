"""WATER MODULE COPY of sewer_app/core/network.py (isolation of sewer and water, user request 21-Oct-2026): changes here do
not reach the sewer module, nor the reverse.

A network read from a drawing as plain Python data (dxf_extract's rows -> network; the network -> its two CSV files):

Network dict:
    nodes     {label: {"ground": m or None, "xy": (x, y) or None, "gl_source": str}}
    conduits  [{"label", "start_node", "stop_node", "length_m", "vertices": [(x, y), ...]}]  (as drawn)
    outfalls  [labels]

The CSV files are those of dxf_extract.py (manholes: Label, X, Y, GL[, GL_source];
conduits: Label, From, To, Length_m, Vertices "x y;x y;..."). The sewer's design inputs (flow direction to the
outfalls, parts without one ...) are not in this copy: water never used them (removed 4-Dec-2026).
"""
import csv
import math


def _num(s):
    s = (s or "").strip()
    return float(s) if s else None


def polyline_length(pts):
    return sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:]))


def from_rows(mh_rows, co_rows, outfalls=()):
    """Network from dxf_extract rows (manholes: Label, X, Y, GL, GL_source; conduits: Label, From, To, Length_m,
    Vertices) - as read from its CSV files (strings) or straight from dxf_extract.extract (numbers)."""
    def num(v):
        return _num(v) if isinstance(v, str) or v is None else float(v)
    nodes = {}
    for r in mh_rows:
        try:
            xy = (float(r["X"]), float(r["Y"]))
        except (ValueError, KeyError, TypeError):
            xy = None
        nodes[str(r["Label"]).strip()] = {"ground": num(r.get("GL")), "xy": xy,
                                          "gl_source": str(r.get("GL_source") or "").strip()}
    conduits = []
    for r in co_rows:
        pts = []
        for v in str(r.get("Vertices") or "").split(";"):
            p = v.split()
            if len(p) == 2:
                pts.append((float(p[0]), float(p[1])))
        L = num(r.get("Length_m"))
        if not L and len(pts) > 1:
            L = polyline_length(pts)
        conduits.append({"label": str(r["Label"]).strip(), "start_node": str(r["From"]).strip(),
                         "stop_node": str(r["To"]).strip(), "length_m": L, "vertices": pts})
    return {"nodes": nodes, "conduits": conduits, "outfalls": list(outfalls)}


def from_extract(ex, outfalls=()):
    """Network straight from dxf_extract.extract(...)."""
    return from_rows(ex["mh_rows"], ex["co_rows"], outfalls)


def write_csv(net, mh_csv, co_csv):
    """The network as the two dxf_extract CSV files (from_rows reads their rows back)."""
    with open(mh_csv, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["Label", "X", "Y", "GL", "GL_source"])
        for n, v in net["nodes"].items():
            xy = v.get("xy") or (None, None)
            w.writerow([n, None if xy[0] is None else round(xy[0], 3), None if xy[1] is None else round(xy[1], 3),
                        None if v.get("ground") is None else round(v["ground"], 3), v.get("gl_source") or ""])
    with open(co_csv, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["Label", "From", "To", "Length_m", "Vertices"])
        for k in net["conduits"]:
            w.writerow([k["label"], k["start_node"], k["stop_node"], round(k["length_m"] or 0.0, 3),
                        ";".join(f"{p[0]:.3f} {p[1]:.3f}" for p in k.get("vertices") or [])])
    return mh_csv, co_csv


