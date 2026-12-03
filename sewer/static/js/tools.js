// The sewer page's features drawn on the map for the zoning and design - barrier lines, zone loops, crossings - their
// properties, kept with the project (/api/lists) with the design's table edits (a sewer's size / slope / trunk, a
// manhole's GL / invert) and the page's zoning inputs. Sent with every zoning / design in the old app's shape (req
// barriers, loops, crossings, edits {conduits, manholes, trunk}). Drawn with Leaflet.draw (drawhelp.js).
// The sewer program's own copy (no code shared with water).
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
const opts = list => list.map(o => [o[0], isEn() ? o[2] : o[1]]);

// kind -> its shape, colour, default properties and the fields of its form
const KINDS = {
  barrier: { shape: "line", color: "#d32f2f", defaults: n => ({ name: `Barrier ${n}`, type: "highway", gap_m: "1" }),
    fields: [["name", "text"], ["type", () => opts(BARRIER_TYPES)], ["gap_m", "number"]] },
  loop: { shape: "polygon", color: "#ad1457", defaults: n => ({ name: `Zone ${n}` }), fields: [["name", "text"]] },
  crossing: { shape: "line", color: "#00897b", defaults: n => ({ name: `Crossing ${n}` }), fields: [["name", "text"]] },
};

let project = "", selected = null, saveTimer = null;
let edits = { conduits: {}, manholes: {}, trunk: [] };
let pageData = () => null;      // the page's zoning / design inputs (design.js), saved with the lists
export function pageSource(fn) { pageData = fn; }

function shapeOf(kind, latlngs) {
  const k = KINDS[kind];
  const o = { color: k.color, weight: 3, fillOpacity: 0.08, dashArray: kind === "crossing" ? "6 4" : null };
  return k.shape === "polygon" ? L.polygon(latlngs, o) : L.polyline(latlngs, o);
}

function tip(layer) {
  const p = layer.props;
  if (layer.kind === "barrier") {
    const ty = BARRIER_TYPES.find(b => b[0] === p.type) || BARRIER_TYPES[4];
    return esc(`${p.name} (${isEn() ? ty[2] : ty[1]}) - ${t("th_barrier_s")}`);
  }
  return esc(p.name || layer.kind);
}

function addFeature(kind, layer, props) {
  layer.kind = kind;
  layer.props = props;
  layer.bindTooltip(() => tip(layer), { sticky: true });
  layer.on("click", e => { L.DomEvent.stopPropagation(e); select(layer); });
  layer.addTo(drawnLayer);
  return layer;
}

function select(layer) {
  if (selected && selected.editing && selected.editing.enabled() && selected !== layer) {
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
    <div class="row"><button class="small" id="tfedit">${t("tfedit")}</button>
      <button class="small" id="tfdel">✕ ${t("tfdel")}</button><button class="small" id="tfdone">${t("tfdone")}</button></div>
    <div class="hint">${t("th_" + l.kind)}</div></div>`);
  $("toolform").querySelectorAll("[data-f]").forEach(inp => {
    inp.onchange = () => { l.props[inp.dataset.f] = inp.value.trim(); saveSoon(); };
  });
  $("tfedit").onclick = () => {
    if (l.editing.enabled()) { l.editing.disable(); saveSoon(); $("tfedit").textContent = t("tfedit"); }
    else { l.editing.enable(); $("tfedit").textContent = t("tfeditdone"); }
  };
  $("tfdel").onclick = () => { drawnLayer.removeLayer(l); selected = null; showForm(); saveSoon(); };
  $("tfdone").onclick = () => { if (l.editing.enabled()) l.editing.disable(); selected = null; showForm(); saveSoon(); };
}

// ---- drawing a new feature (drawhelp.js: one click on the last / first point finishes it, Enter too, Esc gives up)
function startDraw(kind) {
  if (!project) { $("status").textContent = t("nonet"); return; }
  const k = KINDS[kind];
  render($("toolhint"), html`${t("drawhint_" + k.shape)}`);
  draw(k.shape, { color: k.color }, ll => {
    render($("toolhint"), "");
    const n = drawnLayer.getLayers().filter(l => l.kind === kind).length + 1;
    select(addFeature(kind, shapeOf(kind, ll), k.defaults(n)));
    saveSoon();
  }, () => render($("toolhint"), ""));
}

// ---- the lists, in the old app's shape
const pts = ll => ll.map(p => [+p.lat.toFixed(7), +p.lng.toFixed(7)]);

function drawnLists() {
  const out = { barriers: [], loops: [], crossings: [] };
  drawnLayer.eachLayer(l => {
    const p = l.props;
    if (l.kind === "barrier") out.barriers.push({ name: p.name, type: p.type || "other", gap_m: p.gap_m ?? "1", latlngs: pts(l.getLatLngs()) });
    else if (l.kind === "loop") out.loops.push({ name: p.name, latlngs: pts(l.getLatLngs()[0]) });
    else if (l.kind === "crossing") out.crossings.push({ name: p.name, latlngs: pts(l.getLatLngs()) });
  });
  return out;
}

// what a zoning / design takes of them
export function forReq() {
  return { ...drawnLists(), edits };
}

export function saveSoon() {
  if (!project) return;
  clearTimeout(saveTimer);
  saveTimer = setTimeout(async () => {
    const r = await post("/api/lists", { name: project, lists: drawnLists(), edits, page: pageData() });
    if (!r.ok) $("status").textContent = r.log;
  }, 400);
  summary();
}

function summary() {
  const c = {};
  drawnLayer.eachLayer(l => { c[l.kind] = (c[l.kind] || 0) + 1; });
  const ne = Object.keys(edits.conduits).length + Object.keys(edits.manholes).length + edits.trunk.length;
  render($("toolsum"), html`${Object.keys(KINDS).filter(k => c[k]).map(k => html`<span class="leg">${t("tk_" + k)}: ${c[k]}</span>`)}
    ${ne ? html`<span class="leg">${t("edits")}: ${ne} <button class="small" id="editsclear" title="${t("editsclear")}">✕</button></span>` : ""}`);
  if ($("editsclear")) $("editsclear").onclick = () => { if (confirm(t("editsclearq"))) clearEdits(); };
}

// ---- a project opened: its drawing and edits back; the page's inputs to design.js (returned)
export function loadProject(name, kept) {
  project = name;
  drawnLayer.clearLayers();
  selected = null;
  showForm();
  const L_ = (kept && kept.lists) || {};
  const add = (kind, items) => (items || []).forEach(x => {
    const { latlngs, ...props } = x;
    if ((latlngs || []).length >= (kind === "loop" ? 3 : 2)) addFeature(kind, shapeOf(kind, latlngs), props);
  });
  add("barrier", L_.barriers); add("loop", L_.loops); add("crossing", L_.crossings);
  const e = (kept && kept.edits) || {};
  edits = { conduits: Object.assign({}, e.conduits), manholes: Object.assign({}, e.manholes), trunk: (e.trunk || []).slice() };
  showEdits();
  summary();
  render($("editform"), "");
}

// ---- the design's tables: a sewer's size / slope / trunk, a manhole's GL / invert, changed by a click on the map
let sizes = [];
export function setSizes(s) { sizes = s || []; }

export function editSewer(s) {
  const o = s.orig || s.label;                     // the network's conduit (a piece of it was designed)
  const cur = edits.conduits[s.label] || {};
  const trunk = edits.trunk.includes(o);
  render($("editform"), html`<div class="toolform"><b>Sewer ${s.label}</b> <span class="hint">${s.D} mm, 1 in ${Math.round(1 / s.slope)},
      ${s.length.toFixed(1)} m, ${(s.q ?? 0).toFixed(2)} L/s, ${(s.v ?? 0).toFixed(2)} m/s</span>
    <div class="row"><label>${t("tf_D")}</label><select id="esd"><option value="">${t("bydesign")}</option>
      ${sizes.map(z => html`<option value="${z.id_mm}"${String(z.id_mm) === String(cur.D ?? "") ? html` selected` : ""}>${z.id_mm} mm${z.nominal && String(z.nominal) !== `${z.id_mm} mm` ? ` (${z.nominal})` : ""}</option>`)}</select></div>
    <div class="row"><label>${t("tf_slope")}</label><input id="essl" type="number" min="1" step="any" value="${cur.slope ? Math.round(1 / cur.slope) : ""}" placeholder="${Math.round(1 / s.slope)}"></div>
    <div class="row"><label><input type="checkbox" id="estr"${trunk ? html` checked` : ""}> ${t("tf_trunk")}</label></div>
    <div class="hint">${t("edithint")}</div></div>`);
  const upd = () => {
    const y = {};
    if ($("esd").value) y.D = Number($("esd").value);
    const n = Number($("essl").value);
    if ($("essl").value !== "" && n > 0) y.slope = 1 / n;
    if (Object.keys(y).length) edits.conduits[s.label] = y;
    else delete edits.conduits[s.label];
    showEdits();
    saveSoon();
  };
  $("esd").onchange = upd;
  $("essl").onchange = upd;
  $("estr").onchange = () => {
    edits.trunk = $("estr").checked ? [...new Set(edits.trunk.concat([o]))] : edits.trunk.filter(x => x !== o);
    showEdits();
    saveSoon();
  };
}

export function editManhole(m) {
  const cur = edits.manholes[m.label] || {};
  render($("editform"), html`<div class="toolform"><b>Manhole ${m.label}</b> <span class="hint">GL ${m.gl ?? "-"},
      invert ${m.invert != null ? m.invert.toFixed(3) : "-"}, ${t("depth")} ${m.depth != null ? m.depth.toFixed(2) : "-"} m</span>
    <div class="row"><label>GL m</label><input id="emgl" type="number" step="any" value="${cur.gl ?? ""}" placeholder="${m.gl ?? ""}"></div>
    <div class="row"><label>Invert m</label><input id="emil" type="number" step="any" value="${cur.invert ?? ""}" placeholder="${m.invert != null ? m.invert.toFixed(3) : ""}"></div>
    <div class="hint">${t("edithint")}</div></div>`);
  const upd = () => {
    const y = {};
    if ($("emgl").value !== "") y.gl = Number($("emgl").value);
    if ($("emil").value !== "") y.invert = Number($("emil").value);
    if (Object.keys(y).length) edits.manholes[m.label] = y;
    else delete edits.manholes[m.label];
    showEdits();
    saveSoon();
  };
  $("emgl").onchange = upd;
  $("emil").onchange = upd;
}

// the edits as they are now / one changed / a trunk marked or not / all removed - for the data table (table.js)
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
export function toggleTrunk(conduit) {
  edits.trunk = edits.trunk.includes(conduit) ? edits.trunk.filter(x => x !== conduit) : edits.trunk.concat([conduit]);
  showEdits();
  saveSoon();
}
export function clearEdits() {
  edits = { conduits: {}, manholes: {}, trunk: [] };
  showEdits();
  saveSoon();
}

function showEdits() {
  document.dispatchEvent(new CustomEvent("edits-changed"));
  const rows = [
    ...Object.entries(edits.conduits).map(([k, v]) => ["c", k, [v.D ? v.D + " mm" : "", v.slope ? "1 in " + Math.round(1 / v.slope) : ""].filter(Boolean).join(", ")]),
    ...Object.entries(edits.manholes).map(([k, v]) => ["m", k, [v.gl != null ? "GL " + v.gl : "", v.invert != null ? "IL " + v.invert : ""].filter(Boolean).join(", ")]),
    ...edits.trunk.map(k => ["t", k, t("tf_trunk")])];
  render($("editlist"), rows.length ? html`<table class="lay">${rows.map(([kind, k, v]) =>
    html`<tr><td>${k}</td><td>${v}</td><td><button class="small" data-k="${kind}" data-x="${k}">✕</button></td></tr>`)}</table>` : "");
  $("editlist").querySelectorAll("button[data-x]").forEach(b => {
    b.onclick = () => {
      const x = b.dataset.x;
      if (b.dataset.k === "c") delete edits.conduits[x];
      else if (b.dataset.k === "m") delete edits.manholes[x];
      else edits.trunk = edits.trunk.filter(y => y !== x);
      showEdits();
      saveSoon();
    };
  });
}

// the drawn features in the find box (find.js)
findSource(() => drawnLayer.getLayers().map(l => {
  const ll = KINDS[l.kind].shape === "polygon" ? l.getLatLngs()[0] : l.getLatLngs();
  return { name: l.props.name, kind: t("tk_" + l.kind), pts: KINDS[l.kind].shape === "polygon" ? ll.concat([ll[0]]) : ll };
}));

// ---- the buttons
document.querySelectorAll("[data-draw]").forEach(b => { b.onclick = () => startDraw(b.dataset.draw); });

onLang(() => { summary(); showEdits(); });          // a language switch: the counts and the edits' list again
