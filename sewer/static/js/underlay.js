// A PDF page under the map (user request 7-Dec-2026: draw the network straight from a PDF - a CAD print or a scan): the
// PDF sent to the server, a page shown in a small window over the map; the user clicks a place on the page, then the
// same place on the map - two pairs at least (three better) - and "Fit" lays the page on the map there (the server
// fits and turns it, white made see-through: run/underlay.py). Kept with the project and shown again on opening; the
// network is then drawn on it with the page's own tools (Layout). The sewer program's own copy (water's js/underlay.js its twin).
/* global L */
import { get, post } from "./api.js";
import { onLang, t } from "./i18n.js";
import { layers, map, mapMode } from "./map.js";

const $ = id => document.getElementById(id);
const UL = { path: "", pages: [], page: 0, img: null, pairs: [], waiting: null, shown: null, meta: null };
map.createPane("underlay");
map.getPane("underlay").style.zIndex = 250;            // over the background tiles, under every drawing / network
const marks = L.layerGroup().addTo(map);             // the points marked on the map
let pdfMap = null, pdfImg = null, pdfMarks = null;

function status(msg, cls = "") {
  const s = $("status");
  s.textContent = msg;
  s.className = "status " + cls;
}
const pname = () => $("pname").value.trim();

// ---- the PDF sent and its page shown in the window over the map
$("ulfile").onchange = async e => {
  const f = e.target.files[0];
  e.target.value = "";
  if (!f) return;
  status(`${f.name}: ${t("sending")}`);
  const token = (document.querySelector('meta[name="app-token"]') || {}).content || "";
  const r = await fetch("/api/pdf_upload?file=" + encodeURIComponent(f.name),
    { method: "POST", headers: { "Content-Type": "application/octet-stream", "X-App-Token": token }, body: f })
    .then(x => x.json()).catch(err => ({ ok: false, log: String(err) }));
  if (!r.ok) return status(r.log, "err");
  UL.path = r.path;
  UL.pages = r.pages || [];
  const sel = $("ulpage");
  sel.textContent = "";
  UL.pages.forEach((p, i) => {
    const o = document.createElement("option");
    o.value = String(i);
    o.textContent = `${i + 1}  (${Math.round(p[0] / 72 * 25.4)} × ${Math.round(p[1] / 72 * 25.4)} mm)`;
    sel.append(o);
  });
  $("ulpagerow").hidden = UL.pages.length < 2;
  $("ulbox").hidden = false;
  await showPage(0);
};
$("ulpage").onchange = () => showPage(+$("ulpage").value);

async function showPage(i) {
  status(t("ul_rendering"));
  const r = await post("/api/pdf_page", { path: UL.path, page: i });
  if (!r.ok) return status(r.log, "err");
  UL.page = i;
  UL.img = { w: r.w, h: r.h };
  clearPairs();
  openWin("data:image/png;base64," + r.png, r.w, r.h);
  startMarking();
  status(t("ul_shown"), "ok");
}

function openWin(src, w, h) {
  $("ulwin").hidden = false;
  if (!pdfMap) {
    pdfMap = L.map("ulpdf", { crs: L.CRS.Simple, minZoom: -6, maxZoom: 4, zoomSnap: 0.25, attributionControl: false });
    pdfMarks = L.layerGroup().addTo(pdfMap);
    pdfMap.on("click", e => pickOnPdf(e.latlng));
  }
  if (pdfImg) pdfMap.removeLayer(pdfImg);
  const b = [[-h, 0], [0, w]];                         // the page's pixel (x, y down) is the point (lng x, lat -y)
  pdfImg = L.imageOverlay(src, b).addTo(pdfMap);
  setTimeout(() => { pdfMap.invalidateSize(); pdfMap.fitBounds(b); }, 0);
}
$("ulwinclose").onclick = () => { $("ulwin").hidden = true; stopMarking(); };

// ---- the pairs: a place on the page, then the same place on the map
function startMarking() {
  UL.marking = true;
  $("ulmark").classList.add("primary");
  if (!$("ulwin").hidden) step();
}
function stopMarking() {
  UL.marking = false;
  UL.waiting = null;
  if (mapMode.taker === pickOnMap) mapMode.taker = null;
  map.getContainer().style.cursor = "";
  $("ulmark").classList.remove("primary");
  step();
}
$("ulmark").onclick = () => {
  if (!UL.img) return;
  if (UL.marking) return stopMarking();
  $("ulwin").hidden = false;
  setTimeout(() => pdfMap && pdfMap.invalidateSize(), 0);
  startMarking();
};
function step() {
  const n = UL.pairs.length + 1;
  $("ulwinstep").textContent = !UL.marking ? "" : UL.waiting ? t("ul_now_map").replace("{n}", n)
    : t("ul_now_pdf").replace("{n}", n);
  const txt = UL.pairs.map((p, i) => `${i + 1}: (${Math.round(p.px)}, ${Math.round(p.py)}) → ${p.lat.toFixed(6)}, ${p.lng.toFixed(6)}`);
  $("ulpairs").textContent = txt.length ? txt.join("  ·  ") : t("ul_nopairs");
  $("ulapply").disabled = UL.pairs.length < 2;
  if (UL.marking) status(UL.waiting ? t("ul_now_map").replace("{n}", n) : t("ul_now_pdf").replace("{n}", n));
}
function numIcon(n, cls) {
  return L.divIcon({ className: "ulpt " + cls, html: `<span>${n}</span>`, iconSize: [22, 22], iconAnchor: [11, 11] });
}
function pickOnPdf(ll) {
  if (!UL.marking || !UL.img) return;
  const px = ll.lng, py = -ll.lat;
  if (px < 0 || py < 0 || px > UL.img.w || py > UL.img.h) return;
  if (UL.waiting) pdfMarks.removeLayer(UL.waiting.mk);
  const n = UL.pairs.length + 1;
  UL.waiting = { px, py, mk: L.marker(ll, { icon: numIcon(n, "pdf") }).addTo(pdfMarks) };
  mapMode.taker = pickOnMap;                            // the next map click is that place (not a junction's form)
  map.getContainer().style.cursor = "crosshair";
  step();
}
function pickOnMap(ll) {
  if (!UL.waiting) return;
  const n = UL.pairs.length + 1;
  UL.pairs.push({ px: UL.waiting.px, py: UL.waiting.py, lat: ll.lat, lng: ll.lng, pmk: UL.waiting.mk,
    mmk: L.marker(ll, { icon: numIcon(n, "map") }).addTo(marks) });
  UL.waiting = null;
  mapMode.taker = null;
  map.getContainer().style.cursor = "";
  step();
}
map.on("click", e => { if (UL.waiting && mapMode.taker === pickOnMap) pickOnMap(e.latlng); });
$("ulundo").onclick = () => {
  if (UL.waiting) { pdfMarks.removeLayer(UL.waiting.mk); UL.waiting = null; mapMode.taker = null; }
  else if (UL.pairs.length) { const p = UL.pairs.pop(); pdfMarks.removeLayer(p.pmk); marks.removeLayer(p.mmk); }
  map.getContainer().style.cursor = "";
  step();
};
function clearPairs() {
  UL.pairs = [];
  UL.waiting = null;
  if (pdfMarks) pdfMarks.clearLayers();
  marks.clearLayers();
  step();
}

// ---- fitted on the server, laid under the map
$("ulapply").onclick = async () => {
  if (!pname()) return status(t("ul_noname"), "err");
  const r = await post("/api/underlay_align", { name: pname(), path: UL.path, page: UL.page, white: $("ulwhite").checked,
    pairs: UL.pairs.map(p => ({ px: p.px, py: p.py, lat: p.lat, lng: p.lng })) });
  if (!r.ok) return status(r.log, "err");
  stopMarking();
  $("ulwin").hidden = true;
  $("ulbox").hidden = true;                           // "Match the points again" brings them back
  marks.clearLayers();
  show(r, true);
  status(t("ul_done"), "ok");
};

function show(r, fit) {
  if (UL.shown) { map.removeLayer(UL.shown); layers.removeLayer(UL.shown); }
  UL.meta = r;
  UL.shown = L.imageOverlay("data:image/png;base64," + r.png, r.bounds,
    { pane: "underlay", opacity: +$("ulop").value, interactive: false });
  if ($("ulon").checked) UL.shown.addTo(map);
  layers.addOverlay(UL.shown, "PDF");
  $("ulshown").hidden = false;
  info();
  if (fit) map.fitBounds(r.bounds);
}
function info() {
  const r = UL.meta;
  if (!r) return;
  const worst = Math.max(0, ...(r.miss_m || []));
  $("ulinfo").textContent = t("ul_info").replace("{pdf}", r.pdf).replace("{page}", r.page + 1)
    .replace("{n}", (r.pairs || []).length).replace("{miss}", worst.toFixed(1)).replace("{mpx}", (r.m_per_px || 0).toFixed(2));
}
onLang(() => { info(); step(); });
$("ulop").oninput = () => { if (UL.shown) UL.shown.setOpacity(+$("ulop").value); };
$("ulon").onchange = () => {
  if (!UL.shown) return;
  if ($("ulon").checked) UL.shown.addTo(map); else map.removeLayer(UL.shown);
};
$("ulagain").onclick = async () => {                   // the same PDF and points again: more points, or one moved
  const m = UL.meta;
  if (!m) return;
  if (UL.path !== m.path || !UL.img) {
    UL.path = m.path;
    UL.pages = [];
    const r = await post("/api/pdf_page", { path: m.path, page: m.page });
    if (!r.ok) return status(r.log, "err");
    UL.page = m.page;
    UL.img = { w: r.w, h: r.h };
    openWin("data:image/png;base64," + r.png, r.w, r.h);
  } else {
    $("ulwin").hidden = false;
  }
  clearPairs();
  for (const p of m.pairs || []) {                    // the points kept: shown again, to keep or undo
    const n = UL.pairs.length + 1;
    UL.pairs.push({ px: p.px, py: p.py, lat: p.lat, lng: p.lng,
      pmk: L.marker([-p.py, p.px], { icon: numIcon(n, "pdf") }).addTo(pdfMarks),
      mmk: L.marker([p.lat, p.lng], { icon: numIcon(n, "map") }).addTo(marks) });
  }
  $("ulbox").hidden = false;
  startMarking();
};
$("ulclear").onclick = async () => {
  if (!confirm(t("ul_clearq"))) return;
  const r = await post("/api/underlay_clear", { name: pname() });
  if (!r.ok) return status(r.log, "err");
  hide();
};
function hide() {
  if (UL.shown) { map.removeLayer(UL.shown); layers.removeLayer(UL.shown); }
  UL.shown = null;
  UL.meta = null;
  $("ulshown").hidden = true;
}

// a project opened: its PDF under the map, if it has one
export async function loadFor(name) {
  hide();
  if (!name) return;
  const r = await get("/api/underlay", { name });
  if (r.ok && !r.none) show(r, false);
}
