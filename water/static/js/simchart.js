// The simulation's small charts (as the old app): a line per series over the hours, the hour shown now marked, a
// guide line (e.g. the lowest head); a mouse on an hour tells every series' value there. Built as SVG elements (text
// by textContent - names given on the page are never markup). The water program's only charts.

const NS = "http://www.w3.org/2000/svg";
function el(tag, attrs, text) {
  const e = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs || {})) e.setAttribute(k, v);
  if (text != null) e.textContent = text;
  return e;
}
const f2 = v => (v == null || Number.isNaN(v) ? "-" : (Math.round(v * 100) / 100).toString());

// [lo, hi] of the values with a margin (pad, a share of the span); floor0: not below 0
export function range(vals, pad = 0.05, floor0 = false) {
  const f = vals.filter(v => v != null && !Number.isNaN(v));
  if (!f.length) return [0, 1];
  let lo = Math.min(...f), hi = Math.max(...f);
  if (hi - lo < 1e-6) { lo -= 1; hi += 1; }
  const d = (hi - lo) * pad;
  return [floor0 ? Math.max(0, lo - d) : lo - d, hi + d];
}

// series lying on top of each other (tanks sized alike, filled in the same hours): one line named after all of them
export function group(series, tol) {
  const out = [];
  for (const s of series) {
    const g = out.find(o => o.values.length === s.values.length && o.values.every((v, h) => Math.abs((v ?? 0) - (s.values[h] ?? 0)) <= tol));
    if (g) g.names.push(s.name); else out.push({ ...s, names: [s.name] });
  }
  return out.map(o => ({ ...o, name: o.names.join(", ") }));
}

// series [{name, color, values}], the y range, the unit, a guide value (dashed red) or null, the hour marked or null,
// hourName(h) for the hover text -> an <svg> element
export function chart(series, lo, hi, unit, guide, mark, hourName) {
  const n = Math.max(...series.map(s => s.values.length), 2);
  const W = 330, H = 130, Lm = 40, B = 18, T = 10, R = 8, FS = 11;    // FS: the axes' text (9 was too small in a popup)
  const x = h => Lm + (W - Lm - R) * h / (n - 1);
  const y = v => T + (H - T - B) * (1 - (v - lo) / ((hi - lo) || 1));
  const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, width: "100%", role: "img", class: "simchart" });
  for (const v of [lo, (lo + hi) / 2, hi]) {
    svg.append(el("line", { x1: Lm, x2: W - R, y1: y(v), y2: y(v), class: "grid" }),
      el("text", { x: Lm - 3, y: y(v) + 3, "font-size": FS, "text-anchor": "end", class: "ax" }, f2(v)));
  }
  const step = n > 48 ? 12 : 6;
  for (let h = 0; h < n; h += step) svg.append(el("text", { x: x(h), y: H - 4, "font-size": FS, "text-anchor": "middle", class: "ax" }, String(h)));
  if (guide != null && guide >= lo && guide <= hi) svg.append(el("line", { x1: Lm, x2: W - R, y1: y(guide), y2: y(guide), class: "guide" }));
  if (mark != null) svg.append(el("line", { x1: x(mark), x2: x(mark), y1: T, y2: H - B, class: "mark" }));
  for (const s of series) {
    const pl = el("polyline", { fill: "none", stroke: s.color, "stroke-width": 1.7,
      points: s.values.map((v, h) => `${x(h).toFixed(1)},${y(v ?? lo).toFixed(1)}`).join(" ") });
    pl.append(el("title", {}, s.name));
    svg.append(pl);
  }
  const wd = (W - Lm - R) / Math.max(n - 1, 1);               // an hour's strip: every series' value at that hour
  for (let h = 0; h < n; h++) {
    const r = el("rect", { x: (x(h) - wd / 2).toFixed(1), y: T, width: wd.toFixed(1), height: H - T - B, fill: "transparent" });
    r.append(el("title", {}, `${hourName ? hourName(h) : h}\n${series.map(s => `${s.name}: ${f2(s.values[h])} ${unit}`).join("\n")}`));
    svg.append(r);
  }
  svg.append(el("text", { x: Lm + 3, y: T + 8, "font-size": FS, class: "ax" }, unit));
  return svg;
}
