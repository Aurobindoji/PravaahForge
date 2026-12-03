"""The start page and the starting of the programs (as the old app: one icon, the program chosen at the start; only the
one chosen is started - sewer and water stay apart, each its own server).

    GET /                      the start page (language, then sewer / water)
    GET /api/open?module=...   starts that program's server in this process (once) and answers {ok, url} when it
                               answers from this process; {ok: false, log} when its port is held by another program
    GET /api/version           this server's version (the desktop app's check)
    GET /api/ui[?lang=&theme=] the language / theme chosen last (the desktop app's menus and About follow it)
    GET /about                 the About page

Guards as the programs' servers (BLUEPRINT 2.7): this computer only (bound to 127.0.0.1, the Host header checked),
the page under a Content-Security-Policy that runs only its own script file, static files only from a fixed list.
Ports: start page 8774, sewer 8775, water 8776.

    python -m launcher [--no-browser]      (the desktop app runs it in a thread)
"""
import hashlib
import importlib
import json
import os
import re
import sys
import threading
import time
import urllib.request
import webbrowser
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import parse_qs, urlparse

PORT = 8774
HERE = os.path.dirname(os.path.abspath(__file__))
STATIC = os.path.join(HERE, "static")
MODULES = {"sewer": 8775, "water": 8776}                  # program -> its port (its page at /)
# the programs' own pages: the only other origins that may read /api/open's answer (the other program's button)
PAGE_ORIGIN = re.compile(r"^http://(127\.0\.0\.1|localhost):(%s)$" % "|".join(str(p) for p in MODULES.values()))
FILES = {"/start.js": ("start.js", "text/javascript; charset=utf-8"), "/favicon.ico": ("favicon.ico", "image/x-icon"),
         "/icon.png": ("icon.png", "image/png"),
         # the welcome (the old PravaahForge's, 2-Dec-2026): its video, and its last frame the page's backdrop
         "/intro.mp4": ("intro.mp4", "video/mp4"), "/intro_end.jpg": ("intro_end.jpg", "image/jpeg")}
CSP = ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
       "connect-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'")
_LOCK = threading.Lock()
APP_HOOKS = {}                  # set by the desktop app: APP_HOOKS["show"]() brings its windows forward
_SERVERS = {}                   # program -> its server, started in this process
UI_FILE = os.environ.get("APP_UI_PREFS") or os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"),
                                                         "PravaahForge", "ui.json")
OLD_UI_FILE = "" if os.environ.get("APP_UI_PREFS") else os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"),
                                                                     "PravaahForgeReborn", "ui.json")
UI_DEFAULT = {"theme": "system", "lang": "hi"}
UI_VALUES = {"theme": ("light", "dark", "system"), "lang": ("hi", "en")}


def ui_prefs(change=None):
    """{theme, lang} chosen last; change {key: value} (known values only) is kept first."""
    cur = dict(UI_DEFAULT)
    for f in (UI_FILE, OLD_UI_FILE):                 # the app's name before 0.1.28: PravaahForgeReborn
        try:
            with open(f, encoding="utf-8") as fh:
                cur.update({k: v for k, v in json.load(fh).items() if k in UI_VALUES and v in UI_VALUES[k]})
            break
        except (OSError, ValueError):
            continue
    new = {k: v for k, v in (change or {}).items() if k in UI_VALUES and v in UI_VALUES[k]}
    if new and any(cur[k] != v for k, v in new.items()):
        cur.update(new)
        try:
            os.makedirs(os.path.dirname(UI_FILE), exist_ok=True)
            with open(UI_FILE + ".tmp", "w", encoding="utf-8") as fh:
                json.dump(cur, fh)
            os.replace(UI_FILE + ".tmp", UI_FILE)
        except OSError:
            pass
    return cur


def _code_version():
    h = hashlib.sha1()
    for d in (HERE, STATIC):
        for f in sorted(os.listdir(d)):
            p = os.path.join(d, f)
            if os.path.isfile(p) and f.endswith((".py", ".html", ".js")):
                with open(p, "rb") as fh:
                    h.update(fh.read())
    return h.hexdigest()[:12]


VERSION = _code_version()


def _answer(port):
    """What the server on the port says of itself (/api/version), None when nothing answers."""
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/version", timeout=2) as r:
            return json.loads(r.read())
    except Exception:
        return None


def open_module(name, wait_s=20.0):
    """Start the program once in this process and wait until its port answers from here -> (ok, url or problem)."""
    port = MODULES[name]
    err = None
    with _LOCK:
        if name not in _SERVERS:
            try:
                mod = importlib.import_module(f"{name}.web.server")          # imported only now: never both
                srv = mod.Server(("127.0.0.1", port), mod.Handler)
                threading.Thread(target=srv.serve_forever, daemon=True).start()
                _SERVERS[name] = srv
            except OSError:
                err = "busy"
    t0, seen = time.time(), None
    while time.time() - t0 < wait_s:
        seen = _answer(port)
        if seen and seen.get("pid") == os.getpid() and seen.get("module") == name:
            return True, f"http://127.0.0.1:{port}/"
        if err:
            break
        time.sleep(0.2)
    return False, (f"port {port}: " + ("कोई दूसरा program / पुरानी window इसे पकड़े है - उसे बंद करके app फिर खोलें; "
                                       "another program holds it - close it and start the app again"
                                       if seen or err else "जवाब नहीं / no answer"))


class Handler(BaseHTTPRequestHandler):
    server_version = "pravaahforge_launcher"

    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype="application/json; charset=utf-8", headers=None):
        data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if (self.headers.get("Host") or "").split(":")[0] not in ("127.0.0.1", "localhost"):
            return self._send(403, {"ok": False, "log": "local use only"})
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        if u.path in ("/", "/index.html"):
            with open(os.path.join(STATIC, "start.html"), "rb") as fh:
                return self._send(200, fh.read(), "text/html; charset=utf-8", {"Content-Security-Policy": CSP})
        if u.path in FILES:
            fname, ctype = FILES[u.path]
            with open(os.path.join(STATIC, fname), "rb") as fh:
                return self._send(200, fh.read(), ctype)
        if u.path == "/about":
            from . import about
            return self._send(200, about.about_html(lang=q.get("lang")).encode("utf-8"), "text/html; charset=utf-8")
        if u.path == "/api/version":
            from . import about
            return self._send(200, {"ok": True, "version": VERSION, "app_version": about.APP_VERSION,
                                    "pid": os.getpid()})
        if u.path == "/api/app_show":                    # a second start of the desktop app: this one shows itself
            fn = APP_HOOKS.get("show")
            if fn:
                threading.Thread(target=fn, daemon=True).start()
            return self._send(200, {"ok": True, "shown": bool(fn)})
        if u.path == "/api/ui":
            return self._send(200, dict(ui_prefs(q), ok=True))
        if u.path == "/api/open":
            name = q.get("module") or ""
            # the other program's page asks for it ("↗ Sewer" / "↗ Water"): its answer readable there, and only there
            origin = self.headers.get("Origin") or ""
            cors = {"Access-Control-Allow-Origin": origin, "Vary": "Origin"} if PAGE_ORIGIN.match(origin) else {}
            if name not in MODULES:
                return self._send(400, {"ok": False, "log": "module: sewer / water"}, headers=cors)
            try:
                ok, r = open_module(name)
            except Exception as e:
                ok, r = False, f"{type(e).__name__}: {e}"
            return self._send(200, {"ok": True, "url": r} if ok else {"ok": False, "log": r}, headers=cors)
        return self._send(404, {"ok": False})


class Server(ThreadingHTTPServer):
    """The start page's server, the port its own (a second start finds it busy; SO_EXCLUSIVEADDRUSE on Windows)."""
    allow_reuse_address = os.name != "nt"

    def server_bind(self):
        if os.name == "nt":
            import socket
            self.socket.setsockopt(socket.SOL_SOCKET, getattr(socket, "SO_EXCLUSIVEADDRUSE", -5), 1)
        super().server_bind()


def serve(port=PORT, open_browser=True):
    url = f"http://127.0.0.1:{port}/"
    try:
        srv = Server(("127.0.0.1", port), Handler)
    except OSError:
        print(f"Start page पहले से चल रहा है / already running: {url}")
        if open_browser:
            webbrowser.open(url)
        return None
    print(f"PravaahForge start page: {url}   (Ctrl+C to stop)", flush=True)
    if open_browser:
        threading.Timer(0.5, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
    return srv


def main(argv):
    serve(open_browser="--no-browser" not in argv)


if __name__ == "__main__":
    main(sys.argv[1:])
