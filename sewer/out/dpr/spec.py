"""A DPR sheet from its spec (BLUEPRINT 7, milestone 4: the DPR writer from the sheets' spec; user 1-Dec-2026: moved
sheet by sheet, every step 0 differences against the workbook before it - tools/dpr_golden.py).

A spec is data (rules/dpr_sheets/<sheet>.json): what is in each cell, its look, the merged ranges, widths, heights.
The writer code keeps only what is calculated (the values of the design, the references to other sheets) and hands it
in as the context; the spec's texts take it by placeholders:

    {"name": "Coverage",
     "sheet": ["Sewer House Connections - Coverage Status of the City", 4],   the app's heading rows 1-2 (title, heading)
     "widths": {"A": 7, "B": 80},
     "header": [4, ["S. No.", "Description"]],                                the bold, boxed header row
     "cells": [["C5", "={PR[hh_census]}", {"fmt": "#,##0"}], ...],
     "repeat": [{"items": "entries", "row": 5, "cells": [["A", "{item[0]}"], ...]}],   a row per item ("{r}": its row)
     "flow": {"row": 4, "ref_sheet": "Project", "items": [...]},              rows one after another (below)
     "box": ["A4:D12"], "box_used": [4, 3], "fill_ranges": [["C5:E5", "blue"]], "fills": {"blue": "5B9BD5"},
     "fmt_ranges": [["C7:{last}{row[total]}", "#,##0.00"]],                  ranges may take placeholders
     "merge": ["A7:C8"], "heights": {"7": 45}}

Placeholders: a text that is a single placeholder ("{item[0]}", "{hc_count}") gives the value itself (a number stays a
number); inside a longer text it is written in. A whole number may be added: "{row[avg]+1}". A literal brace is
doubled ("{{", "}}"). Nothing is evaluated beyond that.

A flow (a sheet whose sections grow with the design - the census years, the zones) writes its items from "row" down,
a cursor r moving on:
    {"cells": [["B", "label"], ["C", "{v[x]}", {"fill": "yellow"}]], "key": "x", "ref": "C"}   one row; "key" keeps
        its row (row[x]) and, with "ref", its cell: at[x] = "$C$7", refs[x] = "<ref_sheet>!$C$7"; "header": [names]
        boxes the row first; "merge": ["B", "I"], "height": 30; "advance": rows to move on (1)
    {"skip": 2}   {"mark": "top"} (row[top] = r)   {"goto": 4} (the cursor to row 4: lists side by side)
    {"each": "census", "cells": [...], "key": "cen", "min": 1}   a row per item of the list (item, n = 1, 2 ...,
        r, p = r - 1); row[cen_first], row[cen_last], refs[cen] = (first, last); at least "min" rows are moved on;
        with "items" in place of "cells" a flow of its own for every item; "as": the item's name (sec, road ...)
"when": "flag" / "!flag" on an item or a cell (a look) - written only when the context's value is (not) true; a cell
whose item lacks the field ("{item[d]}") is not written; "cols": "sc" writes a cell once for every column of the
list (its column "{c}" or "{c[col]}"); a header's names may be one placeholder giving the list. Looks: "fmt" (number format), "fill" (yellow / head / a spec
fill), "font" (bold / big / italic / red), "align" (wrap / center / hcenter), "border" (box) - the builder's own objects
(B.yellow, B.bold ...), so a sheet from a spec looks as the code wrote it.
"""
import copy
import functools
import json
import os
import re
import string

from openpyxl.styles import Alignment, PatternFill

from sewer import DATA_DIR

SPEC_DIR = os.path.join(DATA_DIR, "dpr_sheets")
ONE = re.compile(r"\{([^{}]+)\}")
PLUS = re.compile(r"^(.*?)([+-]\d+)$")
_FMT = string.Formatter()


@functools.lru_cache(maxsize=1 << 14)
def _plus(name):
    """A field's name and what is added to it ("n+1"), worked out once per name (12-Dec-2026: a large DPR's cells
    repeat a few hundred names)."""
    m = PLUS.match(name)
    return (m.group(1), m.group(2)) if m else None


@functools.lru_cache(maxsize=1 << 14)
def _parsed(v):
    """A spec text's parts (string.Formatter.parse) and whether it is one placeholder - once per text."""
    parts = tuple(_FMT.parse(v))
    return bool(ONE.fullmatch(v)) and len(parts) == 1 and not parts[0][0], parts
FILLS = ("yellow", "head")
FONTS = ("bold", "big", "italic", "red")
ALIGNS = ("wrap", "center", "hcenter")


class Missing(Exception):
    """A field an item does not have: its cell is not written."""


def load(name):
    """The spec of a sheet (its file name: the sheet's name, lower case, spaces and '&' as _)."""
    with open(os.path.join(SPEC_DIR, file_name(name)), encoding="utf-8") as fh:
        return json.load(fh)


def file_name(name):
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_") + ".json"


def _field(name, ctx):
    m = _plus(name)
    base, add = (m[0], int(m[1])) if m else (name, 0)
    try:
        v = _FMT.get_field(base, (), ctx)[0]
    except (KeyError, IndexError):
        if re.match(r"\w+", base).group(0) in ctx.get("_loops", ("item",)):   # a field the item lacks
            raise Missing(base) from None
        raise
    return v + add if add else v


def _shaped(x, conv, fmt, ctx):
    """A placeholder's value as asked: "!t" - the value is itself a spec text (a formula of the code with "{r}"),
    filled here; ":join:+:G{}" - a list joined ("G5+G6+G9"), "0" when empty."""
    if conv == "t":
        x = value(x, ctx)
    if fmt and fmt.startswith("join:"):
        _, sep, pat = fmt.split(":", 2)
        return sep.join(pat.format(v) for v in x) or "0"
    return x if fmt is None else format(x, fmt)


def value(v, ctx):
    """A spec's value with the context's placeholders filled; a text that is one placeholder gives the value itself."""
    if not isinstance(v, str) or "{" not in v:
        return v
    one, parts = _parsed(v)
    if one:
        _, field, fmt, conv = parts[0]
        return _shaped(_field(field, ctx), conv, fmt or None, ctx)
    out = []
    for lit, field, fmt, conv in parts:
        out.append(lit)
        if field is not None:
            out.append(str(_shaped(_field(field, ctx), conv, fmt or "", ctx)))
    return "".join(out)


def _when(w, ctx):
    if not w:
        return True
    neg = w.startswith("!")
    try:
        ok = bool(_field(w[1:] if neg else w, ctx))
    except Missing:
        ok = False
    return ok != neg


def _style(B, c, st, fills):
    """The looks of a cell. The same looks on a cell of the same style give the same style every time: worked out once
    per workbook (openpyxl hashes every style object at each setting - 4-Dec-2026: half of a large DPR's time) and
    copied after; the first time goes the usual way, so the workbook's style lists are made in the same order."""
    if not st:
        return
    wb = getattr(getattr(c, "parent", None), "parent", None)
    memo = wb.__dict__.setdefault("_pf_looks", {}) if wb is not None else None
    if memo is None:
        _style1(B, c, st, fills)
        return
    key = (id(B), id(fills), None if c._style is None else tuple(c._style), tuple(st.items()))
    got = memo.get(key)
    if got is None:
        _style1(B, c, st, fills)
        memo[key] = (copy.copy(c._style), B, fills)     # B, fills kept: their ids stay theirs while the memo lives
    else:
        c._style = copy.copy(got[0])


def _style1(B, c, st, fills):
    for k, x in (st or {}).items():
        if k == "fmt":
            c.number_format = x
        elif k == "fill":
            if x in FILLS:
                c.fill = getattr(B, x)
            elif x in fills:
                c.fill = fills[x]
            else:
                raise ValueError(f"spec: fill '{x}'")
        elif k == "font":
            if x not in FONTS:
                raise ValueError(f"spec: font '{x}'")
            c.font = getattr(B, x)
        elif k == "align":
            if x in ALIGNS:
                c.alignment = getattr(B, x)
            elif "align:" + x in fills:               # a spec's own alignment ("aligns": {"nowrap": {...}})
                c.alignment = fills["align:" + x]
            else:
                raise ValueError(f"spec: align '{x}'")
        elif k == "border":
            if x != "box":
                raise ValueError(f"spec: border '{x}'")
            c.border = B.box
        elif k not in ("when", "cols"):
            raise ValueError(f"spec: look '{k}'")


def _put(B, ws, ref, v, st, ctx, fills):
    if st and st.get("cols"):                     # the cell once for every column of a list (c: the column / its item)
        rest = {k: y for k, y in st.items() if k != "cols"}
        for c in _field(st["cols"], ctx):
            _put(B, ws, ref, v, rest, dict(ctx, c=c), fills)
        return
    if st and not _when(st.get("when"), ctx):
        return
    if "{" in ref:
        ref = value(ref, ctx)
    try:
        x = value(v, ctx)
    except Missing:
        return
    looks = {k: y for k, y in (st or {}).items() if k != "when"}
    if x is None and not looks:
        return
    c = ws[ref]
    if x is not None:
        c.value = x
    _style(B, c, looks, fills)


def _row(B, ws, cells, r, ctx, fills):
    for cell in cells or []:
        _put(B, ws, f"{cell[0]}{r}", cell[1], cell[2] if len(cell) > 2 else None, ctx, fills)


def _items(B, ws, items, r, ctx, fills, sheet):
    """A flow's items from row r on (an "each" with its own "items" runs them for every item: a flow in a flow);
    returns the row after them."""
    rows, at, refs = ctx["row"], ctx["at"], ctx["refs"]
    for it in items:
        if not _when(it.get("when"), ctx):
            continue
        if "skip" in it:
            r += it["skip"]
            continue
        if "mark" in it:
            rows[it["mark"]] = r
            continue
        if "goto" in it:                            # the cursor back to a row (lists side by side, from one row)
            r = it["goto"]
            continue
        if "each" in it:
            first, alias = r, it.get("as", "item")
            loops = tuple(ctx.get("_loops", ("item",))) + (alias,)
            for i, item in enumerate(_field(it["each"], ctx)):
                one = dict(ctx, i=i, n=i + 1, r=r, p=r - 1, _loops=loops, **{alias: item, alias + "_n": i + 1})
                if isinstance(item, dict):           # an item names its row ("_key") / joins a list ("_amount")
                    if item.get("_key"):
                        rows[item["_key"]] = r
                    if item.get("_amount"):
                        ctx.setdefault("lists", {}).setdefault(item["_amount"], []).append(r)
                if "items" in it:
                    r = _items(B, ws, it["items"], r, one, fills, sheet)
                else:
                    _row(B, ws, it["cells"], r, one, fills)
                    r += 1
            if it.get("key"):
                k = it["key"]
                rows[k + "_first"], rows[k + "_last"], refs[k] = first, r - 1, (first, r - 1)
            r = max(r, first + it.get("min", 0))
            continue
        one = dict(ctx, r=r, p=r - 1)
        if it.get("key"):
            k = value(it["key"], one)                   # a key may take the item's name: "count_{sec[tag]}"
            rows[k] = r
            if it.get("ref"):
                at[k] = f"${it['ref']}${r}"
                refs[k] = f"{sheet}!${it['ref']}${r}"
        if it.get("header") is not None:
            B.header(ws, r, [value(x, one) for x in it["header"]])
        _row(B, ws, it.get("cells"), r, one, fills)
        if it.get("merge"):
            ws.merge_cells(f"{it['merge'][0]}{r}:{it['merge'][1]}{r}")
        if it.get("height"):
            ws.row_dimensions[r].height = it["height"]
        r += it.get("advance", 1)
    return r


def _flow(B, ws, fl, ctx, fills):
    ctx.setdefault("row", {}), ctx.setdefault("at", {}), ctx.setdefault("refs", {})
    ctx["end"] = _items(B, ws, fl["items"], fl["row"], ctx, fills, fl.get("ref_sheet") or ws.title)


def write(B, spec, ctx=None):
    """The sheet of spec in B.wb (the builder of workbook.write_dpr); returns it. A flow leaves in ctx its rows
    (ctx["row"]), its cells (ctx["at"], ctx["refs"]) and the row after it (ctx["end"])."""
    ctx = {} if ctx is None else ctx
    fills = {k: PatternFill("solid", fgColor=v) for k, v in (spec.get("fills") or {}).items()}
    fills.update({"align:" + k: Alignment(**v) for k, v in (spec.get("aligns") or {}).items()})
    name = value(spec["name"], ctx)                 # a sheet per station: "EM TS {tag}"
    if spec.get("sheet"):
        heading, ncols = spec["sheet"]
        ws = B.sheet(name, value(heading, ctx), value(ncols, ctx))
    else:
        ws = B.wb.create_sheet(name)
    for col, w in (value(spec.get("widths") or {}, ctx)).items():     # a placeholder: widths from the context
        ws.column_dimensions[col].width = w
    if spec.get("header"):
        names = spec["header"][1]
        B.header(ws, spec["header"][0], value(names, ctx) if isinstance(names, str) else [value(x, ctx) for x in names])
    for cell in spec.get("cells") or []:
        _put(B, ws, cell[0], cell[1], cell[2] if len(cell) > 2 else None, ctx, fills)
    for rep in spec.get("repeat") or []:
        for i, item in enumerate(_field(rep["items"], ctx)):
            r = rep["row"] + i
            _row(B, ws, rep["cells"], r, dict(ctx, item=item, i=i, n=i + 1, r=r, p=r - 1), fills)
    if spec.get("flow"):
        _flow(B, ws, spec["flow"], ctx, fills)
    for fr in spec.get("fmt_ranges") or []:         # a number format over a range ("C7:{last}{row[total]}"),
        for row in ws[value(fr[0], ctx)]:            # "used": only its cells with a value
            for c in row:
                if len(fr) < 3 or c.value is not None:
                    c.number_format = fr[1]
    for rng, f in spec.get("fill_ranges") or []:
        for row in ws[value(rng, ctx)]:
            for c in row:
                _style(B, c, {"fill": f}, fills)
    for rng in spec.get("box") or []:
        for row in ws[value(rng, ctx)]:
            for c in row:
                c.border = B.box
    if spec.get("box_used"):                       # every cell used (a value, or yellow) of the rows down to the end
        top, ncols = spec["box_used"]
        for row in ws.iter_rows(min_row=top, max_row=ctx["end"], max_col=ncols):
            for c in row:
                if c.value is not None or c.fill == B.yellow:
                    c.border = B.box
    if spec.get("box_table"):                      # every cell from this row to the sheet's last row and column
        for row in ws.iter_rows(min_row=spec["box_table"], max_row=ws.max_row, max_col=ws.max_column):
            for c in row:
                c.border = B.box
    for rng in spec.get("merge") or []:
        ws.merge_cells(value(rng, ctx))
    for r, h in (spec.get("heights") or {}).items():
        ws.row_dimensions[int(r)].height = h
    if spec.get("freeze"):
        ws.freeze_panes = spec["freeze"]
    return ws


def patch(B, ws, sp, ctx):
    """A sheet copied from a template, changed by its spec part (a "template" spec: {"sheets": [{"from", "to",
    "cells", "clear", "replace"}]}): "cells" as a sheet's (the column / row may be placeholders), "clear": cells whose
    value goes (the template's checks), "replace": [range, [[old, new], ...]] in the texts of the range."""
    for cell in sp.get("cells") or []:
        _put(B, ws, cell[0], cell[1], cell[2] if len(cell) > 2 else None, ctx, {})
    for rng in sp.get("clear") or []:
        rng = value(rng, ctx)
        for row in (ws[rng] if ":" in rng else ((ws[rng],),)):
            for c in row:
                c.value = None
    for rng, pairs in sp.get("replace") or []:
        for row in ws[value(rng, ctx)]:
            for c in row:
                v = c.value
                if isinstance(v, str):
                    for old, new in pairs:
                        v = v.replace(old, str(value(new, ctx)))
                    c.value = v


def into(B, ws, sp, ctx, row):
    """A spec's flow written into a sheet already there, from row (the signatures below a Form J); returns the row
    after it."""
    _flow(B, ws, dict(sp["flow"], row=row), ctx, {})
    return ctx["end"]
