"""The water server's guards (decision W-SEC-1): local only, this run's token on every POST, the page running only
its own scripts, only the page's own files served, files written whole, names that are no device."""
import json
import os
import re
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

from water.core import store
from water.data import project
from water.web import server


@pytest.fixture(scope="module")
def url():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()
    srv.server_close()


def call(url, body=None, token=server.TOKEN, headers=None):
    h = dict(headers or {})
    if body is not None:
        h["Content-Type"] = "application/json"
        if token is not None:
            h[server.TOKEN_HEADER] = token
    req = urllib.request.Request(url, data=None if body is None else json.dumps(body).encode("utf-8"), headers=h)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, r.headers, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.headers, e.read()


@pytest.mark.parametrize("token", [None, "", "wrong", server.TOKEN[:-1]])
def test_a_post_without_the_runs_token_is_refused(url, token):
    code, _, body = call(url + "/api/save", {"name": "tok_x", "kml": "<kml/>"}, token=token)
    assert code == 403 and json.loads(body)["token"] is True
    assert not os.path.exists(project.path("tok_x", "drawing.kml"))


def test_a_post_of_another_site_is_refused(url):
    code, _, _ = call(url + "/api/save", {"name": "orig_x", "kml": "<kml/>"}, headers={"Origin": "https://example.com"})
    assert code == 403 and not os.path.exists(project.path("orig_x", "drawing.kml"))


def test_the_page_carries_the_token_and_runs_only_its_own_scripts(url):
    code, headers, body = call(url + "/")
    page = body.decode("utf-8")
    assert code == 200 and f'content="{server.TOKEN}"' in page and "__APP_TOKEN__" not in page
    rules = dict((d.split(" ", 1) + [""])[:2] for d in (x.strip() for x in headers["Content-Security-Policy"].split(";")) if d)
    assert rules["script-src"] == "'self'" and rules["object-src"] == "'none'"
    assert not re.search(r"<script(?![^>]*\bsrc=)[^>]*>", page) and not re.search(r"\son[a-z]+\s*=", page)
    assert "://" not in "".join(re.findall(r"<(?:script|link)[^>]+>", page))        # no code from the internet
    js = os.path.join(server.STATIC, "js")
    for name in os.listdir(js):
        with open(os.path.join(js, name), encoding="utf-8") as fh:
            text = fh.read()
        assert not re.search(r"\beval\(|new Function\(|\.innerHTML\s*=(?!\s*h)", text.replace("el.innerHTML = h", "")), name


def test_only_the_pages_own_files_are_served(url):
    for bad in ("/../sewer/__init__.py", "/%2e%2e/sewer/__init__.py", "/vendor/README.txt", "/api/nothing"):
        assert call(url + bad)[0] == 404, bad
    assert call(url + "/vendor/leaflet/leaflet.js")[0] == 200


def test_a_save_and_its_project_with_the_token(url):
    code, _, body = call(url + "/api/save", {"name": "con", "kml": "<kml/>"})
    r = json.loads(body)
    assert code == 200 and r["ok"] and r["name"] == "_con"                      # a device name is no project name
    assert json.loads(call(url + "/api/project?name=_con")[2])["kml"] == "<kml/>"


def test_files_are_written_whole(tmp_path):
    p = tmp_path / "k.json"
    store.write_json(str(p), {"a": 1})
    with pytest.raises(TypeError):
        store.write_json(str(p), {"a": object()})
    assert json.loads(p.read_text(encoding="utf-8")) == {"a": 1} and [f.name for f in tmp_path.iterdir()] == ["k.json"]


def test_no_pickle_anywhere():
    root = os.path.dirname(server.STATIC)
    for d, _, fs in os.walk(root):
        for f in fs:
            if f.endswith(".py"):
                with open(os.path.join(d, f), encoding="utf-8") as fh:
                    assert not re.search(r"\bimport pickle\b|\bpickle\.load", fh.read()), f


def test_no_nan_reaches_the_page():
    """A NaN / infinity of a calculation goes to the page as null (the page could not read the answer at all)."""
    import json as _json

    from water.web import server as srv
    out = _json.loads(srv._json_bytes({"a": float("nan"), "b": [1.5, float("inf")], "c": {"d": -float("inf")}, "e": 2}))
    assert out == {"a": None, "b": [1.5, None], "c": {"d": None}, "e": 2}
