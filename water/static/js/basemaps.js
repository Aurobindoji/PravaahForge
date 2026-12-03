// Maps from a URL (as the old app, as in QGIS): XYZ tiles ({z} {x} {y}; {s} = a,b,c; {-y} = TMS), an ArcGIS
// .../MapServer, or else a WMS with its layer names - a base map (in place of OpenStreetMap / satellite) or an overlay
// (with its opacity). Added with the map's "🌐 URL" button, listed in the layers box, kept in this browser for every
// project. The water program's own copy. Everything shown goes through html`` (escaped).
/* global L */
import { esc, html, render } from "./html.js";
import { onLang, t } from "./i18n.js";
import { bases, layers, map } from "./map.js";

const KEY = "reborn.water.urlmaps";
const $ = id => document.getElementById(id);
const EXAMPLES = [
  ["Google Satellite", "https://mt1.google.com/vt/lyrs=s&x={x}&y={y}&z={z}", 21],
  ["Google Hybrid", "https://mt1.google.com/vt/lyrs=y&x={x}&y={y}&z={z}", 21],
  ["Esri World Imagery", "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer", 19],
  ["OpenTopoMap", "https://{s}.tile.opentopomap.org/{z}/{x}/{y}.png", 17],
];
const maps = [];                                  // {def: {name, url, layers, kind, op, maxz}, layer}

function status(msg, cls = "") {
  const s = $("status");
  if (!s) return;
  s.textContent = msg;
  s.className = "status " + cls;
}

const isXyz = u => /\{z\}/i.test(u) || /\/MapServer\/?$/i.test(u);

function urlLayer(d) {
  let u = d.url.trim();
  const zmax = Math.min(22, Math.max(1, parseInt(d.maxz, 10) || 19));
  const o = { maxNativeZoom: zmax, maxZoom: Math.max(21, zmax), attribution: "",
    opacity: d.kind === "overlay" ? Math.min(1, Math.max(0.1, parseFloat(d.op) || 1)) : 1 };
  if (/\/MapServer\/?$/i.test(u)) u = u.replace(/\/?$/, "/tile/{z}/{y}/{x}");          // ArcGIS REST: its tiles
  if (/\{z\}/i.test(u)) {
    if (/\{-y\}/i.test(u)) { u = u.replace(/\{-y\}/gi, "{y}"); o.tms = true; }
    return L.tileLayer(u.replace(/\{([zxys])\}/gi, (m, c) => `{${c.toLowerCase()}}`), o);
  }
  const ver = (u.match(/[?&]version=([\d.]+)/i) || [])[1];                              // a WMS: GetMap for its layers
  return L.tileLayer.wms(u.split("?")[0], Object.assign(o, { layers: d.layers || "", format: "image/png",
    transparent: d.kind === "overlay", version: ver || "1.1.1" }));
}

const allBases = () => [...Object.values(bases), ...maps.filter(m => m.def.kind === "base").map(m => m.layer)];

function add(d, show) {
  const layer = urlLayer(d);
  let errs = 0;
  layer.on("tileerror", () => { if (++errs === 6) status(t("um_tilesbad").replace("{name}", d.name), "err"); });
  layer.on("tileload", () => { errs = 0; });
  const label = "🌐 " + esc(d.name);                        // the layers box puts the name in as HTML
  if (d.kind === "base") layers.addBaseLayer(layer, label); else layers.addOverlay(layer, label);
  maps.push({ def: d, layer });
  if (show) {
    if (d.kind === "base") allBases().forEach(l => { if (l !== layer) map.removeLayer(l); });
    layer.addTo(map);
  }
}

function keep() { try { localStorage.setItem(KEY, JSON.stringify(maps.map(m => m.def))); } catch (e) { /* not kept */ } }

function remove(i) {
  const m = maps.splice(i, 1)[0];
  layers.removeLayer(m.layer);
  if (map.hasLayer(m.layer)) {
    map.removeLayer(m.layer);
    if (!allBases().some(l => map.hasLayer(l))) Object.values(bases)[0].addTo(map);   // never without a base map
  }
  keep();
  list();
}

try {
  for (const d of JSON.parse(localStorage.getItem(KEY) || "[]") || []) if (d && typeof d.url === "string") add(d, false);
} catch (e) { /* none kept */ }

// ---- the "🌐 URL" button on the map and its box
const Ctl = L.Control.extend({
  options: { position: "topright" },
  onAdd() {
    const d = L.DomUtil.create("div", "leaflet-bar urlmaps");
    render(d, html`<a href="#" id="umbtn" role="button">🌐 URL</a><div id="umbox" hidden></div>`);
    L.DomEvent.disableClickPropagation(d);
    L.DomEvent.disableScrollPropagation(d);
    return d;
  },
});
new Ctl().addTo(map);

function form() {
  render($("umbox"), html`<b>${t("um_title")}</b>
    <div class="row"><label for="um_name">${t("um_name")}</label><input id="um_name" type="text" maxlength="60" placeholder="${t("um_name_ph")}"></div>
    <div class="row"><label for="um_url">URL</label><input id="um_url" type="text" maxlength="500" placeholder="https://…/{z}/{x}/{y}.png  |  WMS: https://…/wms"></div>
    <div class="row" id="um_wmsrow" hidden><label for="um_layers">WMS layers</label><input id="um_layers" type="text" maxlength="200" placeholder="layer1,layer2"></div>
    <div class="row"><label for="um_kind">${t("um_kind")}</label><select id="um_kind">
      <option value="base">${t("um_base")}</option><option value="overlay">${t("um_overlay")}</option></select></div>
    <div class="row" id="um_oprow" hidden><label for="um_op">${t("um_op")}</label><input id="um_op" type="number" min="0.1" max="1" step="0.1" value="1"></div>
    <div class="row"><label for="um_maxz">${t("um_maxz")}</label><input id="um_maxz" type="number" min="1" max="22" step="1" value="19"></div>
    <div class="hint">${t("um_help")}</div>
    <div class="hint">${t("um_examples")} ${EXAMPLES.map(([n], i) => html`<a href="#" data-ex="${i}">${n}</a> `)}</div>
    <div class="row"><button id="um_add" class="small primary">${t("um_add")}</button><button id="um_close" class="small">${t("um_close")}</button></div>
    <div id="um_list"></div>`);
  $("um_url").oninput = () => { const u = $("um_url").value.trim(); $("um_wmsrow").hidden = !u || isXyz(u); };
  $("um_kind").onchange = () => { $("um_oprow").hidden = $("um_kind").value !== "overlay"; };
  $("umbox").querySelectorAll("a[data-ex]").forEach(a => {
    a.onclick = e => {
      e.preventDefault();
      const [n, u, z] = EXAMPLES[+a.dataset.ex];
      $("um_name").value = n; $("um_url").value = u; $("um_maxz").value = z; $("um_kind").value = "base";
      $("um_url").oninput(); $("um_kind").onchange();
    };
  });
  $("um_add").onclick = addFromForm;
  $("um_close").onclick = () => { $("umbox").hidden = true; };
  list();
}

function list() {
  if (!$("um_list")) return;
  render($("um_list"), html`${maps.map((m, i) => html`<div class="row"><span title="${m.def.url}">🌐 <b>${m.def.name}</b>
    <span class="hint">${m.def.kind === "base" ? t("um_base_s") : t("um_overlay_s")}</span></span>
    <button class="small" data-del="${i}" title="${t("um_remove")}">✕</button></div>`)}`);
  $("um_list").querySelectorAll("button[data-del]").forEach(b => { b.onclick = () => remove(+b.dataset.del); });
}

function addFromForm() {
  const d = { name: $("um_name").value.trim(), url: $("um_url").value.trim(), layers: $("um_layers").value.trim(),
    kind: $("um_kind").value, op: $("um_op").value, maxz: $("um_maxz").value };
  if (!/^https?:\/\/\S+$/i.test(d.url)) return status(t("um_badurl"), "err");
  const xyz = isXyz(d.url);
  if (!xyz && !d.layers) return status(t("um_nolayers"), "err");
  if (!xyz && /[?&]request=getcapabilities/i.test(d.url)) d.url = d.url.split("?")[0];
  d.name = d.name || (xyz ? d.url.replace(/^https?:\/\//i, "").split("/")[0] : d.layers);
  add(d, true);
  keep();
  $("um_name").value = ""; $("um_url").value = ""; $("um_layers").value = ""; $("um_wmsrow").hidden = true;
  list();
  status(t("um_added").replace("{name}", d.name), "ok");
}

$("umbtn").title = t("um_tip");
$("umbtn").onclick = e => {
  e.preventDefault();
  const box = $("umbox");
  if (box.hidden) { form(); box.hidden = false; $("um_url").focus(); } else box.hidden = true;
};
onLang(() => { $("umbtn").title = t("um_tip"); if (!$("umbox").hidden) form(); });
