"""The start page and the desktop app's helpers (milestone 6): local use only, the page under its CSP, a program
started only when chosen, the updater off until this app has a repository, its own name and folders apart from the
old app (user decisions 26-Nov-2026)."""
import ast
import http.client
import os
import threading

import pytest
from conftest import ROOT

from launcher import about, server


@pytest.fixture(scope="module")
def srv(tmp_path_factory):
    server.UI_FILE = str(tmp_path_factory.mktemp("ui") / "ui.json")
    s = server.Server(("127.0.0.1", 0), server.Handler)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield s.server_address[1]
    s.shutdown()


def _get(port, path, host="127.0.0.1"):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    c.request("GET", path, headers={"Host": f"{host}:{port}"})
    r = c.getresponse()
    return r.status, dict(r.getheaders()), r.read()


def test_start_page_local_only_under_its_csp(srv):
    st, h, body = _get(srv, "/")
    assert st == 200 and b"<script src=\"/start.js\">" in body and b"<script>" not in body
    assert "script-src 'self'" in h["Content-Security-Policy"]
    assert _get(srv, "/", host="evil.example")[0] == 403
    assert _get(srv, "/../app.py")[0] == 404
    assert _get(srv, "/api/open?module=other")[0] == 400


def test_open_answer_readable_only_by_the_programs_pages(srv):
    """The '↗ Sewer' / '↗ Water' button: the other program's page may read /api/open's answer; no other origin."""
    def origin_of(o):
        c = http.client.HTTPConnection("127.0.0.1", srv, timeout=10)
        c.request("GET", "/api/open?module=other", headers={"Host": f"127.0.0.1:{srv}", "Origin": o})
        r = c.getresponse()
        r.read()
        return r.getheader("Access-Control-Allow-Origin")
    assert origin_of("http://127.0.0.1:8776") == "http://127.0.0.1:8776"
    assert origin_of("http://localhost:8775") == "http://localhost:8775"
    for bad in ("http://evil.example", "http://127.0.0.1:8774", "http://127.0.0.1:87760", "https://127.0.0.1:8775"):
        assert origin_of(bad) is None, bad


def test_ui_choice_kept_only_known_values(srv):
    import json
    assert json.loads(_get(srv, "/api/ui?lang=en&theme=pink")[2]) == {"ok": True, "lang": "en", "theme": "system"}
    assert json.loads(_get(srv, "/api/ui")[2])["lang"] == "en"


def test_updater_off_without_a_repository(monkeypatch):
    assert about.REPO == "Aurobindoji/PravaahForge" and about.APP_NAME == "PravaahForge"     # on (2-Dec-2026)
    monkeypatch.setattr(about, "REPO", "")
    monkeypatch.setattr(about, "REPO_URL", "")
    r = about.check()
    assert r["ok"] is False and r["current"] == about.APP_VERSION
    assert "github.com" not in about.about_html(lang="en", dark=False)
    assert about.newer("0.2.0", "0.1.9") and not about.newer("0.1.0", "0.1.0")


def test_own_name_ports_and_folders_apart_from_the_old_app():
    with open(os.path.join(ROOT, "app.py"), encoding="utf-8") as fh:
        app = fh.read()
    assert "SewerWater" not in app and "SEWER_APP_HOME" not in app and "WATER_APP_HOME" not in app
    assert '"PravaahForge", "config.json"' in app and "127.0.0.1:8774" in app
    assert server.PORT == 8774 and server.MODULES == {"sewer": 8775, "water": 8776}
    with open(os.path.join(ROOT, "installer", "PravaahForge.iss"), encoding="utf-8") as fh:
        iss = fh.read()
    settings = "\n".join(x for x in iss.splitlines() if not x.lstrip().startswith(";"))
    assert "6F1A2C3E" not in settings and "SewerWater" not in settings  # not the old setup's AppId / folder
    assert "DefaultDirName={autopf}\\PravaahForge" in settings


def test_programs_imported_only_when_chosen():
    """The launcher never imports a program at its top (one started never loads the other)."""
    for f in ("server.py", "about.py"):
        with open(os.path.join(ROOT, "launcher", f), encoding="utf-8") as fh:
            tree = ast.parse(fh.read())
        for n in tree.body:
            if isinstance(n, (ast.Import, ast.ImportFrom)):
                names = [a.name for a in n.names] + [getattr(n, "module", "") or ""]
                assert not any(x.split(".")[0] in ("sewer", "water") for x in names), f


def test_a_port_is_its_servers_own():
    """Found 27-Nov-2026: on Windows a second server could bind a port already served (SO_REUSEADDR) and take the
    calls of the app running. Each program's server, and the start page's, refuse a second bind - theirs or any."""
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    from sewer.web import server as sewer_srv
    from water.web import server as water_srv
    for S in (sewer_srv.Server, water_srv.Server, server.Server):
        a = S(("127.0.0.1", 0), BaseHTTPRequestHandler)
        port = a.server_address[1]
        try:
            for B in (S, ThreadingHTTPServer):
                with pytest.raises(OSError):
                    B(("127.0.0.1", port), BaseHTTPRequestHandler)
        finally:
            a.server_close()
