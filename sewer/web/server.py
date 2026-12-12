"""The sewer page's server: python -m sewer [--port 8775] [--no-browser] -> http://127.0.0.1:8775/

Guards from day one (BLUEPRINT 2.7): this computer only (bound to 127.0.0.1, the Host header checked), a POST only
from this computer's pages (Origin) and only with this run's token (written into the page, sent back in X-App-Token),
the page under a Content-Security-Policy that runs only its own script files, a body limit, and static files only
from the page's own folder by a list made at start.
"""
import hmac
import json
import os
import secrets
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from sewer import PKG
from sewer.data import project
from sewer.data import inputs, results
from sewer.run import design_run, dxfnet, layout, underlay, zoning_run

PORT = 8775
STATIC = os.path.join(PKG, "static")
MAX_BODY = 30 * 1024 * 1024
MAX_DXF = 1024 * 1024 * 1024                              # a drawing picked on the page, stored as it is
LOCAL_HOSTS = ("127.0.0.1", "localhost")
TOKEN = secrets.token_urlsafe(32)
TOKEN_HEADER = "X-App-Token"
CSP = ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob: https: http:; "
       "connect-src 'self' http://127.0.0.1:* http://localhost:*; frame-src 'self'; object-src 'none'; base-uri 'self'; "
       "form-action 'self'")
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8",
         ".png": "image/png", ".svg": "image/svg+xml", ".ico": "image/x-icon", ".json": "application/json"}
LOCK = threading.Lock()                                   # one page call that writes the project at a time


def _pages():
    """{url path: (file, type)} - every file of static/ with a known type, read at start (nothing else is served)."""
    out = {"/": ("index.html", TYPES[".html"])}
    for d, _, fs in os.walk(STATIC):
        for f in fs:
            ext = os.path.splitext(f)[1].lower()
            if ext in TYPES:
                rel = os.path.relpath(os.path.join(d, f), STATIC).replace(os.sep, "/")
                out["/" + rel] = (rel, TYPES[ext])
    return out


PAGES = _pages()



class Server(ThreadingHTTPServer):
    """The page's server, the port its own: on Windows SO_REUSEADDR would let a second server bind the same port (and
    take the page's calls of another copy - found 27-Nov-2026), so not that; SO_EXCLUSIVEADDRUSE keeps others off it."""
    allow_reuse_address = os.name != "nt"

    def server_bind(self):
        if os.name == "nt":
            import socket
            self.socket.setsockopt(socket.SOL_SOCKET, getattr(socket, "SO_EXCLUSIVEADDRUSE", -5), 1)
        super().server_bind()

class Handler(BaseHTTPRequestHandler):
    server_version = "pravaahforge_sewer"

    def log_message(self, fmt, *args):
        pass

    # ------------------------------------------------------------------------------------------- guards, answers
    def _send(self, code, body, ctype="application/json; charset=utf-8", headers=None):
        data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def _drain(self):
        self.rfile.read(min(int(self.headers.get("Content-Length") or 0), MAX_BODY))

    def _local(self):
        if (self.headers.get("Host") or "").split(":")[0] in LOCAL_HOSTS:
            return True
        self._send(403, {"ok": False, "log": "local use only"})
        return False

    def _own_page(self):
        origin = self.headers.get("Origin")
        if origin is None or urlparse(origin).hostname in LOCAL_HOSTS:
            return True
        self._drain()
        self._send(403, {"ok": False, "log": "local use only"})
        return False

    def _token(self):
        if hmac.compare_digest(str(self.headers.get(TOKEN_HEADER) or "").encode(), TOKEN.encode()):
            return True
        self._drain()
        self._send(403, {"ok": False, "token": True,
                         "log": "page पुराना है - page दोबारा खोलें (F5) / the page is out of date: reload it"})
        return False

    def _name(self, u):
        return project.safe_name((parse_qs(u.query).get("name") or [""])[0])

    # ------------------------------------------------------------------------------------------------------ GET
    def do_GET(self):
        if not self._local():
            return
        u = urlparse(self.path)
        if u.path in PAGES:
            fname, ctype = PAGES[u.path]
            with open(os.path.join(STATIC, fname), "rb") as fh:
                data = fh.read()
            if fname == "index.html":
                data = data.replace(b"__APP_TOKEN__", TOKEN.encode("ascii"))
                return self._send(200, data, ctype, {"Content-Security-Policy": CSP})
            return self._send(200, data, ctype)
        fn = self.GET.get(u.path)
        if fn is None:
            return self._send(404, {"ok": False, "log": "not found"})
        try:
            return self._send(200, fn(self, u))
        except Exception as e:                            # shown on the page, not a server crash
            return self._send(200, {"ok": False, "log": f"{type(e).__name__}: {e}"})

    def _get_version(self, u):
        return {"ok": True, "app": "PravaahForge", "module": "sewer", "pid": os.getpid()}

    def _get_projects(self, u):
        return {"ok": True, "projects": project.list_projects()}

    def _get_project(self, u):
        nm = self._name(u)
        doc = project.load(nm)
        if doc is None:
            return {"ok": False, "log": f"project '{nm}' नहीं मिला / not found"}
        if (doc.get("inputs") or {}).get("source") == "dxf":
            return {"ok": True, "name": nm, "kind": "dxf", "net": dxfnet.page(nm)}
        return {"ok": True, "name": nm, "kind": "kml", "kml": project.drawing(nm) or "", "layout": layout.result(nm)}

    def _get_net(self, u):
        return dxfnet.page(self._name(u))

    def _get_net_texts(self, u):
        q = parse_qs(u.query)
        bb = [float((q.get(k) or ["0"])[0]) for k in ("s", "w", "n", "e")]
        return dxfnet.texts(self._name(u), bb)

    def _get_catalogs(self, u):
        return {"ok": True, "catalogs": inputs.catalogs()}

    def _get_last(self, u):                             # the zoning / design made last, shown again on opening
        return results.last_results(self._name(u))

    def _get_lists(self, u):                            # what the page drew / chose, kept with the project
        return dict(project.lists_of(self._name(u)), ok=True)

    def _get_outputs(self, u):                          # the Outputs list: the project's files, newest first
        return project.output_files(self._name(u))

    def _get_underlay(self, u):                         # the project's PDF under the map, if any
        return underlay.load(self._name(u))

    def _get_dxf_underlay(self, u):                     # the project's drawing under the map, if kept
        return dxfnet.dxf_underlay_load(self._name(u))

    GET = {"/api/underlay": _get_underlay, "/api/dxf_underlay": _get_dxf_underlay, "/api/outputs": _get_outputs, "/api/version": _get_version, "/api/projects": _get_projects, "/api/project": _get_project,
           "/api/net": _get_net, "/api/net_texts": _get_net_texts, "/api/catalogs": _get_catalogs,
           "/api/last": _get_last, "/api/lists": _get_lists}

    # ----------------------------------------------------------------------------------------------------- POST
    def do_POST(self):
        if not self._local() or not self._own_page() or not self._token():
            return
        n = int(self.headers.get("Content-Length") or 0)
        if urlparse(self.path).path == "/api/dxf_upload":
            return self._dxf_upload(n)
        if urlparse(self.path).path == "/api/pdf_upload":
            return self._pdf_upload(n)
        if n > MAX_BODY:
            self._drain()
            return self._send(413, {"ok": False, "log": "too large"})
        try:
            req = json.loads(self.rfile.read(n).decode("utf-8") or "{}")
        except ValueError:
            return self._send(400, {"ok": False, "log": "bad JSON"})
        if not isinstance(req, dict):
            return self._send(400, {"ok": False, "log": "bad request"})
        fn = self.POST.get(urlparse(self.path).path)
        if fn is None:
            return self._send(404, {"ok": False, "log": "not found"})
        try:
            with LOCK:
                return self._send(200, fn(self, req))
        except ValueError as e:                           # a message for the user
            return self._send(200, {"ok": False, "log": str(e)})
        except Exception as e:
            return self._send(200, {"ok": False, "log": f"{type(e).__name__}: {e}"})

    def _dxf_upload(self, n):
        """The bytes of a drawing picked on the page -> projects/_drawings/<its name>.dxf (or .pdf: a vector PDF read
        as a drawing, 12-Dec-2026); its path back."""
        fname = os.path.basename((parse_qs(urlparse(self.path).query).get("file") or [""])[0])
        ext = os.path.splitext(fname)[1].lower()
        if ext not in (".dxf", ".pdf"):
            self._drain()
            return self._send(400, {"ok": False, "log": "केवल .dxf या .pdf file (DWG हो तो पहले DXF में save करें) / "
                                                        "only .dxf or .pdf"})
        if n > MAX_DXF:
            return self._send(413, {"ok": False, "log": f"file बहुत बड़ी / too large ({n / 1048576:.0f} MB)"})
        folder = os.path.join(project.projects_root(), "_drawings")
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, project.safe_name(fname[:-4]) + ext)
        left = n
        with open(path + ".part", "wb") as fh:
            while left > 0:
                chunk = self.rfile.read(min(left, 1 << 20))
                if not chunk:
                    break
                fh.write(chunk)
                left -= len(chunk)
        if left:
            os.remove(path + ".part")
            return self._send(400, {"ok": False, "log": "upload अधूरा रहा / the upload was cut short"})
        os.replace(path + ".part", path)
        return self._send(200, {"ok": True, "path": path, "mb": round(n / 1048576, 1)})

    def _post_lists(self, req):                         # what the page drew / chose, kept with the project
        project.save_lists(req.get("name"), req.get("lists"), req.get("edits"), req.get("page"))
        return {"ok": True}

    def _pdf_upload(self, n):
        """A PDF picked on the page (to lay under the map) -> projects/_drawings/<its name>.pdf; its pages back."""
        fname = os.path.basename((parse_qs(urlparse(self.path).query).get("file") or [""])[0])
        if not fname.lower().endswith(".pdf"):
            self._drain()
            return self._send(400, {"ok": False, "log": "केवल .pdf file / only .pdf"})
        if n > underlay.MAX_PDF:
            return self._send(413, {"ok": False, "log": f"file बहुत बड़ी / too large ({n / 1048576:.0f} MB)"})
        folder = underlay.drawings_dir()
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, project.safe_name(fname[:-4]) + ".pdf")
        left = n
        with open(path + ".part", "wb") as fh:
            while left > 0:
                chunk = self.rfile.read(min(left, 1 << 20))
                if not chunk:
                    break
                fh.write(chunk)
                left -= len(chunk)
        if left:
            os.remove(path + ".part")
            return self._send(400, {"ok": False, "log": "upload अधूरा रहा / the upload was cut short"})
        os.replace(path + ".part", path)
        try:
            return self._send(200, underlay.info(path))
        except ValueError as e:
            return self._send(200, {"ok": False, "log": str(e)})

    def _post_pdf_page(self, req):                      # one page of the PDF as a picture, to mark points on
        import base64
        png, (w, h) = underlay.render(req.get("path"), req.get("page") or 0)
        return {"ok": True, "png": base64.b64encode(png).decode("ascii"), "w": w, "h": h}

    def _post_underlay_align(self, req):                # the page fitted to the points and kept under the map
        return underlay.align(req.get("name"), req.get("path"), req.get("page") or 0, req.get("pairs"),
                              req.get("white", True) is not False)

    def _post_underlay_clear(self, req):
        return underlay.clear(req.get("name"))

    def _post_dxf_underlay(self, req):                  # the drawing (DXF) under the map, drawn now and kept
        return dxfnet.dxf_underlay(req.get("name"), bool(req.get("all")))

    def _post_dxf_underlay_clear(self, req):
        return dxfnet.dxf_underlay_clear(req.get("name"))

    def _post_save(self, req):                          # the map's drawing kept as it is, without making the layout
        kml = str(req.get("kml") or "")
        old = project.load(req.get("name"))
        if old and (old.get("inputs") or {}).get("source") == "dxf":   # a DXF network's project is not made a KML one
            return {"ok": False, "log": "इस नाम का DXF project है - drawing दूसरे नाम से सहेजें / a DXF project has this "
                                        "name - save the drawing under another name"}
        doc = project.save_drawing(req.get("name"), kml)
        return {"ok": True, "name": doc["name"]}

    def _post_layout(self, req):
        return layout.run(req.get("name"), str(req.get("kml") or ""), gl_mode=req.get("gl_mode") or "spots",
                          flat_gl=req.get("flat_gl"), snap=float(req.get("snap") or 1.0),
                          spacing=float(req.get("spacing") if req.get("spacing") not in (None, "") else 30.0),
                          node_prefix=req.get("node_prefix"), pipe_prefix=req.get("pipe_prefix"))

    def _post_dxf_gl_options(self, req):                # the layers the GL could come from, for the user to tick
        return dxfnet.gl_options(req.get("path"), req.get("pipe_layers"), req.get("mh_layers"))

    def _post_kmz(self, req):                           # a KMZ picked on the page -> its KML's text
        import base64
        import binascii
        try:
            data = base64.b64decode(str(req.get("b64") or ""), validate=True)
        except (binascii.Error, ValueError):
            raise ValueError("KMZ नहीं पढ़ी गई / the KMZ could not be read") from None
        return {"ok": True, "kml": layout.kmz_text(data)}

    def _post_layout_gl(self, req):                     # a layout's GLs given on the page / filled along the pipes
        gls = req.get("gls") or {}
        if not isinstance(gls, dict):
            return {"ok": False, "log": "gls: {manhole: m}"}
        return layout.set_gl(req.get("name"), {str(k): v for k, v in gls.items()}, bool(req.get("fill")))

    def _post_dxf_layers(self, req):
        return dxfnet.layers(req.get("path"))

    def _post_dxf_roads(self, req):                     # road centrelines + levels of a drawing -> KML for the layout
        return dxfnet.roads_kml(req.get("path"), req.get("road_layers"), req.get("level_layers"), req.get("epsg"))

    def _post_dxf_preview(self, req):
        return dxfnet.preview(req.get("path"), req.get("layer"), req.get("epsg"))

    def _post_dxf_netpreview(self, req):
        return dxfnet.net_preview(req.get("path"), req.get("pipe_layers"), req.get("mh_layers"),
                                  req.get("level_layers"), req.get("epsg"), req.get("z_mode") or "auto",
                                  bool(req.get("junctions_first")))

    def _post_dxf_import(self, req):
        return dxfnet.import_dxf(req.get("name"), req.get("path"), req.get("pipe_layers"), req.get("mh_layers"),
                                 req.get("level_layers"), req.get("epsg"), req.get("z_mode") or "auto",
                                 req.get("il_layers"), req.get("node_prefix"), req.get("pipe_prefix"),
                                 bool(req.get("junctions_first")))

    def _post_net_edit(self, req):
        return dxfnet.edit(req.get("name"), req.get("ops"))

    def _post_net_undo(self, req):
        return dxfnet.undo(req.get("name"))

    def _post_net_repair(self, req):
        return dxfnet.repair(req.get("name"), req.get("join_gap_m") or 1.0, req.get("tjoint_m") or 0.5,
                             req.get("loops", True), req.get("gl", True))

    def _post_net_place(self, req):
        return dxfnet.place(req.get("name"), req["from"], req["to"], req.get("points"))

    def _post_zoning(self, req):
        return zoning_run.run_zoning(req.get("name"), req)

    def _post_design(self, req):
        return design_run.run_design(req.get("name"), req)

    def _post_zoning_export(self, req):
        return zoning_run.export_zoning(req.get("name"), req)

    def _post_open(self, req):                          # a file opened, or its folder (folder: true)
        return project.open_output(req.get("name"), req.get("file"), bool(req.get("folder")))

    POST = {"/api/open": _post_open, "/api/zoning": _post_zoning, "/api/design": _post_design, "/api/zoning_export": _post_zoning_export,
            "/api/save": _post_save, "/api/layout": _post_layout, "/api/layout_gl": _post_layout_gl,
            "/api/dxf_layers": _post_dxf_layers,
            "/api/dxf_preview": _post_dxf_preview, "/api/dxf_roads": _post_dxf_roads, "/api/dxf_netpreview": _post_dxf_netpreview,
            "/api/dxf_import": _post_dxf_import, "/api/net_edit": _post_net_edit, "/api/net_undo": _post_net_undo,
            "/api/net_repair": _post_net_repair, "/api/net_place": _post_net_place,
            "/api/lists": _post_lists, "/api/dxf_gl_options": _post_dxf_gl_options, "/api/kmz": _post_kmz,
            "/api/pdf_page": _post_pdf_page, "/api/underlay_align": _post_underlay_align,
            "/api/underlay_clear": _post_underlay_clear, "/api/dxf_underlay": _post_dxf_underlay,
            "/api/dxf_underlay_clear": _post_dxf_underlay_clear}


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    port = int(argv[argv.index("--port") + 1]) if "--port" in argv else PORT
    try:
        srv = Server(("127.0.0.1", port), Handler)
    except OSError:
        print(f"port {port} पहले से व्यस्त (app / दूसरी window चल रही है) / port {port} is in use - "
              f"close it, or give --port", flush=True)
        sys.exit(1)
    url = f"http://127.0.0.1:{srv.server_address[1]}/"
    print(f"PravaahForge sewer: {url}", flush=True)
    if "--no-browser" not in argv:
        webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
