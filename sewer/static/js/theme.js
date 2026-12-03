// Light / dark of the page (as the old app): Windows' choice (auto), or light / dark chosen with the header's button
// (auto -> light -> dark -> auto). The choice is remembered in this browser. The sewer program's own copy.
import { onLang, t } from "./i18n.js";

const KEY = "reborn.sewer.theme";
const ORDER = ["auto", "light", "dark"];
let theme = "auto";
try { theme = ORDER.includes(localStorage.getItem(KEY)) ? localStorage.getItem(KEY) : "auto"; } catch (e) { /* not kept */ }

function show() {
  if (theme === "auto") delete document.documentElement.dataset.theme;
  else document.documentElement.dataset.theme = theme;
  const b = document.getElementById("theme");
  b.textContent = { auto: "◐", light: "☀", dark: "☾" }[theme];
  b.title = t("theme_" + theme);
}

document.getElementById("theme").onclick = () => {
  theme = ORDER[(ORDER.indexOf(theme) + 1) % ORDER.length];
  try { localStorage.setItem(KEY, theme); } catch (e) { /* not kept */ }
  show();
};
onLang(show);
show();
