// The water design on the page: the OHTs placed on the map, the inputs, the zoning (OZ / DMA of every junction), the
// design (pipe sizes, residual heads, checks), the simulation of the designed network (SSA / EPS) and the exports.
// Everything shown goes through html`` (escaped).
/* global L */
import { get, post } from "./api.js";
import { esc, html, render } from "./html.js";
import { isEn, onLang, t } from "./i18n.js";
import { geom, layers, map, mapMode, showBase } from "./map.js";
import { editJunction, editPipe, forReq, joinPreview, loadProject, pageSource, placePoints, replaceWards, saveSoon, savedOhts,
  setExtra, setSizes } from "./tools.js";
import { hooks, kept as wardsKept, projection, restore as wardsRestore, wardTable } from "./wards.js";
import { withDefaults } from "./mode.js";
import { tableDesign } from "./table.js";
import { findSource } from "./find.js";
import { chart, group, range } from "./simchart.js";
import { showStepOf } from "./steps.js";

hooks(saveSoon, replaceWards);
pageSource(wardsKept);

const $ = id => document.getElementById(id);
// the last zoning / design summary / Intze list shown: drawn again in the language switched to
let lastZoning = null, lastDesignShown = null, lastIz = null;
const canvas = L.canvas({ padding: 0.3, tolerance: 6 });     // a click within 6 px of a pipe / junction counts
const ohtLayer = L.layerGroup().addTo(map);
const zoneLayer = L.layerGroup().addTo(map);
const designLayer = L.layerGroup().addTo(map);
// the design's junctions without a problem (to click for an edit): only near (a big network's dots hid the pipes' sizes)
const designNodes = L.layerGroup();
const NODES_ZOOM = 16;
function nodesByZoom() {
  const on = map.getZoom() >= NODES_ZOOM && map.hasLayer(designLayer);
  if (on && !map.hasLayer(designNodes)) designNodes.addTo(map);
  if (!on && map.hasLayer(designNodes)) map.removeLayer(designNodes);
}
map.on("zoomend overlayadd overlayremove", nodesByZoom);   // also the layers box's "Design" tick
const simLayer = L.layerGroup().addTo(map);
const ZC = ["#1e88e5", "#e53935", "#43a047", "#8e24aa", "#fb8c00", "#00897b", "#6d4c41", "#3949ab", "#c0ca33", "#d81b60"];
const SC = ["#90caf9", "#42a5f5", "#1e88e5", "#43a047", "#fdd835", "#fb8c00", "#e53935", "#8e24aa", "#6d4c41", "#263238"];
let ohts = [];               // the page's OHT rows: {name, lat, lng, existing, capacity_kl, staging_m, tubewells}
let placing = false;
let lastDesign = null;
layers.addOverlay(ohtLayer, "OHT");
layers.addOverlay(zoneLayer, "Zoning");
layers.addOverlay(designLayer, "Design");
layers.addOverlay(simLayer, "Simulation");

function status(msg, cls = "") {
  const s = $("status");
  s.textContent = msg;
  s.className = "status " + cls;
}

const hi = (x, en, hiKey) => (isEn() ? x[en] : (x[hiKey] || x[en]));

// ------------------------------------------------------------------------------------------------- the OHTs
function drawOhts(keep = true) {
  if (keep) setExtra({ ohts: ohtRows() });
  ohtLayer.clearLayers();
  ohts.forEach((o, i) => {
    L.marker([o.lat, o.lng], { draggable: true, title: o.name })
      .bindTooltip(esc(o.name), { permanent: false })
      .on("dragend", e => { const p = e.target.getLatLng(); o.lat = +p.lat.toFixed(7); o.lng = +p.lng.toFixed(7); setExtra({ ohts: ohtRows() }); })
      .addTo(ohtLayer);
    void i;
  });
  render($("ohtlist"), ohts.length ? html`<table class="lay">
    <tr><th>${t("ohtname")}</th><th title="${t("existing")}">${t("exist")}</th><th>KL</th><th>${t("staging")}</th><th>TW</th><th></th></tr>
    ${ohts.map((o, i) => html`<tr data-i="${i}">
      <td><input data-k="name" type="text" value="${o.name}" maxlength="30"></td>
      <td><input data-k="existing" type="checkbox"${o.existing ? html` checked` : ""}></td>
      <td><input data-k="capacity_kl" type="number" min="0" step="1" value="${o.capacity_kl ?? ""}"></td>
      <td><input data-k="staging_m" type="number" min="0" step="0.5" value="${o.staging_m ?? ""}"></td>
      <td><input data-k="tubewells" type="number" min="0" step="1" value="${o.tubewells ?? ""}"></td>
      <td><button class="small" data-del="${i}">✕</button></td></tr>
      ${o.existing ? html`<tr data-i="${i}" class="sub2"><td colspan="6">${t("rebore")} <input data-k="rebore" type="number" min="0" step="1" value="${o.rebore ?? ""}" style="width:48px">
        ${t("lowhead")} <select data-k="low_head"><option value="vfd"${o.low_head !== "new_oht" ? html` selected` : ""}>${t("lh_vfd")}</option>
        <option value="new_oht"${o.low_head === "new_oht" ? html` selected` : ""}>${t("lh_new")}</option></select></td></tr>` : ""}`)}
  </table>` : html`<div class="hint">${t("noohts")}</div>`);
  $("ohtlist").querySelectorAll("input, select").forEach(inp => {
    inp.onchange = () => {
      const o = ohts[+inp.closest("tr").dataset.i];
      const k = inp.dataset.k;
      o[k] = inp.type === "checkbox" ? inp.checked : (inp.type === "number" ? (inp.value === "" ? null : +inp.value) : inp.value.trim());
      if (k === "name" || k === "existing") drawOhts();
      else setExtra({ ohts: ohtRows() });
    };
  });
  $("ohtlist").querySelectorAll("button[data-del]").forEach(b => {
    b.onclick = () => { ohts.splice(+b.dataset.del, 1); drawOhts(); };
  });
}

function placeOht(latlng) {
  placing = false;
  mapMode.taker = null;
  $("ohtadd").classList.remove("primary");
  map.getContainer().style.cursor = "";
  let k = ohts.length + 1;
  while (ohts.some(o => o.name === `OHT-${k}`)) k++;
  ohts.push({ name: `OHT-${k}`, lat: +latlng.lat.toFixed(7), lng: +latlng.lng.toFixed(7), existing: false,
    capacity_kl: null, staging_m: null, tubewells: null });
  drawOhts();
  status("");
}

$("ohtadd").onclick = () => {
  simPickStop();                                      // picking a load / fire junction ends
  placing = !placing;
  mapMode.taker = placing ? placeOht : null;          // a click on the network's junction / pipe places it too
  $("ohtadd").classList.toggle("primary", placing);
  map.getContainer().style.cursor = placing ? "crosshair" : "";
  if (placing) status(t("clickmap"));
};

map.on("click", e => { if (placing) placeOht(e.latlng); });

// the OHTs in the find box (find.js): the page's, and the design's (proposed ones too)
findSource(() => [...ohts.map(o => ({ name: o.name, kind: "OHT", ll: [o.lat, o.lng] })),
  ...((lastDesign && lastDesign.outlets) || []).filter(o => o.latlng).map(o => ({ name: o.name, kind: "OHT", ll: o.latlng }))]);

// ------------------------------------------------------------------------------------------------- the inputs
const CONS = ["cases", "pmax", "dmin", "dmax", "hdpe_max", "hl", "stg", "margin", "brk"];
let consVals = {};
function renderCons(c) {
  consVals = Object.assign({}, c || {});
  render($("consbox"), html`${CONS.map(k => html`<div class="row"><label><input type="checkbox" data-con="${k}"${consVals[k] ? html` checked` : ""}>
    ${t("c_" + k)}</label>${k === "cases" ? "" : html`<input data-cv="${k}" type="number" step="any" min="0" value="${consVals[k] && consVals[k] !== "1" ? consVals[k] : ""}" style="width:70px">`}</div>`)}`);
}
function consInputs() {
  const c = {};
  for (const k of CONS) {
    const on = $("consbox").querySelector(`[data-con="${k}"]`).checked;
    c[k] = on ? (k === "cases" ? "1" : $("consbox").querySelector(`[data-cv="${k}"]`).value) : "";
  }
  return c;
}
const SB_DEF = [[2, 1], [5, 2], [10, 3]];
let SB = SB_DEF.map(r => r.slice());
function sbInputs() { return { on: $("wsbon").checked ? "1" : "", rows: SB.map(r => r.slice()) }; }
function renderSb() {
  const on = $("wsbon").checked;
  render($("wsbtab"), on ? html`<table class="lay"><tr><th>${t("sbwork")}</th><th>standby</th><th></th></tr>
    ${SB.map((r, i) => html`<tr><td>≤ <input type="number" min="1" step="1" data-i="${i}" data-c="0" value="${r[0]}" style="width:56px"></td>
      <td><input type="number" min="0" max="20" step="1" data-i="${i}" data-c="1" value="${r[1]}" style="width:56px"></td>
      <td>${SB.length > 1 ? html`<button class="small" data-del="${i}">✕</button>` : ""}</td></tr>`)}</table>
    <div class="row"><button class="small" id="sbadd">${t("sbrow")}</button><button class="small" id="sbdef">${t("sbdef")}</button></div>` : "");
  if (!on) return;
  $("wsbtab").querySelectorAll("input").forEach(inp => { inp.onchange = () => { SB[+inp.dataset.i][+inp.dataset.c] = +inp.value; }; });
  $("wsbtab").querySelectorAll("[data-del]").forEach(b => { b.onclick = () => { SB.splice(+b.dataset.del, 1); renderSb(); }; });
  $("sbadd").onclick = () => { const l = SB[SB.length - 1]; SB.push([l[0] + 5, l[1] + 1]); renderSb(); };
  $("sbdef").onclick = () => { SB = SB_DEF.map(r => r.slice()); renderSb(); };
}
$("wsbon").onchange = renderSb;
$("peak").onchange = () => { $("peakv").hidden = $("peak").value !== "given"; };
renderCons({});

// the app's suggestions taken away (as the old app): all the proposed OHTs (their areas go to the neighbouring OZs) /
// all the suggested tube wells (each OZ then takes the map's only); "bring back" undoes it. Used by the next run.
let SUG = { oht_off: [], oht_off_all: false, tw_off: [], tw_off_all: false };
function sugRender() {
  const one = (kind, off) => html`<div class="row"><b>${t("sug_" + kind)}</b>: ${off
    ? html`<span class="hint">${t("sug_" + kind + "_off")}</span> <button class="small" data-sug="${kind}" data-on="1">${t("sug_back")}</button>`
    : html`<button class="small" data-sug="${kind}" data-on="0">${t("sug_" + kind + "_rm")}</button>`}</div>`;
  const ohtOff = SUG.oht_off_all || SUG.oht_off.length > 0, twOff = SUG.tw_off_all || SUG.tw_off.length > 0;
  render($("sugbox"), html`${one("oht", ohtOff)}${one("tw", twOff)}<div class="hint">${t("sug_hint")}</div>`);
  $("sugbox").querySelectorAll("button[data-sug]").forEach(b => {
    b.onclick = () => {
      const k = b.dataset.sug;
      if (b.dataset.on === "1") { SUG[k + "_off_all"] = false; SUG[k + "_off"] = []; }
      else if (confirm(t("sug_" + k + "_q"))) SUG[k + "_off_all"] = true;
      else return;
      sugRender();
      status(t("sug_rerun"));
    };
  });
}
sugRender();

function ohtRows() {
  return ohts.map(o => ({ ...o, existing: o.existing ? "1" : "0", rebore: o.rebore ?? "", low_head: o.low_head || "vfd" }));
}

// simple mode (as the old app): the hidden fields at their defaults - the ward table and the projection not used,
// no stages, 6 persons per connection, 10 % floating, the urban peak, no fire / constraints / standby, no PRVs, the
// simulation on
const SIMPLE = { projection: null, ward_table: null, base_year: "", pop_initial: "", pop_mid: "", pop_factor: "",
  floating_pct: "10", load_by: "length", persons_per_connection: "6", oht_inflow: "5-12, 13-22", near_m: "50",
  tw_standby: { on: false }, peak: "urban", use_prv: "", simulate: "1", fire_lps: "", fire_min_m: "", cons: {} };

// simple mode: what is typed in the hidden fields goes along (_typed, kept with the run) - the project opened again
// shows it, not the defaults the run used (the ward table and the census are kept with the page's lists)
function req() {
  const typed = reqAsTyped();
  const keep = Object.fromEntries(Object.keys(SIMPLE).filter(k => k in typed && k !== "projection" && k !== "ward_table")
    .map(k => [k, typed[k]]));
  const r = withDefaults(typed, SIMPLE);
  if (r._simple) r._typed = JSON.parse(JSON.stringify(keep));
  return r;
}

function reqAsTyped() {
  const v = id => $(id).value.trim();
  return {
    ...forReq(), name: v("pname"), ohts: ohtRows(),
    pop_total: v("wpop"), persons_per_connection: v("ppc"), floating_pct: v("floating"),
    peak: v("peak") === "given" ? v("peakv") : v("peak"),
    base_year: v("wbaseyear"), pop_initial: v("wpopinit"), pop_mid: v("wpopmid"), pop_factor: v("wpopf"),
    load_by: v("wloadby"), projection: projection(), ward_table: wardTable(),
    oht_inflow: v("winflow"), near_m: v("wnearm"), fire_lps: v("wfirelps"), fire_min_m: v("wfiremin"),
    cons: consInputs(), tw_standby: sbInputs(),
    simulate: $("simon").checked, sug: JSON.parse(JSON.stringify(SUG)),
  };
}

function setInputs(r, kept) {
  if (!r && !kept) return;
  r = r || {};
  if (r._simple) r = Object.assign(Object.fromEntries(Object.entries(r).filter(([k]) => !(k in SIMPLE))), r._typed || {});
  const set = (id, x) => { if (x !== undefined && x !== null) $(id).value = x; };
  set("wpop", r.pop_total); set("ppc", r.persons_per_connection); set("floating", r.floating_pct);
  const pk = String(r.peak ?? "urban");
  $("peak").value = ["urban", "rural", ""].includes(pk) ? (pk || "urban") : "given";
  $("peakv").value = $("peak").value === "given" ? pk : "";
  $("peakv").hidden = $("peak").value !== "given";
  set("wbaseyear", r.base_year); set("wpopinit", r.pop_initial); set("wpopmid", r.pop_mid); set("wpopf", r.pop_factor);
  set("wloadby", r.load_by || "length"); set("winflow", r.oht_inflow); set("wnearm", r.near_m);
  set("wfirelps", r.fire_lps); set("wfiremin", r.fire_min_m);
  renderCons(r.cons);
  const sb = r.tw_standby || {};
  $("wsbon").checked = !!sb.on;
  SB = (sb.rows && sb.rows.length ? sb.rows : SB_DEF).map(x => x.slice());
  renderSb();
  $("simon").checked = !!r.simulate && r.simulate !== "0";
  const sg = r.sug || {};
  SUG = { oht_off: Array.isArray(sg.oht_off) ? sg.oht_off : [], oht_off_all: !!sg.oht_off_all,
    tw_off: Array.isArray(sg.tw_off) ? sg.tw_off : [], tw_off_all: !!sg.tw_off_all };
  sugRender();
  ohts = (kept || r.ohts || []).map(o => ({ name: o.name, lat: +o.lat, lng: +o.lng, existing: ["1", 1, true].includes(o.existing),
    capacity_kl: o.capacity_kl === "" ? null : o.capacity_kl ?? null, staging_m: o.staging_m === "" ? null : o.staging_m ?? null,
    tubewells: o.tubewells === "" ? null : o.tubewells ?? null, rebore: o.rebore === "" ? null : o.rebore ?? null,
    low_head: o.low_head || "vfd" }));
  drawOhts(false);
}

// ------------------------------------------------------------------------------------------------- zoning
function flagsHtml(flags) {
  return (flags || []).slice(0, 10).map(f => html`<div class="hint">⚠ ${hi(f, "text", "hi")}</div>`);
}

function showZoning(z) {
  showBase(false);                                  // the zones' colours on the network, not under it
  zoneLayer.clearLayers();
  designLayer.clearLayers();
  designNodes.clearLayers();
  simLayer.clearLayers();
  const names = z.zones.map(x => x.name);
  const col = name => ZC[Math.max(0, names.indexOf(name)) % ZC.length];
  for (const [p, oz] of Object.entries(z.pipe_zone || {})) {
    const pts = geom.pipes[p];
    if (pts && pts.length > 1) {
      L.polyline(pts, { renderer: canvas, color: col(oz), weight: 3, opacity: 0.85 })
        .bindTooltip(esc(`${p}: ${oz} / ${(z.pipe_dma || {})[p] || ""}`), { sticky: true }).addTo(zoneLayer);
    }
  }
  for (const c of z.closed || []) {
    L.circleMarker(c.latlng, { renderer: canvas, radius: 5, color: "#000", weight: 2, fill: false })
      .bindTooltip(esc(`${c.pipe}: ${t("closedv")}`)).addTo(zoneLayer);
  }
  for (const p of z.proposed || []) {
    L.circleMarker(p.latlng, { radius: 9, color: "#2e7d32", weight: 3, fill: false })
      .bindTooltip(esc(`${p.name} (${t("proposed")})`)).addTo(zoneLayer);
  }
  zoneSummary(z);
  $("drun").disabled = false;
}

// the zoning's table (drawn again on a language switch, the map as it is)
function zoneSummary(z) {
  lastZoning = z;
  const names = z.zones.map(x => x.name);
  const col = name => ZC[Math.max(0, names.indexOf(name)) % ZC.length];
  render($("zsum"), html`<table class="lay">
    <tr><th>OZ</th><th title="${t("pop")}">${t("popsh")}</th><th>KLD</th><th title="${t("reqkl")}">${t("reqklsh")}</th><th>CWR</th><th>TW</th><th>DMA</th></tr>
    ${z.zones.map(x => html`<tr><td><span class="sw" style="background:${col(x.name)}"></span> ${x.name}${x.proposed ? " *" : ""}</td>
      <td>${x.population}</td><td>${x.demand_kld}</td><td>${x.required_kl}${x.existing ? html` (${x.capacity_kl})` : ""}</td>
      <td>${x.cwr_kl ?? ""}</td><td>${x.tubewells ?? ""}${x.tubewells_new ? ` +${x.tubewells_new}` : ""}</td><td>${x.dma_count ?? ""}</td></tr>`)}
  </table>
  <div class="hint">${t("pop")} ${z.population} · ${z.dmas.length} DMA · ${(z.closed || []).length} ${t("closedv")}${z.unserved ? ` · ${z.unserved} ${t("unserved")}` : ""}</div>
  ${flagsHtml(z.flags)}
  ${placeable(z).length ? html`<div class="row"><button class="small" id="placeoht" title="${t("placeohttip")}">${t("placeoht").replace("{n}", placeable(z).length)}</button></div>` : ""}`);
  if ($("placeoht")) $("placeoht").onclick = () => placeOhts(z);
}

// the zoning's proposed OHTs made the page's own (as the old app): new tanks at those places - capacity / staging
// empty (the design's), to be dragged to land that is available; the next zoning takes them as given
const placeable = z => (z.proposed || []).filter(p => p.latlng && !ohts.some(o => o.name === p.name));
function placeOhts(z) {
  const add = placeable(z);
  for (const p of add) {
    ohts.push({ name: p.name, lat: +(+p.latlng[0]).toFixed(7), lng: +(+p.latlng[1]).toFixed(7), existing: false,
      capacity_kl: null, staging_m: null, tubewells: null });
  }
  drawOhts();
  render($("placeoht").parentElement, html`<div class="hint">✔ ${t("placeohtok").replace("{n}", add.length)}</div>`);
  status(t("placeohtok").replace("{n}", add.length), "ok");
}

// the design's suggested PRVs / tube wells (the shortfall's sites and those of the OHTs given) made the page's own
function designPlaceable(d) {
  const r = d.rising || {}, done = d.placedOnMap || {};          // placed once from this design: not offered again
  return { prv: done.prv ? [] : (d.prv_suggest || []).filter(g => g.latlng).map(g => g.latlng),
    tw: done.tw ? [] : (r.tws || []).filter(x => !x.placed && !x.auto && x.latlng).map(x => x.latlng)
      .concat((r.needed || []).filter(x => x.latlng).map(x => x.latlng)) };
}
function designPlaceButtons(d) {
  const p = designPlaceable(d);
  return html`${p.prv.length ? html`<button class="small" id="placeprv" title="${t("placeprvtip")}">${t("placeprv").replace("{n}", p.prv.length)}</button>` : ""}
    ${p.tw.length ? html`<button class="small" id="placetw" title="${t("placetwtip")}">${t("placetw").replace("{n}", p.tw.length)}</button>` : ""}`;
}
function designPlaceWire(d) {
  const p = designPlaceable(d);
  for (const [id, kind] of [["placeprv", "prv"], ["placetw", "tw"]]) {
    if (!$(id)) continue;
    $(id).onclick = () => {
      const n = placePoints(kind, p[kind]);
      d.placedOnMap = Object.assign(d.placedOnMap || {}, { [kind]: true });
      const msg = t(kind === "prv" ? "placeprvok" : "placetwok").replace("{n}", n);
      $(id).replaceWith(Object.assign(document.createElement("div"), { className: "hint", textContent: "✔ " + msg }));
      status(msg, "ok");
    };
  }
}

$("zrun").onclick = async () => {
  if (!$("pname").value.trim()) return status(t("nonet"), "err");
  status(t("zoningrun"));
  $("zrun").disabled = true;
  try {
    const z = await post("/api/zoning", req());
    if (!z.ok) return status(z.log, "err");
    showZoning(z);
    lastDesignShown = null;
    tableDesign(null);
    render($("dsum"), "");
    status(`${z.zones.length} OZ, ${z.dmas.length} DMA`, "ok");
  } finally { $("zrun").disabled = false; }
};

// ------------------------------------------------------------------------------------------------- design
function sizeOrder(s) {
  const m = String(s).match(/(\d+)/);
  return m ? +m[1] : 0;
}

function showDesign(d) {
  simStop();
  SIM.res = null;
  lastDesign = d;
  showBase(false);
  designLayer.clearLayers();
  designNodes.clearLayers();
  simLayer.clearLayers();
  zoneLayer.clearLayers();
  const sizes = [...new Set(d.pipes.map(p => p.size).filter(Boolean))].sort((a, b) => sizeOrder(a) - sizeOrder(b) || (a < b ? -1 : 1));
  const col = s => SC[sizes.indexOf(s) % SC.length];
  const ll = {};
  for (const n of d.nodes) ll[n.label] = n.latlng;
  for (const p of d.pipes) {
    const pts = geom.pipes[p.label] || [ll[p.from], ll[p.to]].filter(Boolean);
    if (pts.length < 2) continue;
    L.polyline(pts, { renderer: canvas, color: p.closed ? "#9e9e9e" : col(p.size), weight: p.closed ? 2 : 3, dashArray: p.closed ? "4 4" : null })
      .bindTooltip(esc(`${p.label}: ${p.size || "-"}, ${p.length} m, ${p.flow} L/s, ${p.v} m/s, ${p.hl_km} m/km` +
        `${p.closed ? " (" + t("closedv") + ")" : ""}${p.checks && p.checks.length ? " ⚠ " + p.checks.join("; ") : ""}`), { sticky: true })
      .on("click", e => {                               // placing / picking: the map's; a simulation shown: its popup first
        if (mapMode.taker) return;
        if (simShown(SIM.pipes, p.label)) return simPipePopup(p.label, e.latlng, () => { $("editbox").open = true; showStepOf($("editbox")); editPipe(p); });
        $("editbox").open = true; showStepOf($("editbox")); editPipe(p);
      })
      .addTo(designLayer);
  }
  const s = d.summary;
  setSizes(d.sizes);
  for (const n of d.nodes) {
    if (!n.latlng || n.p == null) continue;
    const low = n.p < (s.min_required ?? 17) - 1e-6 || (n.checks && n.checks.length);
    L.circleMarker(n.latlng, low ? { renderer: canvas, radius: 4, color: "#c62828", fillOpacity: 1 }
      : { renderer: canvas, radius: 2.5, color: "#455a64", weight: 1, fillColor: "#eceff1", fillOpacity: 1 })
      .bindTooltip(esc(`${n.label}: ${n.p} m${n.checks.length ? " ⚠ " + n.checks.join("; ") : ""}`))
      .on("click", e => {
        if (mapMode.taker) return;
        if (simShown(SIM.nodes, n.label)) return simPopup(n.label, e.latlng, () => { $("editbox").open = true; showStepOf($("editbox")); editJunction(n); });
        $("editbox").open = true; showStepOf($("editbox")); editJunction(n);
      })
      .addTo(low ? designLayer : designNodes);
  }
  nodesByZoom();
  for (const o of d.outlets || []) {
    if (o.latlng) L.circleMarker(o.latlng, { radius: 8, color: "#0d47a1", weight: 3, fill: false })
      .bindTooltip(esc(`${o.name}: ${t("staging")} ${o.staging_m ?? "-"} m, ${o.flow ?? ""} L/s`)).addTo(designLayer);
  }
  designSummary(d);
  tableDesign(d);
  $("simbox").hidden = false;
  simLoadInfo();
  izList();
}

// the design's summary (drawn again on a language switch, the map as it is)
function designSummary(d) {
  lastDesignShown = d;
  const s = d.summary;
  const sizes = [...new Set(d.pipes.map(p => p.size).filter(Boolean))].sort((a, b) => sizeOrder(a) - sizeOrder(b) || (a < b ? -1 : 1));
  const col = k => SC[sizes.indexOf(k) % SC.length];
  const bad = (d.checks || []).filter(c => !c.ok);
  render($("dsum"), html`<table class="sum">
    <tr><td>${t("pop")}</td><td>${s.population}</td></tr>
    <tr><td>${t("avgdemand")}</td><td>${s.demand_avg_lps} L/s (× ${s.peak_factor})</td></tr>
    <tr><td>${t("head")}</td><td>${s.min_pressure} – ${s.max_pressure} m</td></tr>
    <tr><td>${t("sewers")}</td><td>${s.pipes}</td></tr>
    ${Object.entries(s.length_by_size || {}).sort((a, b) => sizeOrder(a[0]) - sizeOrder(b[0])).map(([k, v]) =>
      html`<tr><td><span class="sw" style="background:${col(k)}"></span> ${k}</td><td>${(v / 1000).toFixed(2)} km</td></tr>`)}
  </table>
  <table class="lay">
    <tr><th>OHT</th><th>${t("staging")}</th><th>${t("reqkl")}</th><th>${t("newkl")}</th><th>L/s</th></tr>
    ${(d.outlets || []).map(o => html`<tr><td>${o.name}${o.proposed ? " *" : ""}</td><td>${o.staging_m ?? ""}${o.staging_auto ? " ↑" : ""}</td>
      <td>${o.required_kl ?? ""}</td><td>${o.new_kl ?? (o.existing ? o.capacity_kl : "")}</td><td>${o.flow ?? ""}</td></tr>`)}
  </table>
  <details${bad.length ? html` open` : ""}><summary>${t("checks")} (${(d.checks || []).length}${bad.length ? `, ${bad.length} ✕` : ""})</summary>
    ${(d.checks || []).map(c => html`<div class="hint ${c.ok ? "" : "bad"}">${c.ok ? (c.note ? "•" : "✓") : "✕"} ${hi(c, "check", "check_hi")}: ${hi(c, "detail", "detail_hi")}</div>`)}
  </details>
  ${d.load_cases && d.load_cases.length ? html`<details><summary>${t("cases")}</summary><table class="lay">
    <tr><th></th><th>×</th><th>L/s</th><th>${t("minp")}</th><th>${t("maxp")}</th><th>v max</th></tr>
    ${d.load_cases.map(c => html`<tr><td>${c.case}</td><td>${c.factor}</td><td>${c.demand_lps}</td><td>${c.min_p}</td><td>${c.max_p}</td><td>${c.v_max}</td></tr>`)}
  </table></details>` : ""}
  <div class="row">${designPlaceButtons(d)}</div>
  ${Object.values(d.files || {}).some(f => f) ? html`<div class="hint">${t("files")}:</div>
    ${Object.entries(d.files).filter(([, f]) => f).map(([k, f]) => html`<div class="ofile"><span class="fname">${String(f).split(/[\\/]/).pop()}</span>
      <button class="small${k === "dpr" ? " primary" : ""}" data-open="${String(f).split(/[\\/]/).pop()}">${t("openfile")}</button></div>`)}` : ""}`);
  $("dsum").querySelectorAll("button[data-open]").forEach(b => {      // a file in its program (Excel ...), as the sewer page
    b.onclick = async () => {
      const x = await post("/api/open", { name: $("pname").value.trim(), file: b.dataset.open });
      status(x.ok ? `${t("opened")}: ${x.path.split(/[\\/]/).pop()}` : x.log, x.ok ? "ok" : "err");
    };
  });
  designPlaceWire(d);
}

$("drun").onclick = async () => {
  status(t("designrun"));
  $("drun").disabled = true;
  try {
    const d = await post("/api/design", req());
    if (!d.ok) return status(d.log, "err");
    showDesign(d);
    status(`${t("head")} ${d.summary.min_pressure} – ${d.summary.max_pressure} m, ${d.summary.pipes} ${t("sewers")}`, "ok");
  } finally { $("drun").disabled = false; }
};

// ------------------------------------------------------------------------------------------------- simulation
// The designed network on the map, junctions coloured by their head, pipes by velocity or flow (the colour chosen);
// an EPS has an hour slider and a player (hour by hour, after the last hour again from 0, until ⏸) - as the old app.
const SIM = { res: null, hour: 0, timer: null, colour: "p", nodes: {}, pipes: {},
  info: null, pattern: null, extra: [], fires: [], pick: null };   // what the last design allows; the page's loads; pick: "extra" / "fires" while picking on the map
const V_SCALE = [[0.3, "#90caf9"], [1, "#43a047"], [2, "#fdd835"], [3, "#fb8c00"], [Infinity, "#d32f2f"]];
const Q_SCALE = [[1, "#b3e5fc"], [5, "#4fc3f7"], [20, "#0288d1"], [50, "#01579b"], [Infinity, "#1a237e"]];

function scaleColour(scale, v) {
  if (v == null || Number.isNaN(v)) return "#9e9e9e";
  for (const [lim, c] of scale) if (v < lim) return c;
  return scale[scale.length - 1][1];
}

const lowHead = () => +($("simlo").value || 17);

function pScale() {
  const rh = lowHead();
  return [[rh, "#d32f2f"], [rh + 4, "#2e7d32"], [rh + 13, "#1565c0"], [Infinity, "#6a1b9a"]];
}

function legendItems() {
  const rh = lowHead();
  if (SIM.colour === "p") return [["#d32f2f", `< ${rh} m`], ["#2e7d32", `${rh} - ${rh + 4} m`], ["#1565c0", `${rh + 4} - ${rh + 13} m`], ["#6a1b9a", `> ${rh + 13} m`]];
  if (SIM.colour === "v") return [["#90caf9", "< 0.3 m/s"], ["#43a047", "0.3 - 1"], ["#fdd835", "1 - 2"], ["#fb8c00", "2 - 3"], ["#d32f2f", "> 3"]];
  return [["#b3e5fc", "< 1 L/s"], ["#4fc3f7", "1 - 5"], ["#0288d1", "5 - 20"], ["#01579b", "20 - 50"], ["#1a237e", "> 50"]];
}

function hourName(h) {
  const d = Math.floor(h / 24) + 1, x = h % 24, two = n => String(n).padStart(2, "0");
  return `${t("day")} ${d}, ${two(x)}:00 - ${two(x + 1)}:00`;
}

function vals() {
  const r = SIM.res;
  if (!r) return null;
  if (r.mode === "ssa") return { P: r.P, Q: r.Q, V: r.V };
  return { P: r.P[SIM.hour], Q: r.Q[SIM.hour], V: r.V[SIM.hour] };
}

function nodeTip(lab, i) {
  const v = vals();
  const p = v && v.P[i] != null ? `${v.P[i]} m` : "-";
  return esc(`${lab}: ${p}${SIM.res && SIM.res.mode === "eps" ? " (" + hourName(SIM.hour) + ")" : ""}`);
}

function pipeTip(lab, i) {
  const v = vals();
  return esc(`${lab}: ${v ? v.V[i] : "-"} m/s, ${v ? v.Q[i] : "-"} L/s`);
}

// the network drawn once per run; each hour only re-coloured (canvas: thousands of pipes stay quick)
function simDraw(r) {
  simLayer.clearLayers();
  SIM.nodes = {};
  SIM.pipes = {};
  const ll = {}, ends = {};
  for (const n of (lastDesign && lastDesign.nodes) || []) ll[n.label] = n.latlng;
  for (const p of (lastDesign && lastDesign.pipes) || []) ends[p.label] = [p.from, p.to];
  r.pipes.forEach((lab, i) => {
    const pts = geom.pipes[lab] || (ends[lab] || []).map(n => ll[n] || geom.nodes[n]).filter(Boolean);
    if (pts.length < 2) return;
    SIM.pipes[lab] = { i, line: L.polyline(pts, { renderer: canvas, color: "#90a4ae", weight: 3 })
      .bindTooltip(() => pipeTip(lab, i), { sticky: true })
      .on("click", e => { if (!mapMode.taker) simPipePopup(lab, e.latlng); }).addTo(simLayer) };
  });
  r.nodes.forEach((lab, i) => {
    const pt = geom.nodes[lab] || ll[lab];
    if (!pt) return;
    SIM.nodes[lab] = { i, mk: L.circleMarker(pt, { renderer: canvas, radius: 4.5, color: "#263238", weight: 1,
      fillColor: "#b0bec5", fillOpacity: 1 }).bindTooltip(() => nodeTip(lab, i))
      .on("click", e => { if (!mapMode.taker) simPopup(lab, e.latlng); }).addTo(simLayer) };
  });
}

function simColour() {
  const v = vals();
  if (!v) return;
  const closed = new Set(SIM.res.closed || []), ps = pScale();
  for (const [lab, x] of Object.entries(SIM.pipes)) {
    if (closed.has(lab)) { x.line.setStyle({ color: "#bdbdbd", weight: 2, dashArray: "4 4" }); continue; }
    if (SIM.colour === "p") { x.line.setStyle({ color: "#90a4ae", weight: 2.5, dashArray: null }); continue; }
    const q = Math.abs(v.Q[x.i] ?? 0);
    x.line.setStyle(SIM.colour === "v" ? { color: scaleColour(V_SCALE, v.V[x.i]), weight: 4, dashArray: null }
      : { color: scaleColour(Q_SCALE, q), weight: Math.min(9, 2 + Math.sqrt(q) * 0.9), dashArray: null });
  }
  for (const x of Object.values(SIM.nodes)) {
    x.mk.setStyle(SIM.colour === "p" ? { fillColor: scaleColour(ps, v.P[x.i]), radius: 4.5 } : { fillColor: "#eceff1", radius: 2.5 });
  }
  if ($("simleg")) {
    render($("simleg"), html`${legendItems().map(([c, s]) => html`<span class="leg"><span class="sw" style="background:${c}"></span> ${s}</span>`)}`);
  }
}

function simStop() {
  if (SIM.timer) { clearInterval(SIM.timer); SIM.timer = null; }
  if ($("simplay")) $("simplay").textContent = "▶";
}

function simHour(h) {
  const r = SIM.res;
  SIM.hour = Math.max(0, Math.min(r.n_hours - 1, h));
  $("simslider").value = SIM.hour;
  $("simhourlbl").textContent = hourName(SIM.hour);
  const row = r.hours[SIM.hour], lo = lowHead();
  render($("simhourbox"), html`<table class="sum">
    <tr><td>${t("demand")}</td><td>${row.demand_lps} L/s (× ${row.factor})</td></tr>
    <tr><td>${t("minp")}</td><td class="${row.min_p < lo ? "bad" : ""}">${row.min_p} m (${row.min_at})</td></tr>
    <tr><td>${t("maxp")}</td><td>${row.max_p} m</td></tr>
    <tr><td>v max</td><td>${row.v_max} m/s</td></tr>
    ${Object.entries(row.tanks).map(([k, x]) => html`<tr><td>${k}</td><td class="${x.short_kl ? "bad" : ""}">${x.full_pct} %
      <span class="hint">(+${x.in_kl} / −${x.out_kl} KL${x.short_kl ? ", " + t("short") + " " + x.short_kl : ""})</span></td></tr>`)}
  </table>`);
  $("simout").querySelectorAll("tr[data-h]").forEach(tr => tr.classList.toggle("now", +tr.dataset.h === SIM.hour));
  epsCharts();
  simColour();
}

function colourButtons() {
  return html`<div class="row" id="simcol">${["p", "v", "q"].map(k =>
    html`<button class="small${k === SIM.colour ? " primary" : ""}" data-c="${k}">${t("col_" + k)}</button>`)}</div>
    <div class="hint" id="simleg"></div>`;
}

function wireColours() {
  $("simout").querySelectorAll("#simcol button").forEach(b => {
    b.onclick = () => {
      SIM.colour = b.dataset.c;
      $("simout").querySelectorAll("#simcol button").forEach(x => x.classList.toggle("primary", x === b));
      simColour();
    };
  });
}

function showSsa(r) {
  simStop();
  SIM.res = r;
  simDraw(r);
  ssaPanel(r);
}

function ssaPanel(r) {
  const s = r.summary;
  render($("simout"), html`<table class="sum">
    <tr><td>${t("load")}</td><td>${r.load}, ${r.stage}</td></tr>
    <tr><td>${t("demand")}</td><td>${r.demand_lps} L/s</td></tr>
    <tr><td>${t("minp")}</td><td>${s.min_p} m (${s.min_at})</td></tr>
    <tr><td>${t("maxp")}</td><td>${s.max_p} m (${s.max_at})</td></tr>
    <tr><td>v max</td><td>${s.v_max} m/s</td></tr>
    <tr><td>${t("lown")}</td><td>${s.low_n}</td></tr>
    ${r.extra_lps ? html`<tr><td>${t("simextralps")}</td><td>${r.extra_lps} L/s</td></tr>` : ""}
  </table>
  ${(r.fires || []).length ? html`<table class="lay"><tr><th>Fire</th><th>L/s</th><th>${t("simfirehead")}</th></tr>
    ${r.fires.map(f => html`<tr><td>${f.node}</td><td>${f.lps}</td>
      <td class="${f.ok === false ? "bad" : ""}">${f.p} ${f.p_peak != null ? html`<span class="hint">(${f.p_peak})</span>` : ""}${f.ok === true ? " ✓" : f.ok === false ? " ✕" : ""}</td></tr>`)}
  </table>` : ""}${colourButtons()}`);
  wireColours();
  simColour();
}

function showEps(r) {
  simStop();
  SIM.res = r;
  SIM.hour = 0;
  simDraw(r);
  epsPanel(r);
}

function epsPanel(r) {
  const lo = lowHead();
  render($("simout"), html`<div class="row"><button id="simplay" class="small primary" title="${t("playtip")}">▶</button>
    <input id="simslider" type="range" min="0" max="${r.n_hours - 1}" value="0" style="flex:1">
    <span id="simhourlbl" class="hint"></span></div>
  <div id="simhourbox"></div>
  <div id="simcharts"></div>
  ${colourButtons()}
  <details><summary>${t("hours")} (${r.n_hours})</summary><div class="scroll"><table class="lay">
    <tr><th>h</th><th>×</th><th>L/s</th><th>${t("minp")}</th><th>${t("maxp")}</th>${Object.keys(r.tanks).map(k => html`<th>${k} %</th>`)}</tr>
    ${r.hours.map((h, i) => html`<tr data-h="${i}" class="click"><td>${i}</td><td>${h.factor}</td><td>${h.demand_lps}</td>
      <td class="${h.min_p < lo ? "bad" : ""}">${h.min_p}</td><td>${h.max_p}</td>
      ${Object.keys(r.tanks).map(k => html`<td>${(h.tanks[k] || {}).full_pct ?? ""}</td>`)}</tr>`)}
  </table></div></details>
  <table class="lay"><tr><th>OHT</th><th>KL</th><th>min %</th><th>${t("empty")}</th><th>${t("spill")}</th></tr>
    ${Object.entries(r.tanks).map(([k, x]) => html`<tr><td>${k}</td><td>${x.kl}</td><td>${x.min_pct}</td>
      <td class="${x.empty_h.length ? "bad" : ""}">${x.empty_h.join(", ")}</td><td>${x.spill_kl}</td></tr>`)}
  </table>${r.note ? html`<div class="hint">${r.note}</div>` : ""}`);
  $("simslider").oninput = () => { simStop(); simHour(+$("simslider").value); };
  $("simplay").onclick = () => {
    if (SIM.timer) return simStop();
    $("simplay").textContent = "⏸";
    SIM.timer = setInterval(() => simHour(SIM.hour >= r.n_hours - 1 ? 0 : SIM.hour + 1), 700);
  };
  $("simout").querySelectorAll("tr[data-h]").forEach(tr => { tr.onclick = () => { simStop(); simHour(+tr.dataset.h); }; });
  wireColours();
  if (SIM.timer) $("simplay").textContent = "⏸";       // still playing (a language switch)
  simHour(SIM.hour);
}

$("simlo").onchange = () => {
  if (!SIM.res) return;
  if (SIM.res.mode === "eps") simHour(SIM.hour);
  else simColour();
};

$("simmode").onchange = () => {
  const eps = $("simmode").value === "eps";
  $("simbase").hidden = eps;
  $("simhours").hidden = !eps;
  document.querySelectorAll("#simbox .simssa").forEach(el => { el.hidden = eps; });
  document.querySelectorAll("#simbox .simeps").forEach(el => { el.hidden = !eps; });
  simBase();
};

// ---- the load inputs (as the old app's Simulation tab): an hour / a factor, the pattern, extra loads and fires
function simBase() {
  const eps = $("simmode").value === "eps", b = $("simbase").value;
  $("simhour").hidden = eps || b !== "hour";
  $("simfactor").hidden = eps || b !== "factor";
}
$("simbase").onchange = simBase;

function simRows() {
  for (const [box, list] of [["simextra", SIM.extra], ["simfire", SIM.fires]]) {
    render($(box), list.length ? html`${list.map((x, i) => html`<div class="row">
      <input type="text" list="simnodes" placeholder="junction" value="${x.node}" data-i="${i}" data-f="node" style="width:9em">
      <input type="number" min="0" step="0.5" value="${x.lps}" data-i="${i}" data-f="lps" style="width:5em"> L/s
      <button class="small" data-del="${i}">✕</button></div>`)}` : html`<div class="hint">${t("simnone")}</div>`);
    $(box).querySelectorAll("input[data-f]").forEach(el => { el.oninput = () => { list[+el.dataset.i][el.dataset.f] = el.value; }; });
    $(box).querySelectorAll("button[data-del]").forEach(b => { b.onclick = () => { list.splice(+b.dataset.del, 1); simRows(); }; });
  }
}

function simHourOptions() {
  const pat = SIM.pattern || [], keep = $("simhour").value;
  render($("simhour"), html`${pat.map((f, h) => html`<option value="${h}">${String(h).padStart(2, "0")}:00 (× ${f})</option>`)}`);
  $("simhour").value = keep || "19";
}

function simPatSum() {
  const s = (SIM.pattern || []).reduce((a, b) => a + b, 0);
  render($("simpatsum"), html`${t("simpatsum")} ${s.toFixed(2)}${Math.abs(s - 24) > 0.05 ? html` <b class="bad">(${t("simpatnot24")})</b>` : " ✓"}`);
}

function simPatEditor() {
  render($("simpat"), html`<div class="patgrid">${(SIM.pattern || []).map((f, h) => html`<label class="hint">${h}-${h + 1}
    <input type="number" min="0" max="10" step="0.05" value="${f}" data-h="${h}"></label>`)}</div>`);
  $("simpat").querySelectorAll("input[data-h]").forEach(el => {
    el.oninput = () => {
      const v = parseFloat(el.value);
      if (!Number.isNaN(v)) { SIM.pattern[+el.dataset.h] = v; simPatSum(); simHourOptions(); patChart(); }
    };
  });
  simPatSum();
  patChart();
}

// ---- the charts (simchart.js, as the old app): the pattern; through an EPS the OHTs' water, the network's lowest /
// highest head and the demand, hour by hour, the hour shown marked; a junction's head / a pipe's flow in its popup
const TANK_COL = ["#1565c0", "#ef6c00", "#2e7d32", "#8e24aa", "#c62828", "#00838f", "#6d4c41", "#ad1457", "#9e9d24", "#37474f"];
function chartBox(title, svg) {
  const d = document.createElement("div");
  d.className = "chartbox";
  const h = document.createElement("div");
  h.className = "hint";
  h.textContent = title;
  d.append(h, svg);
  return d;
}
function patChart() {
  const pat = SIM.pattern || [];
  if (!$("simpat") || !pat.length) return;
  let box = $("simpatchart");
  if (!box) { box = document.createElement("div"); box.id = "simpatchart"; $("simpat").append(box); }
  box.replaceChildren(chartBox(t("ch_pattern"), chart([{ name: t("ch_factor"), color: "#6a1b9a", values: pat }], 0,
    Math.max(3, ...pat), "× avg", 1, null, h => `${String(h).padStart(2, "0")}:00 - ${String(h + 1).padStart(2, "0")}:00`)));
}
function epsCharts() {
  const r = SIM.res, box = $("simcharts");
  if (!r || r.mode !== "eps" || !box) return;
  const names = Object.keys(r.tanks || {}), rh = lowHead();
  const lvl = group(names.map((n, i) => ({ name: n, color: TANK_COL[i % TANK_COL.length],
    values: r.hours.map(x => (x.tanks[n] || {}).full_pct ?? null) })), 0.5);
  const pmin = r.hours.map(x => x.min_p), pmax = r.hours.map(x => x.max_p), dem = r.hours.map(x => x.demand_lps);
  const [plo, phi] = range(pmin.concat(pmax, [rh]), 0.05), [dlo, dhi] = range(dem, 0.1, true);
  box.replaceChildren(
    chartBox(t("ch_tanks"), chart(lvl, 0, 100, "%", null, SIM.hour, hourName)),
    chartBox(t("ch_heads").replace("{m}", rh), chart([{ name: t("ch_lowest"), color: "#c62828", values: pmin },
      { name: t("ch_highest"), color: "#1565c0", values: pmax }], plo, phi, "m", rh, SIM.hour, hourName)),
    chartBox(t("ch_demand"), chart([{ name: t("demand"), color: "#6a1b9a", values: dem }], dlo, dhi, "L/s", null, SIM.hour, hourName)));
}

function simPatChanged() {
  const d = SIM.info && SIM.info.pattern;
  return !!(d && SIM.pattern && SIM.pattern.some((v, h) => Math.abs(v - d[h]) > 1e-9));
}

function simInfoText() {
  const r = SIM.info;
  $("siminfo").textContent = r ? t("siminfo").replace("{made}", r.made || "-").replace("{tanks}", (r.tanks || []).length)
    : t("simnodesign");
}

// what the last design allows (its stages, the pattern, the filling hours, the fire flow) - after a design is shown
async function simLoadInfo() {
  const name = $("pname").value.trim();
  const r = name ? await get("/api/sim_info", { name }).catch(() => null) : null;
  SIM.info = r && r.ok ? r : null;
  $("simrun").disabled = !SIM.info;
  simInfoText();
  if (!SIM.info) return;
  for (const o of $("simstage").options) o.disabled = o.value !== "ult" && !(r.stages || {})[o.value];
  if ($("simstage").selectedOptions[0].disabled) $("simstage").value = "ult";
  if (!SIM.pattern || SIM.pattern.length !== 24) SIM.pattern = r.pattern.slice();
  $("siminflow").placeholder = (r.windows || []).map(w => `${w[0]}-${w[1]}`).join(", ");
  render($("simnodes"), html`${((lastDesign && lastDesign.nodes) || []).slice(0, 20000).map(n => html`<option value="${n.label}">`)}`);
  simHourOptions();
  simPatEditor();
  simRows();
}

function simReq() {
  const rows = list => list.filter(x => String(x.node || "").trim()).map(x => ({ node: String(x.node).trim(), lps: x.lps }));
  const q = { name: $("pname").value.trim(), mode: $("simmode").value, stage: $("simstage").value, extra: rows(SIM.extra) };
  if (simPatChanged()) q.pattern = SIM.pattern;
  if (q.mode === "ssa") Object.assign(q, { base: $("simbase").value, hour: $("simhour").value, factor: $("simfactor").value,
    fires: rows(SIM.fires), min_m: $("simfiremin").value });
  else Object.assign(q, { hours: $("simhours").value, inflow: $("siminflow").value.trim() });
  return q;
}

$("simpatreset").onclick = () => {
  if (!SIM.info) return;
  SIM.pattern = SIM.info.pattern.slice();
  simPatEditor();
  simHourOptions();
};
$("simextraadd").onclick = () => { SIM.extra.push({ node: "", lps: 1 }); simRows(); };
$("simfireadd").onclick = () => { SIM.fires.push({ node: "", lps: (SIM.info && SIM.info.fire_lps) || 10 }); simRows(); };

// ---- a load / fire added from the map: "📍 pick" then a click near a junction of the last design, or a simulated
// junction's popup (its head, and "load here" / "fire here" - as the old app)
function simAdd(kind, node) {
  if (kind === "fires") SIM.fires.push({ node, lps: (SIM.info && SIM.info.fire_lps) || 10 });
  else SIM.extra.push({ node, lps: 1 });
  simRows();
  $(kind === "fires" ? "simfirebox" : "simloadbox").open = true;
  showStepOf($("simbox"));
  status(`${t(kind === "fires" ? "simfire" : "simextra")}: ${t("simadded")} ${node}`, "ok");
}

function simPickStop() {
  if (!SIM.pick) return;
  SIM.pick = null;
  if (mapMode.taker === simPickAt) mapMode.taker = null;
  for (const id of ["simextrapick", "simfirepick"]) $(id).classList.remove("primary");
  map.getContainer().style.cursor = "";
}

function simPickAt(latlng) {
  const at = map.latLngToContainerPoint(latlng);
  let best = null, bd = 20;                                   // px: the nearest junction within 20 px of the click
  for (const n of (lastDesign && lastDesign.nodes) || []) {
    if (!n.latlng) continue;
    const d = at.distanceTo(map.latLngToContainerPoint(n.latlng));
    if (d < bd) { bd = d; best = n.label; }
  }
  if (!best) return status(t("simpicknone"), "err");
  simAdd(SIM.pick, best);                                     // the mode stays on for the next junction
}

function simPickStart(kind) {
  const again = SIM.pick === kind;
  simPickStop();
  if (again || !lastDesign) return;
  if (placing) { placing = false; $("ohtadd").classList.remove("primary"); }
  SIM.pick = kind;
  mapMode.taker = simPickAt;
  $(kind === "fires" ? "simfirepick" : "simextrapick").classList.add("primary");
  map.getContainer().style.cursor = "crosshair";
  status(t("simpickhint"));
}
$("simextrapick").onclick = () => simPickStart("extra");
$("simfirepick").onclick = () => simPickStart("fires");
map.on("click", e => { if (SIM.pick) simPickAt(e.latlng); });
document.addEventListener("keydown", e => { if (e.key === "Escape") simPickStop(); });

// a simulation on the map: a click on the design's junction / pipe opens the simulation's popup (its values, chart,
// load / fire), whose "✎ Change" opens the design's form (the design's dots lie over the simulation's when zoomed in)
const simShown = (set, lab) => !!(SIM.res && set[lab] && map.hasLayer(simLayer));
function editButton(el, onEdit) {
  if (!onEdit) return;
  const b = document.createElement("button");
  b.className = "small";
  b.textContent = "✎ " + t("ch_edit");
  b.onclick = () => { map.closePopup(); onEdit(); };
  el.append(b);
}

function simPopup(lab, latlng, onEdit) {
  const x = SIM.nodes[lab], v = vals(), r = SIM.res;
  const p = x && v && v.P[x.i] != null ? v.P[x.i] : null;
  const el = document.createElement("div");
  render(el, html`<b>${lab}</b><br>${p != null
    ? html`${t("simpophead")} <b>${p} m</b>${r.mode === "eps" ? html` <span class="hint">(${hourName(SIM.hour)})</span>` : ""}`
    : html`<span class="hint">${t("simrunfirst")}</span>`}
    <div class="row" style="margin-top:4px"><button class="small" data-a="extra">${t("simloadhere")}</button>
    ${$("simmode").value === "ssa" ? html`<button class="small" data-a="fires">${t("simfirehere")}</button>` : ""}</div>`);
  el.querySelectorAll("button[data-a]").forEach(b => { b.onclick = () => { map.closePopup(); simAdd(b.dataset.a, lab); }; });
  if (x && r && r.mode === "eps") {
    const vs = r.P.map(row => row[x.i]), rh = lowHead(), [lo, hi] = range(vs.concat([rh]), 0.1);
    el.append(chartBox(t("ch_nodehead"), chart([{ name: lab, color: "#1565c0", values: vs }], lo, hi, "m", rh, SIM.hour, hourName)));
  }
  editButton(el, onEdit);
  L.popup({ maxWidth: 360 }).setLatLng(latlng).setContent(el).openOn(map);
}

// a pipe of the simulation clicked: its flow / velocity now; through an EPS its flow's curve
function simPipePopup(lab, latlng, onEdit) {
  const x = SIM.pipes[lab], v = vals(), r = SIM.res;
  if (!x || !v) return;
  const el = document.createElement("div");
  render(el, html`<b>${lab}</b><br>${t("ch_flow")} <b>${Math.abs(v.Q[x.i] ?? 0)} L/s</b>, v ${v.V[x.i] ?? "-"} m/s${r.mode === "eps"
    ? html` <span class="hint">(${hourName(SIM.hour)})</span>` : ""}`);
  if (r.mode === "eps") {
    const q = r.Q.map(row => Math.abs(row[x.i] ?? 0)), [lo, hi] = range(q, 0.1, true);
    el.append(chartBox(t("ch_pipeflow"), chart([{ name: lab, color: "#0288d1", values: q }], lo, hi, "L/s", null, SIM.hour, hourName)));
  }
  editButton(el, onEdit);
  L.popup({ maxWidth: 360 }).setLatLng(latlng).setContent(el).openOn(map);
}
$("simclear").onclick = () => {
  simStop();
  SIM.res = null;
  simLayer.clearLayers();
  render($("simout"), "");
};

$("simrun").onclick = async () => {
  status(t("simrun_"));
  $("simrun").disabled = true;
  try {
    const mode = $("simmode").value;
    const r = await post("/api/sim", simReq());
    if (!r.ok) return status(r.log, "err");
    (mode === "eps" ? showEps : showSsa)(r);
    status(`${mode.toUpperCase()}: ${r.seconds} s`, "ok");
  } catch (e) {
    status(`Simulation ✕ ${e && e.message ? e.message : e}`, "err");
  } finally { $("simrun").disabled = false; }
};

// ------------------------------------------------------------------------------------------------- Intze tanks
const IZ = { zone: "izzone", sbc: "izsbc", soil: "izsoil", vb: "izvb", fck: "izfck", fckf: "izfckf", fy: "izfy",
  depth: "izdepth", per: "izper" };

function izInputs() {
  const o = {};
  for (const [k, id] of Object.entries(IZ)) if ($(id).value.trim() !== "") o[k] = $(id).value.trim();
  o.fbauto = $("izfbauto").checked ? "1" : "0";
  return o;
}

function izFiles(files) {
  return Object.entries(files || {}).map(([k, f]) => html`<button class="small" data-open="${"intze/" + f}">${k.toUpperCase()}</button> `);
}

function izShow(r, made) {
  lastIz = [r, made];
  const done = {};
  for (const x of made || []) done[x.name] = x;
  render($("izlist"), r.ohts.length ? html`<table class="lay">
    <tr><th>OHT</th><th>KL</th><th>${t("staging")}</th><th></th></tr>
    ${r.ohts.map(o => html`<tr><td>${o.name}${o.existing_kl ? html` <span class="hint">(${t("beside")} ${o.existing_kl} KL)</span>` : ""}</td>
      <td>${o.capacity_kl}</td><td>${o.staging_m}</td>
      <td><button class="small primary" data-oht="${o.name}">${t("izrun")}</button></td></tr>
      ${done[o.name] ? html`<tr><td colspan="4" class="hint">Ø ${done[o.name].D_m} m, ${done[o.name].columns} mm, raft Ø ${done[o.name].raft_m} m,
        ${done[o.name].concrete_m3} m³, ${done[o.name].steel_t} t, SBC ${done[o.name].sbc}, freeboard ${done[o.name].freeboard_m} m
        ${done[o.name].freeboard_raised ? html`<div class="good">✓ ${t("fbraised")} ${done[o.name].freeboard_raised.from_m} → ${done[o.name].freeboard_raised.to_m} m (sloshing ${done[o.name].freeboard_raised.slosh_m} m)</div>` : ""}
        ${(done[o.name].warnings || []).map(w => html`<div class="bad">⚠ ${w}</div>`)}</td></tr>` : ""}
      ${Object.keys(o.files || {}).length ? html`<tr><td colspan="4">${izFiles(o.files)}
        <span class="hint">${o.made}${o.stale ? " " + t("izold") : ""}</span></td></tr>` : ""}`)}
  </table>` : html`<div class="hint">${t("iznone")}</div>`);
  $("izlist").querySelectorAll("button[data-oht]").forEach(b => { b.onclick = () => izMake(b.dataset.oht); });
  $("izlist").querySelectorAll("button[data-open]").forEach(b => {
    b.onclick = async () => {
      const x = await post("/api/open", { name: $("pname").value.trim(), file: b.dataset.open });
      status(x.ok ? `${t("opened")}: ${x.path.split(/[\\/]/).pop()}` : x.log, x.ok ? "ok" : "err");
    };
  });
}

async function izList(made) {
  const r = await post("/api/intze_list", { name: $("pname").value.trim() });
  if (!r.ok) { $("izbox").hidden = true; return; }
  $("izbox").hidden = false;
  if (!made) {
    for (const [k, id] of Object.entries(IZ)) $(id).value = (r.intze || {})[k] ?? "";
    $("izfbauto").checked = (r.intze || {}).fbauto !== "0";              // on unless turned off for the project
  }
  izShow(r, made);
}

async function izMake(oht) {
  status(t("izmaking"));
  const r = await post("/api/intze", { name: $("pname").value.trim(), oht, intze: izInputs() });
  if (!r.ok) return status(r.log || "Intze ✕", "err");
  await izList(r.ohts);
  status(`${oht}: ${Object.values(r.ohts[0].files).join(", ")}`, "ok");
}

// ------------------------------------------------------------------------------------------------- exports
async function exportTo(path, body) {
  status(t("writing"));
  const r = await post(path, Object.assign({ name: $("pname").value.trim() }, body));
  if (!r.ok) return status(r.log, "err");
  status(`${t("written")}: ${String(r.path).split(/[\\/]/).pop()}`, "ok");
}

// the drawing written: the zoning, the design or both (as the old page's two buttons), and what is in it - the layers
// and the text height (0.67 x the original drawing's texts, read once per drawing and kept; else from the pipe lengths)
$("xdxf").onclick = async () => {
  render($("xdxfinfo"), "");
  status(t("writing"));
  const r = await post("/api/export_dxf", { name: $("pname").value.trim(), what: $("xdxfwhat").value });
  if (!r.ok) return status(r.log, "err");
  status(`${t("written")}: ${String(r.path).split(/[\\/]/).pop()}`, "ok");
  const n = r.counts || {};
  const from = /original drawing/.test(n.text_height_from || "") ? t("xth_drawing") : t("xth_pipes");
  render($("xdxfinfo"), html`${n.oz ?? 0} OZ (W_OZ_n), ${n.dma ?? 0} DMA, ${n.valves ?? 0} ${t("xclosed")}, ${n.ohts ?? 0} OHT${n.prvs ? `, ${n.prvs} PRV` : ""};
    ${n.pipes ?? 0} pipes, ${n.junctions ?? 0} junctions${n.low ? html` (${n.low} ${t("xlow")})` : ""}<br>
    ${t("xth")}: <b>${n.text_height}</b> m (${from})`);
};

// the DPR workbook of the last design (written once per design and rates, then opened in Excel)
$("xdpr").onclick = async () => {
  status(t("dprrun"));
  $("xdpr").disabled = true;
  try {
    const r = await post("/api/dpr", { name: $("pname").value.trim() });
    if (!r.ok) return status(r.log, "err");
    status(`${t("written")}: ${String(r.path).split(/[\\/]/).pop()}${r.opened ? "" : " " + t("notopened")}`, r.stale ? "err" : "ok");
  } finally { $("xdpr").disabled = false; }
};

let lastRate = null;
function rateStatus(s) {
  lastRate = s;
  render($("ratestatus"), s && s.changed ? html`${s.changed} ${t("rchanged")} (${s.file}, ${s.time})` : html`${t("rown")}`);
}

async function rates(body) {
  const r = await post("/api/rates", Object.assign({ name: $("pname").value.trim() }, body));
  if (!r.ok) return status(r.log, "err");
  rateStatus(r.status);
  const notes = (r.notes || []).map(n => (isEn() ? n[1] : n[0]));
  status([r.path ? `${t("written")}: ${String(r.path).split(/[\\/]/).pop()}` : "", ...notes].filter(Boolean).join("\n") || "OK", "ok");
}

$("rexport").onclick = () => rates({ act: "export" });
$("rreset").onclick = () => rates({ act: "reset" });
$("rfile").onchange = async e => {
  const f = e.target.files[0];
  e.target.value = "";
  if (!f) return;
  const bytes = new Uint8Array(await f.arrayBuffer());
  let bin = "";
  for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
  rates({ act: "import", file: f.name, b64: btoa(bin) });
};
post("/api/rates", { act: "status" }).then(r => r.ok && rateStatus(r.status));
// the project's map for Google Earth (as the old app): the parts ticked (kept in this browser), KML or KMZ
const MAP_PARTS = ["network", "junctions", "tanks", "tubewells", "bulk", "prv", "zones", "dma", "valves", "wards", "barriers"];
let mapParts;
try { mapParts = JSON.parse(localStorage.getItem("reborn.water.mapparts") || "null"); } catch (e) { mapParts = null; }
if (!Array.isArray(mapParts)) mapParts = MAP_PARTS.filter(p => p !== "junctions");      // junctions: very many - asked for
let mapFmt = localStorage.getItem("reborn.water.mapfmt") === "kml" ? "kml" : "kmz";
function mapBox() {
  render($("xkmlbox"), html`<div class="box"><b>${t("mp_head")}</b>
    <div class="mapparts">${MAP_PARTS.map(p => html`<label class="inl"><input type="checkbox" data-mp="${p}"${mapParts.includes(p) ? html` checked` : ""}> ${t("mp_" + p)}</label>`)}</div>
    <div class="row"><label for="mapfmt">File</label><select id="mapfmt"><option value="kmz"${mapFmt === "kmz" ? html` selected` : ""}>KMZ</option>
      <option value="kml"${mapFmt === "kml" ? html` selected` : ""}>KML</option></select>
      <button class="small primary" id="mapget">${t("mp_get")}</button></div>
    <div class="hint">${t("mp_hint")}</div></div>`);
  $("xkmlbox").querySelectorAll("[data-mp]").forEach(i => {
    i.onchange = () => {
      mapParts = [...$("xkmlbox").querySelectorAll("[data-mp]:checked")].map(x => x.dataset.mp);
      try { localStorage.setItem("reborn.water.mapparts", JSON.stringify(mapParts)); } catch (e) { /* not kept */ }
    };
  });
  $("mapfmt").onchange = () => { mapFmt = $("mapfmt").value; try { localStorage.setItem("reborn.water.mapfmt", mapFmt); } catch (e) { /* not kept */ } };
  $("mapget").onclick = () => {
    if (!mapParts.length) return status(t("mp_none"), "err");
    exportTo("/api/export_kml", { fmt: mapFmt, parts: mapParts });
  };
}
$("xkml").onclick = () => {
  const box = $("xkmlbox");
  if (box.hidden) mapBox();
  box.hidden = !box.hidden;
};
onLang(() => { if (!$("xkmlbox").hidden) mapBox(); });

// a project opened: its zoning / design made last, if any (the OHTs and inputs as they were given)
export async function showLast(name, dxf) {
  simStop();
  SIM.res = null;
  for (const l of [zoneLayer, designLayer, simLayer]) l.clearLayers();
  render($("zsum"), "");
  render($("dsum"), "");
  render($("simout"), "");
  lastZoning = lastDesignShown = lastIz = null;
  tableDesign(null);
  $("simbox").hidden = true;
  $("izbox").hidden = true;
  $("drun").disabled = true;
  ohts = [];
  SUG = { oht_off: [], oht_off_all: false, tw_off: [], tw_off_all: false };
  sugRender();
  simPickStop();
  lastDesign = null;
  showBase(true);
  const [r, kept] = await Promise.all([get("/api/last", { name }), get("/api/lists", { name })]);
  loadProject(name, dxf, kept.ok ? kept : null);
  const z = r.zoning, d = r.design;
  setInputs((d && d.req) || (z && z.req) || null, savedOhts());
  await wardsRestore(kept.ok && kept.page && kept.page.ward_table ? kept.page : null, (d && d.req) || (z && z.req) || null);
  if (z && !z.stale) showZoning(z);
  if (d && !d.stale) showDesign(d);
}

$("joinprev").onclick = () => joinPreview(req);
document.addEventListener("project-opened", e => showLast(e.detail.name, e.detail.dxf));

// anything that fails on the page is told in the status line (not left at "running …")
window.addEventListener("unhandledrejection", e => status(`✕ ${(e.reason && e.reason.message) || e.reason}`, "err"));
window.addEventListener("error", e => status(`✕ ${e.message}`, "err"));

// a language switch: the tables and summaries drawn again in it (the map, the hour played, what is typed: as they are)
onLang(() => {
  if (lastZoning) zoneSummary(lastZoning);
  if (lastDesignShown) designSummary(lastDesignShown);
  if (SIM.res) (SIM.res.mode === "eps" ? epsPanel : ssaPanel)(SIM.res);
  simInfoText();
  if (SIM.info) { simRows(); simPatSum(); }
  if (lastIz) izShow(...lastIz);
  sugRender();
  drawOhts(false);                                   // the OHT list's heads / "no OHT placed" (nothing saved)
  if ($("consbox").querySelector("[data-con]")) renderCons(consInputs());   // the design's limits (as they are)
  renderSb();
  rateStatus(lastRate);
  patChart();
});
