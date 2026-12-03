// Find on the map (as the old app): a box at the map's top left - the name (or a part) of a manhole, sewer or a
// feature drawn / read from the KML; the best matches listed, Enter / click goes there (yellow mark). Ctrl+F with the
// mouse over the map puts the cursor in it. Other modules add what they have with findSource(fn -> [{name, kind,
// ll | pts}]). The sewer program's own copy (no code shared with water). Everything shown goes through html`` (escaped).
/* global L */
import { html, render } from "./html.js";
import { onLang, t } from "./i18n.js";
import { geom, kmlGroup, map } from "./map.js";

const $ = id => document.getElementById(id);
const sources = [() => [
  ...Object.entries(geom.nodes).map(([name, ll]) => ({ name, kind: "manhole", ll })),
  ...Object.entries(geom.pipes).filter(([, p]) => p && p.length).map(([name, pts]) => ({ name, kind: "sewer", pts })),
], () => kmlGroup.getLayers().filter(l => l.props && l.props.name).map(l => {
  const k = t("dk_" + l.kind), kind = l.kind && !k.startsWith("dk_") ? k : (l.kind || "KML");
  if (l.getLatLng) return { name: l.props.name, kind, ll: l.getLatLng() };
  const ll = l.getLatLngs(), ring = Array.isArray(ll[0]) ? ll[0] : ll;
  return { name: l.props.name, kind, pts: Array.isArray(ll[0]) ? ring.concat([ring[0]]) : ring };
})];
export function findSource(fn) { sources.push(fn); }

const findLayer = L.layerGroup().addTo(map);

function items() {
  const out = [], seen = new Set();
  for (const fn of sources) {
    let list = [];
    try { list = fn() || []; } catch (e) { list = []; }
    for (const it of list) {
      const key = it.kind + "\u0000" + it.name;
      if (!it.name || seen.has(key) || !(it.ll || (it.pts && it.pts.length))) continue;
      seen.add(key);
      out.push(it);
    }
  }
  return out;
}

function show(it) {
  findLayer.clearLayers();
  let at = it.ll;
  if (it.pts && it.pts.length > 1) {
    const ln = L.polyline(it.pts, { color: "#ffd600", weight: 10, opacity: 0.8, interactive: false }).addTo(findLayer);
    map.fitBounds(ln.getBounds(), { maxZoom: 19, padding: [80, 80] });
    at = at || it.pts[Math.floor(it.pts.length / 2)];
  } else {
    at = at || it.pts[0];
    map.setView(at, Math.max(map.getZoom(), 19));
    L.circleMarker(at, { radius: 16, color: "#ffd600", weight: 5, fill: false, interactive: false }).addTo(findLayer);
  }
  const p = L.popup({ autoPan: false, offset: [0, -8] }).setLatLng(at);
  const box = document.createElement("div");
  render(box, html`<b>${it.name}</b> <span class="hint">${it.kind}</span>`);
  p.setContent(box).openOn(map);
}

const Find = L.Control.extend({
  options: { position: "topleft" },
  onAdd() {
    const d = L.DomUtil.create("div", "leaflet-bar findbox");
    render(d, html`<input type="text" id="findq" autocomplete="off"><div id="findres"></div>`);
    L.DomEvent.disableClickPropagation(d);
    L.DomEvent.disableScrollPropagation(d);
    return d;
  },
});
new Find().addTo(map);

let hits = [], cur = 0, overMap = false;
const q = $("findq"), box = $("findres");
function texts() { q.placeholder = t("find_ph"); q.title = t("find_tip"); }
texts();
onLang(() => { texts(); draw(); });

function draw() {
  render(box, html`${hits.map((h, i) => html`<div data-i="${i}" class="${i === cur ? "on" : ""}"><b>${h.name}</b> <span class="hint">${h.kind}</span></div>`)}${q.value.trim() && !hits.length ? html`<div class="hint">${t("find_none")}</div>` : ""}`);
}

q.addEventListener("input", () => {
  const s = q.value.trim().toLowerCase();
  cur = 0;
  if (!s) { hits = []; draw(); return; }
  const rank = h => { const n = String(h.name).toLowerCase(); return n === s ? 0 : n.startsWith(s) ? 1 : n.includes(s) ? 2 : 9; };
  hits = items().map(h => [rank(h), h]).filter(x => x[0] < 9)
    .sort((a, b) => a[0] - b[0] || String(a[1].name).length - String(b[1].name).length
      || String(a[1].name).localeCompare(String(b[1].name), undefined, { numeric: true }))
    .slice(0, 15).map(x => x[1]);
  draw();
});
const go = i => { if (!hits[i]) return; show(hits[i]); render(box, ""); };
q.addEventListener("keydown", e => {
  if (e.key === "ArrowDown" || e.key === "ArrowUp") {
    e.preventDefault();
    cur = (cur + (e.key === "ArrowDown" ? 1 : hits.length - 1)) % Math.max(hits.length, 1);
    draw();
  } else if (e.key === "Enter") { e.preventDefault(); go(cur); }
  else if (e.key === "Escape") { q.value = ""; hits = []; draw(); findLayer.clearLayers(); q.blur(); }
});
box.addEventListener("click", e => { const r = e.target.closest("[data-i]"); if (r) go(+r.dataset.i); });
const c = map.getContainer();
c.addEventListener("mouseenter", () => { overMap = true; });
c.addEventListener("mouseleave", () => { overMap = false; });
document.addEventListener("keydown", e => {
  if ((e.ctrlKey || e.metaKey) && (e.key || "").toLowerCase() === "f" && overMap) { e.preventDefault(); q.focus(); q.select(); }
}, true);
