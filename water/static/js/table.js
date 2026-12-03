// The design's data table (as the old app's pipe / junction tables): a panel under the map with the pipes and the
// junctions of the last design - sort by a column, find by name, failing rows only, a click on a row shows it on the
// map, the editable cells (a pipe's size, a junction's GL / population) changed in place (yellow = changed, kept with
// the project as the design's edits: tools.js), the design run again with them, and the rows shown as CSV.
// Only the rows in sight are in the table (a big network stays quick). Everything shown goes through html`` (escaped).
/* global L */
import { html, render } from "./html.js";
import { onLang, t } from "./i18n.js";
import { geom, map } from "./map.js";
import { clearEdits, editsNow, setEdit } from "./tools.js";

const $ = id => document.getElementById(id);
const TBL = { tab: "pipes", sort: null, dir: 1, rows: [], sel: null, RH: 23, resizing: false };
const hiLayer = L.layerGroup().addTo(map);
let design = null;

const num = (x, d) => (x === null || x === undefined || x === "" || Number.isNaN(+x) ? "" : Number(x).toFixed(d));

function tabs() {
  if (!design) return null;
  const sizes = design.sizes || [];
  const ed = editsNow();
  return {
    pipes: { title: t("tb_pipes"), rows: design.pipes || [], ed: ed.pipes, group: "pipes", cols: [
      { k: "label", h: "Pipe", l: 1 }, { k: "from", h: t("tb_from"), l: 1 }, { k: "to", h: t("tb_to"), l: 1 },
      { k: "length", h: "L m", f: x => num(x, 1) },
      { k: "size", h: "Size", l: 1, edit: { field: "size", opts: sizes } },
      { k: "id_mm", h: "ID mm", f: x => num(x, 1) },
      { k: "flow", h: "Q L/s", f: x => num(x == null ? x : Math.abs(x), 2), sv: r => (r.flow == null ? null : Math.abs(r.flow)) },
      { k: "v", h: "v m/s", f: x => num(x, 2) },
      ...((design.stages || []).length ? [{ k: "v_init", h: t("tb_vinit"), f: x => num(x, 2) }] : []),
      { k: "hl_km", h: "m/km", f: x => num(x, 2) },
      { k: "closed", h: t("tb_closed"), l: 1, f: x => (x ? "✔" : "") },
      { k: "oz", h: "OZ", l: 1 }, { k: "dma", h: "DMA", l: 1 }, { k: "checks", h: t("tb_checks"), l: 1 }] },
    junctions: { title: t("tb_junctions"), rows: design.nodes || [], ed: ed.junctions, group: "junctions", cols: [
      { k: "label", h: "Junction", l: 1 },
      { k: "gl", h: "GL m", f: x => num(x, 2), edit: { field: "gl" } },
      { k: "head", h: "HGL m", f: x => num(x, 2) }, { k: "p", h: t("tb_head"), f: x => num(x, 2) },
      { k: "q", h: t("tb_peakq"), f: x => num(x, 3) },
      { k: "pop", h: t("pop"), f: x => num(x, 0), edit: { field: "pop", min: 0 } },
      { k: "oz", h: "OZ", l: 1 }, { k: "dma", h: "DMA", l: 1 }, { k: "checks", h: t("tb_checks"), l: 1 }] },
  };
}

const cellText = (c, r) => { const v = r[c.k]; return c.f ? c.f(v) : Array.isArray(v) ? v.join("; ") : (v ?? ""); };
const editCount = () => { const e = editsNow(); return Object.keys(e.pipes).length + Object.keys(e.junctions).length; };

function note() {
  const n = editCount();
  $("tbledits").textContent = n ? t("tb_nedits").replace("{n}", n) : "";
  if ($("tblnedits")) $("tblnedits").textContent = $("tbledits").textContent;
}

// ---- column widths: all the same by default (the widest header fits); a handle at a header's right edge drags one
// wider / narrower, a double-click fits it to its longest text; kept per tab in this browser
const CTX = document.createElement("canvas").getContext("2d");
const WKEY = "reborn.water.tablewidths";
const FONT_H = '600 12px system-ui, "Segoe UI", "Nirmala UI", sans-serif', FONT = '12px system-ui, "Segoe UI", "Nirmala UI", sans-serif';
function savedW() { try { return JSON.parse(localStorage.getItem(WKEY) || "{}"); } catch (e) { return {}; } }
function defaultW(tb) {
  CTX.font = FONT_H;
  const w = Math.max(84, ...tb.cols.map(c => CTX.measureText(c.h).width + 26));
  return tb.cols.map(() => Math.ceil(w));
}
function widths(tb) {
  const s = savedW()[TBL.tab];
  return Array.isArray(s) && s.length === tb.cols.length ? s : defaultW(tb);
}
function setW(W) {
  const all = savedW();
  if (W) all[TBL.tab] = W; else delete all[TBL.tab];
  try { localStorage.setItem(WKEY, JSON.stringify(all)); } catch (e) { /* not kept */ }
}
// the columns, and an empty last one up to the view's right edge (a narrower column does not pull the table back)
function fit(W) {
  const wrap = $("tblwrap"), sum = W.reduce((a, b) => a + b, 0);
  const cols = $("tblt").querySelectorAll("col");
  W.forEach((x, i) => { if (cols[i]) cols[i].style.width = x + "px"; });
  if (cols[W.length]) cols[W.length].style.width = Math.max(0, wrap.scrollLeft + wrap.clientWidth - sum) + "px";
  $("tblt").style.width = sum + Math.max(0, wrap.scrollLeft + wrap.clientWidth - sum) + "px";
}
function fitCol(i, tb) {
  const c = tb.cols[i];
  CTX.font = FONT;
  let best = "";
  for (const r of tb.rows) { const x = String(cellText(c, r)); if (x.length > best.length) best = x; }
  const body = CTX.measureText(best).width + 22;
  CTX.font = FONT_H;
  const W = widths(tb).slice();
  W[i] = Math.ceil(Math.min(2400, Math.max(CTX.measureText(c.h).width + 26, body, c.edit ? 90 : 40)));
  setW(W);
  fit(W);
}
function resize(ev, i, tb) {
  ev.preventDefault();
  ev.stopPropagation();
  const W = widths(tb).slice(), x0 = ev.clientX, w0 = W[i];
  TBL.resizing = true;
  document.body.style.cursor = "col-resize";
  const move = e => { W[i] = Math.max(40, Math.round(w0 + e.clientX - x0)); fit(W); };
  const up = () => {
    document.removeEventListener("mousemove", move);
    document.removeEventListener("mouseup", up);
    document.body.style.cursor = "";
    setW(W);
    setTimeout(() => { TBL.resizing = false; }, 0);              // the click ending a drag does not sort
  };
  document.addEventListener("mousemove", move);
  document.addEventListener("mouseup", up);
}

// ---- the table
function open(tab) {
  const T = tabs();
  if (!T) return;
  if (tab && T[tab]) TBL.tab = tab;
  $("tbl").hidden = false;
  map.invalidateSize();
  render($("tbltabs"), html`${Object.entries(T).map(([k, x]) =>
    html`<button class="small${k === TBL.tab ? " primary" : ""}" data-tab="${k}">${x.title} (${x.rows.length})</button>`)}`);
  $("tbltabs").querySelectorAll("button").forEach(b => {
    b.onclick = () => { TBL.sort = null; TBL.sel = null; $("tblwrap").scrollLeft = 0; open(b.dataset.tab); };
  });
  build();
}

function close() {
  $("tbl").hidden = true;
  hiLayer.clearLayers();
  map.invalidateSize();
}

function build() {
  const T = tabs();
  if (!T) return;
  const tb = T[TBL.tab], q = $("tblq").value.trim().toLowerCase(), fail = $("tblfail").checked;
  let rows = tb.rows.filter(r => (!fail || (r.checks && r.checks.length)) &&
    (!q || [r.label, r.from, r.to, r.oz, r.dma].some(x => x && String(x).toLowerCase().includes(q))));
  if (TBL.sort) {
    const c = tb.cols.find(x => x.k === TBL.sort);
    const get = (c && c.sv) || (r => { const v = r[TBL.sort]; return Array.isArray(v) ? v.join("; ") : v; });
    rows = rows.slice().sort((a, b) => {
      const x = get(a), y = get(b);
      if (x === null || x === undefined || x === "") return 1;
      if (y === null || y === undefined || y === "") return -1;
      return (typeof x === "number" && typeof y === "number" ? x - y
        : String(x).localeCompare(String(y), undefined, { numeric: true })) * TBL.dir;
    });
  }
  TBL.rows = rows;
  const cnt = {};
  for (const r of tb.rows) for (const c of r.checks || []) cnt[c] = (cnt[c] || 0) + 1;
  render($("tblsum"), html`${rows.length} / ${tb.rows.length} ${t("tb_rows")} &nbsp; ${Object.keys(cnt).length
    ? Object.entries(cnt).map(([k, v], i) => html`${i ? ", " : ""}<span class="bad">${k}: <b>${v}</b></span>`)
    : html`<span class="good">${t("tb_allok")}</span>`}`);
  const W = widths(tb);
  render($("tblt"), html`<colgroup>${W.map(x => html`<col style="width:${x}px">`)}<col></colgroup>
    <thead><tr>${tb.cols.map((c, i) => html`<th data-k="${c.k}" class="${c.l ? "l" : ""}${c.edit ? " edh" : ""}"${c.edit ? html` title="${t("tb_edittip")}"` : ""}>${c.h}${TBL.sort === c.k ? (TBL.dir > 0 ? " ▲" : " ▼") : ""}<span class="rsz" data-i="${i}" title="${t("tb_rsz")}"></span></th>`)}</tr></thead><tbody></tbody>`);
  $("tblt").querySelectorAll("th").forEach(th => {
    th.onclick = ev => {
      if (TBL.resizing || ev.target.classList.contains("rsz")) return;
      TBL.dir = TBL.sort === th.dataset.k ? -TBL.dir : 1;
      TBL.sort = th.dataset.k;
      build();
    };
  });
  $("tblt").querySelectorAll("th .rsz").forEach(h => {
    h.onmousedown = ev => resize(ev, +h.dataset.i, tb);
    h.ondblclick = ev => { ev.stopPropagation(); fitCol(+h.dataset.i, tb); };
  });
  $("tblwrap").scrollTop = 0;
  fit(W);
  rowsInSight();
}

function rowsInSight() {
  const T = tabs();
  if (!T || $("tbl").hidden) return;
  const tb = T[TBL.tab], w = $("tblwrap"), RH = TBL.RH;
  const first = Math.max(0, Math.floor(w.scrollTop / RH) - 20);
  const last = Math.min(TBL.rows.length, first + Math.ceil(w.clientHeight / RH) + 40);
  const out = [html`<tr style="height:${first * RH}px"></tr>`];
  for (let i = first; i < last; i++) {
    const r = TBL.rows[i], e = tb.ed[r.label] || {};
    out.push(html`<tr class="trow${TBL.sel === r.label ? " sel" : ""}" data-i="${i}">${tb.cols.map(c => {
      const ed = c.edit, chg = ed && e[ed.field] !== undefined && e[ed.field] !== null && e[ed.field] !== "";
      const txt = chg ? String(e[ed.field]) : String(cellText(c, r));
      const cls = [c.l ? "l" : "", ed ? "ed" : "", chg ? "chg" : "", c.k === "checks" && txt ? "bad" : ""].filter(Boolean).join(" ");
      const tip = chg ? `${t("tb_changed")} ${cellText(c, r)}` : (txt.length > 24 ? txt : "");
      return html`<td class="${cls}" data-k="${c.k}"${tip ? html` title="${tip}"` : ""}>${txt}</td>`;
    })}</tr>`);
  }
  out.push(html`<tr style="height:${(TBL.rows.length - last) * RH}px"></tr>`);
  render($("tblt").tBodies[0], html`${out}`);
}

function showOnMap(r) {
  hiLayer.clearLayers();
  let shape = null;
  const pts = TBL.tab === "pipes" ? geom.pipes[r.label] : null;
  if (pts && pts.length > 1) shape = L.polyline(pts, { color: "#ffd600", weight: 9, opacity: 0.8, interactive: false });
  else {
    const ll = r.latlng || geom.nodes[r.label];
    if (ll) shape = L.circleMarker(ll, { radius: 11, color: "#ffd600", weight: 4, fill: false, interactive: false });
  }
  if (!shape) return;
  shape.addTo(hiLayer);
  if (shape.getBounds) map.fitBounds(shape.getBounds(), { maxZoom: Math.max(map.getZoom(), 18), padding: [60, 60] });
  else map.setView(shape.getLatLng(), Math.max(map.getZoom(), 18));
}

function editCell(td, r, tb, c) {
  const ed = c.edit, e = tb.ed[r.label] || {};
  const cur = e[ed.field] ?? "";
  if (ed.opts) {
    render(td, html`<select><option value="">${t("bydesign")}</option>${ed.opts.map(o =>
      html`<option value="${o}"${String(o) === String(cur) ? html` selected` : ""}>${o}</option>`)}</select>`);
  } else {
    render(td, html`<input type="number" step="any"${ed.min != null ? html` min="${ed.min}"` : ""} value="${cur}" placeholder="${cellText(c, r)}">`);
  }
  const inp = td.firstChild;
  inp.focus();
  let finished = false;
  const done = save => {
    if (finished) return;
    finished = true;
    if (save) {
      let v = inp.value.trim();
      if (!ed.opts && v !== "" && (!Number.isFinite(+v) || (ed.min != null && +v < ed.min))) v = "";
      setEdit(tb.group, r.label, ed.field, v === "" ? null : v);      // tools.js keeps it (and saves it)
      note();
    }
    rowsInSight();
  };
  inp.addEventListener("keydown", k => {
    if (k.key === "Enter") done(true);
    if (k.key === "Escape") done(false);
  });
  inp.addEventListener("change", () => done(true));
  inp.addEventListener("blur", () => setTimeout(() => done(!ed.opts), 0));
}

$("tblwrap").addEventListener("scroll", () => requestAnimationFrame(() => { rowsInSight(); }));
$("tblq").addEventListener("input", build);
$("tblfail").addEventListener("change", build);
$("tblt").addEventListener("click", ev => {
  const td = ev.target.closest("td"), row = ev.target.closest("tr.trow");
  if (!row || !td || ev.target.closest("input,select")) return;
  const T = tabs(), r = TBL.rows[+row.dataset.i];
  if (!T || !r) return;
  const tb = T[TBL.tab], c = tb.cols.find(x => x.k === td.dataset.k);
  TBL.sel = r.label;
  showOnMap(r);
  $("tblt").querySelectorAll("tr.sel").forEach(x => x.classList.remove("sel"));
  row.classList.add("sel");
  if (c && c.edit) editCell(td, r, tb, c);
});
$("tblbtn").onclick = () => ($("tbl").hidden ? open() : close());
$("tblclose").onclick = close;
$("tblwreset").onclick = () => { if (tabs()) { setW(null); build(); } };
$("tblclear").onclick = () => {
  if (!editCount() || !confirm(t("tb_clearq"))) return;
  clearEdits();
  note();
  rowsInSight();
};
$("tblrun").onclick = () => { if (!$("drun").disabled) $("drun").click(); };
$("tblcsv").onclick = () => {
  const T = tabs();
  if (!T) return;
  const tb = T[TBL.tab], q = v => (/[",\r\n]/.test(v) ? `"${v.replace(/"/g, '""')}"` : v);
  const lines = [tb.cols.map(c => q(c.h)).join(",")]
    .concat(TBL.rows.map(r => tb.cols.map(c => q(String(cellText(c, r)))).join(",")));
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob(["﻿" + lines.join("\r\n")], { type: "text/csv;charset=utf-8" }));
  a.download = `${$("pname").value.trim() || "project"}_${TBL.tab}.csv`;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
};

// a design shown (or none: another project): the button, the table if open
export function tableDesign(d) {
  design = d || null;
  hiLayer.clearLayers();
  TBL.sel = null;
  $("tblrow").hidden = !design;
  note();
  if (!design) { if (!$("tbl").hidden) close(); TBL.sort = null; return; }
  if (!$("tbl").hidden) open();
}

// the edits changed elsewhere (the side panel's form / list, a rename): the counts and the cells again
document.addEventListener("edits-changed", () => { note(); rowsInSight(); });
window.addEventListener("resize", () => { if (!$("tbl").hidden) { const T = tabs(); if (T) fit(widths(T[TBL.tab])); rowsInSight(); } });
onLang(() => { note(); if (design && !$("tbl").hidden) open(); });
