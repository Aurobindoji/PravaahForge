// The server's calls. Every POST carries this run's token (written into the page by the server).
import { t } from "./i18n.js";

const TOKEN = (document.querySelector('meta[name="app-token"]') || {}).content || "";

export async function get(path, params) {
  const q = params ? "?" + new URLSearchParams(params).toString() : "";
  const r = await fetch(path + q);
  return r.json();
}

export async function post(path, body) {
  busyOn();
  try {
    const r = await fetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-App-Token": TOKEN },
      body: JSON.stringify(body || {}),
    });
    return await r.json();
  } finally { busyOff(); }
}

// ---- long work (as the old app): a call taking more than BUSY_MS covers the left panel (the seconds counted; the
// map stays free) and closing the window asks first; several calls at once share the cover
const BUSY_MS = 700;
let busyN = 0, busyT0 = 0, busyWait = null, busyTick = null;
const stay = e => { e.preventDefault(); e.returnValue = ""; };
function cover() {
  let c = document.getElementById("busy");
  if (!c) {
    c = document.createElement("div");
    c.id = "busy";
    c.hidden = true;
    const spin = document.createElement("span"), text = document.createElement("span");
    spin.className = "spin";
    text.className = "bt";
    c.append(spin, text);
    document.body.append(c);
  }
  const r = document.getElementById("side").getBoundingClientRect();
  Object.assign(c.style, { left: r.left + "px", top: r.top + "px", width: r.width + "px", height: r.height + "px" });
  return c;
}
function busyText() { cover().querySelector(".bt").textContent = `${t("busy")} … ${Math.round((Date.now() - busyT0) / 1000)} s`; }
function busyOn() {
  if (busyN++ > 0) return;
  busyT0 = Date.now();
  busyWait = setTimeout(() => {
    busyWait = null;
    busyText();
    cover().hidden = false;
    addEventListener("beforeunload", stay);
    busyTick = setInterval(busyText, 1000);
  }, BUSY_MS);
}
function busyOff() {
  if (--busyN > 0) return;
  busyN = 0;
  clearTimeout(busyWait);
  clearInterval(busyTick);
  busyWait = busyTick = null;
  const c = document.getElementById("busy");
  if (c) c.hidden = true;
  removeEventListener("beforeunload", stay);
}

// A KML / KMZ file picked on the page -> the KML's text (a KMZ is unpacked by the server).
export async function kmlText(f) {
  if (!/\.kmz$/i.test(f.name)) return f.text();
  const b = new Uint8Array(await f.arrayBuffer());
  let s = "";
  for (let i = 0; i < b.length; i += 0x8000) s += String.fromCharCode.apply(null, b.subarray(i, i + 0x8000));
  const r = await post("/api/kmz", { b64: btoa(s) });
  if (!r.ok) throw new Error(r.log);
  return r.kml;
}
