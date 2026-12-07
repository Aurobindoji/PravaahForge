// Simple / advanced mode of the sewer page (user request 16-Nov-2026, as the old app): simple hides the fields
// marked "adv" and the request takes their defaults (SIMPLE of the page's own script) - what the user typed there
// is kept and shown again in advanced. The choice is remembered in this browser. The sewer program's own copy.
import { onLang, t } from "./i18n.js";

const KEY = "reborn.sewer.mode";
let simple = false;
try { simple = localStorage.getItem(KEY) === "simple"; } catch (e) { /* not kept */ }

export const isSimple = () => simple;

// the request with the hidden fields at their defaults (simple), else as it is
export function withDefaults(req, defaults) {
  return simple ? Object.assign(req, JSON.parse(JSON.stringify(defaults)), { _simple: true }) : req;
}

function show() {
  document.body.classList.toggle("simple", simple);
  const b = document.getElementById("mode");
  b.textContent = simple ? t("mode_simple") : t("mode_adv");
  b.title = simple ? t("mode_simple_tip") : t("mode_adv_tip");
}

document.getElementById("mode").onclick = () => {
  simple = !simple;
  try { localStorage.setItem(KEY, simple ? "simple" : "advanced"); } catch (e) { /* not kept */ }
  show();
};
onLang(show);                                    // after the switch (a click listener could run before it)
show();
