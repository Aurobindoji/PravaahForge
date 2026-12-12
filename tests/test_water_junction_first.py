"""Junctions first (water/net/junction_first.py, user request 7-Dec-2026): a drawing made from a PDF - each pipe two
strokes, not broken at its junctions, the sheet at a scale, size labels beside the pipes - made a network from its
junction labels: the junctions are the labels, the pipes the strokes between them, each checked by its pipe label and
written length; the scale from the written lengths; nothing joined by force."""
import pytest

from water.net import junction_first as jf
from water.net.dxf_inspect.reading import seg_len

SCALE = 4.0                          # metres per drawing unit (the sheet is at a scale)
H = 0.6                              # the labels' text height


def stroke(pts, layer="PIPE"):
    pts = [(float(x), float(y), 0.0) for x, y in pts]
    return {"pts": pts, "closed": False, "layer": layer, "handle": "h",
            "len": sum(seg_len(pts[i], pts[i + 1]) for i in range(len(pts) - 1))}


def text(s, x, y, layer):
    return {"text": s, "x": float(x), "y": float(y), "h": H, "layer": layer, "rot": 0.0}


def drawing(extra_pipe=False, dup_label=False):
    """A main J-1 (0, 0) - J-2 (40, 0) - J-3 (80, 0) drawn as two long strokes 0.6 apart (not broken at J-2), a branch
    J-2 - J-4 (40, 30) as two strokes; P and L labels beside each pipe, size labels (HD-110) too, GL texts by the
    junctions. extra_pipe: J-3 - J-5 (80, 25) with no labels at all."""
    lines = [stroke([(0, 0), (80, 0)]), stroke([(0, 0.6), (80, 0.6)]),            # the main: two strokes, unbroken
             stroke([(40, 0.6), (40, 30)]), stroke([(40.6, 0.6), (40.6, 30)])]    # the branch
    t = [text("J-1", -1.2, 1.5, "JN"), text("J-2", 41.5, 1.8, "JN"), text("J-3", 81.0, 1.5, "JN"),
         text("J-4", 41.3, 31.0, "JN"),
         text("P-1", 20, 1.8, "PL"), text("L:160M", 20, -1.0, "PL"), text("HD-110", 22, 2.6, "JN"),
         text("P-2" if not dup_label else "P-1", 60, 1.8, "PL"), text("L:160M", 60, -1.0, "PL"),
         text("P-3", 41.8, 15, "PL"), text("L:118M", 39.0, 15, "PL"), text("DI-150", 42.5, 17, "JN")]
    for i, (x, y) in enumerate(((-1.2, 0.6), (41.5, 0.9), (81.0, 0.6), (41.3, 30.1)), 1):
        t.append(text(f"{80 + i * 0.25:.2f}", x, y, "GL"))
    if extra_pipe:
        lines += [stroke([(80, 0.6), (80, 25)]), stroke([(80.6, 0.6), (80.6, 25)])]
        t += [text("J-5", 81.3, 26.0, "JN"), text("81.25", 81.3, 25.1, "GL")]
    # more written lengths, so that the scale is read from enough pipes: a fan of 20 labelled spokes around J-6
    cx, cy = 200.0, 100.0
    t.append(text("J-6", cx + 1.2, cy + 1.2, "JN"))
    for k in range(20):
        import math
        a = 2 * math.pi * k / 20
        ex, ey = cx + 20 * math.cos(a), cy + 20 * math.sin(a)
        lines.append(stroke([(cx, cy), (ex, ey)]))
        t += [text(f"J-{10 + k}", ex + 1.0, ey + 1.0, "JN"),
              text(f"L:{20 * SCALE:.0f}M", (cx + ex) / 2 + 1.0, (cy + ey) / 2 + 1.0, "PL")]
    layers = {n: {"types": {}, "length": 0.0} for n in ("PIPE", "JN", "PL", "GL")}
    return (layers, lines, t, [], []), {"split": None, "scale": None, "labelled": []}


def test_the_junctions_are_the_labels_and_the_pipes_join_them():
    ex = jf.extract(drawing(), ["PIPE"], ["JN"], ["GL"])
    names = {r["Label"] for r in ex["mh_rows"]}
    assert {"J-1", "J-2", "J-3", "J-4", "J-6"} <= names and not any(n.startswith(("HD", "DI")) for n in names)
    pipes = {frozenset((r["From"], r["To"])): r for r in ex["co_rows"]}
    assert set(pipes) >= {frozenset(("J-1", "J-2")), frozenset(("J-2", "J-3")), frozenset(("J-2", "J-4"))}
    assert frozenset(("J-1", "J-3")) not in pipes                     # the unbroken main split at J-2
    assert pipes[frozenset(("J-1", "J-2"))]["Label"] == "P-1" and pipes[frozenset(("J-2", "J-4"))]["Label"] == "P-3"
    # from the written lengths, the slanting spokes measured along their line, not along the flood's steps
    assert ex["scale"] == pytest.approx(SCALE, rel=0.05)
    assert pipes[frozenset(("J-1", "J-2"))]["Length_m"] == 160.0      # the drawing's own length, when it agrees
    j1 = next(r for r in ex["mh_rows"] if r["Label"] == "J-1")
    assert j1["X"] == pytest.approx(0, abs=4.0) and j1["GL"] == pytest.approx(80.25)
    assert sum(1 for r in ex["mh_rows"] if r["GL"] is not None) >= 4


def test_a_pipe_without_a_label_is_kept_and_listed():
    ex = jf.extract(drawing(extra_pipe=True), ["PIPE"], ["JN"], ["GL"])
    pipes = {frozenset((r["From"], r["To"])) for r in ex["co_rows"]}
    assert frozenset(("J-3", "J-5")) in pipes
    chk = [p for p in ex["problems"] if p["Problem"].startswith("joined along the drawing, no pipe label")]
    assert [p["Item"] for p in chk] == ["J-3 - J-5"]


def test_a_pipe_label_written_twice_names_one_pipe():
    ex = jf.extract(drawing(dup_label=True), ["PIPE"], ["JN"], ["GL"])
    labels = [r["Label"] for r in ex["co_rows"]]
    assert labels.count("P-1") == 1 and len(set(labels)) == len(labels)
    assert any("on another pipe too" in p["Detail"] for p in ex["problems"])


def test_no_junction_labels_is_said():
    (layers, lines, t, ins, pts), info = drawing()
    with pytest.raises(ValueError):
        jf.extract(((layers, lines, [x for x in t if not x["text"].startswith("J-")], ins, pts), info),
                   ["PIPE"], ["JN"], ["GL"])
    with pytest.raises(ValueError):
        jf.extract(drawing(), ["NOPE"], ["JN"], ["GL"])


def test_the_page_suggests_labels_first_for_a_split_network():
    """Page polish (12-Dec-2026): the normal preview in many parts, and the drawing writes its labels and lengths ->
    the page suggests the labels-first import; a network in few parts, or a drawing without them, gets no hint."""
    from water.net.netedit.drawing import labels_hint
    t = [text(f"J-{i}", i * 5.0, 0.0, "JN") for i in range(30)] + [text(f"L:{i + 10}M", i * 5.0, 2.0, "PL") for i in range(30)]
    h = labels_hint(t, ["JN"], 12, 200)
    assert h == {"labels": 30, "prefix": "J", "lengths": 30}
    assert labels_hint(t, ["JN"], 2, 200) is None                         # few parts
    assert labels_hint(t[:30], ["JN"], 12, 200) is None                    # no written lengths
