// A DXF drawing -> its water main network, and its corrections: pick the file, tick the layers, read the network, repair, undo,
// a junction's GL / name. Everything the page shows goes through html`` (escaped).
/* global L */
import { get, post } from "./api.js";
import { esc, html, render } from "./html.js";
import { onLang, t } from "./i18n.js";
import { goTo, map, mapMode, showNet } from "./map.js";
import { clear as clearKml } from "./drawkml.js";

const $ = id => document.getElementById(id);
let dxfPath = "", layers = null, netName = "";

function status(msg, cls = "") {
  const s = $("status");
  s.textContent = msg;
  s.className = "status " + cls;
}

function laysOf(kind) {
  return [...document.querySelectorAll(`#laybox input[data-k="${kind}"]:checked`)].map(i => i.value);
}

let lastLayers = null;
// the layers the import from the junction labels takes as well (a PDF-made drawing: black as a whole, its buildings
// do that import little harm) - ticked with that checkbox, unticked again without it (12-Dec-2026)
const jfOn = (r, lay) => $("djf").checked && (r.guess.pipe_jf || []).includes(lay);
function jfLayers() {
  if (!lastLayers) return;
  for (const i of document.querySelectorAll('#laybox input[data-k="pipe"]'))
    if ((lastLayers.guess.pipe_jf || []).includes(i.value)) i.checked = $("djf").checked;
}
function layerTable(r) {
  lastLayers = r;
  const rows = r.layers.filter(l => l.line_m > 0 || l.texts > 0 || l.blocks > 0 || l.circles > 0);
  const tick = (kind, lay, on) => html`<input type="checkbox" data-k="${kind}" value="${lay}"${on ? html` checked` : ""}>`;
  render($("laybox"), html`<table class="lay">
    <tr><th>${t("layer")}</th><th>m</th><th>${t("pipe")}</th><th>${t("mh")}</th><th>${t("level")}</th></tr>
    ${rows.map(l => html`<tr><td><button class="small lp" data-lp="${l.layer}" title="${t("dxflayprev")}">👁</button> ${l.layer}</td><td>${Math.round(l.line_m || 0)}</td>
      <td>${l.line_m > 0 ? tick("pipe", l.layer, r.guess.pipe.includes(l.layer) || jfOn(r, l.layer)) : ""}</td>
      <td>${tick("mh", l.layer, r.guess.mh.includes(l.layer))}</td>
      <td>${l.levels ? tick("gl", l.layer, (r.guess.level || []).includes(l.layer)) : ""}</td></tr>`)}
  </table>`);
}

// ---- looking before reading (as the old app): one layer on the map (👁 in the layer table), or the whole network
// the import would make ("Preview") - nothing saved; parts in colours, the junctions without a GL red
const pcanvas = L.canvas({ padding: 0.3 });
const prevLayer = L.layerGroup().addTo(map);
const PART_COL = ["#1565c0", "#ef6c00", "#8e24aa", "#00897b", "#c62828", "#6d4c41"];
function prevClear() { prevLayer.clearLayers(); render($("dxfprevinfo"), ""); }
function prevFit() {
  const b = L.featureGroup(prevLayer.getLayers()).getBounds();
  if (b.isValid()) map.fitBounds(b.pad(0.05));
}
function prevInfo(body) {
  render($("dxfprevinfo"), html`<div class="box">${body}<div class="row"><button class="small" id="dxfprevclear">${t("dxfprevclear")}</button></div></div>`);
  $("dxfprevclear").onclick = prevClear;
}

async function layerPreview(layer) {
  status(t("reading"));
  const r = await post("/api/dxf_preview", { path: dxfPath, layer, epsg: $("epsg").value });
  if (!r.ok) return status(r.log, "err");
  prevLayer.clearLayers();
  for (const ln of r.lines) if (ln.length > 1) L.polyline(ln, { renderer: pcanvas, color: "#8e24aa", weight: 2, interactive: false }).addTo(prevLayer);
  for (const p of r.points) {
    L.circleMarker([p[0], p[1]], { renderer: pcanvas, radius: 3, color: "#6a1b9a", weight: 1, fillOpacity: 0.8 })
      .bindTooltip(esc(p[2])).addTo(prevLayer);
  }
  prevInfo(html`<b>${t("layer")}: ${r.layer}</b>
    <div class="hint">${Object.entries(r.types || {}).map(([k, v]) => `${k} ${v}`).join(", ")}</div>
    <div class="hint">${r.n_lines} ${t("dxfprevlines")}, ${(r.line_m / 1000).toFixed(2)} km${r.avg_line_m != null ? `, ${t("dxfprevavg")} ${r.avg_line_m} m` : ""}</div>
    ${r.samples.length ? html`<div class="hint">${t("glsamples")}: ${r.samples.slice(0, 8).map(s => html`<code>${s}</code> `)}</div>` : ""}
    ${r.blocks.length ? html`<div class="hint">blocks: ${r.blocks.join(", ")}</div>` : ""}
    ${r.truncated ? html`<div class="hint">${t("dxfprevcut")}</div>` : ""}`);
  prevFit();
  status("");
}
$("djf").addEventListener("change", jfLayers);
$("laybox").addEventListener("click", e => {
  const b = e.target.closest("button[data-lp]");
  if (b) { e.preventDefault(); layerPreview(b.dataset.lp); }
});

$("dxfprev").onclick = async () => {
  if (!dxfPath) return;
  if (!laysOf("pipe").length) return status(t("dxfprevnone"), "err");
  status(t("reading"));
  $("dxfprev").disabled = true;
  try {
    const r = await post("/api/dxf_netpreview", { path: dxfPath, pipe_layers: laysOf("pipe"), mh_layers: laysOf("mh"),
      level_layers: laysOf("gl"), epsg: $("epsg").value, joints_only: $("djoints").checked, junctions_first: $("djf").checked });
    if (!r.ok) return status(r.log, "err");
    prevLayer.clearLayers();
    for (const [part, pts] of r.pipes) {
      if (pts.length > 1) L.polyline(pts, { renderer: pcanvas, color: PART_COL[(Math.max(part, 1) - 1) % PART_COL.length], weight: 2.5, interactive: false }).addTo(prevLayer);
    }
    for (const [lat, lon, name, gl, deg] of r.nodes) {
      if (gl != null && deg !== 1) continue;                  // only the open ends and the junctions without a GL
      L.circleMarker([lat, lon], { renderer: pcanvas, radius: 4, color: gl == null ? "#c62828" : "#2e7d32", weight: 2, fill: false })
        .bindTooltip(esc(`${name}${gl == null ? " - GL ?" : ""}${deg === 1 ? " (" + t("dxfprevend") + ")" : ""}`)).addTo(prevLayer);
    }
    const s = r.summary;
    prevInfo(html`<b>${t("dxfprevhead")}</b>
      <table class="sum"><tr><td>${t("manholes")}</td><td>${s.junctions}</td></tr><tr><td>${t("sewers")}</td><td>${s.pipes}</td></tr>
        <tr><td>${t("length")}</td><td>${(s.length / 1000).toFixed(2)} km</td></tr><tr><td>${t("parts")}</td><td>${s.parts}</td></tr>
        <tr><td>${t("dxfprevends")}</td><td>${s.ends}</td></tr><tr><td>${t("nogl")}</td><td>${s.no_gl}</td></tr></table>
      ${Object.keys(r.problems || {}).length ? html`<div class="hint">${Object.entries(r.problems).map(([k, v]) => `${k}: ${v}`).join("; ")}</div>` : ""}
      ${r.epsg_warn ? html`<div class="hint jfhint">${t("epsgwarn")}</div>` : ""}
      ${r.jf_hint ? html`<div class="hint jfhint">${t("jfhint").replace("{parts}", s.parts).replace("{n}", r.jf_hint.labels)
        .replace("{p}", r.jf_hint.prefix).replace("{l}", r.jf_hint.lengths)} <button class="small" id="jftry">${t("jftry")}</button></div>` : ""}
      <div class="hint">${t("dxfprevhint")}</div>
      ${(r.lines || []).length ? html`<details><summary>${t("implines")}</summary><pre class="implines">${r.lines.join("\n")}</pre></details>` : ""}`);
    if ($("jftry")) $("jftry").onclick = () => { $("djf").checked = true; jfLayers(); $("dxfprev").click(); };
    prevFit();
    status("");
  } finally { $("dxfprev").disabled = false; }
};

// ---- the drawing's own texts near the network, when zoomed in (19+) and asked for
const textLayer = L.layerGroup().addTo(map);
let textTimer = null, textAsk = 0;
async function drawTexts() {
  const ask = ++textAsk;
  if (!NET || $("netbox").hidden || !$("ntexts").checked || map.getZoom() < 19) { textLayer.clearLayers(); return; }
  const b = map.getBounds();
  const r = await get("/api/net_texts", { name: netName, s: b.getSouth(), w: b.getWest(), n: b.getNorth(), e: b.getEast() }).catch(() => null);
  if (ask !== textAsk || !r || !r.ok) return;              // a newer view asked meanwhile
  textLayer.clearLayers();
  // what the import made of each text (user request 7-Dec-2026): green used, orange left over; an orange level is
  // offered as a junction's GL - click the junction, then the level
  for (const [lat, lon, txt, , st, val] of r.texts) {
    const gl = st === "g";
    const mk = L.marker([lat, lon], { interactive: gl, keyboard: false, title: gl ? t("fd_gltip") : "",
      icon: L.divIcon({ className: "dxftext" + (st ? " fd" + st : ""), html: esc(txt), iconSize: null }) }).addTo(textLayer);
    if (gl) mk.on("click", () => glFromText(val));
  }
}
let glPick = null;                                       // the junction whose form was opened last
function glFromText(v) {
  if (!glPick || !NET || !NET.nodes || !NET.nodes[glPick]) return status(t("fd_pickfirst"), "err");
  const mh = glPick;
  map.closePopup();
  edit([{ op: "set_gl", mh, gl: v }], `${mh}: GL ${v}`);
}

// ---- the drawing itself under the map (user request 7-Dec-2026): its pipe layers (or all), drawn on the server in
// the network's own placing, kept with the project; the network and the texts over it to compare and complete
map.createPane("dxfunder");
map.getPane("dxfunder").style.zIndex = 240;             // over the background tiles, under a PDF and every drawing
let dun = null, dunName = "";
function dunShow(r) {
  dunHide();
  dun = L.imageOverlay("data:image/png;base64," + r.png, r.bounds, { pane: "dxfunder", opacity: +$("dunop").value, interactive: false });
  if ($("dunon").checked) dun.addTo(map);
}
function dunHide() { if (dun) { map.removeLayer(dun); dun = null; } }
async function dunLoad(name) {
  dunHide();
  if (!name) return;
  const r = await get("/api/dxf_underlay", { name }).catch(() => null);
  if (!r || !r.ok || r.none || name !== netName) return;
  $("dunon").checked = true;
  $("dunall").checked = !!r.all;
  dunShow(r);
}
async function dunDraw() {
  if (!netName) return;
  status(t("dun_drawing"));
  const r = await post("/api/dxf_underlay", { name: netName, all: $("dunall").checked });
  if (!r.ok) { $("dunon").checked = false; return status(r.log, "err"); }
  dunShow(r);
  status(t("dun_done").replace("{n}", r.lines).replace("{mpx}", (r.m_per_px || 0).toFixed(2)), "ok");
}
$("dunon").onchange = async () => {
  if (!$("dunon").checked) {
    dunHide();
    await post("/api/dxf_underlay_clear", { name: netName });   // not kept: the project opens without it
    return;
  }
  await dunDraw();
};
$("dunall").onchange = () => { if ($("dunon").checked) dunDraw(); };
$("dunop").oninput = () => { if (dun) dun.setOpacity(+$("dunop").value); };
map.on("moveend", () => { clearTimeout(textTimer); textTimer = setTimeout(drawTexts, 250); });
$("ntexts").onchange = () => {
  if ($("ntexts").checked && map.getZoom() < 19) status(t("ntextszoom"));
  drawTexts();
};
$("showrev").onchange = () => { if (NET) draw(NET, false); };

function showSummary(d) {
  const s = d.summary;
  render($("netsum"), html`<table class="sum">
    <tr><td>${t("manholes")}</td><td>${s.manholes}</td></tr>
    <tr><td>${t("sewers")}</td><td>${s.conduits}</td></tr>
    <tr><td>${t("length")}</td><td>${(s.length / 1000).toFixed(2)} km</td></tr>
    <tr><td>${t("parts")}</td><td>${s.parts}</td></tr>
    <tr><td>${t("nogl")}</td><td>${s.no_gl}</td></tr>
  </table>`);
  const open = (d.issues || []).filter(i => !i[6]), done = (d.issues || []).filter(i => i[6]);
  const list = $("showrev").checked ? open.concat(done) : open;         // the checked ones too, greyed, when asked for
  render($("issues"), html`<div class="hint">${t("problems")}: ${open.length}${done.length ? html` (${t("reviewed")} ${done.length})` : ""}</div>
    <ul class="issues">${list.slice(0, 200).map((i, k) => html`<li data-k="${k}"${i[6] ? html` class="done"` : ""}>${i[6] ? "✓ " : ""}${i[1]}: <b>${i[2]}</b>
      ${i[6] ? html`<button class="small rv" data-k="${k}" data-un="1" title="${t("nt_unreview")}">↺</button>`
        : html`<button class="small rv" data-k="${k}" title="${t("nt_review")}">✓</button>`}</li>`)}</ul>`);
  $("issues").querySelectorAll("li").forEach(li => {
    const i = list[Number(li.dataset.k)];
    li.onclick = () => { if (i[3] != null) goTo([i[3], i[4]]); };
  });
  $("issues").querySelectorAll("button.rv").forEach(b => {
    b.onclick = e => { e.stopPropagation(); edit([{ op: "review", key: list[Number(b.dataset.k)][0], ok: !b.dataset.un }]); };
  });
}

function draw(d, fit) {
  netName = d.name;
  $("netimplines").textContent = (d.import_lines || []).join("\n");   // what the import said, kept with the project
  $("netimp").hidden = !(d.import_lines || []).length;
  if (dunName !== d.name) { dunName = d.name; dunLoad(d.name); }
  NET = d;
  $("netbox").hidden = false;
  $("netundo").disabled = !d.summary.undo;
  showNet(Object.assign({}, d, { showRev: $("showrev").checked }), onNode, fit, onPipe);
  showSummary(d);
  prevClear();
  drawTexts();
  $("netlabels").disabled = !d.label_levels;
  $("netsug").disabled = !Object.keys(d.suggest || {}).length;
  render($("netlabels"), html`${t("nt_labels")} (${d.label_levels || 0})`);
  render($("netsug"), html`${t("nt_sug")} (${Object.keys(d.suggest || {}).length})`);
  $("netrejoin").hidden = !d.cuts;                    // only when an earlier repair cut loops (<junction>-C1 ...)
  render($("netrejoin"), html`${t("nt_rejoin")} (${d.cuts || 0})`);
  prefixFill();
}

// ---- names: the main prefix of the junctions / pipes (shown, changed at once), and the app's own names from the tanks
function mainPrefix(labels) {
  const c = {};
  for (const x of labels) {
    const m = /^([A-Za-z]+[-_ /]?)\d/.exec(String(x)) || /^(.*?)(\d+)$/.exec(String(x));
    if (m && m[1]) c[m[1]] = (c[m[1]] || 0) + 1;
  }
  return Object.keys(c).sort((a, b) => c[b] - c[a])[0] || "";
}
const nodeLabels = () => Object.keys(NET.nodes || {});
const pipeLabels = () => (NET.conduits || []).map(c => c.label);
function prefixFill() {
  for (const [id, v] of [["rnpre", mainPrefix(nodeLabels())], ["rppre", mainPrefix(pipeLabels())]]) {
    const el = $(id);
    el.dataset.cur = v;
    if (document.activeElement !== el) el.value = v;
  }
}

$("rnbtn").onclick = () => {
  const ops = [], say = [];
  for (const [id, kind, labels, what] of [["rnpre", "node", nodeLabels(), t("manholes")], ["rppre", "pipe", pipeLabels(), t("sewers")]]) {
    const from = $(id).dataset.cur || "", to = $(id).value.trim();
    if (!from || !to || to === from) continue;
    const n = labels.filter(x => x.startsWith(from) && /\d/.test(x.charAt(from.length))).length;
    ops.push({ op: "rename_prefix", kind, from, to });
    say.push(`${n} ${what}: ${from}… → ${to}…`);
  }
  if (!ops.length) return status(t("rnnone"));
  if (confirm(t("rnq").replace("{list}", say.join("\n")))) edit(ops);
};

$("rnall").onclick = async () => {
  const np = $("rnpre").value.trim() || "J-", pp = $("rppre").value.trim() || "P-";
  if (!confirm(t("rnallq").replaceAll("{np}", np).replaceAll("{pp}", pp))) return;
  status(t("reading"));
  const r = await post("/api/net_renumber", { name: netName, node_prefix: np, pipe_prefix: pp, pipes: true });
  if (!r.ok) return status(r.log, "err");
  document.dispatchEvent(new CustomEvent("net-renamed", { detail: r.renamed }));   // the table edits follow
  draw(r, false);
  status(t("rnallok").replace("{n}", Object.keys(r.renamed.nodes).length).replace("{p}", Object.keys(r.renamed.pipes).length)
    .replace("{k}", r.tanks), "ok");
  document.dispatchEvent(new CustomEvent("net-edited"));
};

$("netjoints").onclick = async () => {
  if (!confirm(t("njointsq"))) return;
  status(t("reading"));
  const r = await post("/api/net_joints", { name: netName });
  if (!r.ok) return status(r.log, "err");
  draw(r, false);
  status(r.removed ? t("njointsok").replace("{n}", r.removed).replace("{m}", r.summary.manholes).replace("{p}", r.summary.conduits)
    : t("njointsnone"), "ok");
  document.dispatchEvent(new CustomEvent("net-edited"));
};

async function edit(ops, msg) {
  const r = await post("/api/net_edit", { name: netName, ops });
  if (!r.ok) return status(r.log, "err");
  draw(await get("/api/net", { name: netName }), false);
  status(msg || t("ok"), "ok");
  document.dispatchEvent(new CustomEvent("net-edited"));
}

// ---- the tools: a mode at a time; the first click (a junction / a place) waits for the second
let NET = null, mode = "select", first = null, pick = null;
const MODES = ["select", "move", "connect", "merge", "split", "place"];

function setMode(m) {
  mode = m;
  first = null;
  if (pick) { map.removeLayer(pick); pick = null; }
  document.querySelectorAll("[data-mode]").forEach(b => b.classList.toggle("primary", b.dataset.mode === m));
  map.getContainer().style.cursor = m === "select" ? "" : "crosshair";
  render($("nethint"), html`${t("nm_" + m)}`);
  $("placerow").hidden = m !== "place";               // shift all: also to a lat, lng typed (a drawing without coordinates)
}

// the whole network shifted so that the point picked first (else the network's middle) comes to the lat, lng typed -
// as the old app (Google Maps: right-click a place to copy its lat, lng)
$("placego").onclick = () => {
  const m = $("placell").value.match(/(-?\d+(?:\.\d+)?)\s*[, ]\s*(-?\d+(?:\.\d+)?)/);
  if (!m || Math.abs(+m[1]) > 90 || Math.abs(+m[2]) > 180) return status(t("placebad"), "err");
  let frm = first && first.at;
  if (!frm) {
    const pts = Object.values(NET.nodes || {}).filter(n => n.latlng).map(n => n.latlng);
    if (!pts.length) return;
    frm = L.latLngBounds(pts).getCenter();
  }
  setMode("select");
  post("/api/net_place", { name: netName, from: [frm.lat, frm.lng], to: [+m[1], +m[2]] }).then(r => {
    if (!r.ok) return status(r.log, "err");
    draw(r, true);
    if (dun) dunLoad(netName);                          // the drawing moved with the network
    status(t("placedone"), "ok");
  });
};

function mark(latlng) {
  if (pick) map.removeLayer(pick);
  pick = L.circleMarker(latlng, { radius: 10, color: "#ff6f00", weight: 3, fill: false }).addTo(map);
}

function onNode(name, n) {
  if (mode === "select") return nodeForm(name, n);
  if (mode === "move") { first = { mh: name }; mark(n.latlng); render($("nethint"), html`${name}: ${t("nm_move2")}`); return; }
  if (mode === "connect" || mode === "merge") {
    if (!first) { first = { mh: name }; mark(n.latlng); render($("nethint"), html`${name}: ${t("nm_" + mode + "2")}`); return; }
    if (first.mh === name) return;
    const ops = mode === "connect" ? [{ op: "connect", a: first.mh, b: name }] : [{ op: "merge", keep: first.mh, drop: name }];
    const msg = mode === "connect" ? `${first.mh} - ${name}` : `${name} → ${first.mh}`;
    setMode(mode);
    edit(ops, msg);
  }
}

// the junction nearest a click within NEAR_PX on the screen (a junction's dot is small: a click beside it counts)
const NEAR_PX = 20;
function nearNode(latlng) {
  const p = map.latLngToContainerPoint(latlng);
  let best = null, bd = NEAR_PX;
  for (const [name, n] of Object.entries(NET.nodes || {})) {
    if (!n.latlng) continue;
    const q = map.latLngToContainerPoint(n.latlng), d = Math.hypot(p.x - q.x, p.y - q.y);
    if (d <= bd) { bd = d; best = [name, n]; }
  }
  return best;
}

function onPipe(c, latlng) {
  if (["move", "connect", "merge"].includes(mode) && !(mode === "move" && first)) {
    const nn = nearNode(latlng);
    if (nn) onNode(nn[0], nn[1]);
    return;
  }
  if (mode === "split") { edit([{ op: "split", id: c.id, latlng: [latlng.lat, latlng.lng] }], `${c.label} ✂`); return; }
  if (mode === "select") pipeForm(c, latlng);
}

map.on("click", e => {
  if (!NET || $("netbox").hidden || mapMode.taker || mapMode.drawing) return;
  if (["select", "connect", "merge"].includes(mode) || (mode === "move" && !first)) {   // a click beside a dot / under a problem's ring
    const nn = nearNode(e.latlng);
    if (nn) onNode(nn[0], nn[1]);
    return;
  }
  if (mode === "move" && first) {
    const mh = first.mh;
    setMode("move");
    edit([{ op: "move", mh, latlng: [e.latlng.lat, e.latlng.lng] }], `${mh} ✥`);
  } else if (mode === "place") {
    if (!first) { first = { at: e.latlng }; mark(e.latlng); render($("nethint"), html`${t("nm_place2")}`); return; }
    const frm = first.at;
    setMode("select");
    post("/api/net_place", { name: netName, from: [frm.lat, frm.lng], to: [e.latlng.lat, e.latlng.lng] }).then(r => {
      if (!r.ok) return status(r.log, "err");
      draw(r, true);
      if (dun) dunLoad(netName);                        // the drawing moved with the network
      status(t("ok"), "ok");
    });
  }
});

document.addEventListener("keydown", e => { if (e.key === "Escape" && mode !== "select") setMode("select"); });

function nodeForm(name, n) {
  glPick = name;
  const box = document.createElement("div");
  render(box, html`<b>${name}</b> <span class="hint">${n.src || ""}</span>
    <div class="row"><label>${t("setgl")}</label><input type="number" step="0.01" class="gl" value="${n.gl ?? ""}"></div>
    <div class="row"><label>${t("rename")}</label><input type="text" class="nm" value="${name}"></div>
    ${NET.suggest && NET.suggest[name] ? html`<div class="hint">${t("nt_sugone")}: ${NET.suggest[name][0]}${NET.suggest[name][2] != null ? ", GL " + NET.suggest[name][2] : ""}
      <button class="small sug">${t("ok")}</button></div>` : ""}
    <div class="row"><button class="primary go">${t("ok")}</button><button class="small del">✕ ${t("nt_delmh")}</button></div>`);
  const pop = L.popup().setLatLng(n.latlng).setContent(box).openOn(map);
  box.querySelector(".go").onclick = () => {
    const ops = [];
    const gl = box.querySelector(".gl").value.trim();
    if (gl !== "" && Number(gl) !== n.gl) ops.push({ op: "set_gl", mh: name, gl: Number(gl) });
    const nm = box.querySelector(".nm").value.trim();
    if (nm && nm !== name) ops.push({ op: "rename", mh: name, to: nm });
    map.closePopup(pop);
    if (ops.length) edit(ops);
  };
  box.querySelector(".del").onclick = () => {
    map.closePopup(pop);
    if (confirm(`${name}: ${t("nt_delmhq")}`)) edit([{ op: "delete_mh", mh: name }], `${name} ✕`);
  };
  if (box.querySelector(".sug")) box.querySelector(".sug").onclick = () => { map.closePopup(pop); edit([{ op: "apply_suggestions", mh: name }]); };
}

function pipeForm(c, latlng) {
  const box = document.createElement("div");
  render(box, html`<b>${c.label}</b> <span class="hint">${c.from} → ${c.to}, ${c.len} m</span>
    <div class="row"><button class="small split">✂ ${t("nt_split")}</button>
      <button class="small nc">${c.nc ? t("nt_conn") : t("nt_noconn")}</button>
      <button class="small del">✕ ${t("nt_delpipe")}</button></div>
    <div class="hint">${t("nt_ncinfo")}</div>`);
  const pop = L.popup().setLatLng(latlng).setContent(box).openOn(map);
  box.querySelector(".split").onclick = () => { map.closePopup(pop); edit([{ op: "split", id: c.id, latlng: [latlng.lat, latlng.lng] }], `${c.label} ✂`); };
  box.querySelector(".nc").onclick = () => { map.closePopup(pop); edit([{ op: "set_noconn", ids: [c.id], value: !c.nc }]); };
  box.querySelector(".del").onclick = () => { map.closePopup(pop); if (confirm(`${c.label}: ${t("nt_delpipeq")}`)) edit([{ op: "delete_conduit", id: c.id }], `${c.label} ✕`); };
}

document.querySelectorAll("[data-mode]").forEach(b => { b.onclick = () => setMode(b.dataset.mode); });
$("netlabels").onclick = () => edit([{ op: "gl_from_labels" }]);
$("netsug").onclick = () => { if (confirm(t("nt_sugq"))) edit([{ op: "apply_suggestions" }]); };
// the loop cut heads of an earlier auto repair merged back into their junctions - a water network's loops are wanted
$("netrejoin").onclick = () => {
  const n = (NET && NET.cuts) || 0;
  if (n && confirm(t("nt_rejoinq").replace("{n}", n))) edit([{ op: "rejoin_cuts" }], t("nt_rejoinok").replace("{n}", n));
};
void MODES;

$("dxffile").onchange = async e => {
  const f = e.target.files[0];
  e.target.value = "";
  if (!f) return;
  status(`${f.name}: ${t("sending")}`);
  const token = (document.querySelector('meta[name="app-token"]') || {}).content || "";
  const r = await fetch("/api/dxf_upload?file=" + encodeURIComponent(f.name),
    { method: "POST", headers: { "Content-Type": "application/octet-stream", "X-App-Token": token }, body: f })
    .then(x => x.json()).catch(err => ({ ok: false, log: String(err) }));
  if (!r.ok) return status(r.log, "err");
  dxfPath = r.path;
  if (/\.pdf$/i.test(dxfPath)) $("epsg").value = "local";   // a PDF page has no map coordinates (12-Dec-2026)
  prevClear();
  status(t("reading"));
  layers = await post("/api/dxf_layers", { path: dxfPath });
  if (!layers.ok) return status(layers.log, "err");
  // the drawing's own name (not that of the project open before - its DXF would replace it)
  const cur = $("pname").value.trim();
  const isProject = [...$("plist").options].some(o => o.value && o.value.toLowerCase() === cur.toLowerCase());
  if (!cur || (isProject && cur !== netName)) $("pname").value = layers.name;
  layerTable(layers);
  $("dxfbox").hidden = false;
  status(f.name, "ok");
};

// ---- where the GL comes from: every layer with decimal texts (how many, how many are their pipes' lengths, their
// range, how many junctions have one near) and the lines' Z - the best ticked; the user confirms (or takes another,
// two, or none) and only then is the network read. Z ticked: Z first ("first"); only layers: the texts first, Z where
// there is none and it agrees ("auto"); nothing: no GL from the drawing ("off" and no level layer)
const NO_GL = ["(no GL layer)"];         // a layer no drawing has: no level layer guessed by itself
const f2 = v => (v == null ? "-" : Number(v).toFixed(2));
async function glChoice(go) {
  $("glbox").hidden = true;
  if (!laysOf("pipe").length) return go(laysOf("gl"), "auto");          // the import says what is missing
  status(t("glfind"));
  const r = await post("/api/dxf_gl_options", { path: dxfPath, pipe_layers: laysOf("pipe"), mh_layers: laysOf("mh") });
  if (!r.ok) return status(r.log, "err");
  status("");
  if (!r.options.length && !r.z.junctions) return go(NO_GL, "off");      // nothing to choose
  const ticked = laysOf("gl"), on = l => (ticked.length ? ticked.includes(l) : r.guess.includes(l));
  const z = r.z, few = z.distinct < Math.max(5, 0.1 * z.junctions);
  render($("glbox"), html`<div class="box"><b>${t("glhead")}</b><div class="hint">${t("glhint")}</div>
    <table class="lay"><tr><th></th><th>${t("layer")}</th><th>${t("gltexts")}</th><th title="${t("gllenstip")}">${t("gllens")}</th>
      <th>${t("glrange")}</th><th title="${t("glneartip")}">${t("glnear")}</th><th>${t("glsamples")}</th></tr>
    ${r.options.map(o => html`<tr><td><input type="checkbox" data-gl="${o.layer}"${on(o.layer) ? html` checked` : ""}></td>
      <td>${o.layer}${o.level_like ? "" : html` <span class="hint">(${t("glnotlike")})</span>`}</td><td>${o.texts}</td>
      <td>${o.lengths ? html`<span class="warn">⚠ ${o.lengths}</span>` : "-"}</td>
      <td>${o.min == null ? "-" : `${f2(o.min)} - ${f2(o.max)} (${f2(o.median)})`}</td><td>${o.near} / ${r.junctions}</td>
      <td>${o.samples.slice(0, 3).map(s => html`<code>${s}</code> `)}</td></tr>`)}
    ${z.junctions ? html`<tr><td><input type="checkbox" id="glz"${r.z_guess ? html` checked` : ""}></td>
      <td>${t("glz")}${z.ground_like ? "" : html` <span class="hint">(${t("glnotlike")})</span>`}</td><td>-</td><td>-</td>
      <td>${f2(z.min)} - ${f2(z.max)} (${f2(z.median)})</td><td>${z.junctions} / ${r.junctions}</td>
      <td>${t("glzdistinct").replace("{n}", z.distinct)}${few ? html` <span class="warn">⚠ ${t("glzfew")}</span>` : ""}${z.text_diff != null
        ? html`; ${t("glzdiff")} ${f2(z.text_diff)} m${z.text_diff > 1 ? html` <span class="warn">⚠</span>` : ""}` : ""}</td></tr>` : ""}
    </table>
    <div class="row"><button id="glok" class="primary">${t("glok")}</button><button id="glcancel">${t("cancel")}</button></div>
    <div class="hint">${t("glfoot")}</div></div>`);
  $("glbox").hidden = false;
  $("glbox").scrollIntoView({ block: "nearest" });
  $("glcancel").onclick = () => { $("glbox").hidden = true; };
  $("glok").onclick = () => {
    const chosen = [...$("glbox").querySelectorAll("[data-gl]:checked")].map(i => i.dataset.gl);
    document.querySelectorAll('#laybox input[data-k="gl"]').forEach(i => { i.checked = chosen.includes(i.value); });
    const zOn = $("glz") && $("glz").checked;
    $("glbox").hidden = true;
    go(chosen.length ? chosen : NO_GL, zOn ? "first" : (chosen.length ? "auto" : "off"));
  };
}

$("dxfimport").onclick = async () => {
  if (!dxfPath) return;
  const name = $("pname").value.trim() || layers.name;
  const taken = [...$("plist").options].some(o => o.value && o.value.toLowerCase() === name.toLowerCase());
  if (taken && name !== netName && !confirm(t("dxf_replace").replace("{name}", name))) return;
  glChoice((levelLayers, zMode) => importNet(name, levelLayers, zMode));
};

async function importNet(name, levelLayers, zMode) {
  status(t("reading"));
  $("dxfimport").disabled = true;
  try {
    const r = await post("/api/dxf_import", { name, path: dxfPath,
      pipe_layers: laysOf("pipe"), mh_layers: laysOf("mh"), level_layers: levelLayers, z_mode: zMode, epsg: $("epsg").value,
      joints_only: $("djoints").checked, junctions_first: $("djf").checked,
      node_prefix: $("dnpre").value.trim(), pipe_prefix: $("dppre").value.trim() });
    if (!r.ok && !r.summary) return status(r.log, "err");
    $("pname").value = r.name;
    clearKml();
    draw(r, true);
    document.dispatchEvent(new CustomEvent("project-opened", { detail: { name: r.name, dxf: true } }));
    status(`${t("manholes")} ${r.summary.manholes}, ${t("sewers")} ${r.summary.conduits}`, "ok");
    if ((r.import_lines || []).some(s => s.startsWith("Coordinates"))) status(t("epsgwarn"), "err");
  } finally { $("dxfimport").disabled = false; }
}

// a survey drawing's roads as the map's own layout (as the water copy, 17-Nov-2026): the layers ticked as Pipe are the
// road centrelines, those ticked as GL the levels (none: the drawing's own level layers and survey points); they come
// onto the map as a KML drawing (roads + GL points) - main.js opens it; the layout is then made as for a KML
$("dxfroads").onclick = async () => {
  if (!dxfPath) return;
  if (!laysOf("pipe").length) return status(t("dxfroadsnone"), "err");
  if ($("epsg").value === "local") return status(t("dxfroadslocal"), "err");
  status(t("reading"));
  $("dxfroads").disabled = true;
  try {
    const r = await post("/api/dxf_roads", { path: dxfPath, road_layers: laysOf("pipe"), level_layers: laysOf("gl"),
      epsg: $("epsg").value });
    if (!r.ok) return status(r.log, "err");
    $("dxfbox").hidden = true;
    $("netbox").hidden = true;                    // a DXF network open before: its tools go, the roads become the layout
    document.dispatchEvent(new CustomEvent("roads-kml", { detail: { kml: r.kml, name: `${layers.name || "roads"}_roads`,
      roads: r.roads, spots: r.spots, far: r.far } }));
  } finally { $("dxfroads").disabled = false; }
};

$("netrepair").onclick = async () => {
  const r = await post("/api/net_repair", { name: netName });
  if (!r.ok && !r.summary) return status(r.log, "err");
  draw(r, false);
  status(r.log, "ok");
};

$("netundo").onclick = async () => {
  const r = await post("/api/net_undo", { name: netName });
  if (!r.ok && !r.summary) return status(r.log, "err");
  draw(r, false);
};

// a DXF project opened from the list
export function openNet(d) {
  clearKml();
  setMode("select");
  draw(d, true);
}

// pipes joined elsewhere on the page (the isolated pieces' joins): the network drawn again
document.addEventListener("net-changed", async () => {
  if (netName) draw(await get("/api/net", { name: netName }), false);
});

// a language switch: the layer table (its ticks as they are now), the network's summary and buttons drawn again
onLang(() => {
  if (lastLayers && !$("laybox").hidden) {
    const ticked = {};
    for (const k of ["pipe", "mh", "gl"]) ticked[k] = laysOf(k);
    layerTable(lastLayers);
    $("laybox").querySelectorAll("input[data-k]").forEach(i => { i.checked = ticked[i.dataset.k].includes(i.value); });
  }
  if (NET) {
    showSummary(NET);
    render($("netlabels"), html`${t("nt_labels")} (${NET.label_levels || 0})`);
    render($("netsug"), html`${t("nt_sug")} (${Object.keys(NET.suggest || {}).length})`);
    render($("netrejoin"), html`${t("nt_rejoin")} (${NET.cuts || 0})`);
  }
  if (!first) render($("nethint"), html`${t("nm_" + mode)}`);    // the tool's hint (a pick half made keeps its own)
});
