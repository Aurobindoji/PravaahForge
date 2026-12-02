"""The layout of the code (BLUEPRINT 2.6, 3): each program's folders in layers - core < engine < net < data < out <
run < web - a lower one never importing a higher one; the sewer and water programs sharing no code (S-ISO-1); every
decision of the register held by a test that exists."""
import ast
import json
import os

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ORDER = ["core", "engine", "net", "data", "out", "run", "web"]
PROGRAMS = [p for p in ("sewer", "water") if os.path.isdir(os.path.join(ROOT, p))]


def _files(top):
    for d, _, fs in os.walk(os.path.join(ROOT, top)):
        if "__pycache__" in d or "static" in d:
            continue
        for f in fs:
            if f.endswith(".py"):
                yield os.path.join(d, f)


def _imports(path):
    """(absolute module, line) of every import in the file (relative ones resolved)."""
    with open(path, encoding="utf-8") as fh:
        tree = ast.parse(fh.read())
    pkg = os.path.relpath(os.path.dirname(path), ROOT).replace(os.sep, ".").split(".")
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            for a in n.names:
                yield a.name, n.lineno
        elif isinstance(n, ast.ImportFrom):
            base = ".".join(pkg[:len(pkg) - n.level + 1]) if n.level else ""
            mod = ".".join(x for x in (base, n.module or "") if x)
            yield mod, n.lineno
            for a in n.names:
                yield f"{mod}.{a.name}", n.lineno


@pytest.mark.parametrize("prog", PROGRAMS)
def test_layers(prog):
    bad = []
    for path in _files(prog):
        rel = os.path.relpath(path, os.path.join(ROOT, prog)).split(os.sep)
        if len(rel) < 2 or rel[0] not in ORDER:
            continue
        mine = ORDER.index(rel[0])
        for name, line in _imports(path):
            parts = name.split(".")
            if parts[0] == prog and len(parts) > 1 and parts[1] in ORDER and ORDER.index(parts[1]) > mine:
                bad.append(f"{os.path.relpath(path, ROOT)}:{line} ({rel[0]}) imports {name}")
    assert not bad, "\n".join(bad)


def test_sewer_and_water_share_no_code():
    bad = []
    for prog in PROGRAMS:
        other = "water" if prog == "sewer" else "sewer"
        for path in _files(prog):
            for name, line in _imports(path):
                if name.split(".")[0] in (other, "tests", "tools", "launcher"):
                    bad.append(f"{os.path.relpath(path, ROOT)}:{line} imports {name}")
    assert not bad, "\n".join(bad)


@pytest.mark.parametrize("prog", PROGRAMS)
def test_every_decision_has_its_test(prog):
    with open(os.path.join(ROOT, prog, "decisions", f"{prog}.json"), encoding="utf-8") as fh:
        reg = json.load(fh)
    ids = [d["id"] for d in reg["decisions"]]
    assert len(ids) == len(set(ids))
    for d in reg["decisions"]:
        f, _, fn = d["test"].partition("::")
        path = os.path.join(ROOT, f)
        assert os.path.isfile(path), f"{d['id']}: no {f}"
        if fn:
            with open(path, encoding="utf-8") as fh:
                assert f"def {fn}(" in fh.read(), f"{d['id']}: no test {fn} in {f}"
