// The server's calls. Every POST carries this run's token (written into the page by the server).

const TOKEN = (document.querySelector('meta[name="app-token"]') || {}).content || "";

export async function get(path, params) {
  const q = params ? "?" + new URLSearchParams(params).toString() : "";
  const r = await fetch(path + q);
  return r.json();
}

export async function post(path, body) {
  const r = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-App-Token": TOKEN },
    body: JSON.stringify(body || {}),
  });
  return r.json();
}

// A KML / KMZ file picked on the page -> the KML's text (a KMZ is unpacked by the server).
export async function kmlText(f) {
  if (!/\.kmz$/i.test(f.name)) return f.text();
  const b = new Uint8Array(await f.arrayBuffer());
  let s = "";
  for (let i = 0; i < b.length; i += 0x8000) s += String.fromCharCode.apply(null, b.subarray(i, i + 0x8000));
  const r = await post("/api/kmz", { b64: btoa(s) });
  if (!r.ok) throw new Error(r.log);
  return r.kml;
}
