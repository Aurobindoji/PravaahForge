// The design's data table (as the old app's conduit / manhole tables): a panel under the map with the sewers and the
// manholes of the last design - every row with its checks; sort by a column, find by name, failing rows only, a click
// on a row shows it on the map; the editable cells (a sewer's diameter / slope / trunk, a manhole's GL / invert)
// changed in place (yellow = changed, kept with the project as the design's edits: tools.js), the design run again
// with them, and the rows shown as CSV. Only the rows in sight are in the table (12,000 sewers stay quick).
// The sewer program's own copy (no code shared with water). Everything shown goes through html`` (escaped).
/* global L */
import { html, render } from "./html.js";
import { onLang, t } from "./i18n.js";
import { map } from "./map.js";
import { clearEdits, editsNow, setEdit, toggleTrunk } from "./tools.js";

const $ = id => document.getElementById(id);
const TBL = { tab: "conduits", sort: null, dir: 1, rows: [], sel: null, RH: 23, resizing: false };
const hiLayer = L.layerGroup().addTo(map);
let design = null;

const num = (x, d) => (x === null || x === undefined || x === "" || Number.isNaN(+x) ? "" : Number(x).toFixed(d));
const oneIn = s => (s > 0 ? String(Math.round(1 / s)) : "");
const isTrunk = r => editsNow().trunk.includes(r.orig || r.label);

function tabs() {
  if (!design) return null;
  const ed = editsNow();
  const sizes = (design.sizes || []).map(z => ({ v: z.id_mm,
    t: z.nominal && String(z.nominal) !== `${z.id_mm} mm` ? `${z.id_mm} mm (${z.nominal})` : `${z.id_mm} mm` }));
  const staged = (design.stages || []).length > 0;
  return {
    conduits: { title: t("tb_conduits"), rows: design.sewers || [], ed: ed.conduits, group: "conduits", cols: [
      { k: "label", h: "Conduit", l: 1 }, { k: "from", h: t("tb_from"), l: 1 }, { k: "to", h: t("tb_to"), l: 1 },
      { k: "length", h: "L m", f: x => num(x, 1) },
      { k: "D", h: "D mm", f: x => num(x, 0), edit: { field: "D", opts: sizes } },
      { k: "slope", h: "1 in", f: oneIn, sv: r => (r.slope > 0 ? 1 / r.slope : null),
        edit: { field: "slope", show: oneIn, parse: v => (v > 0 ? 1 / v : null), min: 1 } },
      { k: "s_min", h: t("tb_smin"), f: oneIn, sv: r => (r.s_min > 0 ? 1 / r.s_min : null) },
      { k: "q", h: "Q L/s", f: x => num(x, 2) }, { k: "v", h: "v m/s", f: x => num(x, 2) },
      { k: "dd", h: "d/D", f: x => num(x, 2) },
      ...(staged ? [{ k: "v_init", h: t("tb_vinit"), f: x => num(x, 2) }, { k: "v_mid", h: t("tb_vmid"), f: x => num(x, 2) }] : []),
      { k: "depth_up", h: t("tb_depthup"), f: x => num(x, 2) }, { k: "depth_dn", h: t("tb_depthdn"), f: x => num(x, 2) },
      { k: "il_up", h: "IL u/s", f: x => num(x, 3) }, { k: "il_dn", h: "IL d/s", f: x => num(x, 3) },
      { k: "gl_up", h: "GL u/s", f: x => num(x, 2) }, { k: "gl_dn", h: "GL d/s", f: x => num(x, 2) },
      { k: "cover_dn", h: "Cover d/s", f: x => num(x, 2) },
      { k: "checks", h: t("tb_checks"), l: 1 }, { k: "flags", h: t("tb_flags"), l: 1 },
      { k: "trunk", h: "Trunk", l: 1, toggle: true, tip: t("tb_trunktip"), sv: r => (isTrunk(r) ? 1 : 0) },
      { k: "pieces", h: t("tb_pieces"), l: 1, f: x => (x || []).map(p => p.label).join(", "), sv: r => (r.pieces || []).length }] },
    manholes: { title: t("tb_manholes"), rows: design.manholes || [], ed: ed.manholes, group: "manholes", cols: [
      { k: "label", h: "Manhole", l: 1 },
      { k: "new", h: t("tb_newmh"), l: 1, tip: t("tb_newmhtip"),
        f: x => (!x ? "" : String(x).startsWith("bend") ? `${t("tb_bend")} ${String(x).replace("bend ", "").replace(" deg", "°")}` : t("tb_spacing")) },
      { k: "gl", h: "GL m", f: x => num(x, 3), edit: { field: "gl" } },
      { k: "invert", h: t("tb_invert"), f: x => num(x, 3), edit: { field: "invert" } },
      { k: "depth", h: t("tb_depth"), f: x => num(x, 2) }, { k: "max_in_drop", h: "Drop m", f: x => num(x, 2) },
      { k: "ins", h: t("tb_ins"), l: 1 }, { k: "outs", h: t("tb_outs"), l: 1 },
      { k: "checks", h: t("tb_checks"), l: 1 }, { k: "drop", h: "Drop manhole", l: 1 }] },
  };
}

const cellText = (c, r) => {
  if (c.toggle) return isTrunk(r) ? "✔ trunk" : "";
  const v = r[c.k];
  return c.f ? c.f(v) : Array.isArray(v) ? v.join("; ") : (v ?? "");
};
const editCount = () => { const e = editsNow(); return Object.keys(e.conduits).length + Object.keys(e.manholes).length + e.trunk.length; };

function note() {
  const n = editCount();
  $("tbledits").textContent = n ? t("tb_nedits").replace("{n}", n) : "";
  $("tblnedits").textContent = $("tbledits").textContent;
}

// ---- column widths: all the same by default (the widest header fits); a handle at a header's right edge drags one
// wider / narrower, a double-click fits it to its longest text; kept per tab in this browser
const CTX = document.createElement("canvas").getContext("2d");
const WKEY = "reborn.sewer.tablewidths";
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
  const fill = Math.max(0, wrap.scrollLeft + wrap.clientWidth - sum);
  const cols = $("tblt").querySelectorAll("col");
  W.forEach((x, i) => { if (cols[i]) cols[i].style.width = x + "px"; });
  if (cols[W.length]) cols[W.length].style.width = fill + "px";
  $("tblt").style.width = sum + fill + "px";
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
    (!q || [r.label, r.from, r.to, ...(r.ins || []), ...(r.outs || []), ...(r.pieces || []).flatMap(p => [p.label, p.to])]
      .some(x => x && String(x).toLowerCase().includes(q))));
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
    <thead><tr>${tb.cols.map((c, i) => html`<th data-k="${c.k}" class="${c.l ? "l" : ""}${c.edit || c.toggle ? " edh" : ""}"${c.tip || c.edit
      ? html` title="${c.tip || t("tb_edittip")}"` : ""}>${c.h}${TBL.sort === c.k ? (TBL.dir > 0 ? " ▲" : " ▼") : ""}<span class="rsz" data-i="${i}" title="${t("tb_rsz")}"></span></th>`)}</tr></thead><tbody></tbody>`);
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
      const ed = c.edit;
      const chg = c.toggle ? isTrunk(r) !== !!r.trunk : ed && e[ed.field] !== undefined && e[ed.field] !== null;
      const txt = chg && ed ? (ed.show ? ed.show(e[ed.field]) : String(e[ed.field])) : String(cellText(c, r));
      const cls = [c.l ? "l" : "", ed || c.toggle ? "ed" : "", chg ? "chg" : "", c.k === "checks" && txt ? "bad" : ""]
        .filter(Boolean).join(" ");
      const tip = c.toggle ? c.tip : chg ? `${t("tb_changed")} ${cellText(c, r)}` : (txt.length > 24 ? txt : "");
      return html`<td class="${cls}" data-k="${c.k}"${tip ? html` title="${tip}"` : ""}>${txt}</td>`;
    })}</tr>`);
  }
  out.push(html`<tr style="height:${(TBL.rows.length - last) * RH}px"></tr>`);
  render($("tblt").tBodies[0], html`${out}`);
}

function showOnMap(r) {
  hiLayer.clearLayers();
  let shape = null;
  if (r.pts && r.pts.length > 1) shape = L.polyline(r.pts, { color: "#ffd600", weight: 9, opacity: 0.8, interactive: false });
  else if (r.latlng) shape = L.circleMarker(r.latlng, { radius: 11, color: "#ffd600", weight: 4, fill: false, interactive: false });
  if (!shape) return;
  shape.addTo(hiLayer);
  if (shape.getBounds) map.fitBounds(shape.getBounds(), { maxZoom: Math.max(map.getZoom(), 18), padding: [60, 60] });
  else map.setView(shape.getLatLng(), Math.max(map.getZoom(), 18));
}

function editCell(td, r, tb, c) {
  const ed = c.edit, e = tb.ed[r.label] || {};
  const cur = e[ed.field];
  if (ed.opts) {
    render(td, html`<select><option value="">${t("bydesign")}</option>${ed.opts.map(o =>
      html`<option value="${o.v}"${cur != null && String(o.v) === String(cur) ? html` selected` : ""}>${o.t}</option>`)}</select>`);
  } else {
    const shown = cur == null ? "" : ed.show ? ed.show(cur) : cur;
    render(td, html`<input type="number" step="any"${ed.min != null ? html` min="${ed.min}"` : ""} value="${shown}" placeholder="${cellText(c, r)}">`);
  }
  const inp = td.firstChild;
  inp.focus();
  let finished = false;
  const done = save => {
    if (finished) return;
    finished = true;
    if (save) {
      const raw = inp.value.trim();
      let v = raw === "" ? null : Number(raw);
      if (v !== null && (!Number.isFinite(v) || (ed.min != null && v < ed.min))) v = null;
      if (v !== null && ed.parse) v = ed.parse(v);
      setEdit(tb.group, r.label, ed.field, v);                       // tools.js keeps it (and saves it)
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
  if (c && c.toggle) { toggleTrunk(r.orig || r.label); note(); rowsInSight(); }
  else if (c && c.edit) editCell(td, r, tb, c);
});
$("tblbtn").onclick = () => ($("tbl").hidden ? open() : close());
$("tblclose").onclick = close;
$("tblwreset").onclick = () => { if (tabs()) { setW(null); build(); } };
$("tblclear").onclick = () => {
  if (!editCount() || !confirm(t("editsclearq"))) return;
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

// a design shown (or none: another project, a new zoning): the button, the table if open
export function tableDesign(d) {
  design = d || null;
  hiLayer.clearLayers();
  TBL.sel = null;
  $("tblrow").hidden = !design;
  note();
  if (!design) { if (!$("tbl").hidden) close(); TBL.sort = null; return; }
  if (!$("tbl").hidden) open();
}

// the edits changed elsewhere (the side panel's form / list): the counts and the cells again
document.addEventListener("edits-changed", () => { note(); rowsInSight(); });
window.addEventListener("resize", () => { if (!$("tbl").hidden) { const T = tabs(); if (T) fit(widths(T[TBL.tab])); rowsInSight(); } });
onLang(() => { note(); if (design && !$("tbl").hidden) open(); });
