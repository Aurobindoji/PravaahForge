"""A water main network from a DXF drawing, corrected on the page (the old app's proven netedit, its working state kept in
the project's folder): import, the drawing's layers and previews, the corrections and their undo, the automatic
repair, and the network kept as schema "network" v1 (network.json) for the next steps.

Only drawings are read on the page's word: a path must end in .dxf and be a file (decision S-SEC-1).
"""
import collections
import os

from water.core import schema
from water.data import project
from water.net import netedit

STATES = project.NETS                      # project name -> netedit working state (kept in memory between the edits)
PREFIX_OK = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_/-"


def dxf_path(path):
    """The drawing named by the page, or ValueError (only an existing .dxf, or a vector .pdf - 12-Dec-2026)."""
    p = str(path or "").strip().strip('"')
    if not p.lower().endswith((".dxf", ".pdf")):
        raise ValueError(f"केवल .dxf या .pdf file / only a .dxf or .pdf file: {p}")
    if not os.path.isfile(p):
        raise ValueError(f"file नहीं मिली / file not found: {p}")
    return p


def name_prefix(v, default):
    """A name prefix chosen on the page (MH-, N-, CO- ...): a letter, then up to 7 letters / digits / - _ /."""
    v = str(v or "").strip()
    ok = 1 <= len(v) <= 8 and v[0].isalpha() and v.isascii() and all(c in PREFIX_OK for c in v)
    return v if ok else default


def epsg_of(v):
    return int(v) if v not in (None, "", "local") else None


def state(name):
    return project.net_state(name)


def keep(name):
    """The network as it is now -> network.json (schema v1) of the project."""
    st = state(name)
    net = netedit._tuples(st["net"])
    plain = {"nodes": {n: {"xy": list(v["xy"]) if v.get("xy") else None, "ground": v.get("ground"),
                           "gl_source": str(v.get("gl_source") or "")} for n, v in net["nodes"].items()},
             "conduits": [{"label": k["label"], "start_node": k["start_node"], "stop_node": k["stop_node"],
                           "length_m": k["length_m"], "vertices": [list(p[:2]) for p in k.get("vertices") or []]}
                          for k in net["conduits"]],
             "outfalls": list(net["outfalls"])}
    crs = {"epsg": st["epsg"]} if st.get("epsg") else {"local": True}
    schema.save_network(project.path(name, "network.json"), plain, crs, {"source": "dxf", "dxf": st["dxf"]})
    project.save(name, network_file="network.json")
    return plain


def import_dxf(name, path, pipe_layers, mh_layers=(), level_layers=(), epsg=None, z_mode="auto", joints_only=False,
               node_prefix=None, pipe_prefix=None, junctions_first=False):
    """The drawing's network -> the project (its working state and network.json); the page's data back. joints_only
    (user request 14-Nov-2026): junctions only where pipes join - those between two pipes taken out."""
    p = dxf_path(path)
    nm = project.safe_name(name or os.path.splitext(os.path.basename(p))[0])
    pipes = [x for x in pipe_layers or [] if x]
    if not pipes:
        raise ValueError("कम से कम एक pipe layer चुनें / choose at least one pipe layer")
    zm = z_mode if z_mode in ("auto", "first", "off") else "auto"
    lines = []
    os.makedirs(project.folder(nm), exist_ok=True)
    old = project.load(nm)
    if old and (old.get("inputs") or {}).get("source") != "dxf":
        # a KML layout of this name replaced (the page asked): its layout files and what was drawn on the map for it
        # (the OHTs, barriers ... of another place) go; the population of the page (ward table, census) stays
        for f in ("population.csv", "layout.json"):
            try:
                os.remove(os.path.join(project.folder(nm), f))
            except OSError:
                pass
        project.save(nm, inputs={"lists": {"ohts": []}, "edits": {}, "use_prv": False})   # ohts: [] - not the old zoning's
    st = netedit.import_dxf(project.projects_root(), nm, p, pipes, list(mh_layers or []), list(level_layers or []),
                            epsg_of(epsg), log=lines.append, z_mode=zm,
                            node_prefix=name_prefix(node_prefix, "J-"), pipe_prefix=name_prefix(pipe_prefix, "P-"),
                            joints_only=bool(joints_only), junctions_first=bool(junctions_first))
    STATES[nm] = st
    project.save(nm, inputs={"source": "dxf", "dxf": p, "pipe_layers": pipes, "mh_layers": list(mh_layers or []),
                             "level_layers": list(level_layers or []), "epsg": epsg_of(epsg),
                             "junctions_first": bool(junctions_first)})
    keep(nm)
    return dict(netedit.page_data(st), log="\n".join(lines))


def page(name):
    return netedit.page_data(state(name))


def texts(name, bbox):
    return {"ok": True, "texts": netedit.texts_in(state(name), bbox)}


def dxf_underlay(name, all_layers=False):
    """The drawing under the map (its pipe layers, or all), drawn now and kept with the project."""
    return netedit.dxf_underlay(state(name), bool(all_layers))


def dxf_underlay_load(name):
    try:
        st = state(name)
    except (OSError, ValueError, KeyError):
        return {"ok": True, "none": True}
    return netedit.load_underlay(st) if st else {"ok": True, "none": True}


def dxf_underlay_clear(name):
    return netedit.clear_underlay(state(name))


def edit(name, ops):
    st = state(name)
    touched = netedit.apply(st, ops or [])
    keep(name)
    return netedit.page_data(st, full=False, touched=touched)


def undo(name):
    st = state(name)
    netedit.undo(st)
    keep(name)
    return netedit.page_data(st)


def repair(name, join_gap_m=1.0, tjoint_m=0.5, loops=False, gl=True):
    """The automatic repair (gaps joined, T-joints split, missing GLs filled; a water main network keeps its loops;
    junctions on one spot merged)."""
    st = state(name)
    rows = netedit.auto_repair(st, float(join_gap_m), float(tjoint_m), bool(loops), bool(gl))
    keep(name)
    out = netedit.page_data(st)
    cnt = collections.Counter(r["repair"] for r in rows)
    out["log"] = "अपने-आप सुधार / repaired: " + (", ".join(f"{k} {v}" for k, v in cnt.most_common()) or "-")
    return out


def place(name, frm, to, points=()):
    st = state(name)
    moved = netedit.place(st, frm, to, list(points or []))
    keep(name)
    return dict(netedit.page_data(st), points=moved)


PLACED = ("ohts", "tws", "bulk")           # what the page places on a junction of a DXF network


def placed_nodes(name, st):
    """The junctions an OHT, a tube well or a bulk consumer of the project stands on (the nearest to each): they stay
    when the junctions between two pipes are taken out."""
    lists = project.lists_of(name)["lists"]
    pts = []
    for kind in PLACED:
        for it in lists.get(kind) or []:
            try:
                pts.append([float(it["lat"]), float(it["lng"])])
            except (KeyError, TypeError, ValueError):
                continue
    nodes = [(n, v["xy"]) for n, v in st["net"]["nodes"].items() if v.get("xy")]
    if not pts or not nodes:
        return set()
    return {min(nodes, key=lambda nv: (nv[1][0] - x) ** 2 + (nv[1][1] - y) ** 2)[0]
            for x, y in netedit.converters(st)[1](pts)}


def joints(name):
    """Junctions only where pipes join (user request 14-Nov-2026), on a network already read: those between two pipes
    taken out, their two pipes made one; ends, joints and the junctions of an OHT / tube well / bulk consumer stay."""
    st = state(name)
    n = netedit.joints_only(st, placed_nodes(name, st))
    keep(name)
    return dict(netedit.page_data(st), removed=n)


def renumber(name, node_prefix=None, pipe_prefix=None, pipes=True):
    """The app's own names (user request 17-Nov-2026): <prefix>1, 2, 3 ... from each tank of the last zoning, along its
    zone's pipes. The table edits kept with the project follow the new names."""
    from water.run import results
    z = results.last_results(project.safe_name(name)).get("zoning")
    if not z or not z.get("zones"):
        raise ValueError("पहले Zoning चलाएँ - नए नाम टंकियों से शुरू होते हैं / run the Zoning first: the new names "
                         "start at the tanks")
    if z.get("stale"):
        raise ValueError("Zoning इस network से पुरानी है - पहले Zoning फिर चलाएँ / the zoning is older than the network: "
                         "run it again first")
    st = state(name)
    by_zone = collections.defaultdict(list)
    for lab, zn in (z.get("pipe_zone") or {}).items():
        by_zone[zn].append(lab)
    seeds = [(zn["node"], by_zone.get(zn["name"], [])) for zn in z["zones"] if zn.get("node")]
    nmap, pmap = netedit.renumber(st, seeds, name_prefix(node_prefix, "J-"), name_prefix(pipe_prefix, "P-"), bool(pipes))
    keep(name)
    ed = project.lists_of(name)["edits"]
    if ed.get("pipes") or ed.get("junctions"):
        re_ = lambda o, m: {m.get(k, k): v for k, v in (o or {}).items()}   # noqa: E731
        project.save(name, inputs={"edits": {"pipes": re_(ed.get("pipes"), pmap),
                                             "junctions": re_(ed.get("junctions"), nmap)}})
    return dict(netedit.page_data(st), renamed={"nodes": nmap, "pipes": pmap}, tanks=len(seeds))


def gl_options(path, pipe_layers, mh_layers=()):
    """The layers the GL could come from (and the lines' Z), for the user to tick before the network is read."""
    from water.net import dxf_extract
    pipes = [x for x in pipe_layers or [] if x]
    if not pipes:
        raise ValueError("कम से कम एक pipe layer चुनें / choose at least one pipe layer")
    p = dxf_path(path)
    return dict(dxf_extract.gl_options(p, pipes, [x for x in mh_layers or [] if x], inv=netedit.drawing(p)), ok=True)


def layers(path):
    rows, guess = netedit.dxf_layers(dxf_path(path), water=True)
    return {"ok": True, "layers": rows, "guess": guess,
            "name": project.safe_name(os.path.splitext(os.path.basename(path))[0])}


def roads_kml(path, road_layers, level_layers=(), epsg=None):
    """A survey drawing's road centrelines and levels as a KML for the map's own layout (netedit.dxf_roads_kml)."""
    lays = [x for x in road_layers or [] if x]
    if not lays:
        raise ValueError("सड़क-केंद्र रेखा (centre line) की layer Pipe column में चुनें / tick the road centreline layer as Pipe")
    return dict(netedit.dxf_roads_kml(dxf_path(path), lays, [x for x in level_layers or [] if x], epsg_of(epsg)), ok=True)


def preview(path, layer, epsg=None):
    return netedit.dxf_preview(dxf_path(path), str(layer or ""), epsg_of(epsg))


def net_preview(path, pipe_layers, mh_layers=(), level_layers=(), epsg=None, z_mode="auto", joints_only=False,
                junctions_first=False):
    pipes = [x for x in pipe_layers or [] if x]
    if not pipes:
        raise ValueError("कम से कम एक pipe layer चुनें / choose at least one pipe layer")
    zm = z_mode if z_mode in ("auto", "first", "off") else "auto"
    return netedit.dxf_net_preview(dxf_path(path), pipes, list(mh_layers or []), list(level_layers or []),
                                   epsg_of(epsg), zm, bool(joints_only), "J-", "P-", bool(junctions_first))
