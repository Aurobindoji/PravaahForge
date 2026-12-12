"""Manholes first (sewer/net/junction_first.py, the water module's twin, user request 7-Dec-2026): a drawing made from
a PDF - each sewer two strokes, not broken at its manholes, the sheet at a scale, size labels beside the sewers - made a
network from its manhole labels: the manholes are the labels, the sewers the strokes between them, each checked by its
sewer label and written length; the scale from the written lengths; IL from the IL texts; nothing joined by force."""
import pytest

from sewer.net import junction_first as jf
from sewer.net import repair
from sewer.net.dxf_inspect.reading import seg_len

SCALE = 4.0                          # metres per drawing unit (the sheet is at a scale)
H = 0.6                              # the labels' text height


def stroke(pts, layer="PIPE"):
    pts = [(float(x), float(y), 0.0) for x, y in pts]
    return {"pts": pts, "closed": False, "layer": layer, "handle": "h",
            "len": sum(seg_len(pts[i], pts[i + 1]) for i in range(len(pts) - 1))}


def text(s, x, y, layer):
    return {"text": s, "x": float(x), "y": float(y), "h": H, "layer": layer, "rot": 0.0}


def drawing(extra_pipe=False, dup_label=False):
    """A main MH-1 (0, 0) - MH-2 (40, 0) - MH-3 (80, 0) drawn as two long strokes 0.6 apart (not broken at MH-2), a branch
    MH-2 - MH-4 (40, 30) as two strokes; P and L labels beside each pipe, size labels (HD-110) too, GL texts by the
    junctions. extra_pipe: MH-3 - MH-5 (80, 25) with no labels at all."""
    lines = [stroke([(0, 0), (80, 0)]), stroke([(0, 0.6), (80, 0.6)]),            # the main: two strokes, unbroken
             stroke([(40, 0.6), (40, 30)]), stroke([(40.6, 0.6), (40.6, 30)])]    # the branch
    t = [text("MH-1", -1.2, 1.5, "JN"), text("MH-2", 41.5, 1.8, "JN"), text("MH-3", 81.0, 1.5, "JN"),
         text("MH-4", 41.3, 31.0, "JN"),
         text("CO-1", 20, 1.8, "PL"), text("L:160M", 20, -1.0, "PL"), text("RCC-300", 22, 2.6, "JN"),
         text("CO-2" if not dup_label else "CO-1", 60, 1.8, "PL"), text("L:160M", 60, -1.0, "PL"),
         text("CO-3", 41.8, 15, "PL"), text("L:118M", 39.0, 15, "PL"), text("SW-250", 42.5, 17, "JN")]
    for i, (x, y) in enumerate(((-1.2, 0.6), (41.5, 0.9), (81.0, 0.6), (41.3, 30.1)), 1):
        t.append(text(f"{80 + i * 0.25:.2f}", x, y, "GL"))
        t.append(text(f"IL {78 - i * 0.3:.2f}", x, y - 0.6, "IL"))
    if extra_pipe:
        lines += [stroke([(80, 0.6), (80, 25)]), stroke([(80.6, 0.6), (80.6, 25)])]
        t += [text("MH-5", 81.3, 26.0, "JN"), text("81.25", 81.3, 25.1, "GL")]
    # more written lengths, so that the scale is read from enough sewers: a fan of 20 labelled spokes around MH-6
    cx, cy = 200.0, 100.0
    t.append(text("MH-6", cx + 1.2, cy + 1.2, "JN"))
    for k in range(20):
        import math
        a = 2 * math.pi * k / 20
        ex, ey = cx + 20 * math.cos(a), cy + 20 * math.sin(a)
        lines.append(stroke([(cx, cy), (ex, ey)]))
        t += [text(f"MH-{10 + k}", ex + 1.0, ey + 1.0, "JN"),
              text(f"L:{20 * SCALE:.0f}M", (cx + ex) / 2 + 1.0, (cy + ey) / 2 + 1.0, "PL")]
    layers = {n: {"types": {}, "length": 0.0} for n in ("PIPE", "JN", "PL", "GL", "IL")}
    return (layers, lines, t, [], []), {"split": None, "scale": None, "labelled": []}


def test_the_manholes_are_the_labels_and_the_sewers_join_them():
    ex = jf.extract(drawing(), ["PIPE"], ["JN"], ["GL"])
    names = {r["Label"] for r in ex["mh_rows"]}
    assert {"MH-1", "MH-2", "MH-3", "MH-4", "MH-6"} <= names and not any(n.startswith(("RCC", "SW")) for n in names)
    pipes = {frozenset((r["From"], r["To"])): r for r in ex["co_rows"]}
    assert set(pipes) >= {frozenset(("MH-1", "MH-2")), frozenset(("MH-2", "MH-3")), frozenset(("MH-2", "MH-4"))}
    assert frozenset(("MH-1", "MH-3")) not in pipes                     # the unbroken main split at MH-2
    assert pipes[frozenset(("MH-1", "MH-2"))]["Label"] == "CO-1" and pipes[frozenset(("MH-2", "MH-4"))]["Label"] == "CO-3"
    # from the written lengths, the slanting spokes measured along their line, not along the flood's steps
    assert ex["scale"] == pytest.approx(SCALE, rel=0.05)
    assert pipes[frozenset(("MH-1", "MH-2"))]["Length_m"] == 160.0      # the drawing's own length, when it agrees
    j1 = next(r for r in ex["mh_rows"] if r["Label"] == "MH-1")
    assert j1["X"] == pytest.approx(0, abs=4.0) and j1["GL"] == pytest.approx(80.25)
    assert sum(1 for r in ex["mh_rows"] if r["GL"] is not None) >= 4
    assert "IL" in j1 and j1["IL"] is None                            # no IL layer chosen: none read


def test_the_invert_levels_from_their_layer():
    ex = jf.extract(drawing(), ["PIPE"], ["JN"], ["GL"], il_layers=["IL"])
    il = {r["Label"]: r["IL"] for r in ex["mh_rows"]}
    assert il["MH-1"] == pytest.approx(77.7) and il["MH-4"] == pytest.approx(76.8)
    assert any(s.startswith("IL ") for s in ex["summary"])


def test_a_sewer_without_a_label_is_kept_and_listed():
    ex = jf.extract(drawing(extra_pipe=True), ["PIPE"], ["JN"], ["GL"])
    pipes = {frozenset((r["From"], r["To"])) for r in ex["co_rows"]}
    assert frozenset(("MH-3", "MH-5")) in pipes
    chk = [p for p in ex["problems"] if p["Problem"].startswith("joined along the drawing, no sewer label")]
    assert [p["Item"] for p in chk] == ["MH-3 - MH-5"]
    # the page's problem list (repair.check) knows the kind
    kinds = {i["type"] for i in repair.check({"nodes": {}, "conduits": []}, {"problems": ex["problems"]}, [])}
    assert repair.JF_NOLABEL in kinds


def test_a_sewer_label_written_twice_names_one_sewer():
    ex = jf.extract(drawing(dup_label=True), ["PIPE"], ["JN"], ["GL"])
    labels = [r["Label"] for r in ex["co_rows"]]
    assert labels.count("CO-1") == 1 and len(set(labels)) == len(labels)
    assert any("on another pipe too" in p["Detail"] for p in ex["problems"])


def test_no_manhole_labels_is_said():
    (layers, lines, t, ins, pts), info = drawing()
    with pytest.raises(ValueError):
        jf.extract(((layers, lines, [x for x in t if not x["text"].startswith("MH-")], ins, pts), info),
                   ["PIPE"], ["JN"], ["GL"])
    with pytest.raises(ValueError):
        jf.extract(drawing(), ["NOPE"], ["JN"], ["GL"])


def test_the_page_suggests_labels_first_for_a_split_network():
    """Page polish (12-Dec-2026): the normal preview in many parts, and the drawing writes its labels and lengths ->
    the page suggests the labels-first import; a network in few parts, or a drawing without them, gets no hint."""
    from sewer.net.netedit.drawing import labels_hint
    t = [text(f"MH-{i}", i * 5.0, 0.0, "JN") for i in range(30)] + [text(f"L:{i + 10}M", i * 5.0, 2.0, "PL") for i in range(30)]
    h = labels_hint(t, ["JN"], 12, 200)
    assert h == {"labels": 30, "prefix": "MH", "lengths": 30}
    assert labels_hint(t, ["JN"], 2, 200) is None                         # few parts
    assert labels_hint(t[:30], ["JN"], 12, 200) is None                    # no written lengths
