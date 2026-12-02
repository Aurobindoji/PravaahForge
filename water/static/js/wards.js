// The population of a water project (the old page's ward table and projection, in this page's way): the town's census
// and the projection by every CPHEEO method (one adopted), the ward table (each ward's population of a year, % covered,
// households, Eq. area, its character by density or chosen, growing by that character's factors), the factors and
// the whole town's population by character (Far-open balanced to the adopted method), the saturation density, a
// ward KML read into the table (and its boundaries onto the map), the town's ward list (xlsx exported / imported,
// kept by town) the table is filled from. Sent with every zoning / design as req projection and ward_table.
import { get, kmlText, post } from "./api.js";
import { esc, html, render } from "./html.js";
import { isEn, onLang, t } from "./i18n.js";

const $ = id => document.getElementById(id);
const tr = (hi, en) => (isEn() ? en : hi);
const fmt = (v, d = 0) => (v == null || v === "" || Number.isNaN(+v) ? "-"
  : (+v).toLocaleString("en-IN", { maximumFractionDigits: d, minimumFractionDigits: d }));

const CH = ["Saturated (Core)", "High (Proximal Developed)", "Medium (Proximal Developing)", "Low (Far-open)"];
const GROWTH_DEF = { [CH[0]]: [1.02, 1.25, 1.50], [CH[1]]: [1.04, 1.40, 1.85], [CH[2]]: [1.06, 1.63, 2.45], [CH[3]]: [1.0932, 1.9183, 3.3282] };
const DENS_DEF = { [CH[0]]: 585, [CH[1]]: 310, [CH[2]]: 170, [CH[3]]: 0 };
const TOWN_DEF = { [CH[0]]: 698311, [CH[1]]: 673088, [CH[2]]: 720858, [CH[3]]: 587585 };
const SAT_DEF = 1880;
const COLS = [["no", "Ward No.", "text", 52], ["name", "नाम|Name", "text", 96], ["char", "चरित्र|Character", "char", 100],
  ["pop", "आबादी|Population", "number", 74], ["cov", "% covered", "number", 48], ["hh", "Households", "number", 64],
  ["area", "क्षेत्रफल ha|Area ha", "number", 60], ["census", "Census 2011", "number", 68]];
const head = s => (s.includes("|") ? tr(...s.split("|")) : s);

let WT = blankTable();
let CENSUS = [];                 // [[year, population], ...] of the town
let PJ = null, METHOD = "";      // the projection's answer, the method adopted
let CW = null, CW_DIFF = [];     // the town's ward list chosen
let onChange = () => {};
let replaceWards = () => {};

function blankTable() {
  return { year: "", rows: [], growth: JSON.parse(JSON.stringify(GROWTH_DEF)), dens: { ...DENS_DEF },
    city: { ...TOWN_DEF }, sat: SAT_DEF, citylist: "" };
}

export function hooks(changed, wards) { onChange = changed; replaceWards = wards; }

// ---- what a zoning / design takes (the old page's shapes)
const covered = r => (+String(r.pop || "").replace(/,/g, "") || 0) * (r.cov === "" || r.cov == null ? 100 : +r.cov) / 100;
const total = () => WT.rows.reduce((a, r) => a + covered(r), 0);
const censusText = () => CENSUS.filter(r => String(r[0]).trim() && String(r[1]).trim()).map(r => `${r[0]} ${r[1]}`).join(", ");

export function wardTable() {
  return WT.rows.length ? { year: WT.year, rows: WT.rows, growth: WT.growth, dens: WT.dens, city: WT.city, sat: WT.sat ?? "",
    citylist: WT.citylist || "" } : null;
}

export function projection() {
  const c = censusText();
  return c && ($("wpopinit").value || total() > 0) ? { base_pop: $("wpopinit").value, census: c, method: METHOD } : null;
}

// what is kept with the project (the table, the census, the method)
export const kept = () => ({ ward_table: wardTable() || { ...WT, rows: [] }, census: CENSUS, method: METHOD });

export async function restore(k, req) {
  WT = blankTable();
  const w = (k && k.ward_table) || (req && req.ward_table);
  if (w) Object.assign(WT, w, { growth: Object.assign(JSON.parse(JSON.stringify(GROWTH_DEF)), w.growth || {}),
    dens: Object.assign({ ...DENS_DEF }, w.dens || {}), city: Object.assign({ ...TOWN_DEF }, w.city || {}) });
  const ptxt = (k && k.census) ? null : (req && req.projection && req.projection.census) || "";
  CENSUS = (k && k.census) || fromText(ptxt);
  METHOD = (k && k.method) || (req && req.projection && req.projection.method) || "";
  PJ = null;
  $("wtyear").value = WT.year || "";
  $("wtn").value = WT.rows.length || "";
  await cityList(WT.citylist);
  if (WT.citylist) await cityLoad(WT.citylist, false);
  renderCensus();
  renderTable();
  if (projection()) await runProjection(true); else render($("pjout"), "");
}

function fromText(s) {
  return String(s || "").split(/[,;\n]+/).map(x => x.trim().split(/[\s:=]+/)).filter(x => x.length >= 2).map(x => [x[0], x[1]]);
}

function changed() { onChange(); }

// ---- the census of the town: a year and its population a row
function renderCensus() {
  if (!CENSUS.length) CENSUS = [["1991", ""], ["2001", ""], ["2011", ""]];
  render($("pjcensus"), html`<table class="lay"><tr><th>${tr("वर्ष", "Year")}</th><th>${tr("शहर की census आबादी", "Town's census population")}</th><th></th></tr>
    ${CENSUS.map((r, i) => html`<tr><td><input data-ci="${i}" data-cj="0" type="number" step="1" value="${r[0]}"></td>
      <td><input data-ci="${i}" data-cj="1" type="number" step="1" min="0" value="${r[1]}"></td>
      <td><button class="small" data-cdel="${i}">✕</button></td></tr>`)}</table>
    <div class="row"><button class="small" id="cadd">+ ${tr("दशक", "decade")}</button></div>`);
  $("pjcensus").querySelectorAll("input").forEach(inp => {
    inp.onchange = () => { CENSUS[+inp.dataset.ci][+inp.dataset.cj] = inp.value.trim(); changed(); if (projection()) runProjection(true); };
  });
  $("pjcensus").querySelectorAll("[data-cdel]").forEach(b => { b.onclick = () => { CENSUS.splice(+b.dataset.cdel, 1); renderCensus(); changed(); }; });
  $("cadd").onclick = () => {
    const last = CENSUS.length ? +CENSUS[CENSUS.length - 1][0] : 2001;
    CENSUS.push([String(last ? last + 10 : ""), ""]);
    renderCensus();
  };
}

// ---- the projection: every method, one adopted; the stages' populations and the factor filled from it
function lock(on) {
  for (const id of ["wpopmid", "wpopf"].concat(total() > 0 ? ["wpopinit"] : [])) $(id).readOnly = on;
  if (!(total() > 0)) $("wpopinit").readOnly = false;
}

export async function runProjection(quiet) {
  const p = projection();
  if (!p) {
    PJ = null;
    render($("pjout"), quiet ? "" : html`<div class="hint bad">${censusText() ? t("pj_nobase") : t("pj_nocensus")}</div>`);
    lock(false);
    return;
  }
  const r = await post("/api/projection", { base_year: $("wbaseyear").value, projection: p, ward_table: wardTable() });
  if (!r.ok || !r.projection) {
    PJ = null;
    lock(false);
    render($("pjout"), html`<div class="hint bad">${r.log || t("pj_none")}</div>`);
    return;
  }
  PJ = r.projection;
  METHOD = PJ.adopted;
  if (PJ.wards) {
    $("wpopinit").value = Math.round(PJ.wards.init); $("wpopmid").value = Math.round(PJ.wards.mid);
    $("wpopf").value = PJ.ratio_from.ult.toFixed(4);
  } else if (PJ.from_year) {
    $("wpopinit").value = Math.round(PJ.base_pop); $("wpopmid").value = Math.round(PJ.pop.mid);
    $("wpopf").value = PJ.ratio_from.ult.toFixed(4);
  } else {
    $("wpopmid").value = Math.round(PJ.pop.mid * (+$("wpopinit").value) / PJ.base_pop);
    $("wpopf").value = PJ.ratio.ult.toFixed(4);
  }
  lock(true);
  renderProjection();
  if (WT.rows.length) renderGrowth();
  changed();
}

function renderProjection() {
  const f = PJ, y = f.years, c = f.census[f.census.length - 1];
  render($("pjout"), html`<table class="lay"><tr><th>${tr("विधि (चुनी = अपनाई)", "Method (chosen = adopted)")}</th><th>${y.init}</th><th>${y.mid}</th><th>${y.ult}</th><th>×</th></tr>
    ${Object.entries(f.by_method).map(([m, v]) => html`<tr class="${m === f.adopted ? "now2" : ""}"><td><label><input type="radio" name="pjm" value="${m}"${m === f.adopted ? html` checked` : ""}>
      ${isEn() ? f.names[m][0] : f.names[m][1]}</label></td><td>${fmt(v.init)}</td><td>${fmt(v.mid)}</td><td>${fmt(v.ult)}</td><td>${(v.ult / v.init).toFixed(2)}</td></tr>`)}
  </table>
  <div class="hint">X = ${fmt(f.X)} ${tr("प्रति दशक", "per decade")}, Y = ${f.Y == null ? "-" : fmt(f.Y)}, r = ${(f.r * 100).toFixed(2)} % ${tr("प्रति दशक", "per decade")}
    (census ${f.census[0][0]}-${c[0]})</div>
  ${f.wards ? html`<div class="hint"><b>${tr("Project (चरित्र सहित)", "Project (with the characters)")}: ${fmt(f.wards.init)} / ${fmt(f.wards.mid)} / ${fmt(f.wards.ult)}</b></div>` : ""}
  ${(f.notes || []).map(n => html`<div class="hint bad">⚠ ${isEn() ? n[1] : n[0]}</div>`)}
  <details><summary>${tr("शहर की आबादी, हर विधि से", "The town's population by each method")} (census ${c[0]}: ${fmt(c[1])})</summary>
    <table class="lay"><tr><th>${tr("विधि", "Method")}</th><th>${y.init}</th><th>${y.mid}</th><th>${y.ult}</th><th>${tr("% / वर्ष", "% / year")}</th></tr>
    ${Object.entries(f.town || {}).map(([m, v]) => {
      const n = y.ult - c[0], rate = n > 0 && c[1] > 0 ? (Math.pow(v.ult / c[1], 1 / n) - 1) * 100 : null;
      return html`<tr class="${m === f.adopted ? "now2" : ""}"><td>${isEn() ? f.names[m][0] : f.names[m][1]}</td><td>${fmt(v.init)}</td><td>${fmt(v.mid)}</td><td>${fmt(v.ult)}</td><td>${rate == null ? "-" : rate.toFixed(2) + " %"}</td></tr>`;
    })}</table></details>
  ${f.saturation && f.saturation.over && f.saturation.over.length ? html`<div class="hint bad">⚠ ${tr("saturation density पार करेंगे", "will pass the saturation density")}: ${f.saturation.over.map(o => `${o.name || o.no} ${fmt(o.d)}/ha`).join(", ")}</div>` : ""}`);
  $("pjout").querySelectorAll('input[name="pjm"]').forEach(b => { b.onchange = () => { METHOD = b.value; runProjection(true); }; });
}

// ---- the ward table
function densChar(r) {
  const p = +String(r.pop || "").replace(/,/g, "") || 0, a = +r.area || 0;
  if (!(p > 0 && a > 0)) return "";
  const d = p / a;
  for (const k of CH.slice(0, 3)) if (d > +WT.dens[k]) return k;
  return CH[3];
}

function auto(r) { if (r.charby !== "user" && r.charby !== "city") r.char = densChar(r); }

function cell(c, r, i) {
  if (c[2] === "char") {
    return html`<select data-i="${i}" data-k="char" style="width:${c[3]}px"><option value="">—</option>
      ${CH.map(x => html`<option value="${x}"${r.char === x ? html` selected` : ""}>${x}</option>`)}</select>`;
  }
  return html`<input data-i="${i}" data-k="${c[0]}" type="${c[2]}" value="${r[c[0]] ?? ""}" style="width:${c[3]}px"${c[0] === "name" && CW ? html` list="cwl"` : ""}>`;
}

function renderTable() {
  if (!WT.rows.length) { render($("wttable"), ""); render($("wtgrowth"), ""); cwStatus(); return; }
  WT.rows.forEach(auto);
  const dup = new Set(CW ? dups().flat() : []);
  render($("wttable"), html`<div class="scroll wide"><table class="lay"><tr>${COLS.map(c => html`<th>${head(c[1])}</th>`)}
      <th>${tr("Project में", "In project")}</th>${CW ? html`<th>${tr("शहर की सूची", "Town's list")}</th>` : ""}</tr>
    ${WT.rows.map((r, i) => html`<tr>${COLS.map(c => html`<td>${cell(c, r, i)}</td>`)}<td id="wtc${i}">${fmt(covered(r))}</td>
      ${CW ? html`<td>${cwCell(r, dup.has(r))}</td>` : ""}</tr>`)}
    <tr><td colspan="${COLS.length}"><b>${tr("कुल", "Total")} (${WT.year || "?"})</b></td><td><b id="wtsum">${fmt(total())}</b></td>${CW ? html`<td></td>` : ""}</tr>
  </table></div><div class="hint">${t("wt_hint")}</div>`);
  $("wttable").querySelectorAll("input, select").forEach(inp => {
    inp.onchange = () => {
      const i = +inp.dataset.i, r = WT.rows[i], k = inp.dataset.k;
      r[k] = inp.value.trim();
      if (k === "name" && CW) {                       // a ward picked from the town's list: "name [no]"
        const m = /^(.*) \[([^\]]+)\]$/.exec(r.name), w = m && CW.rows.find(x => String(x.no) === m[2] && x.name === m[1]);
        if (w) { r.name = w.name; fill(r, w, "user"); totals(); renderTable(); tableChanged(); return; }
      }
      if (k === "char") r.charby = "user";
      else if ((k === "pop" || k === "area") && r.charby !== "user") {
        auto(r);
        const s = $("wttable").querySelector(`select[data-i="${i}"]`);
        if (s) s.value = r.char || "";
      }
      $("wtc" + i).textContent = fmt(covered(r));
      $("wtsum").textContent = fmt(total());
      if (k === "char" || k === "pop" || k === "area") renderGrowth();
      tableChanged();
    };
  });
  renderGrowth();
  cwStatus();
}

function tableChanged() {
  changed();
  if (censusText() && total() > 0) runProjection(true);
  else if (!(total() > 0)) lock(!!PJ);
}

// the characters' factors (on the table's year = 1), their density limits, the whole town's population by character
function farOpen() { return (PJ && PJ.far_open) || null; }

function fitFactors() {
  const R = PJ && PJ.town_ratio_from, ks = CH;
  if (!R) return tr("पहले census भरकर projection निकालें", "run the projection with the census first");
  if (ks.some(k => WT.city[k] === "" || WT.city[k] == null || !(+WT.city[k] >= 0))) return tr("पूरे शहर की चरित्र-वार आबादी चारों भरें", "fill in the whole town's population of all four characters");
  const S = ks.reduce((a, k) => a + +WT.city[k], 0), out = {};
  ks.forEach(k => { out[k] = []; });
  for (const [j, tt] of ["init", "mid", "ult"].entries()) {
    const den = ks.reduce((a, k) => a + +WT.city[k] * (GROWTH_DEF[k][j] - 1), 0);
    if (!(den > 0)) return tr("शहर की आबादी 0", "the town's population 0");
    const m = S * (R[tt] - 1) / den;
    for (const k of ks) out[k].push(Math.round((1 + m * (GROWTH_DEF[k][j] - 1)) * 1e4) / 1e4);
  }
  if (ks.some(k => out[k].some(x => !(x > 0)))) return tr("गुणक 0 से नीचे - हाथ से भरें", "the factors below 0 - fill them in by hand");
  return out;
}

function renderGrowth() {
  const fo = farOpen(), used = new Set(WT.rows.map(r => r.char).filter(Boolean));
  const fcell = (k, j) => (fo && k === CH[3] ? html`<td title="${tr("चुनी विधि से balance", "balanced to the adopted method")}"><b>${fo.factors[j].toFixed(4)}</b></td>`
    : html`<td><input data-g="${k}" data-j="${j}" type="number" step="0.0001" min="0.01" value="${WT.growth[k][j]}" style="width:62px"></td>`);
  const townTot = CH.reduce((a, k) => a + (+WT.city[k] || 0), 0);
  render($("wtgrowth"), html`<details${used.size ? html` open` : ""}><summary>${tr("वार्ड के चरित्र के गुणक", "Factors of the ward's character")} (${WT.year || ""} = 1)</summary>
    <div class="scroll wide"><table class="lay"><tr><th>${tr("चरित्र", "Character")}</th><th>density &gt; /ha</th><th>${tr("आधार", "Base")}</th><th>+15</th><th>+30</th>
      <th>${tr("वार्ड", "Wards")}</th><th>${tr("पूरे शहर में आबादी", "Whole town")} ${WT.year || ""}</th></tr>
    ${CH.map(k => html`<tr><td>${k}</td><td>${k === CH[3] ? tr("बाकी", "the rest") : html`<input data-d="${k}" type="number" step="1" min="0" value="${WT.dens[k]}" style="width:56px">`}</td>
      ${[0, 1, 2].map(j => fcell(k, j))}<td>${WT.rows.filter(r => r.char === k).length || "-"}</td>
      <td><input data-c="${k}" type="number" step="1" min="0" value="${WT.city[k] ?? ""}" style="width:84px"></td></tr>`)}
    ${fo ? html`<tr><td colspan="2"><b>${tr("शहर, चुनी विधि से", "The town, adopted method")}</b></td>${["init", "mid", "ult"].map(x => html`<td>${fmt(fo.target[x])}</td>`)}<td></td><td><b>${fmt(townTot)}</b></td></tr>` : ""}
    </table></div>
    <div class="row"><button class="small" id="wtdensall">↺ ${tr("सब चरित्र density से", "All characters by density")}</button>
      ${PJ && PJ.town_ratio_from ? html`<button class="small" id="wtfit">⇅ ${tr("गुणक projection से मिलाएँ", "Factors to the projection")}</button>` : ""}</div>
    <div class="row"><label>${tr("Saturation density /ha", "Saturation density /ha")}</label><input id="wtsat" type="number" step="1" min="0" value="${WT.sat ?? ""}" style="width:70px"></div>
    ${PJ && PJ.far_open_error ? html`<div class="hint bad">⚠ ${PJ.far_open_error}</div>` : ""}
    ${fo && fo.below && fo.below.length ? html`<div class="hint bad">⚠ ${tr("Far-open का गुणक 1 से कम - 'गुणक projection से मिलाएँ' दबाएँ", "Far-open's factor below 1 - press 'Factors to the projection'")}</div>` : ""}
    <div class="hint">${t("wt_growthhint")}</div></details>`);
  const box = $("wtgrowth");
  box.querySelectorAll("input[data-d]").forEach(inp => { inp.onchange = () => { if (inp.value !== "" && +inp.value >= 0) WT.dens[inp.dataset.d] = +inp.value; renderTable(); tableChanged(); }; });
  box.querySelectorAll("input[data-c]").forEach(inp => { inp.onchange = () => { if (inp.value !== "" && +inp.value >= 0) WT.city[inp.dataset.c] = +inp.value; tableChanged(); }; });
  box.querySelectorAll("input[data-g]").forEach(inp => { inp.onchange = () => { if (+inp.value > 0) WT.growth[inp.dataset.g][+inp.dataset.j] = +inp.value; tableChanged(); }; });
  $("wtsat").onchange = () => { const v = $("wtsat").value.trim(); WT.sat = v === "" ? "" : +v > 0 ? +v : WT.sat; tableChanged(); };
  $("wtdensall").onclick = () => { WT.rows.forEach(r => { delete r.charby; }); renderTable(); tableChanged(); };
  if ($("wtfit")) $("wtfit").onclick = () => {
    const F = fitFactors();
    if (typeof F === "string") { alert(F); return; }
    const L = Object.keys(F).map(k => `${k}: ${F[k].map(x => x.toFixed(4)).join(" / ")}`).join("\n");
    if (!confirm(tr(`गुणक (आधार / +15 / +30) ये हो जाएँ?\n\n${L}`, `Set the factors (base / +15 / +30) to these?\n\n${L}`))) return;
    for (const k of CH) WT.growth[k] = F[k].slice();
    tableChanged();
    renderGrowth();
  };
}

// ---- the table's size, its year, a ward KML
$("wtyear").onchange = () => { WT.year = $("wtyear").value.trim(); renderTable(); tableChanged(); };
$("wtn").onchange = () => {
  const n = Math.max(0, Math.min(500, Math.round(+$("wtn").value || 0)));
  if (n < WT.rows.length && !confirm(tr(`तालिका के आख़िरी ${WT.rows.length - n} वार्ड हटेंगे?`, `Remove the table's last ${WT.rows.length - n} wards?`))) {
    $("wtn").value = WT.rows.length;
    return;
  }
  while (WT.rows.length < n) WT.rows.push({ no: String(WT.rows.length + 1), name: "", pop: "", cov: "", hh: "", area: "", census: "", char: "" });
  WT.rows.length = n;
  renderTable();
  tableChanged();
};

$("wtkmlfile").onchange = async e => {
  const f = e.target.files[0];
  e.target.value = "";
  if (!f) return;
  render($("wtkmlst"), html`${tr("पढ़ रहे हैं …", "Reading …")}`);
  try {
    const r = await post("/api/ward_kml_table", { kml: await kmlText(f) });
    if (!r.ok) { render($("wtkmlst"), html`<span class="bad">${r.log || "KML ✕"}</span>`); return; }
    if (WT.rows.length && !confirm(tr(`तालिका के ${WT.rows.length} वार्ड इस KML के ${r.rows.length} वार्डों से बदलें?`, `Replace the table's ${WT.rows.length} wards with this KML's ${r.rows.length}?`))) return;
    WT.rows = r.rows.map(x => ({ ...x, pop: String(x.pop ?? ""), hh: String(x.hh ?? ""), area: String(x.area ?? "") }));
    $("wtn").value = WT.rows.length;
    if (CW) autoAll();
    if (r.wards && r.wards.length && confirm(tr(`नक्शे के वार्ड इस KML की ${r.wards.length} सीमाओं (Ward No. के साथ) से बदलें?`, `Replace the wards on the map with this KML's ${r.wards.length} boundaries (with their Ward No.)?`))) {
      replaceWards(r.wards.map(w => ({ name: w.name, ward_no: w.no, population: "", character: "", latlngs: w.latlngs })));
    }
    renderTable();
    tableChanged();
    render($("wtkmlst"), html`${f.name}: ${r.rows.length} ${tr("वार्ड", "wards")}${r.zone ? `; zone ${r.zone.name} ${fmt(r.zone.area_ha)} ha` : ""}
      ${(r.notes || []).map(n => html`<div class="hint bad">⚠ ${isEn() ? n[1] : n[0]}</div>`)}`);
  } catch (err) { render($("wtkmlst"), html`<span class="bad">${String(err.message || err)}</span>`); }
};

// ---- the town's ward list: kept by town, the table's wards matched to it (number + name, name, number) and filled
const key = s => String(s || "").toLowerCase().replace(/[^a-z0-9ऀ-ॿ]/g, "");
const wno = s => { const x = String(s ?? "").trim(); return /^\d+$/.test(x) ? String(+x) : x.toLowerCase(); };
const cwChar = w => w.char || densChar({ pop: w.pop, area: w.area });

function find(r) {
  const byNo = CW.rows.filter(w => wno(w.no) === wno(r.no)), byName = CW.rows.filter(w => key(w.name) === key(r.name));
  const both = byNo.find(w => key(w.name) === key(r.name));
  if (both) return [both, "both"];
  if (byName.length === 1) return [byName[0], "name"];
  if (byNo.length === 1) return [byNo[0], "no"];
  return null;
}

function fill(r, w, how) {
  const p0 = +String(r.pop || "").replace(/,/g, "") || 0;
  if (how !== "user" && p0 > 0 && w.pop != null && Math.abs(p0 - w.pop) > 0.01 * w.pop) CW_DIFF.push(`${r.name || r.no} ${fmt(p0)} → ${fmt(w.pop)}`);
  r.cw = String(w.no); r.cwname = w.name; r.cwhow = how;
  for (const k of ["pop", "hh", "census", "area"]) if (w[k] != null && w[k] !== "") r[k] = String(w[k]);
  if (!r.name) r.name = w.name;
  if (w.char) { r.char = w.char; r.charby = "city"; } else { delete r.charby; auto(r); }
}

function autoAll() {
  CW_DIFF = [];
  for (const r of WT.rows) {
    const own = r.cw ? CW.rows.find(w => String(w.no) === r.cw && w.name === r.cwname) : null;
    const f = own ? [own, r.cwhow || "user"] : find(r);
    if (f) fill(r, f[0], f[1]);
    else { delete r.cw; delete r.cwname; delete r.cwhow; }
  }
  totals();
}

function totals() {
  if (!CW) return;
  const s = {};
  for (const k of CH) s[k] = 0;
  for (const w of CW.rows) { const c = cwChar(w); if (c && w.pop) s[c] += +w.pop; }
  WT.city = s;
}

function dups() {
  const m = new Map();
  for (const r of WT.rows) if (r.cw) { const k = `${r.cw}|${r.cwname || ""}`; m.set(k, (m.get(k) || []).concat([r])); }
  return [...m.values()].filter(x => x.length > 1);
}

function cwCell(r, dup) {
  if (!r.cw) return html`<span class="bad">${tr("नहीं मिला - नाम पर click करके खोजें", "not found - click the name to search")}</span>`;
  const s = `${r.cw} ${r.cwname || ""}`;
  if (dup) return html`<span class="bad">⚠ ${s} ×2</span>`;
  return r.cwhow === "no" ? html`<span class="bad" title="${tr("सिर्फ़ Ward No. मिला, नाम अलग", "only the Ward No. matched, the name differs")}">⚠ ${s}</span>` : html`✔ ${s}`;
}

function cwStatus() {
  render($("cwl"), CW ? html`${CW.rows.map(w => html`<option value="${w.name} [${w.no}]">${w.no} · ${w.pop != null ? fmt(w.pop) : "-"} · ${cwChar(w) || "-"}</option>`)}` : "");
  if (!CW) { render($("cwst"), ""); return; }
  const linked = WT.rows.filter(r => r.cw).length, none = CW.rows.filter(w => !cwChar(w)).length;
  const warn = [];
  if (CW.year && WT.year && +CW.year !== +WT.year) warn.push(tr(`सूची की आबादी ${CW.year} की, तालिका का वर्ष ${WT.year}`, `the list's population is of ${CW.year}, the table's year ${WT.year}`));
  if (none) warn.push(tr(`${none} वार्डों का न चरित्र न Eq. area - चरित्र-वार जोड़ में नहीं`, `${none} ward(s) with neither a character nor an Eq. area - not in the sums by character`));
  const D = dups();
  if (D.length) warn.push(tr(`सूची के ${D.length} वार्ड तालिका की कई पंक्तियों से जुड़े - आबादी दो बार गिनी जाएगी`, `${D.length} ward(s) of the list linked from several rows - their population counted twice`));
  if (CW_DIFF.length) warn.push(tr(`KML की आबादी सूची से अलग, सूची की ली: ${CW_DIFF.join(", ")}`, `the KML's population differs from the list's, the list's taken: ${CW_DIFF.join(", ")}`));
  render($("cwst"), html`<div class="hint">${CW.city}: ${CW.rows.length} ${tr("वार्ड", "wards")}${CW.year ? ` (${CW.year})` : ""};
    ${tr(`तालिका के ${linked} / ${WT.rows.length} वार्ड इससे भरे`, `${linked} / ${WT.rows.length} of the table's wards filled from it`)}</div>
    ${warn.map(w => html`<div class="hint bad">⚠ ${w}</div>`)}`);
}

async function cityList(sel) {
  const r = await get("/api/city_wards_list");
  if (!r.ok) return;
  render($("cwsel"), html`<option value="">${tr("— कोई नहीं —", "— none —")}</option>
    ${r.cities.map(c => html`<option value="${c.city}">${c.city} (${c.n}${c.year ? ", " + c.year : ""})</option>`)}`);
  $("cwsel").value = sel || "";
}

async function cityLoad(city, doFill) {
  CW = null;
  if (city) { const r = await get("/api/city_wards", { city }); if (r.ok) CW = r; }
  WT.citylist = CW ? CW.city : "";
  if (CW && doFill) {
    if (CW.dens && Object.keys(CW.dens).length) WT.dens = Object.assign({ ...DENS_DEF }, CW.dens);
    if (CW.census && CW.census.length) { CENSUS = CW.census.map(x => [String(x[0]), String(x[1])]); renderCensus(); }
  }
  if (CW && doFill) autoAll(); else totals();
  renderTable();
  if (doFill) tableChanged();
}

$("cwsel").onchange = () => cityLoad($("cwsel").value, true);

$("cwexp").onclick = async () => {
  render($("cwst"), html`${tr("xlsx बना रहे हैं …", "Making the xlsx …")}`);
  const r = await post("/api/city_wards_xlsx", { city: CW ? CW.city : "", year: WT.year, rows: CW ? null : WT.rows,
    dens: WT.dens, census: CENSUS.filter(x => String(x[0]).trim()).map(x => [x[0], x[1]]) });
  if (!r.ok) { render($("cwst"), html`<span class="bad">${r.log || ""}</span>`); return; }
  const bin = atob(r.b64), u8 = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) u8[i] = bin.charCodeAt(i);
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([u8], { type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" }));
  a.download = r.file;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  render($("cwst"), html`<div class="hint">xlsx: ${r.path || r.file} - ${tr("पूरे शहर के वार्ड भरकर 'Import xlsx' से पढ़ें", "fill in the whole town's wards and read it back with 'Import xlsx'")}</div>`);
};

$("cwfile").onchange = async e => {
  const f = e.target.files[0];
  e.target.value = "";
  if (!f) return;
  const u8 = new Uint8Array(await f.arrayBuffer());
  let bin = "";
  for (let i = 0; i < u8.length; i += 0x8000) bin += String.fromCharCode(...u8.subarray(i, i + 0x8000));
  const r = await post("/api/city_wards_import", { file: f.name, b64: btoa(bin) });
  if (!r.ok) { render($("cwst"), html`<span class="bad">${tr("xlsx नहीं पढ़ी: ", "xlsx not read: ")}${r.log || ""}</span>`); return; }
  await cityList(r.city);
  await cityLoad(r.city, true);
};

$("pjrun").onclick = () => runProjection(false);
void esc;

// a language switch: the census, the table and its growth factors, the projection, the town's lists drawn again
onLang(() => {
  renderCensus();
  renderTable();
  if (PJ) renderProjection();
  cityList($("cwsel").value);
});
