"""Sewer DPR workbook (Excel) in the format of the Riverside Zone Sewerage Scheme estimate of U.P. Jal Nigam (City Council
Springfield; sample hydraulic_design_data_sheet_sample\\Copy of Riverside SewerEstimate.xlsx) - user request 22-Oct-2026: the DPR
as Excel sheets, in that format with live formulas.

    dpr.write_dpr(out, path, title="...", inp=inp, stations=[{"outfall", "dist"}])   # out = pipeline.run result

Each sheet is computed from the one before it by Excel formulas, as in the sample:
    HY DESIGN STATEMENT_<k>  one per zone (outfall): every sewer between two manholes of the design
    Qty <k>                  quantities of each sewer: excavation by 1.5 m slice, road cutting, timbering, bedding
    Manholes                 every manhole with its depth, class (unit estimate) and extra depth
    Abstract                 (the sample's 'Sheet1') the totals of all zones
    BOQ                      the items, their rates and where each rate comes from (column 'Rate from')
    sor                      SOR 2025-26 (data/sor_2025_26.json), for reference and the items not in sewer_sor_rates.json
    Abstract comprehensive, ABS civil, Form j civil, Form j compre
    + dpr_more.py: Population, house connections (hcc2, hcc3, house connection, Table 160), per pumping station the
      Riverside SPS / rising main sheets, E&M SPS, O&M for 5 years, ECONOMICS and its statements
Rates (user, 22-Oct-2026: they were finalised already): those of data/sewer_sor_rates.json and the pipe catalog, as they
are. data/dpr_sewer.json holds the quantity rules and only the rates that file does not have (Riverside values - yellow,
to be confirmed). Yellow cells are inputs the user may change in Excel; the totals follow.
"""
import json
import math
import os

from sewer import DATA_DIR
from sewer.out.dpr import format as dpr_format
from sewer.out.dpr import front
from sewer.out.dpr import more
from sewer.out.dpr import spec

SETTINGS_FILE = os.path.join(DATA_DIR, "dpr_sewer.json")
SOR_FILE = os.path.join(DATA_DIR, "sor_2025_26.json")
RATES_FILE = os.path.join(DATA_DIR, "sewer_sor_rates.json")
BANDS = ["0-1.5 M", "1.5-3.0 M", "3.0-4.5 M", "4.5-6.0 M", "6.0-7.5 M", "7.5-9.0 M", "9.0-10.5 M", "10.5-12.0 M"]
FIRST = 6                       # first data row of the HY DESIGN / Qty sheets (rows 1-5: title and headers)


def _load(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def settings():
    """dpr_sewer.json as {key: value}."""
    return {k: v["value"] for k, v in _load(SETTINGS_FILE).items() if isinstance(v, dict) and "value" in v}


def nominal_mm(d):
    from sewer.engine.quantities import nominal_mm as nom
    return nom(d)


def _order(res):
    """Conduit labels upstream first (each sewer after every sewer that flows into it)."""
    inc = {}
    for lab, d in res.items():
        inc.setdefault(d["to"], []).append(lab)
    seen, order = set(), []
    for lab in res:
        stack = [(lab, False)]
        while stack:
            x, done = stack.pop()
            if done:
                if x not in seen:
                    seen.add(x)
                    order.append(x)
                continue
            if x in seen:
                continue
            stack.append((x, True))
            stack.extend((y, False) for y in inc.get(res[x]["from"], []) if y not in seen)
    return order


def zones_of(res):
    """{conduit: outfall it drains to} - one zone per outfall, as the sample's Zone 1 / Zone 2 / Zone IPS."""
    nxt = {d["from"]: lab for lab, d in res.items()}
    out = {}
    for lab in res:
        path, x = [], lab
        while x is not None and x not in out:
            path.append(x)
            x = nxt.get(res[x]["to"])
        end = out[x] if x is not None else res[path[-1]]["to"]
        for p in path:
            out[p] = end
    return out


def contributory_population(res, pop):
    """{conduit: persons upstream of it, its own upstream manhole included}."""
    inflow, out = {}, {}
    for lab in _order(res):
        d = res[lab]
        out[lab] = (pop or {}).get(d["from"], 0.0) + inflow.get(d["from"], 0.0)
        inflow[d["to"]] = inflow.get(d["to"], 0.0) + out[lab]
    return out


def full_flow_lpd(D_mm, slope, n):
    """Manning full-bore capacity of a circular sewer, L/day (CPHEEO eq. 3.16 p3-27)."""
    if not D_mm or not slope or slope <= 0 or not n:
        return None
    D = D_mm / 1000.0
    return (1.0 / n) * (math.pi * D * D / 4.0) * (D / 4.0) ** (2.0 / 3.0) * math.sqrt(slope) * 86400000.0


def design_rows(out):
    """Every sewer between two manholes of the design (the pieces the new manholes cut a designed conduit into, as in the
    plan DXF): label, from, to, GL and invert at both ends, length, zone, population and the designed conduit d."""
    res, made = out["res"], out.get("made") or {}
    gl = dict(out.get("ground") or {})
    gl.update({m["label"]: m.get("ground") for m in out.get("new_mh") or []})
    zone, pop = zones_of(res), contributory_population(res, out.get("pop"))
    rows = []
    for lab in _order(res):
        d = res[lab]
        pieces = made.get(lab) or []
        if len(pieces) >= 2:
            for p in (pieces[::-1] if d["rev"] else pieces):
                a, b, up, dn = ((p["stop"], p["start"], p["dn"], p["up"]) if d["rev"]
                                else (p["start"], p["stop"], p["up"], p["dn"]))
                rows.append({"label": p["label"], "from": a, "to": b, "g_up": gl.get(a), "g_dn": gl.get(b), "up": up,
                             "dn": dn, "length": p["length"], "zone": zone[lab], "pop": pop[lab], "d": d})
        else:
            rows.append({"label": lab, "from": d["from"], "to": d["to"], "g_up": d["g_up"], "g_dn": d["g_dn"],
                         "up": d["up"], "dn": d["dn"], "length": d["length"], "zone": zone[lab], "pop": pop[lab], "d": d})
    return rows


def manhole_rows(out):
    """Every manhole of the design: label, zone, GL, invert (the new manholes planned on the trunk sewers too)."""
    res = out["res"]
    zone = zones_of(res)
    nxt = {d["from"]: lab for lab, d in res.items()}
    rows = []
    for n, i in out["node_info"].items():
        z = zone[nxt[n]] if n in nxt else n
        rows.append({"label": n, "zone": z, "gl": i.get("ground"), "invert": i.get("invert")})
    for m in out.get("new_mh") or []:
        if m.get("conduit") in zone:
            rows.append({"label": m["label"], "zone": zone[m["conduit"]], "gl": m.get("ground"), "invert": m.get("invert")})
    return rows


def _natural(s):
    import re
    return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", str(s))]


def index_entries(names):
    """(number, description, sheet) of the DPR's sheets, for sheet Index."""
    desc = {"Project": "Project data (texts and inputs used on every sheet)", "Coverage": "Coverage status of the city",
            "Certificate": "Certificate", "Index": "Index", "Form j compre": "Form 'J' comprehensive (with centage)",
            "Form j civil": "Form 'J' (civil works)", "Abstract comprehensive": "General abstract of cost (comprehensive)",
            "ABS civil": "General abstract of cost (civil works)", "ABS (O&M)": "Abstract of 5 years O&M cost",
            "Sewer Lines and RM": "O&M of the civil works", "5 yr O&M": "O&M of the pumping stations for 5 years",
            "SPS O&M": "Annual O&M expenditure of the pumping stations", "ECONOMICS": "Abstract of economics",
            "INCOME": "Statement of annual income", "RECURRING EXP": "Annual recurring expenditure on maintenance",
            "REPAIR WORKS": "Annual expenditure on repair of works",
            "A.R. EXP ON M. STAFF": "Annual recurring expenditure on maintenance staff", "BREAKUP OF COST": "Break up of cost",
            "Bar Chart": "Project implementation schedule", "Tech": "Technical statement",
            "Population": "Population and households", "BOQ": "Estimate of the sewer network",
            "Abstract": "Abstract of quantities", "Manholes": "Detail of manholes", "hcc2": "Number of house connections",
            "hcc3": "Estimate of sewer house connections", "house connection": "Reinstatement of road (house connections)",
            "Table 160": "Cost of house connections", "E&M SPS": "E&M works of the pumping stations",
            "HT": "Unit estimate of HT panel room", "LT": "Unit estimate of LT panel room",
            "Plinth Area Rate": "Plinth area rate", "sor": "Schedule of rates 2025-26"}
    pre = [("HY DESIGN STATEMENT_", "Hydraulic design statement, zone "), ("Qty ", "Quantities, zone "),
           ("DESIGN DATA ", "Design data of "), ("INLET CHAMBER ", "Inlet chamber of "), ("WET WELL ", "Wet well of "),
           ("SCREEN CHANNEL ", "Screen channel of "), ("SCREEN ", "Screen of "),
           ("BOQ R.MAIN ", "Estimate of the rising main of "), ("BOQ ", "Estimate of "),
           ("RM ", "Design of the rising main of ")]
    out = []
    for i, n in enumerate(names, 1):
        d = desc.get(n)
        if d is None:
            d = next((new + n[len(old):] for old, new in pre if n.startswith(old)), n)
        out.append((i, d, n))
    return out


def _book(out, title, inp):
    """The empty workbook of a pipeline.run result and what every sheet of it is made with: the settings and rates
    read, the design rows, the styles, sheet() and header()."""
    from types import SimpleNamespace

    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter as col

    S = settings()
    sor = _load(SOR_FILE)
    rates = _load(RATES_FILE)
    inp = inp or {}
    title_text = title or "SEWERAGE SCHEME"
    title = "=Project!$C$4"                                # every sheet takes the scheme's name from sheet Project
    f_pop = inp.get("forecast") if inp else None
    y0 = int((f_pop or {}).get("base_year") or (inp or {}).get("base_year") or 2027)
    R = out["rules"]
    rows = design_rows(out)
    mhs = manhole_rows(out)
    zone_names = sorted({r["zone"] for r in rows}, key=_natural)
    sor_codes = {it[0] for it in sor["items"] if it[0] and isinstance(it[3], (int, float))}
    sor_desc = {it[0]: it[1] for it in sor["items"] if it[0]}

    bold, head = Font(bold=True), PatternFill("solid", fgColor="D9E1F2")
    yellow = PatternFill("solid", fgColor="FFF2CC")
    thin = Side(style="thin", color="999999")
    box = Border(left=thin, right=thin, top=thin, bottom=thin)
    wrap = Alignment(wrap_text=True, vertical="top")
    center = Alignment(horizontal="center", vertical="center", wrap_text=True)
    wb = Workbook()
    wb.remove(wb.active)

    def sheet(name, heading, ncols):
        ws = wb.create_sheet(name)
        ws.cell(1, 1, title).font = Font(bold=True, size=12)
        ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=ncols)
        ws.cell(2, 1, heading).font = bold
        ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=ncols)
        for r in (1, 2):
            ws.cell(r, 1).alignment = Alignment(horizontal="center")
        return ws

    def header(ws, r, names, widths=None):
        for c, h in enumerate(names, 1):
            x = ws.cell(r, c, h)
            x.font, x.fill, x.alignment, x.border = bold, head, center, box
        for c, w in enumerate(widths or [], 1):
            if w:
                ws.column_dimensions[col(c)].width = w

    return SimpleNamespace(out=out, wb=wb, S=S, sor=sor, rates=rates, inp=inp, title=title, title_text=title_text,
                           f_pop=f_pop, y0=y0, R=R, rows=rows, mhs=mhs, zone_names=zone_names, sor_codes=sor_codes,
                           sor_desc=sor_desc, bold=bold, head=head, yellow=yellow, box=box, wrap=wrap, center=center,
                           big=Font(bold=True, size=12), italic=Font(italic=True), red=Font(italic=True, color="C00000"),
                           hcenter=Alignment(horizontal="center"),
                           sheet=sheet, header=header, col=col, tr=S["trench"], tb=S["timbering"], bd=S["bedding"],
                           dias=sorted({nominal_mm(rw["d"]) for rw in rows}), classes=S["manholes"])


def _zone_sheets(X):
    """HY DESIGN STATEMENT and Qty, one pair per zone (specs rules/dpr_sheets/hy_design_statement.json, qty.json) ->
    X.zone_sheets = [(zone, HY sheet, Qty sheet, last data row, total row, {dia: laying row}, bedding row)]."""
    R, inp, tr = X.R, X.inp, X.tr
    zone_sheets = X.zone_sheets = []
    for k, z in enumerate(X.zone_names, 1):
        zr = [r for r in X.rows if r["zone"] == z]
        pz = max((r["pop"] for r in zr), default=0.0)
        rows = []
        for r in zr:
            d = r["d"]
            cap = full_flow_lpd(d["D"], d["slope"], d["n"])
            q = (d["q"] or 0.0) * 86400.0
            vals = [r["label"], r["from"], r["to"], r["g_up"], r["g_dn"], r["up"], r["dn"], None, r["length"],
                    d["D"], nominal_mm(d), d["size"].get("material"), d["n"],
                    round(1 / d["slope"]) if d["slope"] else None, round(r["pop"]), round(q, 2),
                    round(cap, 2) if cap else None, None,
                    round(d["dd"] * 100, 1) if d.get("dd") is not None else None,
                    round(d["v"], 2) if d.get("v") is not None else None, None, None, None,
                    "; ".join(d.get("flags") or [])]
            rows.append([round(v, 3) if isinstance(v, float) and c not in (16, 17) else v for c, v in enumerate(vals, 1)])
        note = (f"Contributory population at the outfall (design year): {pz:,.0f} persons;  sewage "
                f"{inp.get('sewage_lpcd', '')} LPCD (CPHEEO 3.4.1 p3-3);  peak factor by contributory population "
                f"(CPHEEO Table 3.2 p3-3);  Manning n by pipe material;  max depth of flow {R.ddmax:g} D;  "
                f"Q = (1/n) A R^(2/3) S^(1/2) (CPHEEO 3.15-3.16 p3-27)")
        hy = spec.write(X, spec.load("HY DESIGN STATEMENT"), {"k": k, "zone": z, "note": note, "rows": rows})
        last = FIRST + len(zr) - 1
        ctx = {"k": k, "zone": z, "h": hy.title, "rows": list(range(len(zr))), "last": last, "has_rows": last >= FIRST,
               "dias": X.dias, "tr": tr, "tb": X.tb, "bd": X.bd, "sb": [f"{tr['slice_m'] * b:g}" for b in range(8)],
               "road_type": X.S["road"]["default_type"]}
        qs = spec.write(X, spec.load("Qty"), ctx)
        row = ctx["row"]
        zone_sheets.append((z, hy.title, qs.title, last, row["tot"],
                            {D: row["lay_first"] + i for i, D in enumerate(X.dias)}, row["bed"]))


def _manholes(X):
    """Sheet Manholes (its spec rules/dpr_sheets/manholes.json): every manhole once, its class by depth -> X.mh_last
    (its last data row)."""
    classes = X.classes
    cls = ("".join(f"IF(F{{r}}<={c['upto_m']},{i}," for i, c in enumerate(classes[:-1], 1)) + str(len(classes))
           + ")" * (len(classes) - 1))
    choose = lambda k: "CHOOSE(G{r}," + ",".join(str(c[k]) for c in classes) + ")"       # noqa: E731
    mh_rows = sorted(X.mhs, key=lambda m: (X.zone_names.index(m["zone"]) if m["zone"] in X.zone_names else 99,
                                           _natural(m["label"])))
    r3 = lambda v: round(v, 3) if isinstance(v, float) else v                           # noqa: E731
    ctx = {"classes": len(classes), "cls": cls, "unit": choose("unit_depth_m"), "dia": choose("dia_m"),
           "names": "CHOOSE(G{r}," + ",".join(f'"{c["name"]}"' for c in classes) + ")",
           "lim": ",".join(str(c["upto_m"]) for c in classes),
           "mhs": [[i + 1, m["label"], m["zone"], r3(m["gl"]), r3(m["invert"])] for i, m in enumerate(mh_rows)]}
    spec.write(X, spec.load("Manholes"), ctx)
    X.mh_last = ctx["end"] - 3                         # the flow ends 2 rows below the note's blank row


def _abstract(X):
    """Sheet Abstract (the sample's 'Sheet1', its spec rules/dpr_sheets/abstract.json): the quantities of all zones ->
    X.ref, its cells by what they hold."""
    S, tb, dias, classes, zone_sheets, col = X.S, X.tb, X.dias, X.classes, X.zone_sheets, X.col
    cols = lambda names, s0: [{"col": col(4 + j), "name": n, "src": col(s0 + j)} for j, n in enumerate(names)]   # noqa: E731
    ctx = {"zones": [{"zone": zs[0], "q": zs[2], "tot": zs[4], "bed": zs[6]} for zs in zone_sheets],
           "exc_cols": cols(BANDS, 9), "bed_cols": cols(BANDS, 9), "road_cols": cols(S["road"]["types"], 19),
           "timb_cols": cols([f"Open 0-{tb['open_upto_m']:g} M", "Close 3.0-6.0 M", "Close 6.0 M +"], 22),
           "lay_head": cols(BANDS + ["Total length (m)", "Pipe volume (cum)"], 4),
           "dias": [{"d": D, "f": ["=" + ("+".join(f"'{zs[2]}'!{col(9 + j)}{zs[5][D]}" for zs in zone_sheets) or "0")
                                   for j in range(8)]} for D in dias],
           "classes": classes, "mh_last": X.mh_last}
    spec.write(X, spec.load("Abstract"), ctx)
    row = ctx["row"]
    ref = X.ref = {k: [f"Abstract!{c['col']}{row[k]}" for c in ctx[k + "_cols"]] for k in ("exc", "timb", "bed", "road")}
    ref["lay"] = {(D, j): f"Abstract!{col(4 + j)}{row['lay_first'] + i}" for i, D in enumerate(dias) for j in range(8)}
    ref["len"] = {D: f"Abstract!L{row['lay_first'] + i}" for i, D in enumerate(dias)}
    ref["len_total"], ref["pipe_vol"] = f"Abstract!L{row['len_total']}", f"Abstract!M{row['len_total']}"
    ref["mh_n"] = [f"Abstract!D{row['mh_first'] + i}" for i in range(len(classes))]
    ref["mh_extra"] = [f"Abstract!E{row['mh_first'] + i}" for i in range(len(classes))]
    ref["mh_vol"] = f"Abstract!F{row['mh_tot']}"


def _boq(X):
    """Sheet BOQ, the estimate of the sewer network (its spec rules/dpr_sheets/boq.json) -> X.boq_total (its total's
    cell) and X.boq (its rates' cells the other sheets use)."""
    out, S, sor, rates, rows, dias, classes, ref = X.out, X.S, X.sor, X.rates, X.rows, X.dias, X.classes, X.ref
    sor_codes, sor_desc, tb, bd = X.sor_codes, X.sor_desc, X.tb, X.bd
    # rates: the finalised ones of sewer_sor_rates.json and the pipe catalog; an SOR item not there from sheet 'sor';
    # the rest (Riverside DPR unit estimates / rate analyses) in yellow, named in column H - to be confirmed
    JSON, SORX = "sewer_sor_rates.json", "SOR 2025-26 (sheet sor) - not in sewer_sor_rates.json"
    LAH = "Riverside DPR - NOT in sewer_sor_rates.json, confirm"
    CAT = f"sewer_catalog.json ({out['catalog'][0]})"
    lines, sno = [], [0]

    def title_row(text, number=True):
        t = {"title": True, "text": text}
        if number:
            sno[0] += 1
            t["sno"] = sno[0]
        lines.append(t)

    def item(ref_, text, unit, qty, rate, source, qty_input=False, key=None):
        """One priced line. rate None and ref_ an SOR code -> VLOOKUP in sheet 'sor'. A rate that is not from
        sewer_sor_rates.json / the pipe catalog is yellow (to be confirmed)."""
        if rate is None and ref_ in sor_codes:
            rate = f"=VLOOKUP(B{{r}},sor!$A$4:$D${3 + len(sor['items'])},4,FALSE)"
        rate_in = rate is None or source not in (JSON, CAT)
        line = {"line": True, "code": int(ref_) if str(ref_).isdigit() else ref_, "text": text, "unit": unit,
                "qty": qty, "rate": rate if rate is not None else 0, "src": source if rate is not None else "NO RATE",
                "qty_in" if qty_input else "qty_plain": True, "rate_in" if rate_in else "rate_plain": True,
                "_amount": "amounts"}
        if key:
            line["_key"] = key
        lines.append(line)

    ex = rates["excavation_ordinary_soil"]
    title_row(ex.get("desc") or "Excavation below G.L. for laying sewer and manholes")
    for j in range(8):
        item(ex["codes"][j], BANDS[j].replace(" M", " m"), "cum", f"={ref['exc'][j]}", ex["rates"][j], JSON)
    tc, to = rates["timbering_close"], rates["timbering_open"]
    title_row("Close timbering in trenches (SOR 3033-3034), the part of the trench deeper than 3.0 m")
    item(tc["codes"][1], "3.00 to 6.00 m", "sqm", f"={ref['timb'][1]}", tc["rates"][1], JSON)
    item(tc["codes"][2], "6.00 to 9.00 m (and deeper)", "sqm", f"={ref['timb'][2]}", tc["rates"][2], JSON)
    title_row(f"Close timbering left in the trench (unused timbering), {tb['unused_close_share'] * 100:g} % of the close "
              f"timbering")
    item("3036", "3.00 to 6.00 m", "sqm", f"={ref['timb'][1]}*{tb['unused_close_share']}", None, SORX)
    item("3037", "6.00 to 9.00 m (and deeper)", "sqm", f"={ref['timb'][2]}*{tb['unused_close_share']}", None, SORX)
    title_row(sor_desc.get(to["codes"][0], "Open timbering in trenches"))
    item(to["codes"][0], f"0.00 to {tb['open_upto_m']:.2f} m (trench deeper than {tb['min_depth_m']:g} m)", "sqm",
         f"={ref['timb'][0]}", to["rates"][0], JSON)
    title_row(f"Supply of sewer pipes ({out['catalog'][0]}) - rate of the design catalog")
    rate_of = {}
    for rw in rows:
        rate_of.setdefault(nominal_mm(rw["d"]), (rw["d"]["size"].get("rate_rs_per_m"), rw["d"]["size"].get("material")))
    for D in dias:
        rt, mat = rate_of[D]
        item("Catalog", f"{D} mm {mat or ''}".strip(), "m", f"={ref['len'][D]}", rt, CAT)
    laying = rates["laying_rcc_np3"]["by_nominal_mm"]
    title_row("Carting, lowering, laying and jointing R.C.C. NP3 pipes and specials from store to the work, true to "
              "alignment and gradient, by depth below G.L. (SOR 3196-3214)")
    for D in dias:
        lay = laying.get(str(D)) or {}
        codes, lrates = lay.get("codes") or [], lay.get("rates") or []
        main = codes[0].split(".")[0] if codes else ""
        title_row(sor_desc.get(main, f"{D} mm dia pipe"), number=False)
        for j in range(8):
            ok = j < len(codes)
            item(codes[j] if ok else "", BANDS[j].replace(" M", " m"), "m", f"={ref['lay'][(D, j)]}",
                 lrates[j] if ok else None, JSON)
    gb = rates["granular_bedding"]
    title_row((gb.get("desc") or "Bedding for sewer line") +
              f" (width D + {bd['width_small_add_m']} m below {bd['large_from_mm']} mm, else {bd['width_large_factor']} D;"
              f" thickness {bd['thick_factor']} D + {bd['thick_add_mm']} mm)")
    for j in range(8):
        item(gb["codes"][j], BANDS[j].replace(" M", " m"), "cum", f"={ref['bed'][j]}", gb["rates"][j], JSON)
    title_row("Construction of circular type brick masonry manhole (with extra heavy SFRC cover and frame), complete - "
              "unit estimate")
    for i, c in enumerate(classes):
        item("Unit Estimate", c["name"], "Nos.", f"={ref['mh_n'][i]}", c["rate"], LAH)
    title_row("Extra for every additional depth of 1 m or part thereof (less for a shallower manhole)")
    for i, c in enumerate(classes):
        item("Unit Estimate", c["name"], "m", f"={ref['mh_extra'][i]}", c["extra_rate"], LAH)
    rd = S["road"]
    title_row("Dismantling / cutting of the following type of road for laying sewers")
    for t, name in enumerate(rd["types"]):
        item("Rate Analysis", f"{name} road", "sqm", f"={ref['road'][t]}", rd["cut_rates"][t], LAH, key=f"cut{t}")
    rr = rates["road_reinstatement"]
    title_row("Reinstatement of the following type of road for laying sewers")
    item(rr["BT"]["code"], "Bituminous road", "sqm", f"={ref['road'][0]}", rr["BT"]["rate"], JSON, key="re0")
    item(rr["CC"]["code"], "CC road", "sqm", f"={ref['road'][1]}", rr["CC"]["rate"], JSON, key="re1")
    item("Rate Analysis", "Interlocking tile road", "sqm", f"={ref['road'][2]}", rd["interlocking_reinstate_rate"], LAH,
         key="re2")
    bar = S["barricading"]
    title_row(f"Providing and erecting temporary barricading at site ({bar['share_of_length'] * 100:g} % of the sewer "
              f"length)")
    item("Rate Analysis", "", "m", f"={ref['len_total']}*{bar['share_of_length']}", bar["rate"], LAH)
    title_row("Disposal of surplus earth (volume of the pipes and manholes)")
    item("AOR", "", "cum", f"={ref['pipe_vol']}+{ref['mh_vol']}", S["disposal"]["rate"], LAH, key="disp")
    dw = rates["dewatering"]
    title_row(dw.get("desc") or "Dewatering")
    item(dw["code"], "quantity per project (subsoil water level)", dw.get("unit", "cum"), 0, dw["rate"], JSON,
         qty_input=True)
    for li in S["lump_items"]:
        title_row(li["name"])
        code = li.get("code")
        item(code or li.get("ref", ""), "", li["unit"], li["qty"], None if code else li.get("rate"),
             SORX if code else LAH, qty_input=True)
    ctx = {"lines": lines, "util_sno": sno[0] + 1, "util_share": S["utility_shifting_share"], "lah": LAH}
    spec.write(X, spec.load("BOQ"), ctx)
    row = ctx["row"]
    X.boq_total = f"BOQ!G{row['total']}"
    X.boq = {"bt_cut": f"BOQ!F{row['cut0']}", "cc_cut": f"BOQ!F{row['cut1']}", "il_cut": f"BOQ!F{row['cut2']}",
             "bt_re": f"BOQ!F{row['re0']}", "cc_re": f"BOQ!F{row['re1']}", "il_re": f"BOQ!F{row['re2']}",
             "disposal": f"BOQ!F{row['disp']}"}


def _sor_sheet(X):
    """Sheet sor (its spec rules/dpr_sheets/sor.json): the schedule of rates, for the look-ups of the BOQ."""
    items = [[(int(code) if code.isdigit() else code) or None, desc, unit_ or None, rate]       # numeric codes as numbers
             for code, desc, unit_, rate in X.sor["items"]]
    spec.write(X, spec.load("sor"), {"title": X.sor.get("title") or "SCHEDULE OF RATES", "items": items})


def _abstract_cost(X, ps, hc):
    """Sheets Abstract comprehensive and ABS civil (the sample's rows; specs abstract_comprehensive.json, abs_civil.json)
    -> the cells of the first by what they hold."""
    ref, n_ps = X.ref, len(ps["names"]) if ps else 0
    civil = [("Sewer Network", f'=TEXT({ref["len_total"]}/1000,"0.00")&" Km"', f"={X.boq_total}/100000"),
             ("Sewer house connection", f'=TEXT({hc["count"]},"0")&" Nos"', f"={hc['amount_lakh']}"),
             ("SPS", f"{n_ps} No." if n_ps else "-", ("=(" + "+".join(ps["civil"]) + ")/100000") if ps else 0),
             ("Rising Main", (f'=TEXT({"+".join(f"{more.q(s_)}!D21" for s_ in ps["rm_sheet"])},"0")&" m"' if ps else "-"),
              ("=" + "+".join(ps["rm"])) if ps else 0)]
    em = [(name[:1].upper() + name[1:], cell) for name, cell in (ps or {}).get("em", {}).items()]
    ctx = {"civil": civil, "em": em, "power": f"={ps['power_total']}" if ps else 0,
           "em_title": "E&M Works" + (f" ({', '.join(ps['names'])}: sheet E&M SPS)" if ps else "")}
    spec.write(X, spec.load("Abstract comprehensive"), ctx)
    spec.write(X, spec.load("ABS civil"))
    row = ctx["row"]
    em_cells = [(name, f"'Abstract comprehensive'!D{row['em_first'] + i}")
                for i, name in enumerate((ps or {}).get("em", {}))]
    return {"sewer": "'Abstract comprehensive'!D5", "hc": "'Abstract comprehensive'!D6",
            "sps": "'Abstract comprehensive'!D7", "rm": "'Abstract comprehensive'!D8", "em": em_cells,
            "total_ab": f"'Abstract comprehensive'!D{row['ab']}", "power": f"'Abstract comprehensive'!D{row['pw']}"}


def _form_j_civil(X, PR, omr):
    """Sheet Form j civil (its spec form_j_civil.json): the cost of the civil works with contingency, cess, GST,
    centage and the O&M; the signatures below."""
    fj = X.S["form_j"]
    shares = fj["shares"]
    sc = [X.col(6 + j) for j in range(len(shares))]
    slabs, lo = [], 0
    for upto, pct in fj["centage"]:
        label = (f"Above {lo / 100:g} Cr." if upto is None else
                 (f"{lo / 100:g} Cr. to {upto / 100:g} Cr." if lo else f"Upto {upto / 100:g} Cr."))
        slabs.append(dict({"label": label, "lo": lo, "pct": pct}, **({"upto": upto} if upto is not None else {})))
        lo = upto or lo
    ctx = {"PR": PR, "title": X.title, "fj": fj, "omr": omr, "sc": sc, "last": X.col(5 + len(shares)),
           "head": ["Sl. No.", "Description", "Amount in Lakh", "Rate", "Cost"] + [s_[0] for s_ in shares],
           "shares": [{"col": c, "v": s_[1]} for c, s_ in zip(sc, shares)], "slabs": slabs,
           "cent_col": "G" if len(shares) > 1 else "F"}             # the centage on the State share, as in the sample
    fo = spec.write(X, spec.load("Form j civil"), ctx)
    front.signatures(X, fo, ctx["row"]["grand"] + 2, PR)


def write_dpr(out, path, title="", inp=None, stations=None, previous=None):
    """The DPR workbook of a pipeline.run result at path. stations = the pumping stations of the zoning option
    [{"outfall", "dist" (straight distance to the STP, m, or None)}]; previous = an earlier DPR of the project, whose
    Project sheet texts are kept. Returns path."""
    from types import SimpleNamespace

    from openpyxl.styles import Alignment, Font

    X = _book(out, title, inp)
    wb, inp, f_pop = X.wb, X.inp, X.f_pop
    _zone_sheets(X)
    _manholes(X)
    _abstract(X)
    _boq(X)
    _sor_sheet(X)

    # ------------------------------------------------------------------ the sheets of dpr_more (Riverside estimate)
    B = SimpleNamespace(wb=wb, copied=set(), title=X.title, years=[X.y0, X.y0 + 15, X.y0 + 30], S=X.S, inp=inp, out=out,
                        sheet=X.sheet, header=X.header, col=X.col, bold=X.bold, head=X.head, yellow=X.yellow, box=X.box,
                        wrap=X.wrap, center=X.center, big=Font(bold=True, size=12),
                        italic=Font(italic=True), red=Font(italic=True, color="C00000"),
                        hcenter=Alignment(horizontal="center"), sor_rng=f"sor!$A$4:$D${3 + len(X.sor['items'])}",
                        boq=X.boq)
    PR = front.project(B, f_pop, inp, X.title_text, previous)
    B.PR = PR
    ps = more.pumping_stations(B, more.station_data(out, stations or []))
    T = front.tech(B, PR, f_pop, inp, out, ps, X.ref, X.dias)
    P = more.population(B, T, PR)
    hc = more.house_connections(B, P)
    front.coverage(B, PR, hc["count"])
    front.certificate(B, PR)
    front.bar_chart(B)
    acr = _abstract_cost(X, ps, hc)
    omr = more.om(B, ps, acr)
    fjc = more.form_j_compre(B, acr, omr)
    eco = more.economics(B, P, acr, omr, fjc)
    _form_j_civil(X, PR, omr)

    # sheet order as in the sample: Form J, abstracts, O&M, economics, BOQ, quantities, design statements, SOR
    order = ["Project", "Coverage", "Certificate", "Index", "Form j compre", "Form j civil", "Abstract comprehensive",
             "ABS civil", "ABS (O&M)", "Sewer Lines and RM", "5 yr O&M", "SPS O&M"] + eco + \
        ["Bar Chart", "Tech", "Population", "BOQ", "Abstract", "Manholes"] + \
        [z[2] for z in X.zone_sheets] + [z[1] for z in X.zone_sheets] + \
        ["hcc2", "hcc3", "house connection", "Table 160", "E&M SPS"] + ((ps or {}).get("sheets") or []) + ["sor"]
    front.index(B, index_entries([n for n in order if n in wb.sheetnames or n == "Index"]))
    order = [n for n in order if n in wb.sheetnames]
    wb._sheets = [wb[n] for n in order] + [w for w in wb.worksheets if w.title not in order]
    wb.calculation.fullCalcOnLoad = True
    dpr_format.apply(wb, copied=B.copied)                  # the look of the UPJN estimates, A4 pages
    from sewer.out.dpr import clean as dpr_clean
    dpr_clean.workbook(wb)                                  # no source of a figure named in the DPR (user 22-Nov-2026)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    from sewer.out.dpr.xlsx import save
    save(wb, path)                                          # (no temporary file per sheet)
    return path
