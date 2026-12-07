// The panel in steps (user request 7-Dec-2026: as the old app's tabs): every part of the panel carries its step
// (data-step in index.html); a bar of numbered tabs under the header shows one step at a time, the others hidden by a
// class (the page's own `hidden` switches stay as they are - the simulation and the tank design show after a design:
// till then their step says so). The step is remembered in this browser; a part the page must show (the tour, a form
// opened from the map) brings its step forward (showStepOf). The water program's own copy.
import { applyTexts } from "./i18n.js";

const KEY = "reborn.water.step";
const STEPS = ["project", "network", "pop", "zoning", "design", "sim", "tank", "out"];
const side = document.getElementById("side");
let cur = "";

const bar = document.createElement("nav");
bar.id = "steps";
for (const [i, k] of STEPS.entries()) {
  const b = document.createElement("button");
  b.type = "button";
  b.dataset.step = k;
  b.dataset.tt = "st_" + k + "_tip";
  const n = document.createElement("i");
  n.textContent = String(i + 1);
  const s = document.createElement("span");
  s.dataset.t = "st_" + k;
  b.append(n, s);
  bar.append(b);
}
const empty = document.createElement("div");
empty.id = "stepempty";
empty.className = "hint";
empty.dataset.t = "st_empty";
empty.hidden = true;
side.querySelector("header").after(bar, empty);
applyTexts(bar);
applyTexts(empty);
bar.onclick = e => { const b = e.target.closest("button"); if (b) showStep(b.dataset.step); };

// a step with nothing to show yet (its parts hidden by the page): dimmed, and a line under the bar when chosen
function mark() {
  const has = k => [...side.querySelectorAll(`section[data-step="${k}"]`)].some(el => !el.hidden);
  for (const b of bar.children) b.classList.toggle("dim", !has(b.dataset.step));
  const v = !has(cur);
  if (empty.hidden === v) empty.hidden = !v;          // only a change: the observer below watches 'hidden'
}

export function showStep(k) {
  if (!STEPS.includes(k)) k = STEPS[0];
  cur = k;
  for (const el of side.querySelectorAll("section[data-step]")) el.classList.toggle("offstep", el.dataset.step !== k);
  for (const b of bar.children) b.classList.toggle("on", b.dataset.step === k);
  try { localStorage.setItem(KEY, k); } catch (e) { /* not kept */ }
  side.scrollTop = 0;
  if (k === "out") {                                 // the step is the file list: open it (outputs.js reads it then)
    const box = document.getElementById("outbox");
    if (box && !box.open) box.open = true;
  }
  mark();
}

export const currentStep = () => cur;

// the step of a part the page must show now (the tour's lit part, a form opened from the map)
export function showStepOf(el) {
  const sec = el && el.closest && el.closest("section[data-step]");
  if (sec && sec.dataset.step !== cur) showStep(sec.dataset.step);
}

let first = "";
try { first = localStorage.getItem(KEY) || ""; } catch (e) { /* not kept */ }
showStep(first);
// a part shown / hidden by the page (a design made, a new project): the bar follows
new MutationObserver(mark).observe(side, { attributes: true, attributeFilter: ["hidden"], subtree: true });
