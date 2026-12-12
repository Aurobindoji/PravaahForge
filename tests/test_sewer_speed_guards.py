"""The sewer program's speed-ups and message changes of 4-Dec-2026 keep their answers: the drawing read once for the
layer table, the GL choice, the preview and the import; the T-joint check over a list of the long segments finds what
the plain loop over every pipe found; the DPR spec's looks worked out once per workbook give the cells the same look
as setting them one by one; the design's warnings cite CPHEEO as the user reads it (no file, key or test names) and
each has its Hindi. (On real drawings / DPRs: every answer and file the same - see the commits.)"""
import random
from copy import copy

import ezdxf
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

from sewer.core import hindi
from sewer.engine.check import cite
from sewer.net import dxf_inspect
from sewer.net.dxf_inspect import network
from sewer.net.dxf_inspect.reading import seg_len
from sewer.net.dxf_inspect.spatial import point_seg_dist
from sewer.run import dxfnet


def small_dxf(path):
    doc = ezdxf.new()
    msp = doc.modelspace()
    for lay in ("PIPE", "MH", "GL"):
        doc.layers.add(lay)
    pts = {"MH-1": (0, 0), "MH-2": (30, 0), "MH-3": (60, 0), "MH-4": (60, 30)}
    for a, b in (("MH-1", "MH-2"), ("MH-2", "MH-3"), ("MH-3", "MH-4")):
        msp.add_line(pts[a], pts[b], dxfattribs={"layer": "PIPE"})
    for lab, (x, y) in pts.items():
        msp.add_circle((x, y), 0.6, dxfattribs={"layer": "MH"})
        msp.add_text(lab, dxfattribs={"layer": "MH", "insert": (x + 1, y + 1), "height": 0.8})
        msp.add_text("80.50", dxfattribs={"layer": "GL", "insert": (x + 1, y - 1.5), "height": 0.8})
    doc.saveas(path)


def test_the_drawing_is_read_once_for_the_whole_import(tmp_path, monkeypatch):
    p = str(tmp_path / "once.dxf")
    small_dxf(p)
    reads = []
    real = dxf_inspect.load
    monkeypatch.setattr(dxf_inspect, "load", lambda path: reads.append(path) or real(path))
    dxfnet.layers(p)
    dxfnet.gl_options(p, ["PIPE"], ["MH"])
    dxfnet.net_preview(p, ["PIPE"], ["MH"], ["GL"], None)
    d = dxfnet.import_dxf("read once", p, ["PIPE"], ["MH"], ["GL"], "local")
    assert d["summary"]["conduits"] == 3
    assert len(reads) == 1                         # was 1 (layers) + 1 (GL) + 2 (import)


def plain_tjoints(nodes, edges, tol):
    """The T-joints as the check found them before 4-Dec-2026 (every pipe's long segments walked for each dead end)."""
    dead = [n for n in nodes if n["deg"] == 1]
    sg = network.Grid(25.0)
    for e in edges:
        p = e["pts"]
        for i in range(len(p) - 1):
            sg.add((p[i][0] + p[i + 1][0]) / 2, (p[i][1] + p[i + 1][1]) / 2, (e["id"], i))
    out = []
    for n in dead:
        best = None
        for _, _, _, (eid, i) in sg.near(n["x"], n["y"], 25.0):
            e = edges[eid]
            if n["id"] in (e["a"], e["b"]):
                continue
            a, b = e["pts"][i], e["pts"][i + 1]
            if seg_len(a, b) > 50:
                continue
            d, t = point_seg_dist((n["x"], n["y"]), a, b)
            if d <= tol and 0.0 < t < 1.0:
                best = (n["id"], e["id"], d)
                break
        if best is None:
            for e in edges:
                if n["id"] in (e["a"], e["b"]):
                    continue
                p = e["pts"]
                for i in range(len(p) - 1):
                    if seg_len(p[i], p[i + 1]) <= 50:
                        continue
                    d, t = point_seg_dist((n["x"], n["y"]), p[i], p[i + 1])
                    if d <= tol and 0.0 < t < 1.0:
                        best = (n["id"], e["id"], d)
                        break
                if best:
                    break
        if best:
            out.append(best)
    return out


def line(pts):
    pts = [(float(x), float(y), 0.0) for x, y in pts]
    return {"pts": pts, "closed": False, "layer": "P", "handle": "h",
            "len": sum(seg_len(pts[i], pts[i + 1]) for i in range(len(pts) - 1))}


def test_the_t_joints_are_the_plain_loops_on_random_networks():
    rnd = random.Random(11)
    found = 0
    for _ in range(25):
        lines = []
        for _ in range(rnd.randint(5, 40)):
            x, y = rnd.uniform(0, 400), rnd.uniform(0, 400)
            pts = [(x, y)]
            for _ in range(rnd.randint(1, 4)):
                x += rnd.choice([rnd.uniform(-120, 120), rnd.uniform(-20, 20)])
                y += rnd.choice([rnd.uniform(-120, 120), rnd.uniform(-20, 20)])
                pts.append((x, y))
            lines.append(line(pts))
        for e in list(lines)[:8]:
            a, b = e["pts"][0], e["pts"][1]
            t = rnd.uniform(0.1, 0.9)
            mx, my = a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])
            lines.append(line([(mx + 0.2, my + 0.2), (mx + rnd.uniform(5, 60), my + rnd.uniform(5, 60))]))
        for tol in (0.5, 2.0):
            nodes, edges, _ = network.build_network(lines, tol)
            tj = network.network_checks(nodes, edges, tol)["tjoints"]
            assert tj == plain_tjoints(nodes, edges, tol)
            found += sum(1 for _, eid, _ in tj if any(seg_len(edges[eid]["pts"][i], edges[eid]["pts"][i + 1]) > 50
                                                       for i in range(len(edges[eid]["pts"]) - 1)))
    assert found > 20


def plain_crossings(edges):
    """The crossings as network_checks counted them before 7-Dec-2026: every pair (k, j), k < j, whose midpoints are
    within len(k) / 2 + 50 and whose lines differ - one seg_cross each."""
    import math

    from sewer.net.dxf_inspect.spatial import seg_cross
    segs = [(e["id"], e["pts"][i], e["pts"][i + 1]) for e in edges for i in range(len(e["pts"]) - 1)]
    mid = [((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) for _, a, b in segs]
    n = 0
    for k, (ek, a, b) in enumerate(segs):
        r = seg_len(a, b) / 2 + 50
        for j in range(k + 1, len(segs)):
            ej, c, d = segs[j]
            if ej != ek and math.hypot(mid[j][0] - mid[k][0], mid[j][1] - mid[k][1]) <= r and seg_cross(a, b, c, d):
                n += 1
    return n


def test_the_crossings_are_the_plain_pairs_on_random_networks():
    """7-Dec-2026: the crossings in numpy, each segment looking only as far as its length (two that cross are closer
    than that) - a contour layer taken for pipes, 20,000 segments: ~130 s -> under 1 s. The count is the plain one:
    short and long segments, a grid of crossing lines, lines touching at their ends (no crossing), one line crossing
    itself (not counted), crossings farther than 50 m beyond a long segment's half (not counted, as before)."""
    rnd = random.Random(11)
    total = 0
    for case in range(30):
        lines = []
        for _ in range(rnd.randint(5, 60)):
            x, y = rnd.uniform(0, 300), rnd.uniform(0, 300)
            pts = [(x, y)]
            for _ in range(rnd.randint(1, 5)):
                s = rnd.choice([3, 20, 80, 250])
                x, y = x + rnd.uniform(-s, s), y + rnd.uniform(-s, s)
                pts.append((x, y))
            lines.append(line(pts))
        if case % 5 == 0:                           # a grid: every horizontal crosses every vertical
            lines += [line([(0, 10 * i + 5), (300, 10 * i + 5)]) for i in range(8)]
            lines += [line([(10 * i + 5, 0), (10 * i + 5, 300)]) for i in range(8)]
            lines.append(line([(0, 0), (40, 40), (40, 0), (0, 40)]))            # crossing itself
            lines.append(line([(500, 500), (510, 500)]))
            lines.append(line([(510, 500), (520, 505)]))                       # touching at the end
        for tol in (0.5, 2.0):
            nodes, edges, _ = network.build_network(lines, tol)
            got = network.network_checks(nodes, edges, tol)["crossings"]
            assert got == plain_crossings(edges), case
            total += got
    assert total > 500


def looks_of(c):
    """A cell's look as plain objects (openpyxl gives proxies, and two proxies never compare equal)."""
    return (copy(c.font), copy(c.fill), copy(c.border), copy(c.alignment), c.number_format, copy(c.protection))


def test_spec_looks_once_per_workbook_are_the_looks_set_one_by_one():
    from sewer.out.dpr import spec
    thin = Side(style="thin")
    B = type("B", (), {"bold": Font(bold=True), "yellow": PatternFill("solid", fgColor="FFF2CC"),
                       "box": Border(left=thin, right=thin, top=thin, bottom=thin),
                       "center": Alignment(horizontal="center"), "wrap": Alignment(wrap_text=True)})()
    looks = [{"font": "bold"}, {"fill": "yellow", "border": "box"}, {"fmt": "#,##0.00", "align": "center"},
             {"font": "bold", "fill": "yellow", "fmt": "0.0"}]
    wa, wb_ = Workbook(), Workbook()
    a, b = wa.active, wb_.active
    rnd = random.Random(3)
    for _ in range(60):
        r, c, k = rnd.randint(1, 6), rnd.randint(1, 4), rnd.randrange(len(looks))
        spec._style(B, a.cell(r, c), looks[k], {})
        spec._style1(B, b.cell(r, c), looks[k], {})
    for r in range(1, 7):
        for c in range(1, 5):
            assert looks_of(a.cell(r, c)) == looks_of(b.cell(r, c))
    assert wa.__dict__.get("_pf_looks")


def test_a_criteria_page_cited_as_the_user_reads_it():
    assert cite("CPHEEO_sewer_manual_all p283 (printed 3-124), sec 3.70 'Connection of house sewer' - VERIFIED") \
        == "CPHEEO sec 3.70"
    assert cite("CPHEEO_sewer_manual_all p205 (printed 3-46), note below Table 3.15 - VERIFIED") == "CPHEEO Table 3.15"
    assert cite("CPHEEO_sewer_manual_all p3-125 sec 3.71 ('there will be')") == "CPHEEO sec 3.71"
    assert cite("CPHEEO_sewer_manual_all p205 (printed 3-46)") == "CPHEEO p3-46"
    assert cite("") == "" and cite(None) == "" and cite("user decision") == ""


def test_the_changed_warnings_have_their_hindi_and_no_inner_names():
    msgs = ["cover 0.50 m over the crown is LESS than the minimum cover 1 m (CPHEEO sec 3.70) - user decision "
            "(start depth 0.7 m); check house connections and protection under roads",
            "cover 0.50 m over the crown is LESS than the minimum cover 1 m - user decision "
            "(start depth 0.7 m); check house connections and protection under roads",
            "850 ground level(s) of 3717 were not in the drawing and were interpolated along the sewer from the levels "
            "on either side - depth and cover there are uncertain; take levels on site before a DPR",
            "196 manhole(s) deeper than 6 m (CPHEEO Table 3.15) - no lift stations: accepted up to 10 m, justify in the "
            "DPR: MH-1, MH-2",
            "3 manhole(s) deeper than 6 m - lift / pumping station needed: MH-1, MH-2, MH-3",
            "maximum sewer depth NOT checked - the design rules give no depth limit",
            "trunk sewers not found in the network: T-1"]
    for m in msgs:
        h = hindi.hi(m)
        assert h != m and any("ऀ" <= ch <= "ॿ" for ch in h), m
        for inner in (".json", "key '", "oakdale", "repair.", "_m "):
            assert inner not in m and inner not in h


# ---------------------------------------------------------------- 12-Dec-2026: DPR writing and drawing reading
def test_the_xlsx_saved_without_temporary_files_has_the_same_parts(tmp_path):
    import zipfile
    from sewer.out.dpr import xlsx

    def book():
        wb = Workbook()
        ws = wb.active
        ws["A1"] = "two\nlines"
        ws["B2"] = "=SUM(C1:C3)"
        ws["C1"] = 1.5
        ws["A1"].font = Font(name="Times New Roman", bold=True)
        ws.merge_cells("A3:C3")
        ws2 = wb.create_sheet("Two")
        ws2.append(["x", "y\r\nz", 3])
        return wb
    a, b = str(tmp_path / "a.xlsx"), str(tmp_path / "b.xlsx")
    book().save(a)
    xlsx.save(book(), b)
    za, zb = zipfile.ZipFile(a), zipfile.ZipFile(b)
    assert za.namelist() == zb.namelist()
    for n in za.namelist():
        if n != "docProps/core.xml":
            assert za.read(n) == zb.read(n), n


def test_a_text_no_rule_finds_is_left_by_every_rule():
    from sewer.out.dpr import clean
    texts = ["Pipe length (m)", "As the Riverside DPR (p55).", "UPJN rates", "Total", "SOR U.P. Jal Nigam p12", "",
             "cost index of Springfield", "DI K-7 pipe 150 mm", "user decision 3-Dec", "R3 'E&M' A5: x"]
    for s in texts:
        if not clean.ANY.search(s):
            assert all(rx.sub(rep, s) == s for rx, rep in clean.RULES), s
        else:
            assert any(rx.search(s) for rx, _ in clean.RULES), s


def test_a_drawing_the_plain_reader_refuses_is_read_by_recover(tmp_path, monkeypatch):
    p = str(tmp_path / "r.dxf")
    small_dxf(p)

    def refuse(path):
        raise ezdxf.DXFStructureError("broken")
    monkeypatch.setattr(ezdxf, "readfile", refuse)
    doc, auditor = dxf_inspect.load(p)
    assert len(doc.modelspace()) > 0 and auditor is not None
