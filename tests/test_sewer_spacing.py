"""Manholes at bends and for the spacing (sewer/core/spacing.py, CPHEEO 3.71): a drawn sewer with bends gets a manhole
at every bend of the criteria's angle or more (the wobble of a drawn road is no bend, a bend close to an end or to a
larger bend gets none), every straight stretch is divided for the 30 m spacing, the new manholes' ground interpolated
along the sewer and their names fixed by the drawing."""
import math

import pytest

from sewer.core import criteria, spacing


def test_a_bend_found_where_the_line_turns_not_where_it_wobbles():
    L = [(0, 0), (50, 0.4), (100, 0)]                       # 0.4 m off a straight line: no bend (tolerance 1 m)
    assert spacing.bends(L, 20) == []
    corner = [(0, 0), (40, 0), (40, 40)]                     # a right angle at 40 m along
    (ch, ang), = spacing.bends(corner, 20)
    assert ch == pytest.approx(40) and ang == pytest.approx(90)
    assert spacing.bends(corner, 95) == []                   # turns less than asked for
    assert spacing.bends([(0, 0), (1, 0), (1, 30)], 20) == []                 # 1 m from an end: no manhole of its own
    two = [(0, 0), (30, 0), (31, 1.5), (29, 40)]             # bends of 56 and 37 deg, 1.8 m apart
    (ch, ang), = spacing.bends(two, 20)                      # within 2 m: the larger one only
    assert ch == pytest.approx(30) and ang == pytest.approx(56.3, abs=0.1)
    assert spacing.bends(corner, None) == [] and spacing.bends([(0, 0), (5, 0)], 20) == []


def test_points_and_pieces_along_a_polyline():
    P = [(0, 0), (30, 0), (30, 40)]
    assert spacing.plen_of(P) == 70
    assert spacing.point_at(P, 15) == (15, 0) and spacing.point_at(P, 50) == (30, 20)
    assert spacing.point_at(P, 999) == (30, 40)
    assert spacing.sub_poly(P, 10, 50) == [(10, 0), (30, 0), (30, 20)]           # the corner kept between


def test_a_drawn_sewer_split_at_its_bend_and_for_the_spacing():
    crit = criteria.load_criteria()
    lim = criteria.val(crit["sewer"], "max_manhole_spacing_m")
    angle = spacing.bend_angle(crit, None)
    assert lim and angle
    poly = [(0.0, 0.0), (70.0, 0.0), (70.0, 25.0)]           # 70 m, a right angle, 25 m
    net = {"nodes": {"MH-1": {"xy": (0.0, 0.0), "ground": 80.0}, "MH-2": {"xy": (70.0, 25.0), "ground": 79.05}},
           "conduits": [{"label": "CO-1", "start_node": "MH-1", "stop_node": "MH-2", "length_m": 95.0,
                         "vertices": [list(p) for p in poly], "force_D": 200}],
           "outfalls": ["MH-2"]}
    out, rows = spacing.presplit(net, crit)
    whys = [r["why"] for r in rows]
    assert whys.count("bend 90 deg") == 1
    n_70 = math.ceil(70 / lim - 1e-9)                         # the 70 m stretch in equal parts not over the spacing
    assert whys.count("spacing") == n_70 - 1 + (1 if 25 > lim + 0.5 else 0)
    assert [r["label"] for r in rows] == [f"MH-1-{i}" for i in range(1, len(rows) + 1)]
    pieces = [k for k in out["conduits"] if k.get("piece_of") == "CO-1"]
    assert [k["label"] for k in pieces][0] == "CO-1" and len(pieces) == len(rows) + 1
    assert sum(k["length_m"] for k in pieces) == pytest.approx(95.0)
    assert all(k["length_m"] <= lim + 0.5 and k["force_D"] == 200 for k in pieces)         # the edits go along
    assert pieces[0]["start_node"] == "MH-1" and pieces[-1]["stop_node"] == "MH-2"
    bend = next(r for r in rows if r["why"].startswith("bend"))
    assert (bend["x"], bend["y"]) == pytest.approx((70.0, 0.0))
    assert bend["ground"] == pytest.approx(80.0 - 0.95 * 70 / 95)                # interpolated along the sewer
    assert "interpolated along the sewer" in out["nodes"][bend["label"]]["gl_source"]


def test_a_trunk_sewer_not_split_for_the_spacing_before_its_design():
    crit = criteria.load_criteria()
    crit["sewer"].setdefault("trunk_conduits", {})["value"] = ["CO-1"]
    net = {"nodes": {"A": {"xy": (0.0, 0.0), "ground": 80.0}, "B": {"xy": (200.0, 0.0), "ground": 79.0}},
           "conduits": [{"label": "CO-1", "start_node": "A", "stop_node": "B", "length_m": 200.0,
                         "vertices": [[0.0, 0.0], [200.0, 0.0]]}], "outfalls": ["B"]}
    out, rows = spacing.presplit(net, crit)
    assert rows == [] and [k["label"] for k in out["conduits"]] == ["CO-1"]
