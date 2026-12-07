// Help on the page (as the old app): a tip on every button / field (shown on mouse over), the page tour (the page dimmed,
// one part lit at a time - Back / Next / Skip, arrow keys, Esc; shown once on the first visit, again from ▶) and the
// step-by-step guide (?). The texts: helpdata.js. The water program's own copy. Everything through html`` / textContent.
import { html, render } from "./html.js";
import { isEn, onLang } from "./i18n.js";
import { GUIDE, TIPS, TOUR } from "./helpdata.js";
import { currentStep, showStep, showStepOf } from "./steps.js";

const $ = id => document.getElementById(id);
const TOUR_KEY = "reborn.water.tourdone";
const say = p => (isEn() ? p[1] : p[0]);

// ---- tips: a title where the page gives none (ours marked, so a language switch can rewrite them)
function tipOne(el, text) {
  if (el.title && !el.dataset.htip) return;               // the page's own tip (data-tt or set by its code) stays
  el.title = text;
  el.dataset.htip = "1";
  if (el.id) {
    const lab = document.querySelector(`label[for="${el.id}"]`);
    if (lab && (!lab.title || lab.dataset.htip)) { lab.title = text; lab.dataset.htip = "1"; }
  }
}
function applyTips(root = document) {
  for (const [sel, hi, en] of TIPS) {
    let els;
    try { els = [...root.querySelectorAll(sel)]; if (root.matches && root.matches(sel)) els.push(root); } catch (e) { continue; }
    for (const el of els) tipOne(el, isEn() ? en : hi);
  }
}
applyTips();
// parts of the left panel drawn later (lists, forms) get theirs too - once a frame, however many nodes came (the
// table under the map is not watched: it redraws its rows on every scroll, and its own bar is there from the start)
let tipFrame = 0;
new MutationObserver(() => {
  if (!tipFrame) tipFrame = requestAnimationFrame(() => { tipFrame = 0; applyTips($("side")); });
}).observe($("side"), { childList: true, subtree: true });

// ---- the tour
let at = null;
function tourEls() {
  if ($("tourcard")) return;
  const block = document.createElement("div");
  block.id = "tourblock";
  for (const k of ["t", "b", "l", "r"]) {
    const d = document.createElement("div");
    d.className = "tourdim";
    d.dataset.k = k;
    block.append(d);
  }
  const lit = document.createElement("div");
  lit.id = "tourlit";
  const card = document.createElement("div");
  card.id = "tourcard";
  card.setAttribute("role", "dialog");
  render(card, html`<div class="tc-n"></div><h3></h3><p></p><div class="tc-act">
    <button type="button" class="small" data-a="skip"></button><span class="grow"></span>
    <button type="button" class="small" data-a="back"></button><button type="button" class="small primary" data-a="next"></button></div>`);
  card.onclick = e => { const b = e.target.closest("button"); if (b) go(b.dataset.a); };
  document.body.append(block, lit, card);
}
function target(s) {
  const el = document.querySelector(s.sel);
  if (el) showStepOf(el);                          // a part on another step: that step shown (7-Dec-2026)
  return el && s.sec ? el.closest("section") || el : el;
}
function shown(el) {
  for (let x = el; x && x !== document.body; x = x.parentElement) if (x.hidden || getComputedStyle(x).display === "none") return false;
  return !!el && el.getBoundingClientRect().width > 0;
}
function show(i, dir = 1) {
  while (i >= 0 && i < TOUR.length && !shown(target(TOUR[i]))) i += dir;
  if (i < 0 || i >= TOUR.length) { end(); return; }
  at = i;
  const s = TOUR[i], el = target(s);
  el.scrollIntoView({ block: "nearest", inline: "nearest" });
  const r = el.getBoundingClientRect(), pad = 6;
  const L = r.left - pad, Tp = r.top - pad, W = r.width + 2 * pad, H = Math.min(r.height, innerHeight - 40) + 2 * pad;
  Object.assign($("tourlit").style, { left: L + "px", top: Tp + "px", width: W + "px", height: H + "px" });
  const px = v => Math.max(0, v) + "px";
  const box = { t: [0, 0, innerWidth, Tp], b: [0, Tp + H, innerWidth, innerHeight - Tp - H], l: [0, Tp, L, H], r: [L + W, Tp, innerWidth - L - W, H] };
  for (const d of document.querySelectorAll("#tourblock .tourdim")) {
    const [x, y, w, h] = box[d.dataset.k];
    Object.assign(d.style, { left: px(x), top: px(y), width: px(w), height: px(h) });
  }
  const card = $("tourcard"), [h3, p] = say([s.hi, s.en]);
  card.querySelector("h3").textContent = h3;
  card.querySelector("p").textContent = p;
  card.querySelector(".tc-n").textContent = `${i + 1} / ${TOUR.length}`;
  card.querySelector('[data-a="skip"]').textContent = say(["छोड़ें", "Skip"]);
  card.querySelector('[data-a="back"]').textContent = say(["← पीछे", "← Back"]);
  card.querySelector('[data-a="back"]').disabled = i === 0;
  card.querySelector('[data-a="next"]').textContent = i === TOUR.length - 1 ? say(["समाप्त ✓", "Done ✓"]) : say(["आगे →", "Next →"]);
  const cw = Math.min(330, innerWidth - 24), ch = card.offsetHeight || 170;   // beside the lit part, on the screen
  let x = r.right + 14, y = r.top;
  if (x + cw > innerWidth - 12) { x = Math.max(12, Math.min(r.left, innerWidth - cw - 12)); y = r.bottom + 14; }
  if (y + ch > innerHeight - 12) y = Math.max(12, r.top - ch - 14);
  Object.assign(card.style, { left: x + "px", top: Math.max(12, Math.min(y, innerHeight - ch - 12)) + "px", width: cw + "px" });
  card.querySelector('[data-a="next"]').focus();
}
function go(a) {
  if (a === "skip") return end();
  if (a === "back") return show(at - 1, -1);
  if (at >= TOUR.length - 1) return end();
  return show(at + 1, 1);
}
function keys(e) {
  if (at === null) return;
  if (e.key === "Escape") { e.preventDefault(); end(); }
  else if (e.key === "ArrowRight" || e.key === "Enter") { e.preventDefault(); go("next"); }
  else if (e.key === "ArrowLeft") { e.preventDefault(); go("back"); }
}
function reflow() { if (at !== null) show(at, 1); }
let stepBefore = "";                             // the step shown before the tour: shown again after it
export function tourStart() {
  stepBefore = currentStep();
  hideGuide();
  tourEls();
  document.body.classList.add("touring");
  document.addEventListener("keydown", keys, true);
  addEventListener("resize", reflow);
  show(0, 1);
}
function end() {
  at = null;
  document.body.classList.remove("touring");
  document.removeEventListener("keydown", keys, true);
  removeEventListener("resize", reflow);
  try { localStorage.setItem(TOUR_KEY, "1"); } catch (e) { /* not kept */ }
  if (stepBefore) showStep(stepBefore);
}

// ---- the guide: a panel over the page
function guide() {
  let g = $("guide");
  if (!g) {
    g = document.createElement("div");
    g.id = "guide";
    g.hidden = true;
    g.setAttribute("role", "dialog");
    document.body.append(g);
    g.addEventListener("click", e => {
      if (e.target === g || e.target.closest("[data-gclose]")) hideGuide();
      const a = e.target.closest("[data-gch]");
      if (a) { e.preventDefault(); const c = $("gch" + a.dataset.gch); if (c) c.scrollIntoView({ block: "start" }); }
    });
  }
  const G = GUIDE;
  render(g, html`<div class="gbox"><div class="ghead"><b>${say(G.title)}</b><span class="grow"></span>
      <button class="small" data-gtour>▶ ${say(["Tour", "Tour"])}</button><button class="small" data-gclose title="Esc">✕</button></div>
    <div class="gbody"><p class="hint">${say(G.sub)}</p>
      <ol class="gtoc">${G.chapters.map((c, i) => html`<li><a href="#" data-gch="${i}">${say(c.title)}</a></li>`)}</ol>
      ${G.chapters.map((c, i) => html`<h3 id="${"gch" + i}">${say(c.title)}</h3>
        <ol>${c.steps.map(s => html`<li>${say(s)}</li>`)}</ol>
        ${c.fields ? html`<table class="gfields">${c.fields.map(f => { const [n, w] = say(f).split(" — "); return html`<tr><td><b>${n}</b></td><td>${w || ""}</td></tr>`; })}</table>` : ""}`)}
    </div></div>`);
  g.querySelector("[data-gtour]").onclick = () => { hideGuide(); tourStart(); };
  return g;
}
function showGuide() { const g = guide(); g.hidden = false; g.querySelector(".gbody").scrollTop = 0; }
function hideGuide() { if ($("guide")) $("guide").hidden = true; }
document.addEventListener("keydown", e => { if (e.key === "Escape" && $("guide") && !$("guide").hidden) hideGuide(); });

$("guidebtn").onclick = () => ($("guide") && !$("guide").hidden ? hideGuide() : showGuide());
$("tourbtn").onclick = tourStart;
onLang(() => {
  applyTips();
  if (at !== null) show(at, 1);
  if ($("guide") && !$("guide").hidden) { const top = $("guide").querySelector(".gbody").scrollTop; guide(); $("guide").querySelector(".gbody").scrollTop = top; }
});

// the first visit: the tour once, when the page has settled
let done = true;
try { done = !!localStorage.getItem(TOUR_KEY); } catch (e) { done = true; }
if (!done) setTimeout(() => { if (at === null) tourStart(); }, 1200);
