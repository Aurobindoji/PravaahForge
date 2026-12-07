"""The water design in the cases the page can ask for (water/run/design_run.py): the stage-wise check, a staging
limit, an existing OHT too low (a VFD pump, or its higher ground to a new OHT), PRVs on the map with the option off,
tube wells placed or taken away, the night's maximum head, the page's fire inputs, and a design that stands when its
Excel / simulation / DPR data cannot be kept. The sample's layout gives each junction its own population (9,000 in
all), so the page's total is not used here."""
import pytest
from conftest import SAMPLE_KML

from water.run import design_run, layout, zoning_run

OHT_A = {"name": "OHT-A", "lat": 25.3322, "lng": 82.9905, "capacity_kl": 300, "staging_m": 18, "existing": "1",
         "tubewells": 1}
OHT_B = {"name": "OHT-B", "lat": 25.3340, "lng": 82.9960}
STEM = "water_cases"


@pytest.fixture(scope="module", autouse=True)
def sample():
    with open(SAMPLE_KML, encoding="utf-8") as fh:
        assert layout.run("water cases", fh.read(), spacing=30)["ok"]


def design(**kw):
    req = dict({"name": STEM, "pop_total": 60000, "ohts": [OHT_A, OHT_B], "simulate": False}, **kw)
    assert zoning_run.run_zoning(STEM, req)["ok"]
    d = design_run.run_design(STEM, req)
    assert d["ok"], d.get("log")
    return d


def check(d, start):
    return next((c for c in d["checks"] if c["check"].startswith(start)), None)


def test_the_stages_and_a_population_that_falls():
    d = design(pop_initial=5000, pop_mid=7000, base_year=2026)
    st = {s["stage"]: s for s in d["stages"]}
    assert [s["stage"] for s in d["stages"]] == ["init", "mid", "ult"]
    assert (st["init"]["pop"], st["mid"]["pop"], st["ult"]["pop"]) == (5000, 7000, d["summary"]["population"])
    assert st["init"]["year"] == 2026 and st["mid"]["year"] == 2041 and st["ult"]["year"] == 2056
    assert st["init"]["avg_lps"] < st["mid"]["avg_lps"] < st["ult"]["avg_lps"]
    assert [o["oht"] for o in st["ult"]["oz"]] == ["OHT-A", "OHT-B"]
    assert check(d, "stage population") is None
    assert any("v_init" in p for p in d["pipes"])
    bad = design(pop_initial=8000, pop_mid=6000, base_year=2026)
    c = check(bad, "stage population")
    assert c and not c["ok"] and "6,000 at +15 years is less than 8,000" in c["detail"]


def test_a_staging_limit_below_what_the_ground_needs():
    d = design(ohts=[OHT_B], cons={"stg": "5"})
    c = check(d, "OHT-B: staging limit 5 m")
    assert c and not c["ok"] and "it would need" in c["detail"]
    low = check(d, "residual head >= 17")
    assert not low["ok"] and "its staging 5 m is" in low["detail"] and "no pipe size helps" in low["detail"]
    assert next(o for o in d["outlets"] if o["name"] == "OHT-B")["staging_m"] == 5


def test_an_existing_oht_too_low_gets_a_vfd_pump():
    d = design(ohts=[dict(OHT_A, staging_m=2), OHT_B])
    c = check(d, "OHT-A: VFD pump at the outlet")
    assert c and c["ok"] and "its staging 2 m cannot give 17 m" in c["detail"] and "kW" in c["detail"]
    a = next(o for o in d["outlets"] if o["name"] == "OHT-A")
    assert a["vfd_head_m"] > 0 and a["staging_m"] == 2
    assert check(d, "residual head >= 17")["ok"]


def test_an_existing_oht_too_low_gives_its_higher_ground_to_a_new_oht():
    d = design(ohts=[dict(OHT_A, staging_m=2, low_head="new_oht"), OHT_B])
    c = check(d, "OHT-A: higher ground to new OHTs")
    assert c and "taken by Prop-OHT" in c["detail"]
    assert d.get("zoning_changed") or "stay with it" in c["detail"]
    assert check(d, "OHT-A: VFD pump") is None


def test_prvs_on_the_map_with_the_option_off():
    d = design(prvs=[{"lat": 25.333, "lng": 82.993}])
    c = check(d, "PRV")
    assert c and c["check"] == "PRV" and "1 PRVs on the map not used" in c["detail"] and not d["prv_option"]


def test_tube_wells_placed_on_the_map_or_taken_away():
    d = design(tws=[{"name": "TW-X", "lat": 25.3345, "lng": 82.9965}, {"lat": "bad"}])
    c = check(d, "rising mains")
    assert c and "(1 on the map, 1 suggested)" in c["detail"]
    tw = next(t for t in d["rising"]["tws"] if t["name"] == "TW-X")
    assert tw["placed"] and tw["latlng"] and tw.get("path")
    off = design(sug={"tw_off_all": True})
    assert check(off, "tube wells for the demand") and not check(off, "tube wells for the demand")["ok"]


def test_the_nights_maximum_head_checked_in_the_simulation():
    d = design(simulate=True, cons={"pmax": "18"})
    c = check(d, "night: residual head <= 18 m")
    assert c and not c["ok"] and "junctions above" in c["detail"] and c["detail_hi"]
    assert check(d, "night (lowest hour)") and check(d, "24 h: OHT levels")
    assert d["day"]["tanks"] and d["load_cases"]


def test_the_design_stands_without_its_excel_simulation_or_dpr_data(monkeypatch):
    def boom(*a, **k):
        raise OSError("disk full")
    for f in ("_excel", "_keep_sim", "_keep_dpr"):
        monkeypatch.setattr(design_run, f, boom)
    d = design()
    assert "Excel not written: OSError: disk full" in d["log"]
    assert "Simulation data not kept" in d["log"] and "DPR data not kept" in d["log"]
    assert "files" not in d


def test_the_pages_fire_inputs_and_switches():
    assert design_run._fire_inputs({}) == (None, None)
    assert design_run._fire_inputs({"fire_lps": "10", "fire_min_m": ""}) == (10.0, None)
    for bad in ({"fire_lps": "ten"}, {"fire_lps": "900"}, {"fire_min_m": "-1"}):
        with pytest.raises(ValueError):
            design_run._fire_inputs(bad)
    assert design_run.sim_on({}) and not design_run.sim_on({"simulate": "off"}) and not design_run.sim_on({"simulate": False})
    assert design_run.prv_on({"use_prv": "Yes"}) and not design_run.prv_on({})
    crit = {"design_cases": {"value": True}, "draw_off_pattern": {"value": [1.0, 2.0]}, "peak_factor": {"value": 2.5}}
    assert design_run.design_cases({}, crit) == [] and design_run.design_cases({}, {}) == []
    assert design_run.fire_case({"fire_lps": "10"}, crit, None, None) is None          # no head to check: not designed for
    assert sorted(["DI 250", "HDPE 110", "HDPE 90"], key=design_run._size_order) == ["HDPE 90", "HDPE 110", "DI 250"]


def test_the_dpr_with_a_ward_table_a_projection_and_the_towns_list():
    """The DPR's ward sheets (tech.py): the page's ward table grown by each ward's character - Far-open balanced to
    the adopted projection - in T16 Ward Population with its growth table, the town's list in T2, both in T3."""
    import openpyxl

    from water.data import city_wards as cw
    from water.run import results
    cw.save({"city": "Casetown", "year": 2025, "rows": [
        {"no": "1", "name": "C1", "pop": 400000, "hh": 80000, "area": 600, "census": 350000, "char": ""},
        {"no": "2", "name": "C2", "pop": 300000, "hh": 60000, "area": 900, "census": 280000, "char": "Far-open"}]})
    wt = {"year": "2025", "citylist": "Casetown", "sat": "1500",
          "rows": [{"no": "1", "name": "W1", "pop": "4000", "area": "2", "char": "Saturated (Core)"},
                   {"no": "2", "name": "W2", "pop": "3000", "cov": "80", "area": "12", "char": ""}]}
    d = design(base_year="2027", ward_table=wt,
               projection={"base_pop": "", "census": "1991 1139236, 2001 1374963, 2011 1636569",
                           "method": "geometrical"})
    assert d["projection"]["from_year"] == 2025
    a = results.dpr_file(STEM, open_it=False)
    assert a["ok"], a
    wb = openpyxl.load_workbook(a["path"])
    assert {"T2 Town Wards", "T3 Ward Projection", "T16 Ward Population"} <= set(wb.sheetnames)
    text = " ".join(str(c.value) for row in wb["T16 Ward Population"].iter_rows() for c in row if c.value is not None)
    assert "W1" in text and "W2" in text and "Saturated (Core)" in text and "saturation" in text.lower()
    town = " ".join(str(c.value) for row in wb["T2 Town Wards"].iter_rows() for c in row if c.value is not None)
    assert "C1" in town and "C2" in town and "CASETOWN" in town
