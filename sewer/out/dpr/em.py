"""E&M works of the pumping stations in the sewer DPR (dpr_more.pumping_stations) - user decisions 26-Oct-2026: the
format of the U.P. Jal Nigam E&M estimate 'R2 DISTRICT-Elmwood ZONE VNS SENDED TO cd' (Construction Division E/M,
Springfield), every station worked out from the design:

    EM rates            the estimate's rates (yellow) and how each grows with the size (rate x (size / size0)^exp),
                        the commercial ratings of motors, DG sets, transformers, pipes, cables, the efficiency and
                        motor margin tables of the estimate
    EM TS SPS-k         technical statement (the estimate's 'Revise c'): pumps for the +15 years peak of the design
                        (CPHEEO Table 2.1 p2-9), head from sheet RM SPS-k, motors, load, DG, transformer, column pipes,
                        header, cables - live formulas
    EM Est SPS-k        the estimate's sheets as sections: pumping plants, screens and sluice gates, DG sets,
                        automation, LT panel and cable, HT panel and sub-station, trial run, power connection
    Abstract E&M SPS-k  as the estimate's 'Abstract E&M'
    E&M SPS             all stations: each part (Rs lakh), the total E&M, the power connection

    write(B, stations) -> {"em": {part: cell}, "em_total": [cell per station], "power_total": cell, "sheets": [...]}
    stations = [{"tag", "outfall", "q_avg", "q_peak", "given", "rm_sheet"}]  (q in L/s, +15 years)
"""
import json
import os

from sewer import DATA_DIR
from sewer.out.dpr import spec

SETTINGS = os.path.join(DATA_DIR, "dpr_em_sps.json")
PARTS = ["Pumping plants, main piping, valves and accessories", "Bar screens and sluice gates", "D.G. sets",
         "Automation", "L.T. panel and cable", "H.T. panel, cable and sub-station", "Trial run for three months"]


def settings():
    with open(SETTINGS, encoding="utf-8") as fh:
        return {k: v["value"] for k, v in json.load(fh).items() if isinstance(v, dict) and "value" in v}


def q(name):
    return "'" + name.replace("'", "''") + "'"


def _rates_sheet(B, E):
    """Sheet EM rates (its spec rules/dpr_sheets/em_rates.json); returns {"rate": {key: row}, "list": {name: range}}."""
    ctx = {"rates": list(E["rates"].items()), "motor": E["motor_hp"], "dg": E["dg_kva"], "tr": E["transformer_kva"],
           "pipe": E["pipe_mm"], "cable": E["cable_sqmm"], "eff": E["efficiency"], "margin": E["margin"]}
    spec.write(B, spec.load("EM rates"), ctx)
    row = ctx["row"]
    out = {"rate": {k: row["rates_first"] + i for i, k in enumerate(E["rates"])}, "list": {}}
    cols = [("Motor (HP)", "I", "motor"), ("DG set (kVA)", "K", "dg"), ("Transformer (kVA)", "M", "tr"),
            ("Pipe / valve (mm)", "O", "pipe"), ("Cable (sq mm)", "Q", "cable"), ("Current rating (A)", "R", "cable"),
            ("Discharge (LPM) from", "T", "eff"), ("Pump efficiency", "U", "eff"), ("Motor kW from", "W", "margin"),
            ("Margin", "X", "margin")]
    for name, c, key in cols:
        out["list"][name] = f"'EM rates'!${c}$4:${c}${row[key + '_last']}"
    return out


def _ts(B, E, R, s):
    """Technical statement of one station (its spec rules/dpr_sheets/em_ts.json); returns {name: absolute cell}."""
    ctx = {"tag": s["tag"], "outfall": s["outfall"], "qa": round(s["q_avg"], 2), "qp": round(s["q_peak"], 2),
           "qa_note": "design (stage table at the outfall)" + ("" if s["given"] else " - +15 years not given on the page: +30 years"),
           "given": s["given"], "rm": s["rm_sheet"], "rm_q": q(s["rm_sheet"]), "Z": E["sizing"], "L": R["list"]}
    ws = spec.write(B, spec.load("EM TS"), ctx)
    return ws.title, {k: f"{q(ws.title)}!$C${v}" for k, v in ctx["row"].items()}


def _estimate(B, E, R, s, T):
    """The cost sheet of one station: the R2 estimates as sections (its spec rules/dpr_sheets/em_est.json). Returns
    {part: Rs cell} with "power" (the power connection)."""
    F = E["fixed"]
    nb, ns = f"({T['nb']}+{T['nbs']})", f"({T['ns']}+{T['nss']})"
    npump = f"({nb}+{ns})"
    t = F["trial"]
    pumping = []
    for text, unit, rate in F["pumping"]:
        per = unit.endswith("/pump")
        pumping.append({"text": text, "qty": f"={npump}" if per else 1, "unit": unit.replace("/pump", ""), "rate": rate,
                        "qty_in": not per})
    ctx = {"tag": s["tag"], "outfall": s["outfall"], "T": T, "rr": R["rate"], "nb": nb, "ns": ns,
           "sf": f"{npump}/6*({T['dh']}/250)^1.5", "E": E, "F": F, "pumping": pumping, "t": t,
           "staff": [{"text": f"{text} ({n_} x {t['months']} months)", "n": n_ * t["months"], "rate": rate}
                     for text, n_, rate in t["staff"]],
           "hours": t["hours"], "days": 30 * t["months"], "sur_pct": t["surcharge"] * 100, "duty_pct": t["duty"] * 100,
           "sur_duty": t["surcharge"] + t["duty"], "P": F["power"]}
    ws = spec.write(B, spec.load("EM Est"), ctx)
    row = ctx["row"]
    out = {p: f"{q(ws.title)}!$F${row[f'tot{i}']}" for i, p in enumerate(PARTS)}
    out["power"] = f"{q(ws.title)}!$F${row['power']}"
    return ws.title, out


def write(B, stations):
    """All the E&M sheets of the stations (see the module text)."""
    E = settings()
    R = _rates_sheet(B, E)
    made, per = ["EM rates"], []
    for s in stations:
        tname, T = _ts(B, E, R, s)
        ename, cost = _estimate(B, E, R, s, T)
        ab = spec.write(B, spec.load("Abstract E&M"), {"tag": s["tag"], "outfall": s["outfall"],
                                                       "cost": [cost[p] for p in PARTS], "power": cost["power"]})
        x = 4 + len(PARTS)
        per.append({"tag": s["tag"], "outfall": s["outfall"], "abs": ab.title, "rows": 4, "sub": x, "power": x + 2})
        made += [tname, ename, ab.title]

    # E&M SPS: all stations (Rs lakh)
    n = len(per)
    cols = [B.col(3 + j) for j in range(n)]
    tc = B.col(3 + n)
    ctx = {"ncols": 3 + n, "widths": {B.col(c + 1): w for c, w in enumerate([6, 52] + [16] * n + [16])},
           "head": ["S.No.", "Item"] + [f"{p['tag']} ({p['outfall']})" for p in per] + ["Total"], "parts": PARTS,
           "st": [{"col": c, "abs": q(p["abs"]), "power": p["power"]} for c, p in zip(cols, per)],
           "all": cols + [tc], "tc": tc, "lastc": B.col(2 + n)}
    spec.write(B, spec.load("E&M SPS"), ctx)
    row = ctx["row"]
    return {"em": {part: f"'E&M SPS'!{tc}{4 + i}" for i, part in enumerate(PARTS)},
            "em_total": [f"'E&M SPS'!{c}{row['total']}" for c in cols], "power_total": f"'E&M SPS'!{tc}{row['power']}",
            "sheets": made}
