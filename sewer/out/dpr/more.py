"""The rest of the sewer DPR workbook (dpr.py) as in the Riverside estimate - user, 22-Oct-2026: house connections, the
SPS, the rising main, O&M for 5 years and the economics are all in that estimate; take them from there.

    population(B)            sheet Population: the stages' population and households (Riverside 'Tech ' rows 113-126)
    house_connections(B)     hcc2, hcc3, house connection, Table 160
    pumping_stations(B, st)  per pumping station the Riverside sheets DESIGN DATA SPS, INLET CHAMBER, WET WELL, SCREEN
                             CHANNEL, SCREEN, BOQ SPS, RM SPS, BOQ R.MAIN (data/dpr_sps_template.xlsx - their formulas
                             and layout, with this design's flows, levels and rising main put in) + HT, LT, Plinth Area
                             Rate once; the E&M of each station in the format of the U.P. Jal Nigam E&M estimate R2
                             (dpr_em.py: technical statement, estimate, abstract) and sheet 'E&M SPS' of all
    om(B, ...)               SPS O&M, 5 yr O&M, Sewer Lines and RM, ABS (O&M)
    economics(B)             ECONOMICS, INCOME, RECURRING EXP, REPAIR WORKS, A.R. EXP ON M. STAFF, BREAKUP OF COST
    form_j_compre(B)         Form j compre
B = the workbook context of dpr.write_dpr (wb, title, styles, settings S, out, inp, cells of the BOQ rates, ...).
"""
import os
import re
from copy import copy

from sewer import DATA_DIR
from sewer.out.dpr import em as dpr_em
from sewer.out.dpr import spec
from sewer.engine import rising_main

TEMPLATE = os.path.join(DATA_DIR, "dpr_sps_template.xlsx")
STAGES = ("init", "mid", "ult")
ROADS = ["B.O.E", "C.C Roads", "Bitumin road", "Bitumin road pwd", "Interlocking tiles", "Kaccha Road"]
SHEET_REF = re.compile(r"(?:'((?:[^']|'')+)'|([A-Za-z_][\w\.]*))!")
SOR_LOOKUP = re.compile(r"VLOOKUP\(([^,()]+),sor!\$A\$6:\$D\$1509,4,0\)")


def q(name):
    """A sheet name as written in a formula."""
    return "'" + name.replace("'", "''") + "'"


# ---------------------------------------------------------------------------------------------------------- population
def population(B, T, PR):
    """Population and households of the stages, from the Technical statement (T = dpr_front.tech cells, PR = Project
    cells) - for the house connections and the economics. Its spec: rules/dpr_sheets/population.json."""
    spec.write(B, spec.load("Population"), {"PR": PR, "T": T})
    return {"pop": ["Population!C6", "Population!D6", "Population!E6"],
            "hh": ["Population!C8", "Population!D8", "Population!E8"], "hc": "Population!C9",
            "years": ["Population!C5", "Population!D5", "Population!E5"]}


# ---------------------------------------------------------------------------------------------------- house connections
def house_connections(B, P):
    """Sheets hcc2, hcc3, house connection, Table 160 - their specs in rules/dpr_sheets; here the settings' values."""
    H = B.S["house_connection"]
    shares = H["road_shares"]
    cut = [str(H["boe_cut_rate"]), f"={B.boq['cc_cut']}", f"={B.boq['bt_cut']}", f"={B.boq['bt_cut']}",
           f"={B.boq['il_cut']}", "0"]
    reinst = [str(H["boe_reinstate_rate"]), f"={B.boq['cc_re']}", f"={B.boq['bt_re']}", f"={B.boq['bt_re']}",
              f"={B.boq['il_re']}", "0"]
    c2 = {"P": P, "shares": [list(x) for x in shares]}
    spec.write(B, spec.load("hcc2"), c2)
    first = c2["row"]["sh_first"]
    roads = []
    for i, rn in enumerate(ROADS):                    # an input rate (a number) is yellow; a formula is the BOQ's rate
        roads.append({"label": f"{rn} ({shares[i][1] * 100:g} %)", "share": f"hcc2!$B${first + i}",
                      "cut": cut[i] if cut[i].startswith("=") else float(cut[i]), "cut_in": not cut[i].startswith("="),
                      "re": reinst[i] if reinst[i].startswith("=") else float(reinst[i]),
                      "re_in": not reinst[i].startswith("=")})
    sections = [{"tag": "A", "name": "For sewer connection by 110 mm dia pipe from house to H.C.C.", "cnt": "=hcc2!$D$3",
                 "area": H["area_house_to_hcc_sqm"]},
                {"tag": "B", "name": "For construction of H.C.C.", "cnt": f"=hcc2!$D$3/{H['connections_per_hcc']}",
                 "area": H["area_hcc_sqm"]},
                {"tag": "C", "name": "For sewer line from H.C.C. to M.H.", "cnt": None, "area": H["area_hcc_to_mh_sqm"]}]
    c3 = {"H": H, "interceptor_pct": H["interceptor_share"] * 100, "sections": sections, "roads": roads}
    spec.write(B, spec.load("hcc3"), c3)
    hcc3_total = f"hcc3!I{c3['row']['tot']}"
    secs = [{"tag": "A", "name": "For sewer connection from house to H.C.C.", "cnt": "=hcc2!$D$3",
             "area": H["area_house_to_hcc_sqm"]},
            {"tag": "B", "name": "For sewer line from H.C.C. to M.H.", "cnt": f"=hcc3!C{c3['row']['count_C']}",
             "area": H["area_hcc_to_mh_sqm"]}]
    ch = {"sections": secs, "roads": roads}
    spec.write(B, spec.load("house connection"), ch)
    spec.write(B, spec.load("Table 160"), {"hcc3_total": hcc3_total,
                                           "reinst_lakh": f"'house connection'!I{ch['row']['lakh']}"})
    return {"amount_lakh": "'Table 160'!C6", "count": "hcc2!D3"}


# ---------------------------------------------------------------------------------------------------- pumping stations
def station_data(out, stations):
    """Per pumping station: its outfall, GL, invert, depth, diameter of the incoming sewer, and per stage (base / +15 /
    +30) the population, average flow (MLD) and peak flow (L/s) at that outfall (pipeline.stage_table)."""
    res, info = out["res"], out["node_info"]
    by = {st["stage"]: {o["outfall"]: o for o in st["outfalls"]} for st in out.get("stages") or []}
    rows = []
    for s in stations:
        o = s["outfall"]
        i = info.get(o, {})
        inc = [d["D"] for d in res.values() if d["to"] == o]
        st = {}
        for tag in STAGES:
            x = by.get(tag, {}).get(o) or by.get("ult", {}).get(o)
            st[tag] = {"pop": x["pop"], "avg_mld": x["avg_mld"], "avg_lps": x["avg_lps"], "peak_lps": x["peak_lps"],
                       "given": o in by.get(tag, {})} if x else None
        if not st["ult"]:
            continue
        rows.append({"outfall": o, "gl": i.get("ground"), "invert": i.get("invert"), "depth": i.get("depth"),
                     "dia": max(inc) if inc else 300, "dist": s.get("dist"), "stages": st})
    return rows


def _copy_cell(c, d):
    if c.has_style:
        d.font, d.border, d.fill = copy(c.font), copy(c.border), copy(c.fill)
        d.number_format, d.alignment, d.protection = c.number_format, copy(c.alignment), copy(c.protection)


def _copy_sheet(B, src, name, names):
    """Template sheet src -> new sheet `name`; formulas with the sheet names mapped (names) and the SOR look-ups on this
    workbook's sheet 'sor' (a code not in the SOR counts 0, as the blank look-ups of the template)."""
    ws = B.wb.create_sheet(name)
    B.copied.add(name)                                  # keeps the estimate's fonts (dpr_format: page setup only)

    def sub(m):
        s = (m.group(1) or m.group(2)).replace("''", "'")
        return q(names[s]) + "!" if s in names else m.group(0)

    for row in src.iter_rows():
        for c in row:
            v = c.value
            if isinstance(v, str) and v.startswith("="):
                v = SHEET_REF.sub(sub, v)
                v = SOR_LOOKUP.sub(lambda m: f"IFERROR(VLOOKUP({m.group(1)},{B.sor_rng},4,0),0)", v)
            elif isinstance(v, str) and v.strip() == "#REF!":
                v = None
            if v is None and not c.has_style:
                continue
            d = ws.cell(c.row, c.column, v)
            _copy_cell(c, d)
    for m in src.merged_cells.ranges:
        ws.merge_cells(str(m))
    for k, dim in src.column_dimensions.items():
        if dim.width:
            ws.column_dimensions[k].width = dim.width
        ws.column_dimensions[k].hidden = dim.hidden
    for k, dim in src.row_dimensions.items():
        if dim.height:
            ws.row_dimensions[k].height = dim.height
    return ws


def pumping_stations(B, stations):
    """The pumping-station sheets for every station (station_data). Returns {"civil": [Rs cells], "rm": [Rs lakh
    cells], "em": {component: [Rs lakh cells]}, "power": [Rs lakh cells], "names": [...], "sheets": [...], ...}."""
    import openpyxl
    if not stations:
        return None
    tpl = openpyxl.load_workbook(TEMPLATE)
    sp = spec.load("pumping station")                  # which template sheets, under which names, changed how
    shared = {n: n for n in sp["shared"]}
    for n in shared:
        _copy_sheet(B, tpl[n], n, shared)
    K = rising_main.load_rates()
    ref = {"civil": [], "civil_lakh": [], "rm": [], "power": [], "em": {}, "names": [], "sheets": [], "stations": [],
           "rm_sheet": [], "ww_sheet": [], "em_total": []}
    y0 = B.inp.get("base_year")
    years = [int(y0) + a if y0 else None for a in (0, 15, 30)]
    em_in = []
    for k, s in enumerate(stations, 1):
        tag = f"SPS-{k}"
        names = {x["from"]: spec.value(x["to"], {"tag": tag}) for x in sp["sheets"]}
        names.update(shared)
        made = {x["from"]: _copy_sheet(B, tpl[x["from"]], names[x["from"]], names) for x in sp["sheets"]}
        st = s["stages"]
        qp = st["ult"]["peak_lps"]
        n_rm, dia, _v = rising_main.size(qp, K)
        sup = K["pipe_supply_di_k7"]["by_dia_mm"][str(dia)]["rate"]
        sf = K["specials_fraction"]["value"]
        ctx = {"tag": tag, "s": s, "st": st, "avg3": {tg: round(st[tg]["avg_mld"], 3) for tg in STAGES},
               "pf": round(st["ult"]["peak_lps"] / st["ult"]["avg_lps"] if st["ult"]["avg_lps"] else 2.25, 2),
               "year_label": [f"Base Year- {years[0]}" if years[0] else "Base Year",
                              f"Middle Year- {years[1]}" if years[1] else "Middle Year (+15)",
                              f"Design Year- {years[2]}" if years[2] else "Design Year (+30)"],
               "y_mid": years[1] or "+15", "y_design": years[2] or "+30",
               "dia_in": int(round(s["dia"])), "inv": round(s["invert"], 3) if s["invert"] is not None else 0,
               "gl": round(s["gl"], 3) if s["gl"] is not None else 0, "dd_q": q(names["DESIGN DATA SPS"]), "K": K,
               "rm_dia": dia, "rm_len": round((s["dist"] or 0) * K["design"]["route_factor"]["value"], 1), "n_rm": n_rm,
               "many_rm": n_rm > 1, "sup": sup, "lay": (K["laying_di"]["by_dia_mm"].get(str(dia)) or {}).get("rate", 0),
               "sf": sf, "sf_pct": sf * 100, "title": B.title, "boq": B.boq}
        for x in sp["sheets"]:
            spec.patch(B, made[x["from"]], x, ctx)
            spec.patch(B, made[x["from"]], {"cells": x.get("after")}, ctx)
        rm, br, bs, ww = made["RM SPS - 1"], made["BOQ R.MAIN"], made["BOQ SPS1"], made["WET WELL MPS"]
        # E&M (dpr_em.py, R2 format): pumps on the +15 years flows (CPHEEO Table 2.1 p2-9), head from sheet RM
        em_in.append({"tag": tag, "outfall": s["outfall"], "q_avg": st["mid"]["avg_lps"], "q_peak": st["mid"]["peak_lps"],
                      "given": st["mid"]["given"], "rm_sheet": rm.title})
        ref["civil"].append(f"{q(bs.title)}!L179")
        ref["civil_lakh"].append(f"{q(bs.title)}!L180")
        ref["rm"].append(f"{q(br.title)}!K18")
        ref["names"].append(tag)
        ref["stations"].append(s)
        ref["rm_sheet"].append(rm.title)
        ref["ww_sheet"].append(ww.title)
        ref["sheets"] += [made[x["from"]].title for x in sp["sheets"]]
    ref["sheets"] += list(shared)

    # E&M of the stations: technical statement, estimate and abstract of each (dpr_em.py), sheet E&M SPS
    er = dpr_em.write(B, em_in)
    ref.update(em=er["em"], em_total=er["em_total"], power_total=er["power_total"])
    ref["sheets"] += er["sheets"]
    return ref


# ------------------------------------------------------------------------------------------------------------------ O&M
def om(B, ps, ac):
    """SPS O&M, 5 yr O&M, Sewer Lines and RM, ABS (O&M). ac = cells of Abstract comprehensive. Returns the cells Form J
    and the economics use."""
    blocks, sps_elec = _sps_om(B, ps)
    tot = _om_5_years(B, ps, blocks)
    _om_civil(B, ac)
    _om_abstract(B, tot)
    out = {"sps_elec": sps_elec} if ps else {}
    out.update({"civil_om": "'ABS (O&M)'!E13", "total_om": "'ABS (O&M)'!G19"})
    return out


def _om_ctx(B):
    """The O&M settings and their shares in % (the sheets' texts: 'GST @ 18 %')."""
    O = B.S["om"]
    return {"O": O, "pct": {k: v * 100 for k, v in O.items() if isinstance(v, (int, float)) and not isinstance(v, bool)}}


def _sps_om(B, ps):
    """Sheet SPS O&M (its spec rules/dpr_sheets/sps_o_m.json): the yearly electricity, D.G. set and operation of each
    pumping station -> (the rows of each station by what they hold, the cells of the electricity by stage); ([], None)
    with no pumping station."""
    if not ps:
        return [], None
    stations = []
    for k, (tag, rmn, wwn) in enumerate(zip(ps["names"], ps["rm_sheet"], ps["ww_sheet"])):
        stations.append({"title": f"{tag} ({ps['stations'][k]['outfall']})",
                         "kw": [f"={q(rmn)}!{c}31" for c in "EHK"],
                         "conn": [f"={q(rmn)}!{c}31*{q(wwn)}!$D$39/{q(wwn)}!$D$40" for c in "FIL"]})
    ctx = dict(_om_ctx(B), stations=stations)
    spec.write(B, spec.load("SPS O&M"), ctx)
    blocks = [{key: ctx["row"][f"{key}_{k + 1}"] for key in ("kw", "kwh", "conn", "fixed", "run", "duty", "elec", "dg", "op")}
              for k in range(len(stations))]
    return blocks, ["+".join(f"'SPS O&M'!{c}{b['elec']}" for b in blocks) for c in "CDE"]


def _om_5_years(B, ps, blocks):
    """Sheet 5 yr O&M of the E&M (Rs lakh; its spec rules/dpr_sheets/5_yr_o_m.json) -> the cells of its 5-year totals by
    kind."""
    ctx = _om_ctx(B)
    O = ctx["O"]
    ctx.update(dlp_col=B.col(4 + O["dlp_years"]), dlp_next=O["dlp_years"] + 1,
               blocks=[dict(b, name=ps["names"][k], em_total=ps["em_total"][k]) for k, b in enumerate(blocks)])
    spec.write(B, spec.load("5 yr O&M"), ctx)
    return {key: [f"'5 yr O&M'!I{ctx['row'][f'{key}_{k + 1}']}" for k in range(len(blocks))]
            for key in ("mach", "elec", "dg", "op")}


def _om_civil(B, ac):
    """Sheet Sewer Lines and RM: the O&M of the civil works (Rs lakh) - its spec rules/dpr_sheets/sewer_lines_and_rm.json."""
    spec.write(B, spec.load("Sewer Lines and RM"), dict(_om_ctx(B), ac=ac))


def _om_abstract(B, tot):
    """Sheet ABS (O&M): the O&M of 5 years, civil and E&M - its spec rules/dpr_sheets/abs_o_m.json."""
    em = {k: ("=" + "+".join(v)) if v else 0 for k, v in tot.items()}
    spec.write(B, spec.load("ABS (O&M)"), dict(_om_ctx(B), em=em))


# ------------------------------------------------------------------------------------------------------------ economics
def economics(B, P, ac, omr, fj):
    """ECONOMICS and its statements - their specs in rules/dpr_sheets. ac = Abstract comprehensive cells, omr = om()
    cells, fj = Form j compre cells."""
    E = B.S["economics"]
    yrs, stage = _stages(B)
    rows = [("Sewer Network", ac["sewer"], "F"), ("Sewer house connection", ac["hc"], "F"), ("SPS", ac["sps"], "E"),
            ("Rising Main", ac["rm"], "F")] + [(n, c, "H" if "trial" in n.lower() else "G") for n, c in ac["em"]]
    cb = {"rows": [{"name": n, "cell": c, w: True} for n, c, w in rows]}
    spec.write(B, spec.load("BREAKUP OF COST"), cb)
    heads = ("Sewer Network", "Building Work", "RCC Work", "Machinery", "Misc.")
    spec.write(B, spec.load("REPAIR WORKS"), {"yrs": yrs, "t": cb["row"]["t"],
                                              "rp": [E["repair_percent"].get(h, [0, 0, 0]) for h in heads]})
    cs = {"staff": E["staff"]}
    spec.write(B, spec.load("A.R. EXP ON M. STAFF"), cs)
    spec.write(B, spec.load("RECURRING EXP"), {"stage": stage, "st": cs["row"]["st"],
                                               "elec": omr.get("sps_elec") or ["0", "0", "0"]})
    ns = E["nontaxable_share"]
    spec.write(B, spec.load("INCOME"), {"stage": stage, "P": P, "E": E, "tax_share": 1 - ns, "tax_pct": (1 - ns) * 100,
                                        "nontax_pct": ns * 100})
    spec.write(B, spec.load("ECONOMICS"), {"yrs": yrs, "P": P, "fj": fj})
    return ["ECONOMICS", "INCOME", "RECURRING EXP", "REPAIR WORKS", "A.R. EXP ON M. STAFF", "BREAKUP OF COST"]


def _stages(B):
    """The three stages' years as texts, and their names."""
    yrs = [str(y) for y in B.years]
    return yrs, [f"Base year {yrs[0]}", f"Middle year {yrs[1]}", f"Design year {yrs[2]}"]


# -------------------------------------------------------------------------------------------------------- Form j compre
def form_j_compre(B, ac, omr):
    """Form J (comprehensive) as the sample: on Abstract comprehensive Total (A+B), power connection, O&M 5 years - its
    spec rules/dpr_sheets/form_j_compre.json."""
    fj = B.S["form_j"]
    shares = fj["shares"]
    sc = [B.col(6 + j) for j in range(len(shares))]
    slabs, lo = [], 0
    for upto, pct in fj["centage"]:
        label = (f"Above {lo / 100:g} Cr." if upto is None else
                 (f"{lo / 100:g} Cr. to {upto / 100:g} Cr." if lo else f"Upto {upto / 100:g} Cr."))
        slabs.append(dict({"label": label, "lo": lo, "pct": pct}, **({"upto": upto} if upto is not None else {})))
        lo = upto or lo
    ctx = {"PR": B.PR, "title": B.title, "fj": fj, "ac": ac, "omr": omr, "sc": sc, "last": B.col(5 + len(shares)),
           "head": ["Sl. No.", "Description", "Amount in Lakh", "Rate", "Cost"] + [s_[0] for s_ in shares],
           "shares": [{"col": c, "v": s_[1]} for c, s_ in zip(sc, shares)], "slabs": slabs}
    fo = spec.write(B, spec.load("Form j compre"), ctx)
    from sewer.out.dpr.front import signatures
    signatures(B, fo, ctx["row"]["grand"] + 2, B.PR, em=True)
    return {"total": f"'Form j compre'!E{ctx['row']['tot']}", "centage": f"'Form j compre'!E{ctx['row']['cent']}"}
