// Zoning options and the design of the chosen one: the inputs, the options' table, the designed sewers on the map
// (coloured by diameter), the summary and the files. Everything shown goes through html`` (escaped).
/* global L */
import { get, post } from "./api.js";
import { esc, html, render } from "./html.js";
import { isEn, onLang, t, tr } from "./i18n.js";
import { layers, map, mapMode, showBase } from "./map.js";
import { editManhole, editSewer, forReq, pageSource, saveSoon, setSizes } from "./tools.js";
import { withDefaults } from "./mode.js";
import { tableDesign } from "./table.js";
import { findSource } from "./find.js";
import { showStepOf } from "./steps.js";

const $ = id => document.getElementById(id);
const designLayer = L.layerGroup().addTo(map);
// the design's manholes (to click for an edit): only near - a big network's dots would hide the sewers' sizes
const designNodes = L.layerGroup();
const NODES_ZOOM = 16;
function nodesByZoom() {
  const on = map.getZoom() >= NODES_ZOOM && map.hasLayer(designLayer);
  if (on && !map.hasLayer(designNodes)) designNodes.addTo(map);
  if (!on && map.hasLayer(designNodes)) map.removeLayer(designNodes);
}
map.on("zoomend overlayadd overlayremove", nodesByZoom);
const canvas = L.canvas({ padding: 0.3, tolerance: 6 });     // a click within 6 px of a sewer / manhole counts
const COLOURS = ["#1e88e5", "#43a047", "#fdd835", "#fb8c00", "#e53935", "#8e24aa", "#6d4c41", "#00897b", "#3949ab"];
let chosen = "";
let options = [];               // the zoning's options: the chosen one's total cost and its parts in the design's summary
layers.addOverlay(designLayer, "Design");

function status(msg, cls = "") {
  const s = $("status");
  s.textContent = msg;
  s.className = "status " + cls;
}

// the page's zoning / design inputs: id -> the request's key (kept with the project, back on opening)
const INPUTS = { stp: "stp", catalog: "catalog", joint: "joint", lpcd: "sewage_lpcd", startdepth: "start_depth", popbase: "pop_initial",
  baseyear: "base_year", census: "census", popmeth: "pop_method", popfl: "floating_pct", zmode: "mode",
  maxdepth: "max_depth", bdrop: "bend_drop", mhsp: "mh_spacing", bangle: "bend_angle", maxz: "max_zones" };

function inputs() {
  const out = {};
  for (const [id, k] of Object.entries(INPUTS)) {
    const el = $(id);
    out[k] = el.type === "checkbox" ? el.checked : el.value.trim();
  }
  return out;
}

export function restoreInputs(page) {
  for (const [id, k] of Object.entries(INPUTS)) {
    const el = $(id), v = (page || {})[k];
    if (v === undefined || v === null) continue;
    if (el.type === "checkbox") el.checked = !!v;
    else if (el.tagName !== "SELECT" || [...el.options].some(o => o.value === String(v))) el.value = v;
    if (id === "catalog") fillJoints();               // the joints of the catalog given, before its joint is set
  }
}

pageSource(inputs);
for (const id of Object.keys(INPUTS)) $(id).addEventListener("change", () => saveSoon());

// simple mode: the hidden fields at their defaults (the population of the base year and its year stay the user's -
// a DXF network's population comes from them)
const SIMPLE = { sewage_lpcd: "108", start_depth: "0.7", census: "", pop_method: "geometrical", floating_pct: "10",
  mode: "auto", max_depth: "", bend_drop: true, mh_spacing: "30", bend_angle: "20", max_zones: "8" };

function req() {
  const r = withDefaults(Object.assign({ name: $("pname").value.trim() }, inputs(), forReq()), SIMPLE);
  if (!r.joint) r.joint = "ss";                         // a catalog without joints (DWC): the program's default
  return r;
}

function costParts(o) {
  return Object.entries(o.groups_lakh || {}).map(([k, v]) => `${k.replace(/^\d+ /, "")}: ${v}`).join("\n");
}

// the last zoning / its export / design shown: drawn again in the language switched to
let lastZoning = null, lastZex = null, lastDesignShown = null;

function showOptions(z) {
  options = z.options;
  chosen = z.options.length ? z.options[0].option : "";
  optionsTable(z);
  $("drun").disabled = !chosen;
  $("zexport").disabled = !chosen;
  lastZex = null;
  render($("zexres"), "");
}

// the options' table, the chosen one ticked
function optionsTable(z) {
  lastZoning = z;
  render($("options"), html`<table class="sum opts">
    <tr><th></th><th>${t("option")}</th><th>${t("zones")}</th><th>${t("pumps")}</th><th>${t("maxdepth")}</th><th>${t("totalcost")}</th></tr>
    ${z.options.map(o => html`<tr><td><input type="radio" name="opt" value="${o.option}"${o.option === chosen ? html` checked` : ""}></td>
      <td>${o.option}</td><td>${o.zones}</td><td>${o.pumping}</td><td>${o.max_depth}</td>
      <td title="${costParts(o)}">${o.total_lakh ?? o.pipe_lakh}</td></tr>`)}
  </table>${z.forecast ? html`<div class="hint">${z.forecast}</div>` : ""}`);
  $("options").querySelectorAll("input[name=opt]").forEach(r => { r.onchange = () => { chosen = r.value; }; });
}

// the stage-wise check of the design: per stage its population, the lowest velocity and the sewers below the limit;
// per outfall its peak flow at each stage
const STAGE = { init: ["आधार वर्ष", "Base year"], mid: ["+15 वर्ष", "+15 years"], ult: ["+30 वर्ष", "+30 years"] };
const f_ = (v, d = 0) => (v === null || v === undefined || v === "" ? "-" : Number(v).toFixed(d));

function stageBox(stages) {
  if (!stages || !stages.length) return "";
  const head = st => `${tr(...(STAGE[st.stage] || [st.stage, st.stage]))}${st.year ? " " + st.year : ""}`;
  const role = o => {
    const x = stages[0].outfalls.find(y => y.outfall === o) || {};
    return x.role === "pumping station" ? "PS" : (x.role || "").startsWith("STP") ? "STP" : "";
  };
  return html`<div class="hint"><b>${t("stagecheck")}</b></div>
    <table class="wz"><tr><th>Stage</th><th>${t("pop")}</th><th>${t("vmin")}</th><th>${t("vlimit")}</th><th>${t("below")}</th><th>d/D</th></tr>
    ${stages.map(st => html`<tr><td>${head(st)}</td><td>${f_(st.pop)}</td><td>${f_(st.v_min, 2)}</td>
      <td>${st.stage === "mid" ? html`<span class="hint">(${f_(st.v_limit, 1)})</span>` : f_(st.v_limit, 1)}</td>
      <td>${st.slow_n ? html`<b class="${st.stage === "mid" ? "" : "bad"}">${st.slow_n}</b> <span class="hint">${f_(st.slow_m / 1000, 2)} km</span>` : "0"}</td>
      <td>${f_(st.dd_max, 2)}</td></tr>`)}</table>
    <table class="wz"><tr><th>Outfall</th>${stages.map(st => html`<th>${head(st)}</th>`)}</tr>
    ${stages[0].outfalls.map(({ outfall: o }) => html`<tr><td>${o} <span class="hint">${role(o)}</span></td>
      ${stages.map(st => { const x = st.outfalls.find(y => y.outfall === o) || {};
        return html`<td>${f_(x.peak_lps, 1)} L/s</td>`; })}</tr>`)}</table>
    <div class="hint">${t("stagenote")}</div>`;
}

// the design's manholes (the new ones too) and sewers in the find box (find.js)
let designShown = null;
findSource(() => (designShown ? [...(designShown.manholes || []).filter(m => m.latlng).map(m => ({ name: m.label, kind: "manhole", ll: m.latlng })),
  ...(designShown.sewers || []).filter(x => x.pts && x.pts.length > 1).map(x => ({ name: x.label, kind: "sewer", pts: x.pts }))] : []));

function showDesign(d) {
  designShown = d;
  showBase(false);
  designLayer.clearLayers();
  designNodes.clearLayers();
  setSizes(d.sizes);
  const sizes = [...new Set(d.sewers.map(s => s.D))].sort((a, b) => a - b);
  const colour = D => COLOURS[sizes.indexOf(D) % COLOURS.length];
  for (const s of d.sewers) {
    L.polyline(s.pts, { renderer: canvas, color: colour(s.D), weight: 3 })
      .bindTooltip(esc(`${s.label}: ${s.D} mm, 1 in ${Math.round(1 / s.slope)}, ${s.length.toFixed(1)} m, ` +
        `${t("maxdepth")} ${Math.max(s.depth_up ?? 0, s.depth_dn ?? 0).toFixed(2)} m${s.checks.length ? " ⚠ " + s.checks.join("; ") : ""}`),
        { sticky: true })
      .on("click", () => { if (mapMode.taker) return; $("editbox").open = true; showStepOf($("editbox")); editSewer(s); })
      .addTo(designLayer);
  }
  for (const m of d.manholes || []) {
    if (!m.latlng) continue;
    const bad = m.checks.length > 0;
    L.circleMarker(m.latlng, bad || m.outfall
      ? { renderer: canvas, radius: m.outfall ? 6 : 4, color: m.outfall ? "#2e7d32" : "#c62828", weight: 2, fillColor: "#fff", fillOpacity: 1 }
      : { renderer: canvas, radius: 2.5, color: "#455a64", weight: 1, fillColor: "#eceff1", fillOpacity: 1 })
      .bindTooltip(esc(`${m.label}: GL ${m.gl ?? "-"}, ${t("depth")} ${m.depth != null ? m.depth.toFixed(2) : "-"} m` +
        `${m.checks.length ? " ⚠ " + m.checks.join("; ") : ""}`))
      .on("click", () => { if (mapMode.taker) return; $("editbox").open = true; showStepOf($("editbox")); editManhole(m); })
      .addTo(bad || m.outfall ? designLayer : designNodes);
  }
  for (const b of d.barriers || []) {
    L.polyline(b.latlngs, { color: "#d32f2f", weight: 2, dashArray: "2 4", interactive: false }).addTo(designLayer);
  }
  for (const c of d.cuts || []) {
    if (c.latlng) L.circleMarker(c.latlng, { radius: 6, color: "#d32f2f", weight: 2, fill: false })
      .bindTooltip(esc(tr(`${c.pipe}: ${c.barrier} पर कटा - दोनों ओर रेखा से पहले बंद`, `${c.pipe}: cut at ${c.barrier} - ends short of it on both sides`)))
      .addTo(designLayer);
  }
  nodesByZoom();
  designSummary(d);
  tableDesign(d);
}

// the design's summary (drawn again on a language switch, the map as it is)
function designSummary(d) {
  lastDesignShown = d;
  const sizes = [...new Set(d.sewers.map(s => s.D))].sort((a, b) => a - b);
  const colour = D => COLOURS[sizes.indexOf(D) % COLOURS.length];
  const s = d.summary;
  const opt = options.find(o => o.option === s.option);
  render($("dsum"), html`<table class="sum">
    <tr><td>${t("option")}</td><td>${s.option}</td></tr>
    <tr><td>${t("sewers")}</td><td>${s.sewers}, ${(s.length / 1000).toFixed(2)} km</td></tr>
    <tr><td>${t("maxdepth")}</td><td>${s.max_depth} m</td></tr>
    <tr><td>${t("pipecost")}</td><td>${s.pipe_lakh}</td></tr>
    ${opt && opt.total_lakh != null ? html`<tr><td>${t("totalcost")} <span class="hint">(${t("approx")})</span></td><td>${opt.total_lakh}</td></tr>
      ${Object.entries(opt.groups_lakh || {}).map(([k, v]) => html`<tr class="sub"><td>· ${k.replace(/^\d+ /, "")}</td><td>${v}</td></tr>`)}` : ""}
    ${s.by_diameter.map(([D, L_]) => html`<tr><td><span class="sw" style="background:${colour(D)}"></span> ${D} mm</td><td>${(L_ / 1000).toFixed(2)} km</td></tr>`)}
  </table>
  ${((isEn() ? d.warnings : d.warnings_hi) || d.warnings_hi || []).slice(0, 8).map(w => html`<div class="hint">⚠ ${w}</div>`)}
  ${(d.zone_loops || []).map(z => html`<div class="hint">${t("tk_loop")} ${z.name}: ${z.manholes} manholes, outlet ${z.outlet || "-"}</div>`)}
  ${stageBox(d.stages)}
  <div class="files"><div class="hint">${t("files")}:</div>
    ${Object.entries(d.files || {}).map(([k, f]) => html`<div class="file"><span class="fname">${String(f).split(/[\\/]/).pop()}</span>
      <button class="small${k === "dpr" ? " primary" : ""}" data-open="${String(f).split(/[\\/]/).pop()}">${t("openfile")}</button></div>`)}
  </div>`);
  $("dsum").querySelectorAll("button[data-open]").forEach(b => {
    b.onclick = async () => {
      const r = await post("/api/open", { name: $("pname").value.trim(), file: b.dataset.open });
      status(r.ok ? `${t("opened")}: ${r.path.split(/[\\/]/).pop()}` : r.log, r.ok ? "ok" : "err");
    };
  });
}

$("zrun").onclick = async () => {
  if (!$("pname").value.trim()) return status(t("nonet"), "err");
  status(t("zoningrun"));
  $("zrun").disabled = true;
  try {
    const z = await post("/api/zoning", req());
    if (!z.ok) return status(z.log, "err");
    showOptions(z);
    status(`${z.options.length} ${t("option")}`, "ok");
  } finally { $("zrun").disabled = false; }
};

const fileName = f => String(f).split(/[\\/]/).pop();

$("zexport").onclick = async () => {
  if (!chosen) return;
  status(t("zexrun"));
  $("zexport").disabled = true;
  try {
    const r = await post("/api/zoning_export", { name: $("pname").value.trim(), option: chosen });
    if (!r.ok) return status(r.log, "err");
    zexFiles(r, chosen);
    status(t("zexdone"), "ok");
  } finally { $("zexport").disabled = !chosen; }
};

// the files of the zoning's export (drawn again on a language switch)
function zexFiles(r, opt) {
  lastZex = [r, opt];
  render($("zexres"), html`<div class="files"><div class="hint">${t("option")} ${opt}${r.design ? "" : html` - ${t("zexnodesign")}`}</div>
    ${Object.values(r.files || {}).map(f => html`<div class="file"><span class="fname">${fileName(f)}</span>
      <button class="small" data-open="${fileName(f)}">${t("openfile")}</button></div>`)}</div>`);
  $("zexres").querySelectorAll("button[data-open]").forEach(b => {
    b.onclick = async () => {
      const o = await post("/api/open", { name: $("pname").value.trim(), file: b.dataset.open });
      status(o.ok ? `${t("opened")}: ${fileName(o.path)}` : o.log, o.ok ? "ok" : "err");
    };
  });
}

$("drun").onclick = async () => {
  if (!chosen) return;
  status(t("designrun"));
  $("drun").disabled = true;
  try {
    const d = await post("/api/design", Object.assign(req(), { option: chosen }));
    if (!d.ok) return status(d.log, "err");
    showDesign(d);
    status(`${t("option")} ${d.summary.option}: ${d.summary.sewers} ${t("sewers")}`, "ok");
  } finally { $("drun").disabled = false; }
};

// the pipe catalogs, and the joints of the one chosen (a RCC catalog's Manning n is by its joint; S/S the default)
let catalogs = [];
function fillJoints() {
  const c = catalogs.find(x => x.name === $("catalog").value), keep = $("joint").value;
  const js = (c && c.joints) || [];
  render($("joint"), js.length ? html`${js.map(j => html`<option value="${j}">${t("joint_" + j).startsWith("joint_") ? j : t("joint_" + j)}</option>`)}`
    : html`<option value="">${t("joint_none")}</option>`);
  $("joint").value = js.includes(keep) ? keep : js.includes("ss") ? "ss" : (js[0] || "");
  $("joint").disabled = !js.length;
}
$("catalog").addEventListener("change", fillJoints);   // (saved by the inputs' own listener)

export async function loadCatalogs() {
  const r = await get("/api/catalogs");
  catalogs = r.catalogs || [];
  // shown without the organisation's prefix (UPJN_RCC_NP3_SRC -> RCC NP3 SRC); the value stays the catalog's own name,
  // which the saved projects keep
  render($("catalog"), html`${catalogs.map(c => html`<option value="${c.name}">${String(c.name).replace(/^UPJN_/i, "").replace(/_/g, " ")}</option>`)}`);
  fillJoints();
}

// a project opened: its zoning / design made last, if any
export async function showLast(name) {
  showBase(true);
  options = [];
  chosen = "";
  designLayer.clearLayers();
  designNodes.clearLayers();
  render($("options"), "");
  render($("dsum"), "");
  render($("zexres"), "");
  lastZoning = lastZex = lastDesignShown = null;
  designShown = null;
  tableDesign(null);
  $("drun").disabled = true;
  $("zexport").disabled = true;
  const r = await get("/api/last", { name });
  if (r.zoning && !r.zoning.stale) showOptions(r.zoning);
  if (r.design && !r.design.stale) showDesign(r.design);
}

// a language switch: the options (the chosen one kept), the export's files and the design's summary again (the map as it is)
onLang(() => {
  fillJoints();
  if (lastZoning) optionsTable(lastZoning);
  if (lastZex) zexFiles(...lastZex);
  if (lastDesignShown) designSummary(lastDesignShown);
});
