// The Outputs list of the sewer page: every output of the project in one place - each kind with its make button (the
// step's own button, clicked), its newest file (name, time, size), open it in its program, show it in its folder -
// and below, every other file of the project's output folder. The server lists them (/api/outputs) and opens them
// (/api/open, within the project's output folder only). The sewer program's own copy (no code shared with water).
import { get, post } from "./api.js";
import { html, render } from "./html.js";
import { t, tr } from "./i18n.js";

const $ = id => document.getElementById(id);

// kind: its names, the file pattern (path in the output folder), the button that makes it, every file or the newest
const KINDS = [
  { hi: "Layout - drawing (DXF)", en: "Layout - drawing (DXF)", re: /_layout\.dxf$/, make: "mklayout" },
  { hi: "नक्शे की boundary (KML)", en: "Map boundary (KML)", re: /_boundary\.kml$/, make: "mklayout" },
  { hi: "Zoning options - workbook, लागत, zone सीमाएँ, नक्शे", en: "Zoning options - workbook, costs, zone boundaries, maps",
    re: /_zoning_\d{8}_\d{4}(\.xlsx|_costs\.xlsx|_zone_boundaries\.dxf|_\d{2}_[^/]*\.(dxf|png)|_GL[^/]*\.png)$/, make: "zrun", all: true },
  { hi: "चुने option के zones - DXF + KML + Excel", en: "The chosen option's zones - DXF + KML + Excel",
    re: /_zones_.+_\d{8}_\d{4}\.(dxf|kml|xlsx)$/, make: "zexport", all: true },
  { hi: "Design - report (xlsx)", en: "Design - report (xlsx)", re: /_sewer_design_\d{8}_\d{4}(_PFR)?\.xlsx$/, make: "drun" },
  { hi: "DPR (xlsx)", en: "DPR (xlsx)", re: /_DPR\.xlsx$/, make: "drun" },
  { hi: "Design - plan (DXF)", en: "Design - plan (DXF)", re: /_sewer_design_\d{8}_\d{4}(_PFR)?\.dxf$/, make: "drun" },
  { hi: "Design - L-section (DXF)", en: "Design - L-section (DXF)", re: /_Lsection\.dxf$/, make: "drun" },
];

const size = b => (b >= 1048576 ? (b / 1048576).toFixed(1) + " MB" : Math.max(1, Math.round(b / 1024)) + " KB");
const name = () => $("pname").value.trim();

function row(f, old = false) {
  return html`<div class="ofile${old ? " old" : ""}"><span class="fname" title="${f.file}">${f.file.split("/").pop()}</span>
    <span class="otime">${f.time} · ${size(f.size)}</span>
    <button class="small" data-open="${f.file}">${t("openfile")}</button>
    <button class="small" data-folder="${f.file}" title="${tr("Explorer में folder, यह file चुनी हुई", "Its folder in Explorer, this file selected")}">📁</button></div>`;
}

export async function refresh() {
  const box = $("outlist");
  if (!name()) { render(box, html`<div class="hint">${t("nonet")}</div>`); return; }
  const r = await get("/api/outputs", { name: name() });
  if (!r.ok) { render(box, html`<div class="hint bad">${r.log || "-"}</div>`); return; }
  const used = new Set();
  const cards = KINDS.map(k => {
    const fs = r.files.filter(f => k.re.test(f.file));
    fs.forEach(f => used.add(f.file));
    // a kind of many files: those of the newest run (its date stamp in the name; else the newest 12), older runs folded
    const stamp = f => (f.file.match(/_(\d{8}_\d{4,6})/) || [])[1] || "";
    const latest = !k.all ? fs.slice(0, 1) : fs.length && stamp(fs[0])
      ? fs.filter(f => stamp(f) === stamp(fs[0])) : fs.slice(0, 12);
    const older = fs.filter(f => !latest.includes(f));
    return html`<div class="ocard"><div class="ohead"><b>${tr(k.hi, k.en)}</b>
        ${k.make ? html`<button class="small" data-make="${k.make}">${fs.length ? t("omakeagain") : t("omake")}</button>` : ""}</div>
      ${latest.length ? latest.map(f => row(f)) : html`<div class="hint">${t("notyet")}</div>`}
      ${older.length ? html`<details><summary class="hint">${tr(`पुरानी ${older.length}`, `${older.length} older`)}</summary>
        ${older.map(f => row(f, true))}</details>` : ""}</div>`;
  });
  const rest = r.files.filter(f => !used.has(f.file));
  render(box, html`<div class="hint">${tr("जगह", "Location")}: <code>${r.folder}</code></div>
    <div class="row"><button class="small" data-folder="">📁 ${t("openfolder")}</button>
      <button class="small" id="outre">↻ ${t("refresh")}</button></div>
    ${cards}
    ${rest.length ? html`<details class="ocard"><summary><b>${tr(`बाकी files (${rest.length})`, `Other files (${rest.length})`)}</b></summary>
      ${rest.map(f => row(f))}</details>` : ""}`);
}

async function open(file, folder) {
  const r = await post("/api/open", { name: name(), file, folder });
  const s = $("status");
  s.textContent = r.ok ? `${t("opened")}: ${String(r.path).split(/[\\/]/).pop()}` : r.log;
  s.className = "status " + (r.ok ? "ok" : "err");
}

$("outlist").addEventListener("click", e => {
  const b = e.target.closest("button");
  if (!b) return;
  if (b.id === "outre") { refresh(); return; }
  if (b.dataset.open !== undefined) { open(b.dataset.open, false); return; }
  if (b.dataset.folder !== undefined) { open(b.dataset.folder, true); return; }
  if (b.dataset.make) {                         // the step's own button: its checks and messages stay there
    const m = $(b.dataset.make);
    if (!m || m.disabled) { alert(t("runfirst")); return; }
    m.click();
    for (const ms of [1500, 5000, 15000, 40000]) setTimeout(() => { if ($("outbox").open) refresh(); }, ms);
  }
});
$("outbox").addEventListener("toggle", () => { if ($("outbox").open) refresh(); });
