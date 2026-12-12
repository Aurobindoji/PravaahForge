"""netedit: the drawing's coordinates to latitude / longitude and back."""


# ---------------------------------------------------------------- coordinates
def converters(st):
    """(to_latlng([[x, y], ...]) -> [[lat, lon], ...], to_xy([[lat, lon], ...]) -> [[x, y], ...]). Without an EPSG
    (local drawing coordinates) metres are laid out around 0 deg / 0 deg (no background map). A network placed on
    the map (place) is shifted by st["shift"] metres in its EPSG; x, y stay the drawing's."""
    if st.get("epsg"):
        from pyproj import Transformer
        fwd = Transformer.from_crs(st["epsg"], 4326, always_xy=True)
        inv = Transformer.from_crs(4326, st["epsg"], always_xy=True)
        dx, dy = st.get("shift") or (0.0, 0.0)

        def to_ll(pts):
            if not pts:
                return []
            lon, lat = fwd.transform([p[0] + dx for p in pts], [p[1] + dy for p in pts])
            return [[round(a, 7), round(b, 7)] for a, b in zip(lat, lon)]

        def to_xy(pts):
            if not pts:
                return []
            x, y = inv.transform([p[1] for p in pts], [p[0] for p in pts])
            return [[round(a - dx, 3), round(b - dy, 3)] for a, b in zip(x, y)]
        return to_ll, to_xy
    x0, y0 = st.get("origin") or (0.0, 0.0)
    return (lambda pts: [[round((p[1] - y0) / 110574.0, 8), round((p[0] - x0) / 111320.0, 8)] for p in pts],
            lambda pts: [[round(p[1] * 111320.0 + x0, 3), round(p[0] * 110574.0 + y0, 3)] for p in pts])


def epsg_warning(epsg, xys):
    """A line saying the drawing's coordinates cannot be in this EPSG, or None (12-Dec-2026: a drawing in local
    coordinates - x -2485, y 886 - imported as EPSG 32644 lands near the equator, in the sea): the middle of the
    junctions, taken in that EPSG, falls outside the area the EPSG is made for (pyproj area_of_use, 1 deg spare)."""
    if not epsg or not xys:
        return None
    try:
        from pyproj import CRS, Transformer
        area = CRS.from_epsg(int(epsg)).area_of_use
        xs = sorted(p[0] for p in xys)
        ys = sorted(p[1] for p in xys)
        x, y = xs[len(xs) // 2], ys[len(ys) // 2]
        lon, lat = Transformer.from_crs(int(epsg), 4326, always_xy=True).transform(x, y)
    except Exception:
        return None
    if area is None:
        return None
    ok = (area.west - 1 <= lon <= area.east + 1) and (area.south - 1 <= lat <= area.north + 1)
    if ok and lon == lon and lat == lat:                       # (NaN: not a place at all)
        return None
    where = f"{lat:.3f}, {lon:.3f}" if lat == lat and lon == lon else "nowhere"
    return (f"Coordinates : the drawing's middle ({x:,.1f}, {y:,.1f}) in EPSG {epsg} is at {where} - outside the "
            f"area EPSG {epsg} is for (lon {area.west:g} to {area.east:g}, lat {area.south:g} to {area.north:g}); the drawing is likely in local coordinates (choose 'local') or "
            f"another EPSG")
