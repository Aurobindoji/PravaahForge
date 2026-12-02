// HTML made safe by default (BLUEPRINT 2.7): every value put into html`...` is escaped; only raw(...) passes as it is.
// So a name from a drawing or a KML can never become markup or code on the page (the page's CSP stops code anyway).

const RAW = Symbol("raw");

export function esc(v) {
  return String(v ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

export function raw(s) {
  return { [RAW]: true, s: String(s) };
}

function part(v) {
  if (v && v[RAW]) return v.s;
  if (Array.isArray(v)) return v.map(part).join("");
  return esc(v);
}

export function html(strings, ...values) {
  let out = strings[0];
  values.forEach((v, i) => { out += part(v) + strings[i + 1]; });
  return raw(out);
}

// put the result of html`` into an element
export function render(el, h) {
  el.innerHTML = h && h[RAW] ? h.s : esc(h);
}
