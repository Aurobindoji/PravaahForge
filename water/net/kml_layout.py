"""A water main layout from one KML drawn on the map (or made in Google Earth): roads -> junctions and pipes, the
ground level of each junction, its population, and the named points - pure: the KML text in,
the result out; no file is written (the old app ran its command line and read its printout).

The rules are the old app's (its run_layout + cmd_layout, user decisions there): the project boundary is the
polygon named "boundary" / "सीमा" (the largest of those), else all polygons together (the wards); spot levels are
points with a GL value (ExtendedData GL / level / RL, else a number in the name, else a non-zero altitude) - OHTs, bulk consumers,
PRVs and new tube wells of the page skipped; a ground level for every manhole from the spots (TIN) or one flat value.
"""
import math
import re

from water.core import geo
from water.net import layout

STP_WORDS = re.compile(r"stp|outfall|outlet|sps|ips|pump", re.I)
BOUNDARY_WORDS = re.compile(r"boundary|सीमा", re.I)
OHT_WORDS = re.compile(r"\bOHT\b|\bESR\b|टंकी", re.I)
BULK_FOLDER = "Bulk consumers"      # the map page's folders of points that are no level / STP (user 30 / 31-Oct-2026)
PRV_FOLDER = "PRVs"
TW_FOLDER = "Tube wells"


def _bulk_pt(f):
    """A point of the page that is no spot level / STP: a bulk consumer, a PRV or a new tube well."""
    return f.get("folder") in (BULK_FOLDER, PRV_FOLDER, TW_FOLDER) or \
        str((f.get("data") or {}).get("kind") or "") in ("bulk", "prv", "tw")


class LayoutError(ValueError):
    """The KML cannot give a layout (no road, too few levels ...) - the message is for the user."""


def _area(P):
    return abs(sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(P, P[1:] + P[:1])))


def spots_of(points, to_xy):
    """(x, y, GL) of the KML points that carry a ground level."""
    out = []
    for f in points:
        if not f["coords"]:
            continue
        if OHT_WORDS.search(f"{f.get('folder') or ''} {f.get('name') or ''}") or _bulk_pt(f):
            continue                                       # an OHT / bulk consumer / PRV / tube well (no level)
        v = next((geo.number(val) for key, val in f["data"].items()
                  if key and key.lower() in ("gl", "level", "ground level", "rl")), None)
        if v is None:
            v = geo.number(f["name"])
        if v is None and len(f["coords"][0]) > 2 and abs(f["coords"][0][2]) > 0.001:
            v = f["coords"][0][2]
        if v is not None:
            x, y = to_xy(f["coords"])[0]
            out.append((x, y, v))
    return out


def layout_from_kml(kml, gl_mode="spots", flat_gl=None, snap=1.0, spacing=30.0, bend_nodes=False,
                    node_prefix="J-", pipe_prefix="P-", population_field="population", min_dangle_m=0.0):
    """{network, crs, population {junction: persons}, population_rows, marks [{name, manhole, dist}], summary} from
    the KML text. spacing 0 = junctions only at the road junctions and ends; no junction at a bend (a main follows
    the road). Raises LayoutError with the user's message."""
    k = geo.parse_kml(kml)
    roads = [f for f in k["lines"] if len(f["coords"]) >= 2]
    if not roads:
        raise LayoutError("कोई सड़क नहीं मिली (KML में LineString / Path) / no road in the KML")
    epsg = geo.utm_epsg(roads[0]["coords"][0][0], roads[0]["coords"][0][1])

    def to_xy(coords):
        return geo.to_xy(coords, epsg)
    lines = [to_xy(f["coords"]) for f in roads]
    polys = [f for f in k["polygons"] if len(f["coords"]) >= 3]
    named = [f for f in polys if BOUNDARY_WORDS.search(f"{f.get('folder') or ''} {f.get('name') or ''}")]
    if named:
        boundary = max((to_xy(f["coords"]) for f in named), key=_area)
    elif polys:
        boundary = [to_xy(f["coords"]) for f in polys]            # the wards together are the project area
    else:
        boundary = None
    max_spacing = float(spacing) if float(spacing or 0) > 0 else 1e6
    nodes, edges = layout.road_graph(lines, snap=float(snap), max_spacing=max_spacing, boundary=boundary,
                                     bend_nodes=bend_nodes, min_dangle_m=min_dangle_m)
    if not edges and boundary:
        multi = isinstance(boundary[0][0], (list, tuple))
        allb = [p for pg in boundary for p in pg] if multi else boundary
        cx = (min(p[0] for p in allb) + max(p[0] for p in allb)) / 2
        cy = (min(p[1] for p in allb) + max(p[1] for p in allb)) / 2
        d = min(math.dist((cx, cy), p) for ln in lines for p in ln) / 1000.0
        raise LayoutError(f"Project boundary के भीतर कोई सड़क नहीं - boundary सड़कों से लगभग {d:.1f} km दूर है / "
                          f"no road inside the project boundary (about {d:.1f} km from the roads)")
    if not edges:
        raise LayoutError("सड़कों से कोई pipe नहीं बना / the roads gave no pipe")
    if gl_mode == "flat":
        if flat_gl in (None, ""):
            raise LayoutError("समतल GL का मान दें (m) / give the flat ground level (m)")
        v = float(flat_gl)
        gl_fn, gls = (lambda x, y: v), f"assumed flat {v:g} m"
    elif gl_mode == "spots":
        spots = spots_of(k["points"], to_xy)
        if len(spots) < 3:
            raise LayoutError(f"{len(spots)} spot level मिले - कम से कम 3 चाहिए / {len(spots)} spot level(s) with a "
                              f"value - at least 3 are needed")
        gl_fn, gls = layout.gl_from_spots(spots), f"{len(spots)} spot levels (TIN)"
    else:
        gl_fn, gls = None, "none"
    net = layout.make_network(nodes, edges, gl_fn, gls, node_prefix=node_prefix, pipe_prefix=pipe_prefix)
    marks = []
    for f in k["points"]:
        nm = (f["name"] or "").strip()
        if f["coords"] and STP_WORDS.search(nm) and not _bulk_pt(f):
            xy = to_xy(f["coords"])[0]
            mh = layout.nearest_node(net, xy)
            marks.append({"name": nm, "manhole": mh, "dist": round(math.dist(net["nodes"][mh]["xy"], xy))})
    pop_polys = []
    for f in polys:
        low = {key.lower(): val for key, val in f["data"].items() if key}
        v = next((geo.number(low[key]) for key in (population_field.lower(),) + geo.POP_KEYS
                  if low.get(key) not in (None, "")), None)
        if v is not None:
            pop_polys.append((to_xy(f["coords"]), v))
    population, rows = layout.population_by_polygons(net, pop_polys) if pop_polys else ({}, [])
    summary = {"junctions": len(net["nodes"]), "pipes": len(net["conduits"]),
               "length_m": round(sum(c["length_m"] for c in net["conduits"]), 1), "gl": gls,
               "boundary": "named" if named else ("wards" if polys else "none")}
    return {"network": net, "crs": {"epsg": epsg}, "population": population, "population_rows": rows,
            "marks": marks, "summary": summary}
