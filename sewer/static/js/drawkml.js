// The layout's drawing on the map: the roads, the project boundary, the wards with their population, the spot levels,
// the STP and other named points - read from a KML (each one editable), drawn new, changed, deleted - and the KML the layout is
// made from. A KML opened and not changed goes to the layout as it is (the same layout as before); once changed, the
// drawing is written as a KML of its own (names and ExtendedData kept).
/* global L */
import { draw, stop } from "./drawhelp.js";
import { esc, html, render } from "./html.js";
import { isEn, onLang, t } from "./i18n.js";
import { kmlGroup as group, map } from "./map.js";

// the spot levels' values only near (zoom >= LABEL_ZOOM): a survey drawing's thousands of labels hid the network; the
// dots stay, a value on its tooltip / form
const LABEL_ZOOM = 17;
function labelsByZoom() { map.getContainer().classList.toggle("spotnolabel", map.getZoom() < LABEL_ZOOM); }
map.on("zoomend", labelsByZoom);
labelsByZoom();

const $ = id => document.getElementById(id);
const BOUNDARY = /boundary|सीमा/i;
const POP_KEYS = ["population", "pop", "w_pop", "total_pop", "tot_pop", "jansankhya", "जनसंख्या"];
const GL_KEYS = ["gl", "level", "ground level", "rl"];
const KINDS = {
  road: { shape: "line", color: "#e53935" },
  boundary: { shape: "polygon", color: "#f9a825" },
  ward: { shape: "polygon", color: "#8d6e63" },
  spot: { shape: "point", color: "#6d4c41" },
  stp: { shape: "point", color: "#2e7d32" },
  point: { shape: "point", color: "#455a64" },
};
let original = "", dirty = false, selected = null;

// the first number of a text ("GL 81.21", "12,345 persons") - as geo.number
const num1 = v => { const m = /-?\d[\d,]*\.?\d*/.exec(String(v ?? "")); return m ? parseFloat(m[0].replace(/,/g, "")) : null; };
const dataOf = (d, keys) => { const low = {}; for (const [k, v] of Object.entries(d || {})) low[k.toLowerCase()] = v; return keys.map(k => low[k]).find(v => v !== undefined && v !== ""); };

function icon(kind, p) {
  if (kind === "spot") return L.divIcon({ className: "spoticon", html: `<span></span><b>${esc(p.gl ?? "?")}</b>`, iconSize: [10, 10], iconAnchor: [5, 5] });
  return L.divIcon({ className: "tmark", iconSize: [18, 18], html: `<span style="background:${KINDS[kind].color}">${kind === "point" ? "•" : "S"}</span>` });
}

function style(kind) {
  const c = KINDS[kind].color;
  return kind === "road" ? { color: c, weight: 3 } : kind === "boundary" ? { color: c, weight: 3, dashArray: "8 6", fill: false }
    : { color: c, weight: 2, fillOpacity: 0.08 };
}

function shape(kind, ll, p) {
  if (KINDS[kind].shape === "point") return L.marker(ll, { icon: icon(kind, p), draggable: true });
  return KINDS[kind].shape === "polygon" ? L.polygon(ll, style(kind)) : L.polyline(ll, style(kind));
}

function tip(l) {
  const p = l.props;
  if (l.kind === "spot") return esc(`GL ${p.gl ?? "?"}`);
  if (l.kind === "ward" || l.kind === "boundary") return esc(`${p.name || ""}${p.population ? ": " + p.population : ""}`);
  return esc(p.name || "");
}

function add(kind, ll, props) {
  const l = shape(kind, ll, props);
  l.kind = kind;
  l.props = props;
  l.bindTooltip(() => tip(l), { sticky: KINDS[kind].shape !== "point" });
  l.on("click", e => { L.DomEvent.stopPropagation(e); select(l); });
  if (KINDS[kind].shape === "point") l.on("dragend", touched);
  l.addTo(group);
  return l;
}

function touched() { dirty = true; counts(); }

// ---- a KML read into the drawing (the browser reads it - no server call)
export function load(text) {
  stop();
  group.clearLayers();
  selected = null;
  form();
  original = text || "";
  dirty = false;
  if (!original) { counts(); return { roads: 0, polygons: 0, points: 0 }; }
  const doc = new DOMParser().parseFromString(original, "application/xml");
  if (doc.querySelector("parsererror")) throw new Error("KML पढ़ा नहीं जा सका / the KML could not be read");
  const coords = el => (el.textContent || "").trim().split(/\s+/).map(s => s.split(",").map(Number))
    .filter(c => c.length >= 2 && isFinite(c[0]) && isFinite(c[1]));
  const ll = cs => cs.map(c => [c[1], c[0]]);
  doc.querySelectorAll("Placemark").forEach(pm => {
    const name = ((pm.querySelector(":scope > name") || {}).textContent || "").trim();
    const folder = (pm.closest("Folder") && (pm.closest("Folder").querySelector(":scope > name") || {}).textContent) || "";
    const data = {};
    pm.querySelectorAll("ExtendedData Data").forEach(d => { data[d.getAttribute("name")] = (d.querySelector("value") || {}).textContent || ""; });
    pm.querySelectorAll("ExtendedData SimpleData").forEach(d => { data[d.getAttribute("name")] = d.textContent || ""; });
    pm.querySelectorAll("LineString > coordinates").forEach(c => add("road", ll(coords(c)), { name, data }));
    pm.querySelectorAll("Polygon").forEach(pg => {
      const c = pg.querySelector("outerBoundaryIs coordinates");
      if (!c) return;
      const isB = BOUNDARY.test(`${folder} ${name}`);
      add(isB ? "boundary" : "ward", ll(coords(c)), { name, data, population: dataOf(data, POP_KEYS) ?? "", folder });
    });
    pm.querySelectorAll("Point > coordinates").forEach(c => {
      const p = coords(c)[0];
      if (!p) return;
      // as the layout reads a point (kml_layout.spots_of): its data's GL, else the first number of its name, else its Z
      const gl = num1(dataOf(data, GL_KEYS)) ?? num1(name) ?? (p.length > 2 && Math.abs(p[2]) > 0.001 ? p[2] : null);
      const spot = gl != null && !/\bOHT\b|\bESR\b|टंकी/i.test(`${folder} ${name}`);
      const stp = !spot && /stp|outfall|outlet|sps|ips|pump/i.test(name);
      add(spot ? "spot" : stp ? "stp" : "point", [p[1], p[0]],
        spot ? { name, data, gl: String(gl), z: p[2], folder } : { name, data, folder, z: p[2] });
    });
  });
  const b = group.getBounds();
  if (b.isValid()) map.fitBounds(b.pad(0.05));
  counts();
  const n = { roads: 0, polygons: 0, points: 0 };
  group.eachLayer(l => { n[l.kind === "road" ? "roads" : KINDS[l.kind].shape === "polygon" ? "polygons" : "points"]++; });
  return n;
}

export function clear() { stop(); group.clearLayers(); original = ""; dirty = false; selected = null; form(); counts(); }

export const hasRoads = () => group.getLayers().some(l => l.kind === "road");

// ---- the KML of the drawing: the original when nothing changed, else written from the features
const x = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&apos;" }[c]));
const cs = (ll, z) => ll.map(p => `${(+p.lng).toFixed(7)},${(+p.lat).toFixed(7)},${z ?? 0}`).join(" ");

export function text() {
  if (!dirty) return original;
  const pm = l => {
    const p = l.props, data = Object.assign({}, p.data || {});
    if (l.kind === "ward" || l.kind === "boundary") {
      const k = Object.keys(data).find(k => POP_KEYS.includes(k.toLowerCase())) || "population";
      if (String(p.population ?? "").trim() !== "") data[k] = p.population; else delete data[k];
    }
    if (l.kind === "spot") { const k = Object.keys(data).find(k => GL_KEYS.includes(k.toLowerCase())) || "gl"; data[k] = p.gl; }
    const ed = Object.keys(data).length ? `<ExtendedData>${Object.entries(data).map(([k, v]) => `<Data name="${x(k)}"><value>${x(v)}</value></Data>`).join("")}</ExtendedData>` : "";
    let name = p.name || "";
    if (l.kind === "boundary" && !BOUNDARY.test(name)) name = name ? `${name} (Project boundary)` : "Project boundary";
    if (l.kind === "spot" && !name) name = String(p.gl);
    let g;
    if (l.kind === "road") g = `<LineString><coordinates>${cs(l.getLatLngs())}</coordinates></LineString>`;
    else if (KINDS[l.kind].shape === "polygon") {
      const r = l.getLatLngs()[0];
      g = `<Polygon><outerBoundaryIs><LinearRing><coordinates>${cs(r.concat([r[0]]))}</coordinates></LinearRing></outerBoundaryIs></Polygon>`;
    } else g = `<Point><coordinates>${cs([l.getLatLng()], l.props.z)}</coordinates></Point>`;
    return `<Placemark><name>${x(name)}</name>${ed}${g}</Placemark>`;
  };
  const items = [];
  group.eachLayer(l => items.push(pm(l)));
  return `<?xml version="1.0" encoding="UTF-8"?>\n<kml xmlns="http://www.opengis.net/kml/2.2"><Document><name>PravaahForge drawing</name>\n${items.join("\n")}\n</Document></kml>\n`;
}

// ---- drawing new features, the selected one's form
function counts() {
  const c = {};
  group.eachLayer(l => { c[l.kind] = (c[l.kind] || 0) + 1; });
  render($("drawinfo"), html`${Object.keys(KINDS).filter(k => c[k]).map(k => html`<span class="leg">${t("dk_" + k)}: ${c[k]}</span>`)}
    ${dirty ? html`<span class="leg bad">${t("dk_changed")}</span>` : ""}`);
  if ($("dkget")) $("dkget").disabled = !group.getLayers().length;
}

// ---- the drawing downloaded as a KML file (the opened KML as it is while unchanged)
if ($("dkget")) $("dkget").onclick = () => {
  if (!group.getLayers().length) return;
  stop();
  if (selected && selected.editing && selected.editing.enabled && selected.editing.enabled()) { selected.editing.disable(); touched(); }
  const name = ($("pname").value.trim() || "project").replace(/[\\/:*?"<>|]+/g, "_");
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([text()], { type: "application/vnd.google-earth.kml+xml" }));
  a.download = `${name}_drawing.kml`;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
};

function select(l) {
  if (selected && selected !== l && selected.editing && selected.editing.enabled && selected.editing.enabled()) { selected.editing.disable(); touched(); }
  selected = l;
  form();
}

function form() {
  const l = selected;
  if (!l || !group.hasLayer(l)) { render($("drawform"), ""); return; }
  const fields = l.kind === "spot" ? [["gl", "GL m", "number"]] : l.kind === "ward" || l.kind === "boundary"
    ? [["name", t("tf_name"), "text"], ["population", t("tf_population"), "number"]] : [["name", t("tf_name"), "text"]];
  render($("drawform"), html`<div class="toolform"><b>${t("dk_" + l.kind)}</b>
    ${fields.map(([f, lab, type]) => html`<div class="row"><label>${lab}</label><input data-f="${f}" type="${type}" value="${l.props[f] ?? ""}"${type === "number" ? html` step="any"` : ""}></div>`)}
    ${l.kind === "ward" || l.kind === "boundary" ? html`<div class="row"><label><input type="checkbox" id="dkb"${l.kind === "boundary" ? html` checked` : ""}> ${t("dk_isb")}</label></div>` : ""}
    <div class="row">${KINDS[l.kind].shape !== "point" ? html`<button class="small" id="dkedit">${t("tfedit")}</button>` : ""}
      <button class="small" id="dkdel">✕ ${t("tfdel")}</button><button class="small" id="dkdone">${t("tfdone")}</button></div></div>`);
  $("drawform").querySelectorAll("[data-f]").forEach(inp => {
    inp.onchange = () => {
      l.props[inp.dataset.f] = inp.value.trim();
      if (l.kind === "spot") l.setIcon(icon("spot", l.props));
      touched();
    };
  });
  if ($("dkb")) $("dkb").onchange = () => { l.kind = $("dkb").checked ? "boundary" : "ward"; l.setStyle(style(l.kind)); touched(); form(); };
  if ($("dkedit")) $("dkedit").onclick = () => {
    if (l.editing.enabled()) { l.editing.disable(); touched(); $("dkedit").textContent = t("tfedit"); }
    else { l.editing.enable(); $("dkedit").textContent = t("tfeditdone"); }
  };
  $("dkdel").onclick = () => { group.removeLayer(l); selected = null; form(); touched(); };
  $("dkdone").onclick = () => { if (l.editing && l.editing.enabled && l.editing.enabled()) { l.editing.disable(); touched(); } selected = null; form(); };
}

function startDraw(kind) {
  const k = KINDS[kind];
  if (!map.hasLayer(group)) group.addTo(map);              // the drawing shown again (a design hides it)
  render($("drawhint"), html`${t("drawhint_" + k.shape)}`);
  draw(k.shape, { color: k.color, icon: icon(kind, { gl: "?" }) }, ll => {
    render($("drawhint"), "");
    const n = group.getLayers().filter(l => l.kind === kind).length + 1;
    const props = kind === "road" ? { name: `Road ${n}`, data: {} } : kind === "boundary" ? { name: "Project boundary", data: {}, population: "" }
      : kind === "ward" ? { name: `Ward ${n}`, data: {}, population: "" } : kind === "spot" ? { name: "", data: {}, gl: "" }
        : kind === "stp" ? { name: "STP", data: {} } : { name: `Point ${n}`, data: {} };
    const l = add(kind, ll, props);
    touched();
    select(l);
  }, () => render($("drawhint"), ""));
}

document.querySelectorAll("[data-dk]").forEach(b => { b.onclick = () => startDraw(b.dataset.dk); });
void isEn;

// the layout was made from the drawing: it is the drawing's KML now (not "changed" any more)
export function saved() {
  original = text();
  dirty = false;
  counts();
}

onLang(() => { if (group.getLayers().length) counts(); });     // a language switch: the counts again
