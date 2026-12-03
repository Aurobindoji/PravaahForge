// The map: background layers, the KML drawing (roads, boundary, wards, points) and the layout (manholes, sewers).
/* global L */
import { esc } from "./html.js";

export const map = L.map("map", { zoomControl: true }).setView([25.33, 82.99], 14);

export const bases = {
  "OpenStreetMap": L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png",
    { maxZoom: 19, attribution: "© OpenStreetMap contributors" }),
  "Satellite (Google)": L.tileLayer("https://mt1.google.com/vt/lyrs=y&x={x}&y={y}&z={z}",
    { maxZoom: 21, attribution: "Map data © Google" }),
};
bases["OpenStreetMap"].addTo(map);

const drawing = L.featureGroup().addTo(map);
export const kmlGroup = drawing;
// the map's click taken by a placement (an OHT: taker(latlng)) or a shape being drawn - then the network's junctions and
// pipes do not open their forms (a dense network: nearly every click is on one)
export const mapMode = { taker: null, drawing: false };
const network = L.layerGroup().addTo(map);
export const layers = L.control.layers(bases, { "KML": drawing, "Layout": network }).addTo(map);

// the KML's features as the browser reads them (no server call): counts back
export function showKml(text) {
  drawing.clearLayers();
  const doc = new DOMParser().parseFromString(text, "application/xml");
  if (doc.querySelector("parsererror")) throw new Error("KML पढ़ा नहीं जा सका / the KML could not be read");
  const coords = el => (el.textContent || "").trim().split(/\s+/).map(s => s.split(",").map(Number))
    .filter(c => c.length >= 2 && isFinite(c[0]) && isFinite(c[1])).map(c => [c[1], c[0]]);
  const n = { roads: 0, polygons: 0, points: 0 };
  doc.querySelectorAll("Placemark").forEach(pm => {
    const name = (pm.querySelector("name") || {}).textContent || "";
    pm.querySelectorAll("LineString > coordinates").forEach(c => {
      L.polyline(coords(c), { color: "#e53935", weight: 3 }).bindTooltip(esc(name), { sticky: true }).addTo(drawing); n.roads++;
    });
    pm.querySelectorAll("Polygon outerBoundaryIs coordinates, Polygon > outerBoundaryIs coordinates").forEach(c => {
      L.polygon(coords(c), { color: "#fbc02d", weight: 2, fillOpacity: 0.05 }).bindTooltip(esc(name), { sticky: true }).addTo(drawing); n.polygons++;
    });
    pm.querySelectorAll("Point > coordinates").forEach(c => {
      const p = coords(c)[0];
      if (p) { L.circleMarker(p, { radius: 4, color: "#6d4c41" }).bindTooltip(esc(name)).addTo(drawing); n.points++; }
    });
  });
  const b = L.featureGroup(drawing.getLayers()).getBounds();
  if (b.isValid()) map.fitBounds(b.pad(0.05));
  return n;
}

// the network's pipes and junctions as last drawn: the design / simulation colour them by name
export const geom = { pipes: {}, nodes: {} };
export const geomGl = {};                           // the nodes' GLs (labels.js writes them by the names)
const geomChanged = () => document.dispatchEvent(new CustomEvent("geom-changed"));

export function showLayout(lay) {
  showBase(true);
  network.clearLayers();
  geom.pipes = {};
  geom.nodes = {};
  for (const k of Object.keys(geomGl)) delete geomGl[k];
  if (!lay || !lay.network) { geomChanged(); return; }
  for (const n of lay.network.nodes) { if (n.latlng) geom.nodes[n.name] = n.latlng; geomGl[n.name] = n.gl; }
  for (const c of lay.network.conduits) {
    geom.pipes[c.name] = c.latlngs.length > 1 ? c.latlngs : [geom.nodes[c.from], geom.nodes[c.to]].filter(Boolean);
    if (c.latlngs.length > 1) {
      L.polyline(c.latlngs, { color: "#1565c0", weight: 2 })
        .bindTooltip(`${esc(c.name)}: ${esc(c.from)} → ${esc(c.to)}, ${c.length_m.toFixed(1)} m`, { sticky: true })
        .addTo(network);
    }
  }
  for (const n of lay.network.nodes) {
    if (!n.latlng) continue;
    L.circleMarker(n.latlng, n.gl == null ? { radius: 4, color: "#c62828", fillOpacity: 1 } : { radius: 3, color: "#0d47a1", fillOpacity: 1 })
      .bindTooltip(`${esc(n.name)}${n.gl == null ? " - GL ?" : ", GL " + n.gl.toFixed(2)}`)
      .on("click", e => {                                    // its GL given in a popup (main.js), unless placing / drawing
        if (layoutNodeFn && !mapMode.taker && !mapMode.drawing) { L.DomEvent.stopPropagation(e); layoutNodeFn(n, e.latlng); }
      })
      .addTo(network);
  }
  geomChanged();
}

// what a click on a layout's junction does (main.js: its GL)
let layoutNodeFn = null;
export function onLayoutNode(fn) { layoutNodeFn = fn; }

// a DXF network being corrected: drawn on a canvas (thousands of manholes), a click on a manhole -> onNode(name)
const netLayer = L.layerGroup().addTo(map);
const canvas = L.canvas({ padding: 0.3, tolerance: 6 });     // a click within 6 px of a pipe / junction counts
const issueLayer = L.layerGroup().addTo(map);
layers.addOverlay(netLayer, "DXF network");

export function showNet(d, onNode, fit, onPipe) {
  if (fit) showBase(true);
  netLayer.clearLayers();
  issueLayer.clearLayers();
  network.clearLayers();
  drawing.clearLayers();
  geom.pipes = {};
  geom.nodes = {};
  for (const k of Object.keys(geomGl)) delete geomGl[k];
  for (const [name, n] of Object.entries(d.nodes || {})) { if (n.latlng) geom.nodes[name] = n.latlng; geomGl[name] = n.gl; }
  geomChanged();
  for (const c of d.conduits || []) {
    geom.pipes[c.label] = c.pts;
    if (c.pts.length > 1) {
      L.polyline(c.pts, { renderer: canvas, color: c.nc ? "#9e9e9e" : c.aj ? "#8e24aa" : "#1565c0", weight: c.nc ? 2 : 2.5,
        dashArray: c.nc ? "4 4" : null })
        .bindTooltip(`${esc(c.label)}: ${esc(c.from)} → ${esc(c.to)}, ${c.len} m`, { sticky: true })
        .on("click", e => {
          L.DomEvent.stopPropagation(e);
          if (mapMode.taker) mapMode.taker(e.latlng);
          else if (!mapMode.drawing && onPipe) onPipe(c, e.latlng);
        })
        .addTo(netLayer);
    }
  }
  for (const [name, n] of Object.entries(d.nodes || {})) {
    if (!n.latlng) continue;
    L.circleMarker(n.latlng, { renderer: canvas, radius: n.out ? 6 : 3, color: n.out ? "#2e7d32" : (n.gl == null ? "#c62828" : "#0d47a1"),
      fillOpacity: 1 })
      .bindTooltip(`${esc(name)}${n.gl == null ? " - GL ?" : ", GL " + Number(n.gl).toFixed(2)}${n.out ? " (outfall)" : ""}`)
      .on("click", e => {
        L.DomEvent.stopPropagation(e);
        if (mapMode.taker) mapMode.taker(e.latlng);
        else if (!mapMode.drawing && onNode) onNode(name, n);
      })
      .addTo(netLayer);
  }
  for (const i of d.issues || []) {
    if (i[3] == null || (i[6] && !d.showRev)) continue;      // no place / checked (shown grey when asked for)
    L.circleMarker([i[3], i[4]], { renderer: canvas, radius: 8, color: i[6] ? "#9e9e9e" : "#ef6c00", fill: false, weight: 2,
      dashArray: i[6] ? "3 3" : null })
      .bindTooltip(`${i[6] ? "✓ " : ""}${esc(i[1])}: ${esc(i[2])}`).addTo(issueLayer);
  }
  if (fit) {
    const pts = Object.values(d.nodes || {}).filter(n => n.latlng).map(n => n.latlng);
    if (pts.length) map.fitBounds(L.latLngBounds(pts).pad(0.05));
  }
}

export function goTo(latlng) {
  map.setView(latlng, Math.max(map.getZoom(), 18));
}

// the layout / DXF network and the KML drawing shown or not (hidden under the zoning / design colours; the layers' box
// shows them again)
export function showBase(on) {
  for (const l of [network, netLayer, drawing]) {
    if (on) l.addTo(map);
    else map.removeLayer(l);
  }
}
