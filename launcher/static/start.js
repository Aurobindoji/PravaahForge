// The start page (the welcome of the old PravaahForge, user decision 2-Dec-2026): the welcome video once a run of the
// app, then the language, then the program (sewer / water) - started on its button (/api/open), opened in this window.
// The page's script file: the start page runs no inline script (CSP script-src 'self').
"use strict";
const TXT = {
  hi: { t2: "क्या डिज़ाइन करना है?", s2: "विषय चुनें", sewer: "सीवर<small>सीवर network - zoning, design, DPR</small>",
        water: "पेयजल<small>पेयजल network - zoning, design, DPR</small>", back: "← भाषा बदलें", about: "परिचय (About)",
        starting: "शुरू हो रहा है …", failed: "शुरू नहीं हुआ: " },
  en: { t2: "What would you like to design?", s2: "Choose the module", sewer: "Sewer<small>Sewer network - zoning, design, DPR</small>",
        water: "Water supply<small>Water network - zoning, design, DPR</small>", back: "← Change language", about: "About",
        starting: "Starting …", failed: "Could not start: " },
};
const $ = id => document.getElementById(id);
let lang = "hi";

function step2(l) {
  lang = l;
  fetch("/api/ui?lang=" + l).catch(() => { });          // the desktop app's tray, menus and About in this language
  document.documentElement.lang = l;
  const t = TXT[l];
  $("t2").textContent = t.t2;
  $("s2").textContent = t.s2;
  $("sewer").innerHTML = t.sewer;                       // the page's own fixed texts
  $("water").innerHTML = t.water;
  $("back").textContent = t.back;
  $("about").textContent = t.about;
  $("step1").hidden = true;
  $("step2").hidden = false;
  $("sewer").focus();
}
document.querySelectorAll("button[data-lang]").forEach(b => { b.onclick = () => step2(b.dataset.lang); });

async function openModule(name) {
  const st = $("s2"), was = st.textContent;
  st.textContent = TXT[lang].starting;
  document.querySelectorAll("#step2 button").forEach(b => { b.disabled = true; });
  try {
    const r = await (await fetch("/api/open?module=" + name)).json();
    if (!r.ok) throw new Error(r.log || "error");
    if (window.pywebview && window.pywebview.api && window.pywebview.api.module_opened) {
      await window.pywebview.api.module_opened(name);            // the desktop window: its title, its program
    }
    location.href = r.url + "?lang=" + lang;                     // in this window, alone
  } catch (e) {
    st.textContent = was;
    document.querySelectorAll("#step2 button").forEach(b => { b.disabled = false; });
    alert(TXT[lang].failed + (e && e.message ? e.message : e));
  }
}
$("sewer").onclick = () => openModule("sewer");
$("water").onclick = () => openModule("water");
$("back").onclick = () => { $("step2").hidden = true; $("step1").hidden = false; };

// the theme, shared with the program pages (launcher/server.py /api/ui); this page itself always in its dark look
let theme = "system";
function applyTheme() {
  const dark = theme === "dark" || (theme === "system" && matchMedia("(prefers-color-scheme: dark)").matches);
  document.documentElement.dataset.theme = dark ? "dark" : "light";
  $("theme").value = theme;
}
fetch("/api/ui").then(r => r.json()).then(r => { theme = r.theme || "system"; applyTheme(); }).catch(() => applyTheme());
matchMedia("(prefers-color-scheme: dark)").addEventListener("change", applyTheme);
$("theme").onchange = e => { theme = e.target.value; applyTheme(); fetch("/api/ui?theme=" + theme).catch(() => { }); };

// About: the desktop app's own window, else this page's tab
fetch("/api/version").then(r => r.json()).then(r => { $("ver").textContent = "· v" + r.app_version; }).catch(() => { });
$("about").onclick = e => {
  e.preventDefault();
  if (window.pywebview && window.pywebview.api && window.pywebview.api.show_about) window.pywebview.api.show_about();
  else location.href = "/about?lang=" + lang;
};

// the welcome video: once a run of the app (not after a reload), silent; a click, a key or its end goes to the page
// (9 s at most); none where the system asks for less motion
{
  const box = $("intro"), vid = $("introvid");
  let seen = false;
  try { seen = sessionStorage.getItem("pf_intro") === "1"; sessionStorage.setItem("pf_intro", "1"); } catch (e) { /* none */ }
  const still = window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (!seen && !still) {
    let done = false;
    // under the video the backdrop is its last frame, sharp (body.intro); at its end the video goes at once (the same
    // picture stays), then the backdrop dims / blurs and the card rises (CSS transitions); skipped early: it fades
    const end = () => {
      if (done) return;
      done = true;
      const atEnd = vid.ended || (vid.duration && vid.currentTime >= vid.duration - 0.15);
      if (atEnd) box.remove(); else { box.classList.add("out"); setTimeout(() => box.remove(), 650); }
      requestAnimationFrame(() => requestAnimationFrame(() => document.body.classList.remove("intro")));
      document.removeEventListener("keydown", end);
      setTimeout(() => {
        const b = document.querySelector("#step1:not([hidden]) button, #step2:not([hidden]) button");
        if (b) b.focus();
      }, 900);
    };
    document.body.classList.add("intro");
    box.hidden = false;
    vid.src = "/intro.mp4";
    vid.onended = end; vid.onerror = end; box.onclick = end;
    document.addEventListener("keydown", end);
    setTimeout(end, 9000);
    const p = vid.play();
    if (p && p.catch) p.catch(end);
  } else box.remove();
}
