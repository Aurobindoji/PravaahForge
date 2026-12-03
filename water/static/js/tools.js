// The features the page draws on the map for the zoning and design - barriers, zone loops, crossings, wards (a DXF
// network's), bulk consumers, PRVs, new tube wells - their properties, kept with the project (/api/lists), and the
// pipe / junction edits of the design. Sent with every zoning / design in the old app's shape (req barriers, loops,
// crossings, wards, bulk, prvs, tws, use_prv, edits). Drawn with Leaflet.draw.
/* global L */
import { post } from "./api.js";
import { esc, html, render } from "./html.js";
import { isEn, onLang, t } from "./i18n.js";
import { draw } from "./drawhelp.js";
import { layers, map } from "./map.js";
import { findSource } from "./find.js";

const $ = id => document.getElementById(id);
const drawnLayer = L.featureGroup().addTo(map);
layers.addOverlay(drawnLayer, "Drawn");

const BARRIER_TYPES = [["highway", "Highway", "Highway"], ["expressway", "Expressway", "Expressway"],
  ["railway", "रेलवे लाइन", "Railway line"], ["canal", "नहर / नाला", "Canal / nala"], ["other", "अन्य", "Other"]];
const LOOP_MODES = [["", "पूछें", "Ask"], ["keep", "यही zone सीमा रखें", "Keep this zone boundary"],
  ["merge", "बगल वाले zone में merge", "Merge into the neighbouring zone"], ["split", "स्वतः नया zone बनाएँ", "Make new zones by itself"]];
const CH = ["Saturated (Core)", "High (Proximal Developed)", "Medium (Proximal Developing)", "Low (Far-open)"];
const WARD_CHARS = [["", "— (page का गुणक)", "— (the page's factor)"]].concat(CH.map(c => [c, c, c]));
const opts = list => list.map(o => [o[0], isEn() ? o[2] : o[1]]);

// kind -> the req list it goes to, its shape, colour, default properties and the fields of its form
const KINDS = {
  barrier: { list: "barriers", shape: "line", color: "#d32f2f", defaults: n => ({ name: `Barrier ${n}`, type: "highway", gap_m: "1" }),
    fields: [["name", "text"], ["type", () => opts(BARRIER_TYPES)], ["gap_m", "number"]] },
  loop: { list: "loops", shape: "polygon", color: "#ad1457", defaults: n => ({ name: `Zone ${n}`, on_limit: "" }),
    fields: [["name", "text"], ["on_limit", () => opts(LOOP_MODES)]] },
  crossing: { list: "crossings", shape: "line", color: "#00897b", defaults: n => ({ name: `Crossing ${n}`, tol_m: "", snap_m: "" }),
    fields: [["name", "text"], ["tol_m", "number"], ["snap_m", "number"]] },
  ward: { list: "wards", shape: "polygon", color: "#f9a825", dxfOnly: true,
    defaults: n => ({ name: `Ward ${n}`, population: "", ward_no: "", character: "" }),
    fields: [["name", "text"], ["population", "number"], ["ward_no", "text"], ["character", () => opts(WARD_CHARS)]] },
  bulk: { list: "bulk", shape: "point", color: "#6d4c41", defaults: n => ({ name: `Bulk ${n}`, kld: "", peak: "" }),
    fields: [["name", "text"], ["kld", "number"], ["peak", "number"]] },
  prv: { list: "prvs", shape: "point", color: "#ff6f00", defaults: n => ({ name: `PRV ${n}`, setting_m: "" }),
    fields: [["name", "text"], ["setting_m", "number"]] },
  tw: { list: "tws", shape: "point", color: "#00897b", defaults: n => ({ name: `TW ${n}`, discharge_lpm: "" }),
    fields: [["name", "text"], ["discharge_lpm", "number"]] },
};

let project = "", isDxf = false, selected = null, saveTimer = null;
let extra = {};                 // the other lists kept with these (the OHTs: water.js) - saved along
let edits = { pipes: {}, junctions: {} };
let onChange = () => {};
let pageData = () => null;      // the ward table / census / method (wards.js), saved with the lists
export function pageSource(fn) { pageData = fn; }

export function whenChanged(fn) { onChange = fn; }

function dot(color, letter) {
  return L.divIcon({ className: "tmark", iconSize: [18, 18], html: `<span style="background:${color}">${letter}</span>` });
}

function shapeOf(kind, latlngs) {
  const k = KINDS[kind];
  if (k.shape === "point") return L.marker(latlngs, { icon: dot(k.color, kind[0].toUpperCase()), draggable: true });
  const o = { color: k.color, weight: 3, fillOpacity: 0.08, dashArray: kind === "crossing" ? "6 4" : null };
  return k.shape === "polygon" ? L.polygon(latlngs, o) : L.polyline(latlngs, o);
}

function tip(layer) {
  const p = layer.props, k = layer.kind;
  let s = p.name || k;
  if (k === "bulk") s += `: ${p.kld || "?"} KL/day${p.peak ? ", peak " + p.peak : ""}`;
  if (k === "prv") s += `: ${p.setting_m ? p.setting_m + " m" : t("auto")}`;
  if (k === "tw") s += `: ${p.discharge_lpm || 1500} LPM`;
  if (k === "ward") s += `: ${p.population || "population ?"}`;
  return esc(s);
}

function addFeature(kind, layer, props) {
  layer.kind = kind;
  layer.props = props;
  layer.bindTooltip(() => tip(layer), { sticky: KINDS[kind].shape !== "point" });
  layer.on("click", e => { L.DomEvent.stopPropagation(e); select(layer); });
  if (layer.on && KINDS[kind].shape === "point") layer.on("dragend", saveSoon);
  layer.addTo(drawnLayer);
  return layer;
}

// the design's suggestions made the page's own (as the old app's "Place the suggested PRVs / tube wells"): a point of
// that kind at each place, named on from those drawn, kept with the project; they can then be moved / changed
export function placePoints(kind, latlngs) {
  const k = KINDS[kind];
  if (!k || k.shape !== "point") return 0;
  let n = drawnLayer.getLayers().filter(l => l.kind === kind).length;
  for (const ll of latlngs) addFeature(kind, shapeOf(kind, ll), k.defaults(++n));
  if (latlngs.length) saveSoon();
  return latlngs.length;
}

function select(layer) {
  if (selected && selected.editing && selected.editing.enabled && selected.editing.enabled() && selected !== layer) {
    selected.editing.disable();
    saveSoon();
  }
  selected = layer;
  showForm();
}

function showForm() {
  const l = selected;
  if (!l || !drawnLayer.hasLayer(l)) { render($("toolform"), ""); return; }
  const k = KINDS[l.kind];
  render($("toolform"), html`<div class="toolform"><b>${t("tk_" + l.kind)}</b>
    ${k.fields.map(([f, type]) => html`<div class="row"><label>${t("tf_" + f)}</label>${typeof type === "function"
      ? html`<select data-f="${f}">${type().map(([v, n]) => html`<option value="${v}"${(l.props[f] ?? "") === v ? html` selected` : ""}>${n}</option>`)}</select>`
      : html`<input data-f="${f}" type="${type}" value="${l.props[f] ?? ""}"${type === "number" ? html` step="any" min="0"` : ""}>`}</div>`)}
    ${k.dxfOnly && !isDxf ? html`<div class="hint bad">${t("wardkml")}</div>` : ""}
    <div class="row">${k.shape !== "point" ? html`<button class="small" id="tfedit">${t("tfedit")}</button>` : ""}
      <button class="small" id="tfdel">✕ ${t("tfdel")}</button><button class="small" id="tfdone">${t("tfdone")}</button></div>
    <div class="hint">${t("th_" + l.kind)}</div></div>`);
  $("toolform").querySelectorAll("[data-f]").forEach(inp => {
    inp.onchange = () => { l.props[inp.dataset.f] = inp.value.trim(); saveSoon(); };
  });
  if ($("tfedit")) $("tfedit").onclick = () => {
    if (l.editing.enabled()) { l.editing.disable(); saveSoon(); $("tfedit").textContent = t("tfedit"); }
    else { l.editing.enable(); $("tfedit").textContent = t("tfeditdone"); }
  };
  $("tfdel").onclick = () => { drawnLayer.removeLayer(l); selected = null; showForm(); saveSoon(); summary(); };
  $("tfdone").onclick = () => { if (l.editing && l.editing.enabled && l.editing.enabled()) l.editing.disable(); selected = null; showForm(); saveSoon(); };
}

// ---- drawing a new feature (drawhelp.js: one click on the last / first point finishes it, Enter too, Esc gives up)
function startDraw(kind) {
  if (!project) return $("status") && ($("status").textContent = t("nonet"));
  const k = KINDS[kind];
  render($("toolhint"), html`${t("drawhint_" + k.shape)}`);
  draw(k.shape, { color: k.color, icon: dot(k.color, kind[0].toUpperCase()) }, ll => {
    render($("toolhint"), "");
    const n = drawnLayer.getLayers().filter(l => l.kind === kind).length + 1;
    const layer = addFeature(kind, shapeOf(kind, ll), k.defaults(n));
    select(layer);
    saveSoon();
    summary();
  }, () => render($("toolhint"), ""));
}

// ---- the lists, in the old app's shape
const pts = ll => ll.map(p => [+p.lat.toFixed(7), +p.lng.toFixed(7)]);

export function drawnLists() {
  const out = { barriers: [], loops: [], crossings: [], wards: [], bulk: [], prvs: [], tws: [] };
  drawnLayer.eachLayer(l => {
    const p = l.props, k = l.kind;
    if (k === "barrier") out.barriers.push({ name: p.name, type: p.type || "other", gap_m: p.gap_m ?? "1", latlngs: pts(l.getLatLngs()) });
    else if (k === "loop") out.loops.push({ name: p.name, on_limit: p.on_limit || "", latlngs: pts(l.getLatLngs()[0]) });
    else if (k === "crossing") out.crossings.push({ name: p.name, tol_m: p.tol_m ?? "", snap_m: p.snap_m ?? "", latlngs: pts(l.getLatLngs()) });
    else if (k === "ward") out.wards.push({ name: p.name, population: p.population ?? "", ward_no: p.ward_no ?? "",
      character: p.character || "", latlngs: pts(l.getLatLngs()[0]) });
    else {
      const ll = l.getLatLng(), at = { name: p.name, lat: +ll.lat.toFixed(7), lng: +ll.lng.toFixed(7) };
      if (k === "bulk") out.bulk.push({ ...at, kld: p.kld ?? "", peak: p.peak ?? "" });
      else if (k === "prv") out.prvs.push({ ...at, setting_m: p.setting_m ?? "" });
      else if (k === "tw") out.tws.push({ ...at, discharge_lpm: p.discharge_lpm ?? "" });
    }
  });
  return out;
}

// what a zoning / design takes of them (wards only on a DXF network: a layout has its own population)
export function forReq() {
  const l = drawnLists();
  if (!isDxf) l.wards = [];
  return { ...l, use_prv: $("useprv").checked ? "1" : "", edits };
}

export function setExtra(lists) { extra = Object.assign(extra, lists); saveSoon(); }

export function saveSoon() {
  if (!project) return;
  clearTimeout(saveTimer);
  saveTimer = setTimeout(async () => {
    const r = await post("/api/lists", { name: project, lists: { ...extra, ...drawnLists() }, use_prv: $("useprv").checked, edits,
      page: pageData() });
    if (!r.ok && $("status")) $("status").textContent = r.log;
  }, 400);
  summary();
  onChange();
}

function summary() {
  const c = {};
  drawnLayer.eachLayer(l => { c[l.kind] = (c[l.kind] || 0) + 1; });
  const ne = Object.keys(edits.pipes).length + Object.keys(edits.junctions).length;
  render($("toolsum"), html`${Object.keys(KINDS).filter(k => c[k]).map(k => html`<span class="leg">${t("tk_" + k)}: ${c[k]}</span>`)}
    ${ne ? html`<span class="leg">${t("edits")}: ${ne} <button class="small" id="editsclear">✕</button></span>` : ""}`);
  if ($("editsclear")) $("editsclear").onclick = clearEdits;
}

// ---- a project opened: its drawing back on the map
export function loadProject(name, dxf, drawn) {
  project = name;
  isDxf = !!dxf;
  drawnLayer.clearLayers();
  selected = null;
  showForm();
  const L_ = (drawn && drawn.lists) || {};
  extra = L_.ohts ? { ohts: L_.ohts } : {};
  const add = (kind, items, ll) => (items || []).forEach(x => {
    const g = ll(x);
    if (!g) return;
    const { latlngs, lat, lng, ...props } = x;
    void latlngs; void lat; void lng;
    addFeature(kind, shapeOf(kind, g), props);
  });
  const ring = x => (x.latlngs || []).length >= 2 ? x.latlngs : null;
  const pt = x => (x.lat != null && x.lng != null ? [x.lat, x.lng] : null);
  add("barrier", L_.barriers, ring); add("loop", L_.loops, ring); add("crossing", L_.crossings, ring);
  add("ward", L_.wards, ring); add("bulk", L_.bulk, pt); add("prv", L_.prvs, pt); add("tw", L_.tws, pt);
  $("useprv").checked = !!(drawn && drawn.use_prv);
  edits = Object.assign({ pipes: {}, junctions: {} }, (drawn && drawn.edits) || {});
  showEdits();
  summary();
  $("wardbtn").hidden = !isDxf;
  $("joinbox").hidden = !isDxf;
  render($("joinres"), "");
  joinLayer.clearLayers();
}

export const savedOhts = () => extra.ohts;

// ---- the design's tables: a pipe's size, a junction's GL / population, changed by a click on the map
let sizes = [];
export function setSizes(s) { sizes = s || []; }

export function editPipe(p) {
  const cur = (edits.pipes[p.label] || {}).size || "";
  render($("editform"), html`<div class="toolform"><b>Pipe ${p.label}</b> <span class="hint">${p.size || "-"}, ${p.length} m, ${p.flow} L/s, ${p.v} m/s</span>
    <div class="row"><label>${t("tf_size")}</label><select id="epsize"><option value="">${t("bydesign")}</option>
      ${sizes.map(s => html`<option value="${s}"${s === cur ? html` selected` : ""}>${s}</option>`)}</select></div>
    <div class="hint">${t("edithint")}</div></div>`);
  $("epsize").onchange = () => {
    if ($("epsize").value) edits.pipes[p.label] = { size: $("epsize").value };
    else delete edits.pipes[p.label];
    showEdits();
    saveSoon();
  };
}

export function editJunction(n) {
  const cur = edits.junctions[n.label] || {};
  render($("editform"), html`<div class="toolform"><b>Junction ${n.label}</b> <span class="hint">GL ${n.gl}, ${n.p} m, ${t("pop")} ${n.pop}</span>
    <div class="row"><label>GL m</label><input id="ejgl" type="number" step="any" value="${cur.gl ?? ""}" placeholder="${n.gl}"></div>
    <div class="row"><label>${t("pop")}</label><input id="ejpop" type="number" min="0" step="any" value="${cur.pop ?? ""}" placeholder="${n.pop}"></div>
    <div class="hint">${t("edithint")}</div></div>`);
  const upd = () => {
    const y = {};
    if ($("ejgl").value !== "") y.gl = $("ejgl").value;
    if ($("ejpop").value !== "") y.pop = $("ejpop").value;
    if (Object.keys(y).length) edits.junctions[n.label] = y;
    else delete edits.junctions[n.label];
    showEdits();
    saveSoon();
  };
  $("ejgl").onchange = upd;
  $("ejpop").onchange = upd;
}

// the edits as they are now / one changed / all removed - for the data table (table.js)
export const editsNow = () => edits;
export function setEdit(group, label, field, value) {
  const x = Object.assign({}, edits[group][label]);
  if (value === null || value === undefined || value === "") delete x[field];
  else x[field] = value;
  if (Object.keys(x).length) edits[group][label] = x;
  else delete edits[group][label];
  showEdits();
  saveSoon();
}
export function clearEdits() {
  edits = { pipes: {}, junctions: {} };
  showEdits();
  saveSoon();
}

function showEdits() {
  document.dispatchEvent(new CustomEvent("edits-changed"));
  const rows = [...Object.entries(edits.pipes).map(([k, v]) => [k, v.size]),
    ...Object.entries(edits.junctions).map(([k, v]) => [k, [v.gl != null ? "GL " + v.gl : "", v.pop != null ? t("pop") + " " + v.pop : ""].filter(Boolean).join(", ")])];
  render($("editlist"), rows.length ? html`<table class="lay">${rows.map(([k, v]) =>
    html`<tr><td>${k}</td><td>${v}</td><td><button class="small" data-x="${k}">✕</button></td></tr>`)}</table>` : "");
  $("editlist").querySelectorAll("button[data-x]").forEach(b => {
    b.onclick = () => { delete edits.pipes[b.dataset.x]; delete edits.junctions[b.dataset.x]; showEdits(); saveSoon(); };
  });
}

// ---- the isolated pieces of a DXF network: their joins (a preview first, joined on the user's word: one Undo)
const joinLayer = L.featureGroup().addTo(map);
let joinPlan = null;

export async function joinPreview(reqOf) {
  render($("joinres"), html`<div class="hint">${t("joinrun")}</div>`);
  const r = await post("/api/join_plan", Object.assign(reqOf(), { join_max_m: $("joinmax").value }));
  joinLayer.clearLayers();
  if (!r.ok) { render($("joinres"), html`<div class="bad">${r.log}</div>`); return; }
  joinPlan = r;
  for (const j of r.joins) {
    L.polyline(j.latlngs, { color: "#8e24aa", weight: 4, dashArray: "6 4" })
      .bindTooltip(esc(`${j.a} → ${j.b}: ${j.dist_m} m (${j.nodes} junctions, ${t("pop")} ${j.population})`)).addTo(joinLayer);
  }
  for (const x of r.left) if (x.latlng) {
    L.circleMarker(x.latlng, { radius: 11, color: "#ef6c00", weight: 2, fill: false, dashArray: "3 3" })
      .bindTooltip(esc(`${t("joinleft")}: ${x.nodes} junctions, ${x.near_m ?? "-"} m${x.cut ? " - barrier" : ""}`)).addTo(joinLayer);
  }
  const len = r.joins.reduce((a, j) => a + j.dist_m, 0);
  render($("joinres"), html`<div class="hint">${r.pieces} ${t("pieces")} (${r.unserved} junctions); ${r.joins.length} ${t("joins")}, ${len.toFixed(1)} m;
    ${r.left.length} ${t("joinleft")}</div><div class="hint bad">${t("joinwarn")}</div>
    ${r.joins.length ? html`<div class="row"><button class="small primary" id="joingo">${t("joingo")} (${r.joins.length})</button>
      <button class="small" id="joinoff">${t("joinoff")}</button></div>` : ""}`);
  if ($("joinoff")) $("joinoff").onclick = () => { joinLayer.clearLayers(); render($("joinres"), ""); };
  if ($("joingo")) $("joingo").onclick = async () => {
    if (!confirm(t("joinconfirm"))) return;
    const e = await post("/api/net_edit", { name: project, ops: joinPlan.joins.map(j => ({ op: "connect", a: j.a, b: j.b, auto: true })) });
    if (!e.ok && e.log) { render($("joinres"), html`<div class="bad">${e.log}</div>`); return; }
    joinLayer.clearLayers();
    render($("joinres"), html`<div class="good">✓ ${joinPlan.joins.length} ${t("joined")}</div>`);
    document.dispatchEvent(new CustomEvent("net-changed", { detail: e }));
  };
}

// the drawn features in the find box (find.js)
findSource(() => drawnLayer.getLayers().map(l => {
  const k = KINDS[l.kind];
  if (k.shape === "point") return { name: l.props.name, kind: t("tk_" + l.kind), ll: l.getLatLng() };
  const ll = k.shape === "polygon" ? l.getLatLngs()[0] : l.getLatLngs();
  return { name: l.props.name, kind: t("tk_" + l.kind), pts: k.shape === "polygon" ? ll.concat([ll[0]]) : ll };
}));

// ---- the buttons
document.querySelectorAll("[data-draw]").forEach(b => { b.onclick = () => startDraw(b.dataset.draw); });
$("useprv").onchange = saveSoon;

// the network's junctions / pipes named afresh (dxf.js "all new names"): the table edits go with the names (the server
// renamed the kept ones too; this keeps the page's copy the same, so the next save does not bring the old names back)
document.addEventListener("net-renamed", e => {
  const m = e.detail || {}, re = (o, mp) => Object.fromEntries(Object.entries(o || {}).map(([k, v]) => [(mp || {})[k] || k, v]));
  edits = { pipes: re(edits.pipes, m.pipes), junctions: re(edits.junctions, m.nodes) };
  showEdits();
});

// the wards of a ward KML (wards.js): the wards on the map replaced by its boundaries
export function replaceWards(list) {
  drawnLayer.eachLayer(l => { if (l.kind === "ward") drawnLayer.removeLayer(l); });
  for (const w of list) {
    const { latlngs, ...props } = w;
    if ((latlngs || []).length >= 3) addFeature("ward", shapeOf("ward", latlngs), props);
  }
  saveSoon();
}

onLang(() => { summary(); showEdits(); });          // a language switch: the counts and the edits' list again
