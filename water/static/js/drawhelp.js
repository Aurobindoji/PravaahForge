// Drawing on the map with Leaflet.draw - one shape at a time, for the tools (tools.js) and the KML drawing (drawkml.js).
// Lines and areas with the mouse as the old app: Leaflet.draw's own clicks lose points with Leaflet 1.9 (Chrome counts
// as touch; a press and release apart counted as a drag) - here every left press + release within CLICK_TOL_PX is a
// point where the button went down; a longer drag pans the map. One click on the last point (a line) / the first
// point (an area) finishes it, and Enter; Esc gives it up.
/* global L */
import { map, mapMode } from "./map.js";

const CLICK_TOL_PX = 20;
let active = null;              // {handler, done(latlngs | latlng), shape}

L.Draw.Polyline.prototype._onMouseDown = function () { };
L.Draw.Polyline.prototype._onMouseUp = function () { };

{
  const c = map.getContainer();
  const poly = () => active && active.handler.addVertex && active.handler._markers;
  let down = null;
  c.addEventListener("pointerdown", e => {
    down = null;
    if (e.pointerType !== "mouse" || e.button !== 0 || !poly() || e.target.closest(".leaflet-control")) return;
    down = { x: e.clientX, y: e.clientY, ll: map.mouseEventToLatLng(e) };
  }, true);
  c.addEventListener("pointerup", e => {
    const d = down;
    down = null;
    if (!d || e.pointerType !== "mouse" || e.button !== 0 || !poly()) return;
    if (Math.hypot(e.clientX - d.x, e.clientY - d.y) > CLICK_TOL_PX) return;          // a drag: the map was panned
    const h = active.handler, ms = h._markers;
    const mk = ms.find(m => m.getElement() && m.getElement().contains(e.target));
    if (mk) {
      const i = ms.indexOf(mk), line = h.type === L.Draw.Polyline.TYPE;
      if (line ? i === ms.length - 1 && ms.length >= 2 : i === 0 && ms.length >= 3) {
        e.stopPropagation();
        h._finishShape();
        return;
      }
      if (line ? i === ms.length - 1 : i === 0) return;                              // too few points yet
      h.addVertex(mk.getLatLng());
    } else h.addVertex(d.ll);
  }, true);
}

document.addEventListener("keydown", e => {
  if (!active) return;
  const h = active.handler;
  if (e.key === "Escape") { stop(); return; }
  if (e.key === "Enter" && h._markers && h._markers.length >= (h.type === L.Draw.Polyline.TYPE ? 2 : 3)) h._finishShape();
});

map.on(L.Draw.Event.CREATED, e => {
  const a = active;
  active = null;
  mapMode.drawing = false;
  if (!a) return;
  const ll = a.shape === "point" ? e.layer.getLatLng() : a.shape === "polygon" ? e.layer.getLatLngs()[0] : e.layer.getLatLngs();
  a.done(ll);
});
map.on(L.Draw.Event.DRAWSTOP, () => {
  if (active && active.onStop) active.onStop();
  if (active) { active = null; }
  mapMode.drawing = false;
});

// draw one shape ("point" / "line" / "polygon"); done(latlng or latlngs) when finished
export function draw(shape, look, done, onStop) {
  stop();
  const o = { shapeOptions: { color: look.color, weight: 3 } };
  const handler = shape === "point" ? new L.Draw.Marker(map, look.icon ? { icon: look.icon } : {})
    : shape === "polygon" ? new L.Draw.Polygon(map, o) : new L.Draw.Polyline(map, o);
  active = { handler, done, shape, onStop };
  mapMode.drawing = true;
  handler.enable();
}

export function stop() {
  mapMode.drawing = false;
  if (active) { const a = active; active = null; a.handler.disable(); }
}

export const drawing = () => !!active;
