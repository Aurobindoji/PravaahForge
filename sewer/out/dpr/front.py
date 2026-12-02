"""The front sheets of the sewer DPR workbook (dpr.py) - user request 22-Oct-2026:

    project(B, ...)     sheet 'Project', the first sheet: every text that repeats or does not change (name of the scheme,
                        ULB, district, programme, offices, names of the officers, years) and the population inputs of
                        the page. Every other sheet takes them from here by formula, so a change here changes them all.
                        The texts the user typed into the Project sheet of the previous DPR of the project are kept.
    tech(B, ...)        Technical statement (Riverside 'T' / 'Tech '): design period, census, the three methods of
                        population projection, the adopted population, floating population, sewage, house connections,
                        the zones' flows and the sewer network
    coverage(B, ...), certificate(B), index(B, ...), bar_chart(B)     as the Riverside sheets of the same names
"""
import os

from sewer.out.dpr import spec

# the Project sheet: (key, label, default) - row = 4 + position; column C holds the value
TEXTS = [("title", "Name of the scheme", ""), ("ulb", "Name of the ULB / town", ""), ("district", "District", ""),
         ("under", "Programme (UNDER ...)", ""), ("office", "Office (division)", ""), ("circle", "Circle", ""),
         ("zone", "Zone (Chief Engineer's office)", ""),
         ("ae", "Assistant Engineer (Civil) - name", ""), ("ee", "Executive Engineer (Civil) - name", ""),
         ("se", "Superintending Engineer (Civil) - name", ""), ("ce", "Chief Engineer - name", ""),
         ("ae_em", "Assistant Engineer (E&M) - name", ""), ("ee_em", "Executive Engineer (E&M) - name", ""),
         ("se_em", "Superintending Engineer (E&M) - name", ""), ("computer", "Computer / checked by - name", "")]
COVER = [("hh_census", "Households of the city as per the last census", None),
         ("hh_base", "Households of the city in the base year", None),
         ("hh_before", "Households with sewer connections before AMRUT 1.0", None),
         ("hh_amrut1", "Households connected under AMRUT 1.0", None),
         ("hh_amrut2", "Households with connections already sanctioned under AMRUT 2.0", None)]



def _previous(path):
    """{key: value} of the Project sheet of an earlier DPR (the texts the user typed there), or {}."""
    if not path or not os.path.isfile(path):
        return {}
    try:
        import openpyxl
        ws = openpyxl.load_workbook(path, read_only=True)["Project"]
        rows = {r[1]: r[2] for r in ws.iter_rows(min_row=1, max_row=80, max_col=3, values_only=True) if r[1]}
    except Exception:
        return {}
    out = {}
    for key, label, _ in TEXTS + COVER:
        v = rows.get(label)
        if v not in (None, "") and not (isinstance(v, str) and v.startswith("=")):
            out[key] = v
    return out


def project(B, f, inp, title, previous=None):
    """The Project sheet - its spec rules/dpr_sheets/project.json. f = population.forecast of the design (or None).
    Returns {key: absolute cell}, census = (first row, last row)."""
    S = B.S
    old = _previous(previous)
    defaults = {"title": title, "district": S.get("district") or "", "under": S.get("scheme_under") or "",
                "office": S.get("office") or ""}
    v = {key: old.get(key, defaults.get(key, "")) for key, _, _ in TEXTS}
    f = f or {}
    v.update(base_year=int(f.get("base_year") or inp.get("base_year") or 2027),
             base_pop=f.get("pop", {}).get("init") or inp.get("pop_initial") or inp.get("pop_total"),
             method=f.get("method") or "geometrical", default_rate=S["forecast"]["default_decadal_rate"],
             floating=f.get("floating_share", S["forecast"]["floating_share"]),
             floating_lpcd=S["forecast"]["floating_lpcd"], sewage_lpcd=float(inp.get("sewage_lpcd") or 0),
             return_factor=S["forecast"]["return_factor"], hh_size=S["population"]["persons_per_household"])
    v.update({key: old.get(key) for key, _, _ in COVER})
    note = (f"(name kept from the previous DPR; the app's project name is '{title}')"
            if old.get("title") and old["title"] != title else None)
    ctx = {"v": v, "title_note": note, "census": [(int(y), p) for y, p in f.get("census") or []]}
    spec.write(B, spec.load("Project"), ctx)
    return dict(ctx["refs"])


def tech(B, PR, f, inp, out, ps, ref, dias):
    """Technical statement - its spec rules/dpr_sheets/tech.json. Returns the cells of the adopted population (without
    floating), the households and the design population."""
    c0, c1 = PR["census"]
    n = c1 - c0 + 1 if c1 >= c0 else 0
    census = [dict({"src": c0 + i}, **({"d": True} if i else {}), **({"e": True} if i > 1 else {})) for i in range(n)]
    by = {st["stage"]: {o["outfall"]: o for o in st["outfalls"]} for st in out.get("stages") or []}
    sps = {s["outfall"]: n_ for s, n_ in zip((ps or {}).get("stations", []), (ps or {}).get("names", []))}
    zones = []
    for o in sorted(by.get("ult", {})):
        u = by["ult"][o]
        zones.append({"outfall": o, "role": f"pumping station {sps[o]}" if o in sps else "STP / gravity",
                      "pop": [by[tg][o]["pop"] if by.get(tg, {}).get(o) else None for tg in ("init", "mid", "ult")],
                      "avg": u["avg_mld"], "peak": u["peak_lps"]})
    ctx = {"PR": PR, "census": census, "trend": n >= 2, "incr": n >= 3, "trend_only": n == 2, "zones": zones,
           "dias": [{"name": f"{D} mm", "len": ref["len"][D]} for D in dias], "len_total": ref["len_total"],
           "mh_formula": "=" + "+".join(ref["mh_n"]), "n_ps": len((ps or {}).get("names", []))}
    spec.write(B, spec.load("Tech"), ctx)
    row = ctx["row"]
    return {"pop": [f"Tech!{c}{row['adopted']}" for c in "DEF"], "hh": [f"Tech!{c}{row['hh']}" for c in "DEF"],
            "design": [f"Tech!{c}{row['tot']}" for c in "DEF"]}


def coverage(B, PR, hc_count):
    """Sheet Coverage - its spec rules/dpr_sheets/coverage.json."""
    spec.write(B, spec.load("Coverage"), {"PR": PR, "hc_count": hc_count})


def certificate(B, PR):
    """Sheet Certificate - its spec rules/dpr_sheets/certificate.json."""
    spec.write(B, spec.load("Certificate"), {"PR": PR})


def index(B, entries):
    """Sheet Index - its spec rules/dpr_sheets/index.json; entries = [(number, description, sheet name)] in the order
    of the workbook."""
    spec.write(B, spec.load("Index"), {"entries": entries})


def bar_chart(B):
    """Sheet Bar Chart (the implementation schedule) - its spec rules/dpr_sheets/bar_chart.json."""
    spec.write(B, spec.load("Bar Chart"))


def signatures(B, ws, x, PR, em=False):
    """The signature block of a Form J (names from the Project sheet): prepared / checked / recommended / approved -
    its spec rules/dpr_sheets/signatures.json. Returns the row after it."""
    return spec.into(B, ws, spec.load("signatures"), {"PR": PR, "em": em, "sfx": " (Civil) / (E&M)" if em else ""}, x)
