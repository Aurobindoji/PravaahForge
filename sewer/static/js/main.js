// The sewer page: project, KML, layout. Each part of the page in its own module (ES modules, no build step).
import { get, kmlText as fileText, post } from "./api.js";
import { html, render } from "./html.js";
import "./theme.js";
import "./basemaps.js";
import "./steps.js";
import "./help.js";
import "./pageui.js";
import "./cpheeo.js";
import { applyTexts, isEn, onLang, setLang, t } from "./i18n.js";
import { loadCatalogs, restoreInputs, showLast } from "./design.js";
import { loadProject } from "./tools.js";
import { openNet } from "./dxf.js";
import { map, onLayoutNode, showLayout } from "./map.js";
import { hasRoads, load as loadKml, saved as kmlSaved, text as kmlText } from "./drawkml.js";
import { refresh as refreshOutputs } from "./outputs.js";
import { loadFor as loadUnderlay } from "./underlay.js";

const $ = id => document.getElementById(id);
let kml = "";

function status(msg, cls = "") {
  const s = $("status");
  s.textContent = msg;
  s.className = "status " + cls;
}

let lastLayout = null;                              // drawn again on a language switch
/* global L */
function showSummary(lay) {
  lastLayout = lay;
  if (lay && lay.name) layoutName = lay.name;
  const s = lay && lay.summary;
  if (!s) { render($("summary"), ""); return; }
  render($("summary"), html`<table class="sum">
    <tr><td>${t("manholes")}</td><td>${s.manholes}</td></tr>
    <tr><td>${t("sewers")}</td><td>${s.sewers}</td></tr>
    <tr><td>${t("length")}</td><td>${(s.length_m / 1000).toFixed(2)} km</td></tr>
    <tr><td>${t("glsrc")}</td><td>${s.gl}</td></tr>
    ${lay.no_gl ? html`<tr><td>${t("nogl")}</td><td class="bad">${lay.no_gl}</td></tr>` : ""}
  </table>
  ${lay.no_gl ? html`<div class="hint">${t("lgl_hint")}</div>
    <div class="row"><button class="small" id="lglfill" title="${t("lgl_filltip")}">${t("lgl_fill")}</button></div>` : ""}
  ${(lay.marks || []).map(m => html`<div class="hint">${m.name} → ${t("near")} ${m.manhole} (${m.dist} m)</div>`)}`);
  if ($("lglfill")) $("lglfill").onclick = () => layoutGl({}, true);
}

// a layout's ground levels after it is made (GL "none", or one to correct): a junction's GL given in its popup, and
// the missing ones filled along the pipes between known levels (the server keeps them in the layout)
let layoutName = "";
async function layoutGl(gls, fill) {
  const r = await post("/api/layout_gl", { name: layoutName || $("pname").value.trim(), gls, fill });
  if (!r.ok) return status(r.log, "err");
  showLayout(r);
  showSummary(r);
  status(fill ? t("lgl_filled").replace("{n}", r.filled).replace("{left}", r.left) : t("lgl_saved").replace("{left}", r.left), r.left ? "" : "ok");
}
onLayoutNode((n, latlng) => {
  const box = document.createElement("div");
  render(box, html`<b>${n.name}</b><div class="row"><label>GL m</label><input type="number" step="0.01" class="gl" value="${n.gl ?? ""}" style="width:7em"></div>
    <div class="row"><button class="small primary sv">${t("lgl_save")}</button></div>`);
  const pop = L.popup({ maxWidth: 260 }).setLatLng(latlng).setContent(box).openOn(map);
  const inp = box.querySelector(".gl");
  inp.focus();
  const save = () => { map.closePopup(pop); layoutGl({ [n.name]: inp.value.trim() }, false); };
  box.querySelector(".sv").onclick = save;
  inp.addEventListener("keydown", e => { if (e.key === "Enter") save(); });
});

function useKml(text, name) {
  const n = loadKml(text);
  kml = text;
  render($("drawinfo"), html`${n.roads} ${t("drawn")}, ${n.polygons} polygons, ${n.points} points`);
  if (name && !$("pname").value.trim()) $("pname").value = name;
}

async function refreshList() {
  const r = await get("/api/projects");
  render($("plist"), html`<option value="">${t("saved")}</option>${(r.projects || []).map(p =>
    html`<option value="${p.name}">${p.name}</option>`)}`);
}

$("popen").onclick = async () => {
  const nm = $("plist").value;
  if (!nm) return;
  const r = await get("/api/project", { name: nm });
  if (!r.ok) return status(r.log, "err");
  $("pname").value = r.name;
  if (r.kind === "dxf") {
    openNet(r.net);
  } else {
    useKml(r.kml);
    showLayout(r.layout);
    showSummary(r.layout);
  }
  const kept = await get("/api/lists", { name: r.name });
  loadProject(r.name, kept);
  restoreInputs(kept.page);
  showLast(r.name);
  await loadUnderlay(r.name);                        // its PDF under the map, if any
  status(`${t("opened")}: ${r.name}`, "ok");
  if ($("outbox").open) refreshOutputs();
};

$("kmlfile").onchange = async e => {
  const f = e.target.files[0];
  e.target.value = "";
  if (!f) return;
  try {
    useKml(await fileText(f), f.name.replace(/\.km[lz]$/i, ""));
    showLayout(null);
    showSummary(null);
    status(`${t("opened")}: ${f.name}`, "ok");
  } catch (err) { status(String(err.message || err), "err"); }
};

// a survey drawing's roads and levels (dxf.js): on the map as the KML drawing of a new layout project
document.addEventListener("roads-kml", e => {
  const d = e.detail;
  $("pname").value = "";
  useKml(d.kml, d.name);
  showLayout(null);
  showSummary(null);
  $("glmode").value = "spots";
  $("flatgl").hidden = true;
  status(t("dxfroadsok").replace("{roads}", d.roads).replace("{spots}", d.spots)
    + (d.far ? " " + t("dxfroadsfar").replace("{far}", d.far) : ""), "ok");
});

$("glmode").onchange = () => { $("flatgl").hidden = $("glmode").value !== "flat"; };

// the map's drawing kept under the project's name without making the layout (as the old app's Save); a DXF network
// open has no drawing of its own
$("psave").onclick = async () => {
  if (!$("netbox").hidden) return status(t("psavedxf"), "err");
  const name = $("pname").value.trim() || "project", text = kmlText();
  if (!/<Placemark/.test(text || "")) return status(t("psavenone"), "err");
  const r = await post("/api/save", { name, kml: text });
  if (!r.ok) return status(r.log, "err");
  $("pname").value = r.name;
  status(`${t("psaved")}: ${r.name}`, "ok");
  refreshList();
};

// a new project: the page as it opens (asked first; nothing saved is deleted)
$("pnew").onclick = () => {
  if (confirm(t("pnewq"))) location.reload();
};

$("mklayout").onclick = async () => {
  if (!hasRoads()) return status(t("nokml"), "err");
  kml = kmlText();
  const name = $("pname").value.trim() || "project";
  status(t("making"));
  $("mklayout").disabled = true;
  try {
    const r = await post("/api/layout", { name, kml, gl_mode: $("glmode").value, flat_gl: $("flatgl").value,
      spacing: $("spacing").value, snap: $("snap").value, node_prefix: $("lnpre").value.trim(), pipe_prefix: $("lppre").value.trim() });
    if (!r.ok) return status(r.log, "err");
    kmlSaved();
    $("pname").value = r.name;
    loadProject(r.name, await get("/api/lists", { name: r.name }));
    showLayout(r);
    showSummary(r);
    status(`${t("manholes")} ${r.summary.manholes}, ${t("sewers")} ${r.summary.sewers}`
      + ((r.files || []).length ? ` · Outputs: ${r.files.join(", ")}` : ""), "ok");
    refreshList();
    if ($("outbox").open) refreshOutputs();
  } finally { $("mklayout").disabled = false; }
};

$("lang").onclick = () => { setLang(!isEn()); $("lang").textContent = t("lang"); refreshList(); };

applyTexts();
$("lang").textContent = t("lang");
refreshList();
loadCatalogs();

onLang(() => { if (lastLayout) showSummary(lastLayout); });     // a language switch: the layout's summary again
