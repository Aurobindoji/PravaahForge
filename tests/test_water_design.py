"""Water zoning, design and simulation on a project (the old app's engine, on this program's files). The same inputs
give the same zoning and design as the old app (tools/compare_water.py: 0 differences on 26-Nov-2026 - the sample at
0 / 15 / 30 m, with an existing and a new OHT, and a real drawing of 2,866 pipes). Here: what the decisions hold."""
import math
import os

import pytest
from conftest import SAMPLE_KML

from water.data import project
from water.engine import demand as dm
from water.run import design_run, layout, results, sim_run, zoning_run
from water.run.zoning_run import _crit

OHTS = [{"name": "OHT-A", "lat": 25.3322, "lng": 82.9905, "capacity_kl": 300, "staging_m": 18, "existing": "1",
         "tubewells": 1},
        {"name": "OHT-B", "lat": 25.3340, "lng": 82.9960}]


@pytest.fixture(scope="module")
def designed():
    with open(SAMPLE_KML, encoding="utf-8") as fh:
        assert layout.run("water one", fh.read(), spacing=30)["ok"]
    req = {"name": "water_one", "pop_total": 60000, "ohts": OHTS, "simulate": True}
    z = zoning_run.run_zoning("water_one", req)
    assert z["ok"], z.get("log")
    d = design_run.run_design("water_one", req)
    assert d["ok"], d.get("log")
    return req, z, d


def test_every_junction_gets_its_head_or_says_why(designed):
    _, _, d = designed
    crit = _crit({})
    rh = crit["residual_head_m"]["value"]
    assert rh == 17.0
    assert d["summary"]["min_pressure"] >= rh - 1e-6
    for n in d["nodes"]:
        if n["p"] is not None and n["p"] < rh - 1e-6:
            assert n["checks"], n                          # below 17 m only with its reason shown
    assert all(p["size"] for p in d["pipes"] if not p["closed"])
    assert os.path.isfile(d["files"]["excel"])


def test_oht_capacity_is_storage_share_plus_a_third_of_the_fire(designed):
    """User decision 6-Nov-2026: OHT = max(33 %, mass balance) x (demand without fire) + fire / 3, rounded up."""
    _, z, _ = designed
    crit = _crit({})
    share = dm.storage_share(crit)
    assert share >= 0.33 - 1e-9
    rnd = crit["oht_capacity_round_kl"]["value"]
    for x in z["zones"]:
        need = share * (x["demand_kld"] - x["fire_kld"]) + x["fire_kld"] / 3
        assert x["required_kl"] == pytest.approx(math.ceil(need / rnd - 1e-6) * rnd, abs=rnd)
        assert x["required_kl"] >= need - 1e-6


def test_cwr_only_when_more_than_three_new_tube_wells(designed):
    """User decision 27-Oct-2026 (UPJN): a CWR when more than 3 NEW tube wells fill one ESR; existing ones not counted."""
    _, z, _ = designed
    crit = _crit({})
    for x in z["zones"]:
        if x["tubewells_new"] > crit["cwr_when_tubewells_over"]["value"]:
            assert x["cwr_kl"] and x["cwr_kl"] > 0
        else:
            assert x["cwr_kl"] is None


def test_fire_is_stored_not_in_the_peak_flow(designed):
    """User decision 30-Oct-2026: the fire demand is held in the OHTs, not added to the network's peak flow."""
    _, _, d = designed
    assert any(c["check"] == "fire demand" for c in d["checks"])
    s = d["summary"]
    peak = next(c for c in d["load_cases"] if c["case"] == "peak")
    assert peak["demand_lps"] == pytest.approx(s["demand_avg_lps"] * s["peak_factor"], rel=1e-3)


def test_peak_factor_urban_rural_or_given():
    assert _crit({})["peak_factor"]["value"] == 2.5
    assert _crit({"peak": "rural"})["peak_factor"]["value"] == 3.0
    assert _crit({"peak": "2.2"})["peak_factor"]["value"] == 2.2
    with pytest.raises(ValueError):
        _crit({"peak": "9"})


def test_zoning_and_design_are_kept_and_go_stale_with_the_network(designed):
    req, _, _ = designed
    last = results.last_results("water_one")
    assert last["zoning"]["stale"] is False and last["design"]["stale"] is False
    assert last["design"]["req"]["ohts"] == OHTS                     # the page's OHTs come back on opening
    with open(SAMPLE_KML, encoding="utf-8") as fh:                   # a new layout: the results are of the old one
        layout.run("water one", fh.read(), spacing=15)
    last = results.last_results("water_one")
    assert last["zoning"]["stale"] and last["design"]["stale"]
    with open(SAMPLE_KML, encoding="utf-8") as fh:                   # back as it was, for the other tests
        layout.run("water one", fh.read(), spacing=30)
    assert zoning_run.run_zoning("water_one", req)["ok"]
    assert design_run.run_design("water_one", req)["ok"]


def test_simulation_of_the_designed_network(designed):
    s = sim_run.run("water_one", {"mode": "ssa", "base": "peak"})
    assert s["ok"] and len(s["P"]) == len(s["nodes"])
    e = sim_run.run("water_one", {"mode": "eps", "hours": 24})
    assert e["ok"] and len(e["hours"]) == 24 and len(e["P"]) == 24
    assert all(len(row) == len(e["nodes"]) for row in e["P"])
    with pytest.raises(ValueError):
        sim_run.run("water_one", {"mode": "eps", "hours": 30})


def test_dpr_on_its_button_once_per_design(designed):
    """User decision 15-Nov-2026: the design keeps the DPR's data (typed JSON, never pickle); the workbook is written on
    the Export DPR button, once per design and rates - a second click gives the same file."""
    folder = project.paths("water_one")[0]
    assert os.path.isfile(os.path.join(folder, "water_one_wdesign_dpr.json"))
    assert not any(f.endswith(".pkl") for f in os.listdir(folder))
    a = results.dpr_file("water_one", open_it=False)
    assert a["ok"] and os.path.isfile(a["path"]) and a["path"].endswith("_DPR.xlsx")
    import openpyxl
    wb = openpyxl.load_workbook(a["path"])
    assert {"Project", "Abstract"} <= set(wb.sheetnames) or len(wb.sheetnames) > 50
    assert results.dpr_file("water_one", open_it=False)["path"] == a["path"]
    r = results.rate_export("water_one", open_it=False)
    assert r["ok"] and os.path.isfile(r["path"]) and r["design"]


def test_outputs_open_only_inside_their_folder(designed):
    folder = project.paths("water_one")[0]
    with open(os.path.join(folder, "x.bat"), "w") as fh:
        fh.write("echo")
    for bad in ("x.bat", "../../projects/water_one/project.json", "nothing.xlsx"):
        with pytest.raises(ValueError):
            project.open_output("water_one", bad)
        with pytest.raises(ValueError):                # nor its folder shown outside the output folder
            project.open_output("water_one", bad if bad != "x.bat" else "../..", folder=True)
    # the Outputs list (28-Nov-2026): the output kinds only, newest first, paths inside the folder
    lst = project.output_files("water_one")
    names = [f["file"] for f in lst["files"]]
    assert names and "x.bat" not in names and all(not n.startswith(("/", "..")) for n in names)
    assert all(n.lower().endswith(project.OUTPUT_EXT) for n in names)
    assert [f["mtime"] for f in lst["files"]] == sorted((f["mtime"] for f in lst["files"]), reverse=True)


def test_intze_one_new_tank_at_a_time(designed):
    """User decisions 9 / 10-Nov-2026: the full Intze package (DXF, PDF, the design report as a PDF, the design / BBS
    xlsx) of a NEW OHT of the last design, one tank by its own button; existing OHTs are not drawn."""
    from water.run import intze_run
    lst = intze_run.tanks("water_one")
    names = [o["name"] for o in lst["ohts"]]
    assert "OHT-B" in names and "OHT-A" not in names               # OHT-A is existing (300 KL, enough)
    r = intze_run.export_all("water_one", {"intze": {"zone": "III", "sbc": "150", "per": "OHT-B=120"}}, only="OHT-B")
    assert r["ok"] and len(r["ohts"]) == 1
    t = r["ohts"][0]
    assert t["sbc"] == 120                                          # the tank's own SBC over the common one
    assert set(t["files"]) == {"dxf", "pdf", "calc", "xlsx"}
    assert all(os.path.isfile(os.path.join(r["folder"], f)) for f in t["files"].values())
    assert t["concrete_m3"] > 0 and t["steel_t"] > 0
    with pytest.raises(ValueError):
        intze_run.export_all("water_one", {}, only="OHT-A")
    opts, per = intze_run.settings({"intze": {"zone": "VI", "sbc": "5", "fck": "30", "per": "X=90; Y=abc"}})
    assert "zone" not in opts and "sbc_kn_m2" not in opts and opts["fck"] == 30 and per == {"X": 90.0}


def test_intze_freeboard_raised_to_the_sloshing_wave(tmp_path):
    """User request 27-Nov-2026: on the page's choice the freeboard is raised to the sloshing wave (5 cm steps) and the
    tank designed again - its warning gone, the taller wall in the quantities and the drawings; off, as before."""
    from water.intze import design as intze
    from water.intze import drawing
    from water.run import intze_run
    swd = intze_run.swd_of(550)
    a = intze.design(550, 20, swd, {})
    b = intze.design(550, 20, swd, {"freeboard_auto": True})
    assert a["geo"]["fb"] == 0.20 and any("sloshing" in w for w in a["warnings"])
    assert b["geo"]["fb"] >= b["slosh_m"] - 1e-9 and round(b["geo"]["fb"] / 0.05, 6) % 1 == 0
    assert not any("sloshing" in w for w in b["warnings"])
    assert b["freeboard_raised"]["from_m"] == 0.20 and "freeboard_raised" not in a
    assert sum(intze.quantities(b)[0].values()) > sum(intze.quantities(a)[0].values())
    assert b["levels"]["wall_top"] - b["levels"]["FSL"] == pytest.approx(b["geo"]["fb"])
    assert os.path.isfile(drawing.export(b, str(tmp_path), "t", pdf=False)["dxf"])
    opts, _ = intze_run.settings({"intze": {"fbauto": "1"}})
    assert opts["freeboard_auto"] is True
    assert "freeboard_auto" not in intze_run.settings({"intze": {"fbauto": "0"}})[0]


def test_the_pages_drawing_is_kept_plain_and_used(designed):
    """User request 27-Nov-2026 (the water tools on the page): what the page draws - barriers, zone loops, crossings,
    wards, bulk consumers, PRVs, tube wells - its PRV choice and table edits kept in project.json (known kinds, plain
    data only), and a zoning / design takes them in the old page's shape (tools/compare_water.py with them: 0
    differences with the old app, 27-Nov-2026)."""
    lists = {"barriers": [{"name": "B", "type": "highway", "gap_m": "1",
                           "latlngs": [[25.3342518, 82.9943758], [25.3309645, 82.9943758]]}],
             "bulk": [{"name": "Bulk 1", "lat": 25.3326712, "lng": 82.9951805, "kld": "500", "peak": ""}],
             "evil": [{"x": 1}], "ohts": OHTS}
    project.save_lists("water_one", lists, use_prv=False, edits={"pipes": {}, "junctions": {"J-54": {"pop": "2000"}}})
    kept = project.lists_of("water_one")
    assert set(kept["lists"]) == {"barriers", "bulk", "ohts"} and kept["edits"]["junctions"]["J-54"]["pop"] == "2000"
    with pytest.raises(ValueError):
        project.save_lists("water_one", {"bulk": [{"name": object()}]})
    with pytest.raises(ValueError):
        project.save_lists("no_such_project", lists)
    req = {"name": "water_one", "pop_total": 60000, "ohts": OHTS, **{k: v for k, v in kept["lists"].items() if k != "ohts"},
           "edits": kept["edits"]}
    z = zoning_run.run_zoning("water_one", req)
    assert z["ok"] and any("bulk consumer" in f["text"] for f in z["flags"])
    assert z["cuts"]                                                   # the barrier cut a pipe
    d = design_run.run_design("water_one", req)
    assert d["ok"] and d["bulk"] and d["bulk"][0]["kld"] == 500


def test_a_new_oht_with_a_capacity_typed_stays_new(designed):
    """The page sends existing "0" for a new OHT (as the old page): a capacity typed for it does not make it existing."""
    from water.run.zoning_run import _ohts
    net = project.project_net("water_one")
    rows = [dict(OHTS[1], existing="0", capacity_kl=500), dict(OHTS[1], name="X", existing="", capacity_kl=500, staging_m=18)]
    a, b = _ohts("water_one", net, {"ohts": rows})
    assert a["capacity_kl"] is None and b["capacity_kl"] == 500


def test_ward_table_projection_and_town_list(designed, tmp_path):
    """User request 27-Nov-2026 (the old page's ward table on this page): the projection by every method from the
    town's census (one adopted), the ward table's wards growing by their character (Far-open balanced to the method),
    a ward KML read into a table, the town's ward list exported as an xlsx and read back (kept by town); the page's
    table kept with the project. compare_water.py with all of it and the design's limits, fire, standby and filling
    hours: 0 differences with the old app (27-Nov-2026)."""
    import base64

    from water.data import city_wards as cw
    from water.data import wards
    wt = {"year": "2025", "rows": [{"no": "1", "name": "W1", "pop": "4000", "area": "5", "char": "Saturated (Core)"},
                                   {"no": "2", "name": "W2", "pop": "3000", "cov": "80", "area": "12", "char": ""}]}
    req = {"base_year": "2027", "ward_table": wt,
           "projection": {"base_pop": "", "census": "1991 1139236, 2001 1374963, 2011 1636569", "method": "arithmetical"}}
    f = wards.projection_of(req)
    assert f["adopted"] == "arithmetical" and set(f["by_method"]) >= {"arithmetical", "geometrical", "incremental"}
    assert f["from_year"] == 2025 and f["from_pop"] == pytest.approx(4000 + 3000 * 0.8)
    assert f["wards"]["ult"] > f["wards"]["init"] > 0
    ring = lambda x0, y0: " ".join(f"{x},{y},0" for x, y in ((x0, y0), (x0 + .002, y0), (x0 + .002, y0 + .002), (x0, y0 + .002), (x0, y0)))
    pm = lambda no, nm, pop, x0: (f"<Placemark><name>{nm}</name><ExtendedData><Data name=\"W_NUM\"><value>{no}</value></Data>"
                                  f"<Data name=\"W_Name\"><value>{nm}</value></Data><Data name=\"population\"><value>{pop}</value>"
                                  f"</Data></ExtendedData><Polygon><outerBoundaryIs><LinearRing><coordinates>{ring(x0, 25.331)}"
                                  "</coordinates></LinearRing></outerBoundaryIs></Polygon></Placemark>")
    kml = ('<?xml version="1.0"?><kml xmlns="http://www.opengis.net/kml/2.2"><Document>' + pm(1, "Ward A", 4000, 82.990)
           + pm(2, "Ward B", 3000, 82.993) + "</Document></kml>")
    k = wards.ward_kml_table(kml)
    assert [r["no"] for r in k["rows"]] == ["1", "2"] and len(k["wards"]) == 2 and len(k["wards"][0]["latlngs"]) >= 4
    x = cw.export_b64({"city": "", "year": 2025, "rows": wt["rows"], "census": [[2011, 1636569]]})
    d = cw.import_xlsx(base64.b64decode(x["b64"]), x["file"])
    d["city"] = "Mocktown"
    cw.save(d, x["file"])
    assert any(c["city"] == "Mocktown" for c in cw.cities())
    assert [r["name"] for r in cw.load("Mocktown")["rows"]][:2] == ["W1", "W2"]
    project.save_lists("water_one", {}, page={"ward_table": wt, "census": [["2011", "1636569"]], "method": "arithmetical"})
    assert project.lists_of("water_one")["page"]["ward_table"]["rows"][1]["cov"] == "80"


def _grid(n=8, step=60.0, d_mm=99.3, tail=None):
    """An n x n grid of 110 mm pipes fed at a corner from a tank 30 m up; tail = a long dead end (length m) hung on
    the junction next to the source, 0 demand (weak only in a fire)."""
    nodes = {f"J{i}_{j}": {"elev": 0.0, "demand": 0.05} for i in range(n) for j in range(n)}
    nodes["T"] = {"elev": 0.0, "head": 30.0}
    pipes = {"src": {"a": "T", "b": "J0_0", "length": 10.0, "d_mm": 300.0, "C": 140}}
    for i in range(n):
        for j in range(n):
            if i + 1 < n:
                pipes[f"h{i}_{j}"] = {"a": f"J{i}_{j}", "b": f"J{i + 1}_{j}", "length": step, "d_mm": d_mm, "C": 145}
            if j + 1 < n:
                pipes[f"v{i}_{j}"] = {"a": f"J{i}_{j}", "b": f"J{i}_{j + 1}", "length": step, "d_mm": d_mm, "C": 145}
    if tail:
        nodes["Jtail"] = {"elev": 0.0, "demand": 0.0}
        pipes["tail"] = {"a": "J0_1", "b": "Jtail", "length": tail, "d_mm": d_mm, "C": 145}
    return {"nodes": nodes, "pipes": pipes}


def test_the_fire_is_tried_at_every_junction():
    """W-FIRE-2 (1-Dec-2026): the weakest junction in a fire is found among all (screened, then solved in full) - a
    long dead end near the source is weakest in a fire although the far corner is weakest at the peak."""
    from water.engine import hydraulics as hy
    net = _grid(tail=900.0)
    peak = hy.solve(net, minor_loss=1.1)
    weakest_at_peak = min((n for n in net["nodes"] if n != "T"), key=peak["pressure"].get)
    assert weakest_at_peak == "J7_7"
    sc = hy.fire_scan(net, 10.0, 1.1)
    brute = {}
    for n in net["nodes"]:
        if n == "T":
            continue
        net["nodes"][n]["demand"] += 10.0
        brute[n] = hy.solve(net, minor_loss=1.1)["pressure"][n]
        net["nodes"][n]["demand"] -= 10.0
    assert sc["weakest"][None] == min(brute, key=brute.get) == "Jtail"
    assert sc["checked"]["Jtail"] == pytest.approx(brute["Jtail"], abs=1e-6)
    assert all(sc["est"][n] <= brute[n] + 1e-6 for n in brute)          # the screening errs on the low side


def test_a_main_out_is_designed_for():
    """W-BRK-1 (1-Dec-2026): with the page's head for a main out, the mains with the largest flows (another way round
    each) are tested closed one at a time and the failing ones designed for; a bridge is never taken out."""
    from water.engine import design as wd
    crit = wd.load_criteria()
    net = _grid(n=7, tail=100.0)
    for v in net["nodes"].values():
        if v.get("head") is None:
            v["demand"] = v["avg"] = 0.25
    net["nodes"]["T"]["head"] = 24.0
    br = wd.bridges(net)
    assert "src" in br and "tail" in br and not any(p.startswith(("h", "v")) for p in br)
    oz = {n: "OZ" for n in net["nodes"]}
    pf = crit["peak_factor"]["value"]
    r = wd.design(net, crit)
    before = wd.mains_out(net, r["result"], oz, pf, 1.1)
    assert before and min(p for _, p in before.values()) < 12.0          # the plain design: a main out costs heads
    cases, covered = [], set()
    for _ in range(4):
        new = wd.break_cases(net, r["result"], oz, 12.0, pf, 1.1, covered)
        if not new:
            break
        for c in new:
            covered |= set(c["closed"])
        cases += new
        r = wd.design(net, crit, cases=cases)
    assert cases and all(c["closed"] and not set(c["closed"]) & br for c in cases)
    after = wd.mains_out(net, r["result"], oz, pf, 1.1)
    assert min(p for _, p in after.values()) >= 12.0 - 1e-6
    assert min(p for n, p in r["result"]["pressure"].items() if n != "T") >= 17.0 - 1e-6


def test_the_pages_fire_and_main_out_constraints(designed):
    """The page: constraint "brk" (m) and the fire flow with "cases" - both designed for, both checked."""
    req = dict(designed[0], cons={"cases": "1", "brk": "12"}, fire_lps="10", fire_min_m="7")
    crit = zoning_run._crit(req)
    assert crit["break_min_m"]["value"] == 12.0
    d = design_run.run_design("water_one", req)
    assert d["ok"], d.get("log")
    main = next(c for c in d["checks"] if c["check"].startswith("a main out"))
    assert main["ok"], main
    designed_for = next(c for c in d["checks"] if c["check"].startswith("fire flow 10 L/s: residual head"))
    assert designed_for["ok"], designed_for
    fire = next(c for c in d["checks"] if c["check"] == "fire flow 10 L/s")
    assert "every junction tried" in fire["detail"] and fire["ok"], fire
    with pytest.raises(ValueError):
        zoning_run._crit(dict(req, cons={"brk": "99"}))
