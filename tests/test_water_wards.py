"""The wards and population projection of a water project on their own (water/data/wards.py): the ward table of the
page, a ward KML read into it, the character factors and Far-open's balance, the saturation density, the projection
and its flags, the table's wards without a boundary, the growth by character on the junctions, the town's list, and
a total population spread by area / equally. Made-up numbers and names only."""
import math

import pytest

from water.data import wards as W
from water.engine import design as wd

CORE, HIGH, MED, FAR = W.WARD_CHARS
G0 = wd.load_criteria()["ward_growth"]["value"]
CENSUS = "1991 400000, 2001 480000, 2011 560000"


def table(**kw):
    rows = [{"no": "1", "name": "Hill", "pop": "12,000", "cov": 100, "area": 10, "char": CORE},
            {"no": "2", "name": "Lake", "pop": 8000, "cov": 50, "hh": "1,500", "char": "Core"},
            {"no": "", "name": "", "pop": 4000, "cov": "", "census": 3000, "kcov": 80.5},
            {"no": "9", "name": "Bad", "pop": "many"}]
    return dict({"year": 2025, "rows": rows}, **kw)


# ---------------------------------------------------------------- the table
def test_the_ward_table_read_from_the_page():
    wt = W.ward_table({"ward_table": table()})
    assert [r["no"] for r in wt["rows"]] == ["1", "2", "3"]                # "many" left out; a blank no. by its place
    r1, r2, r3 = wt["rows"]
    assert (r1["pop"], r1["covered"], r1["char"]) == (12000.0, 12000.0, CORE)
    assert (r2["covered"], r2["hh"], r2["char"]) == (4000.0, 1500.0, HIGH)  # an old character name read as the new
    assert (r3["name"], r3["cov"], r3["census"], r3["kcov"], r3["char"]) == ("Ward 3", 1.0, 3000.0, 80.5, "")
    assert wt["total"] == 20000.0 and wt["year"] == 2025
    assert wt["city"][FAR] == wd.load_criteria()["ward_town_population"]["value"][FAR]
    assert wt["sat"] == wd.load_criteria()["ward_saturation_density"]["value"] and wt["dens"] == W.WARD_DENS
    assert W.ward_table({}) is None and W.ward_table({"ward_table": {"rows": [{"pop": 0}]}}) is None


def test_the_pages_own_factors_town_and_densities():
    t = table(growth={HIGH: [1, 2, 3], MED: ["x", 1, 1], CORE: [1, 2], "Nobody": [1, 1, 1], FAR: [0, 1, 1]},
              city={"Far-open": "5,000", CORE: "", HIGH: "abc"}, sat="", dens={"Proximal Developed": 600, MED: "x"},
              _far_open=[1.1, 1.2, 1.3])
    wt = W.ward_table({"ward_table": t})
    assert wt["growth"][HIGH] == [1.0, 2.0, 3.0] and wt["growth"][MED] == G0[MED] and wt["growth"][CORE] == G0[CORE]
    assert wt["growth"][FAR] == [1.1, 1.2, 1.3]
    assert wt["city"][FAR] == 5000.0 and wt["city"][CORE] is None and wt["city"][HIGH] is None
    assert wt["sat"] is None
    assert wt["dens"][CORE] == 600.0 and wt["dens"][MED] == W.WARD_DENS[MED]
    assert W.ward_table({"ward_table": table(sat="abc")})["sat"] is None


def test_character_names_and_the_page_factor():
    assert W.char_name(" Far-open ") == FAR and W.char_name(None) == "" and W.char_name(MED) == MED
    assert W._factor({}) == 1.0 and W._factor({"pop_factor": "2.5"}) == 2.5
    with pytest.raises(ValueError):
        W._factor({"pop_factor": 20})


# ---------------------------------------------------------------- Far-open, saturation, stages
def test_far_open_balanced_so_the_town_adds_up_to_the_projection():
    wt = W.ward_table({"ward_table": table()})
    R = {"init": 1.1, "mid": 1.6, "ult": 2.4}
    fo = W.far_open_balance(wt, {"town_ratio_from": R})
    P, G = wt["city"], wt["growth"]
    for j, t in enumerate(("init", "mid", "ult")):
        town = sum(P[k] * (fo["factors"][j] if k == FAR else G[k][j]) for k in P)
        assert town == pytest.approx(fo["target"][t], rel=1e-5) == fo["total"] * R[t]
    assert W.far_open_balance(wt, {}) is None
    assert W.far_open_balance(dict(wt, city={FAR: None}), {"town_ratio_from": R}) is None
    assert "error" in W.far_open_balance(dict(wt, city=dict(P, **{FAR: 0})), {"town_ratio_from": R})
    low = W.far_open_balance(wt, {"town_ratio_from": {"init": 0.9, "mid": 1.2, "ult": 1.8}})
    assert low["below"] == ["init", "mid"] and low["low"]
    assert "error" in W.far_open_balance(wt, {"town_ratio_from": {"init": 0.1, "mid": 1, "ult": 1}})


def test_wards_above_the_saturation_density():
    wt = W.ward_table({"ward_table": table(sat=2000)})
    wt["rows"][1]["area"] = 2.0                                        # Lake: 8000 / 2 ha x 1.85 = 7400 per ha
    over = W.saturation_over(wt, {"ult": 2.0})
    assert [o["name"] for o in over] == ["Lake"] and over[0]["d"] == pytest.approx(4000 * G0[HIGH][2], abs=0.1)
    assert W.saturation_over(dict(wt, sat=None), {"ult": 2}) == []
    assert W.saturation_over(wt, None) == [o for o in over if o["char"]]


def test_the_wards_in_each_stage():
    wt = W.ward_table({"ward_table": table()})
    st = W.ward_stages(wt, {"init": 1.0, "mid": 1.5, "ult": 2.0})
    assert st["ult"] == pytest.approx(12000 * G0[CORE][2] + 4000 * G0[HIGH][2] + 4000 * 2.0)
    assert W.ward_stages(wt, None)["rows"][2]["mid"] is None


# ---------------------------------------------------------------- the projection
def test_the_projection_from_a_total_and_its_flags():
    assert W.projection_of({"projection": {"base_pop": 1000}}) is None              # no census
    with pytest.raises(ValueError):
        W.projection_of({"projection": {"base_pop": 1000, "census": CENSUS}})       # no base year
    req = {"projection": {"base_pop": "6,00,000", "census": CENSUS}, "base_year": 2026, "pop_initial": 1}
    f = W.projection_of(req)
    out = W._with_projection(req)
    assert out["pop_total"] == f["base_pop"] and out["pop_factor"] == f["ratio"]["ult"] and "pop_initial" not in out
    flags = W._proj_flags(f, 400000)
    assert flags[0]["text"].startswith("population projection - ") and flags[0]["hi"]
    assert "not the base-year population given" in flags[-1]["text"]
    assert not any("not the base-year" in x["text"] for x in W._proj_flags(f, f["base_pop"]))
    assert W._proj_flags(None, 1) == []
    assert W._with_projection({"x": 1}) == {"x": 1}


def test_the_projection_of_the_ward_table_with_its_warnings():
    t = table(sat=1500, growth={CORE: [1.1, 1.3, 1.6]})
    with pytest.raises(ValueError):
        W.projection_of({"ward_table": dict(t, year=""), "projection": {"census": CENSUS}, "base_year": 2026})
    req = {"ward_table": t, "projection": {"census": CENSUS}, "base_year": 2026}
    f = W.projection_of(req)
    assert f["from_year"] == 2025 and f["from_pop"] == 20000.0
    assert f["core_factor"] == 1.6 and f["saturation"]["over"] and f["wards"]["rows"]
    assert "far_open" in f or "far_open_error" in f
    out = W._with_projection(req)
    assert out["pop_total"] == 20000.0 and out["pop_factor"] == f["ratio_from"]["ult"]
    if f.get("far_open"):
        assert out["ward_table"]["_far_open"] == f["far_open"]["factors"]
    text = " ".join(x["text"] for x in W._proj_flags(f, 1))
    assert "saturation density" in text and f"{CORE} x 1.60" in text
    assert "not the base-year" not in text                          # the table's population is the one spread
    nocensus = W._with_projection({"ward_table": t})
    assert nocensus["pop_total"] == 20000.0


def test_the_far_open_flags():
    f = {"names": {"a": ("Arithmetic", "अंकगणितीय")}, "adopted": "a", "years": {"init": 1, "mid": 2, "ult": 3},
         "pop": {"init": 1, "mid": 2, "ult": 3}, "ratio": {"ult": 3.0}, "notes": [("हि", "a note")], "from_year": 2025}
    low = dict(f, far_open={"factors": [1.1, 1.2, 1.3], "total": 5, "below": [], "low": True})
    below = dict(f, far_open={"factors": [0.9, 1.2, 1.3], "total": 5, "below": ["init"], "low": True})
    err = dict(f, far_open_error="x")
    t = lambda g: " | ".join(x["text"] for x in W._proj_flags(g, None))
    assert "a note" in t(f) and "grows slower" in t(low) and "Far-open balanced by Arithmetic" in t(low)
    assert "below 1 (init 0.9000)" in t(below) and "grows slower" not in t(below)
    assert "Far-open not balanced: x" in t(err)


# ---------------------------------------------------------------- a ward KML
def kml(*marks):
    pm = []
    for name, ring, data in marks:
        ext = "".join(f'<Data name="{k}"><value>{v}</value></Data>' for k, v in data.items())
        co = " ".join(f"{x},{y},0" for x, y in ring + ring[:1])
        pm.append(f"<Placemark><name>{name}</name><ExtendedData>{ext}</ExtendedData><Polygon><outerBoundaryIs>"
                  f"<LinearRing><coordinates>{co}</coordinates></LinearRing></outerBoundaryIs></Polygon></Placemark>")
    return ('<?xml version="1.0" encoding="UTF-8"?><kml xmlns="http://www.opengis.net/kml/2.2"><Document>'
            + "".join(pm) + "</Document></kml>")


def sq(x0, y0, d):
    return [(x0, y0), (x0 + d, y0), (x0 + d, y0 + d), (x0, y0 + d)]


def test_a_ward_kml_read_into_the_table():
    zone = sq(80.000, 25.000, 0.010)                                   # the zone: the west half of ward 1
    text = kml(("Zone A", zone, {}),
               ("", sq(80.000, 25.000, 0.020), {"W_NUM": "1", "W_Name": "Hill", "W_POP": "12,345", "HH": "2000"}),
               ("Lake", sq(80.030, 25.000, 0.010), {"ward_no": "2"}),
               ("Lake", sq(80.050, 25.000, 0.004), {"ward_no": "2"}),
               ("dot", sq(80.1, 25.1, 1e-7), {"ward_no": "3"}))               # no area: left out
    t = W.ward_kml_table(text)
    assert [r["no"] for r in t["rows"]] == ["1", "2"]
    hill, lake = t["rows"]
    assert hill["name"] == "Hill" and hill["pop"] == 12345 and hill["hh"] == 2000
    assert hill["kcov"] == pytest.approx(25.0, abs=2.0)                # a quarter of its square in the zone
    assert lake["kcov"] == 0.0 and lake["pop"] == "" and lake["name"] == "Lake"
    assert lake["area"] == pytest.approx(hill["area"] * (1 + 0.16) / 4, rel=0.02)    # both parts
    assert len(t["wards"][1]["latlngs"]) == 5 and t["wards"][1]["latlngs"][0] == [25.0, 80.03]   # the larger part
    assert t["zone"]["name"] == "Zone A" and t["zone"]["area_ha"] > 0
    en = [e for _, e in t["notes"]]
    assert any("2 parts" in e for e in en) and any("population filled in 1 ward" in e for e in en)


def test_a_ward_kml_without_a_zone_or_wards():
    t = W.ward_kml_table(kml(("A", sq(80, 25, 0.01), {"ward_name": "A"})))
    assert t["zone"] is None and t["rows"][0]["kcov"] == "" and t["rows"][0]["no"] == "1"
    assert any("no zone polygon" in e for _, e in t["notes"])
    with pytest.raises(ValueError):
        W.ward_kml_table(kml(("Zone", sq(80, 25, 0.01), {})))
    with pytest.raises(ValueError):
        W.ward_kml_table(kml())


# ---------------------------------------------------------------- on the junctions
def grid_net(n=5, step=100.0, no_conn=()):
    """n x n junctions `step` apart, pipes along the rows and columns."""
    nodes = {f"J{i}_{j}": {"xy": (i * step, j * step)} for i in range(n) for j in range(n)}
    conds = []
    for i in range(n):
        for j in range(n):
            for di, dj in ((1, 0), (0, 1)):
                if i + di < n and j + dj < n:
                    lab = f"C{i}{j}{di}"
                    conds.append({"label": lab, "start_node": f"J{i}_{j}", "stop_node": f"J{i + di}_{j + dj}",
                                  "length_m": step, "no_conn": lab in no_conn})
    return {"nodes": nodes, "conduits": conds}


@pytest.mark.parametrize("by", ["length", "area", "equal"])
def test_a_total_spread_on_the_served_junctions(by):
    net = grid_net()
    p = W.spread_total(net, 10000.0, by)
    assert sum(p.values()) == pytest.approx(10000.0) and len(p) == 25
    if by == "equal":
        assert len({round(v, 6) for v in p.values()}) == 1
    elif by == "length":                                             # a corner: half the pipe of the middle
        assert p["J0_0"] == pytest.approx(p["J2_2"] / 2)
    else:                                                            # a corner: the land beyond the edge too
        assert p["J0_0"] > p["J2_2"]


def test_a_feeder_without_connections_carries_no_population():
    net = grid_net(n=2, no_conn={"C000", "C001"})                     # J0_0's two pipes: no connections
    assert "J0_0" not in W.spread_total(net, 100.0, "equal")


@pytest.mark.parametrize("by", ["area", "equal"])
def test_polygons_by_area_or_equally(by):
    net = grid_net()
    west, empty = [(-50, -50), (150, -50), (150, 450), (-50, 450)], [(900, 900), (950, 900), (950, 950)]
    pop, rows = W.population_in_polygons(net, [(west, 1000.0), (empty, 50.0)], by)
    assert sum(pop.values()) == pytest.approx(1000.0) and len(pop) == 10
    assert rows[0]["manholes inside"] == 10 and rows[1]["manholes inside"] == 0


def test_the_table_wards_without_a_boundary_on_the_junctions_in_no_ward():
    net = grid_net(n=3)
    pop = {"J0_0": 100.0}
    net["ward_note"] = {"outside": ["J2_2", "J2_1"], "population": 100}
    wards = [{"table": {"no": "1"}}]
    req = {"ward_table": table()}
    W._ward_rest(net, pop, wards, req)
    rest = 4000 + 4000                                                # wards 2 and 3 of the table (covered)
    assert pop["J2_2"] + pop["J2_1"] == pytest.approx(rest)
    note = net["ward_note"]
    assert note["rest"]["wards"] == ["2", "3"] and note["rest"]["chars"] == 1 and note["outside"] == []
    assert note["population"] == 100 + rest
    assert set(note["rest_parts"]["J2_2"]) == {HIGH, ""}
    # every junction in a ward: the rest over all of them
    net2 = dict(grid_net(n=3), ward_note={"outside": [], "population": 0})
    pop2 = {}
    W._ward_rest(net2, pop2, [], req)
    assert len(pop2) == 9 and sum(pop2.values()) == pytest.approx(20000.0)
    before = dict(net2["ward_note"])
    W._ward_rest(net2, pop2, [{"table": {"no": n}} for n in ("1", "2", "3")], req)    # nothing left
    assert net2["ward_note"] == before
    W._ward_rest(net2, pop2, [], {})                                  # no table


def test_the_growth_by_character_on_the_junctions():
    crit = {"ward_growth": {"value": G0}}
    wnet = {"nodes": {"a": {"pop": 200.0}, "b": {"pop": 100.0}, "c": {"pop": 50.0}, "d": {"pop": 0.0}}}
    pop = {"a": 100.0, "b": 50.0, "c": 25.0}
    wn = {"list": [{"character": CORE}, {"character": ""}], "ward_of": {"a": 0, "b": 1},
          "rest": {"chars": 1}, "rest_parts": {"c": {MED: 10.0, "": 5.0, "Other": 3.0}}}
    req = {"pop_factor": 2.0, "pop_initial": 150, "pop_mid": 250}
    n = W._ward_growth(wn, wnet, pop, crit, req)
    assert n == 2
    a, b, c = (wnet["nodes"][k] for k in "abc")
    assert a["pop"] == pytest.approx(100 * G0[CORE][2])
    assert a["stage"]["init"] == pytest.approx(G0[CORE][0] / G0[CORE][2])
    assert b["pop"] == 100.0 and b["stage"] == {"init": 150 / 350, "mid": 250 / 350}   # no character: the page's
    assert c["pop"] == pytest.approx(10 * G0[MED][2] + 15 * 2.0)                       # mixed: MED + the page's factor
    assert wnet["nodes"]["d"]["stage"] == {"init": 150 / 350, "mid": 250 / 350}
    proj = {"ratio": {"init": 1.0, "mid": 1.5, "ult": 2.0}}
    wnet2 = {"nodes": {"a": {"pop": 200.0}}}
    W._ward_growth(wn, wnet2, pop, crit, dict(req, _proj=proj))
    assert wnet2["nodes"]["a"]["pop"] == pytest.approx(100 * G0[CORE][2])
    assert W._ward_growth({"list": [{"character": ""}]}, wnet, pop, crit, req) == 0
    assert W._ward_growth(None, wnet, pop, crit, req) == 0


def test_the_ward_flags_list_at_most_eight_names():
    note = {"wards": 9, "population": 1000, "junctions": 20, "by": "area", "outside": ["x"], "outside_m": 30,
            "empty": [f"W{i}" for i in range(10)], "no_pop": ["Z"]}
    f, pts = W._ward_flags(note, lambda p: ("ll", p), {"x": (1, 2)})
    assert len(f) == 4 and "Thiessen" in f[0]["text"] and f[2]["text"].endswith("W7 ...")
    assert pts == [("ll", (1, 2))]
    assert W._ward_flags(None, None, None) == ([], [])


def test_the_towns_list_of_wards(monkeypatch):
    from water.data import city_wards as cw
    rows = [{"no": "1", "name": "A", "pop": 70000, "area": 100, "char": ""},          # 700 per ha: the core
            {"no": "2", "name": "B", "pop": 20000, "area": 100, "char": "Far-open"},  # the list's own
            {"no": "3", "name": "C", "pop": 1000, "area": 100},                       # thin: Far-open
            {"no": "4", "name": "D", "pop": 5000, "area": None, "hh": 9}]             # no area: none
    monkeypatch.setattr(cw, "load", lambda name: {"city": name, "year": 2025, "rows": rows} if name == "Mocktown"
                        else (_ for _ in ()).throw(ValueError(name)))
    wt = {"dens": W.WARD_DENS}
    t = W._town_list({"ward_table": {"citylist": "Mocktown"}}, wt)
    assert t["city"] == "Mocktown" and [r["char"] for r in t["rows"]] == [CORE, FAR, FAR, ""]
    assert t["rows"][3]["hh"] == 9 and "area" in t["rows"][0]
    assert W._town_list({"ward_table": {"citylist": "Nowhere"}}, wt) is None
    assert W._town_list({}, wt) is None


def test_area_grid_helpers():
    import numpy as np
    sq_ = [(0.0, 0.0), (10.0, 0.0), (10.0, 10.0), (0.0, 10.0)]
    X, Y, cell = W._grid([0, 10], [0, 10], 100.0)
    assert cell == 4.0 and len(X) == 25
    assert W._inside_np(np.array([5.0, 15.0]), np.array([5.0, 5.0]), sq_).tolist() == [True, False]
    assert W._ring_area(sq_) == 100.0
    assert W._area_shares({}, X, Y) == {} and math.isclose(sum(W._area_shares({"a": (0, 0), "b": (10, 10)}, X, Y).values()), 25)
