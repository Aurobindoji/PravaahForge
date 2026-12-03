// Small parts of the page the old app had (its second old-vs-new list, 9-12): the junction names on the map (zoom 17+,
// the GL too from 18), the left panel's width dragged at its edge, and the sewer program opened from here. The long
// work's cover is in api.js. The water program's own copy. Everything shown goes through html`` / esc / textContent.
/* global L */
import { esc, html, render } from "./html.js";
import { isEn, onLang, t } from "./i18n.js";
import { geom, geomGl, map } from "./map.js";

const $ = id => document.getElementById(id);
const PROG = "water", OTHER = "sewer";
const keep = (k, v) => { try { localStorage.setItem(`reborn.${PROG}.${k}`, v); } catch (e) { /* not kept */ } };
const kept = k => { try { return localStorage.getItem(`reborn.${PROG}.${k}`); } catch (e) { return null; } };

// ---- 9. the names on the map: the junctions in sight (at most 1500), from zoom 17; their GL too from zoom 18
const MAX_LABELS = 1500;
let labelsOn = kept("labels") !== "0";
const labelLayer = L.layerGroup().addTo(map);
function drawLabels() {
  labelLayer.clearLayers();
  const z = map.getZoom();
  if (!labelsOn || z < 17) return;
  const b = map.getBounds().pad(0.1);
  let n = 0;
  for (const [name, ll] of Object.entries(geom.nodes)) {
    if (!ll || !b.contains(ll)) continue;
    if (++n > MAX_LABELS) break;
    const gl = geomGl[name];
    const text = z >= 18 && gl != null ? `${name} (${Number(gl).toFixed(2)})` : name;
    L.marker(ll, { interactive: false, keyboard: false,
      icon: L.divIcon({ className: "nodelabel", html: esc(text), iconSize: null, iconAnchor: [-5, 7] }) }).addTo(labelLayer);
  }
}
let labelTimer = null;
const labelsSoon = () => { clearTimeout(labelTimer); labelTimer = setTimeout(drawLabels, 150); };
map.on("moveend zoomend", labelsSoon);
document.addEventListener("geom-changed", labelsSoon);

const LabelCtl = L.Control.extend({
  options: { position: "topleft" },
  onAdd() {
    const d = L.DomUtil.create("div", "leaflet-bar labelctl");
    render(d, html`<label><input type="checkbox" id="maplabels"${labelsOn ? html` checked` : ""}> <span id="maplabelst"></span></label>`);
    L.DomEvent.disableClickPropagation(d);
    return d;
  },
});
new LabelCtl().addTo(map);
function labelTexts() { $("maplabelst").textContent = t("maplabels"); $("maplabels").parentElement.title = t("maplabelstip"); }
labelTexts();
$("maplabels").onchange = () => { labelsOn = $("maplabels").checked; keep("labels", labelsOn ? "1" : "0"); drawLabels(); };

// ---- 10. the left panel's width: drag its right edge (double-click: back to the usual width); kept in this browser
const side = $("side"), bar = document.createElement("div");
bar.id = "splitter";
side.after(bar);
const W0 = 340, wMax = () => Math.max(300, innerWidth - 320);
function setWidth(w, save) {
  w = Math.round(Math.min(wMax(), Math.max(280, w)));
  side.style.width = w + "px";
  map.invalidateSize();
  if (save) keep("sidew", String(w));
}
const w0 = Number(kept("sidew"));
if (w0) setWidth(w0, false);
bar.addEventListener("pointerdown", e => {
  e.preventDefault();
  bar.setPointerCapture(e.pointerId);
  bar.classList.add("on");
  const x0 = e.clientX, start = side.getBoundingClientRect().width;
  const move = ev => setWidth(start + ev.clientX - x0, false);
  const up = ev => {
    bar.releasePointerCapture(ev.pointerId);
    bar.classList.remove("on");
    bar.removeEventListener("pointermove", move);
    bar.removeEventListener("pointerup", up);
    setWidth(side.getBoundingClientRect().width, true);
  };
  bar.addEventListener("pointermove", move);
  bar.addEventListener("pointerup", up);
});
bar.addEventListener("dblclick", () => setWidth(W0, true));

// ---- 11. the sewer program, in a window of its own: the start page's server starts it (once) and tells its address;
// one open already is brought forward (the desktop app's window.open). Without the start page: told.
const LAUNCHER = "http://127.0.0.1:8774";
function otherTexts() { $("otherapp").textContent = "↗ " + t("otherapp"); $("otherapp").title = t("otherapptip"); }
otherTexts();
$("otherapp").onclick = async () => {
  $("otherapp").disabled = true;
  try {
    const r = await fetch(`${LAUNCHER}/api/open?module=${OTHER}`).then(x => x.json()).catch(() => null);
    if (!r || !r.ok || !/^http:\/\/127\.0\.0\.1:\d+\/$/.test(String(r.url || ""))) {
      alert(t("otherfail") + (r && r.log ? `\n${r.log}` : ""));
      return;
    }
    window.open(`${r.url}?lang=${isEn() ? "en" : "hi"}`, `${OTHER}_network_design`);
  } finally { $("otherapp").disabled = false; }
};

onLang(() => { labelTexts(); otherTexts(); });
