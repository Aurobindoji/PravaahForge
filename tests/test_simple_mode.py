"""Simple mode of both pages (S-UI-1, W-UI-1; 28-Nov-2026, as the old app 16-Nov-2026): the fields simple mode hides
run at their defaults - the SIMPLE values each page sends give the same zoning and design as leaving them empty
(the program's own defaults). SIMPLE is read from the page's own script, so a default changed on one side only fails."""
import json
import os
import re

from conftest import ROOT, SAMPLE_KML


def simple_of(prog, script):
    """The SIMPLE object of a page script, as JSON (its keys unquoted in the script)."""
    with open(os.path.join(ROOT, prog, "static", "js", script), encoding="utf-8") as fh:
        js = fh.read()
    body = re.search(r"const SIMPLE = (\{.*?\});", js, re.S).group(1)
    return json.loads(re.sub(r"([{,]\s*)([a-z_]+):", r'\1"\2":', body))


def test_sewer_simple_defaults_are_the_programs_own():
    from sewer.data.inputs import catalogs
    from sewer.run import design_run, layout, zoning_run
    with open(SAMPLE_KML, encoding="utf-8") as fh:
        assert layout.run("simple one", fh.read(), spacing=30)["ok"]
    simple = simple_of("sewer", "design.js")
    base = {"name": "simple_one", "stp": "MH-17", "catalog": catalogs()[0]["name"], "joint": "ss"}
    out = []
    for req in (base, dict(base, **simple)):
        z = zoning_run.run_zoning("simple_one", req)
        assert z["ok"], z.get("log")
        d = design_run.run_design("simple_one", dict(req, option=z["options"][0]["option"]))
        assert d["ok"], d.get("log")
        out.append(([(o["option"], o["pipe_lakh"], o["total_lakh"]) for o in z["options"]],
                    sorted((s["label"], s["D"], s["slope"], s["depth_up"], s["depth_dn"]) for s in d["sewers"])))
    assert out[0] == out[1]


def test_water_simple_defaults_are_the_programs_own():
    from water.run import design_run, layout, zoning_run
    with open(SAMPLE_KML, encoding="utf-8") as fh:
        assert layout.run("simple two", fh.read(), spacing=30)["ok"]
    simple = simple_of("water", "water.js")
    base = {"name": "simple_two", "pop_total": 60000, "ohts": [{"name": "OHT-B", "lat": 25.3340, "lng": 82.9960}],
            "simulate": "1"}
    out = []
    for req in (base, dict(base, **simple)):
        z = zoning_run.run_zoning("simple_two", req)
        assert z["ok"], z.get("log")
        d = design_run.run_design("simple_two", req)
        assert d["ok"], d.get("log")
        out.append(json.dumps([d.get("summary"), sorted((p["label"], p.get("size")) for p in d["pipes"]),
                               sorted((n["label"], n.get("p")) for n in d["nodes"])], sort_keys=True, default=str))
    assert out[0] == out[1]
