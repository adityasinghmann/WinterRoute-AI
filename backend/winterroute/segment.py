"""Split a route polyline into ~fixed-length segments with distance offsets."""
from .geo import haversine_km, interpolate


def segment_route(geometry, target_km=10.0):
    """Return segments: dicts with midpoint, start/end km and length.

    Long routes get ~target_km segments; each segment is later evaluated at the
    forecast hour when the vehicle is expected to be on it.
    """
    if len(geometry) < 2:
        raise ValueError("route geometry needs at least two points")
    cum = [0.0]
    for a, b in zip(geometry, geometry[1:]):
        cum.append(cum[-1] + haversine_km(a, b))
    total = cum[-1]
    n = max(1, round(total / target_km))
    seg_len = total / n

    def point_at(km):
        for i in range(1, len(cum)):
            if cum[i] >= km:
                span = cum[i] - cum[i - 1]
                f = 0 if span == 0 else (km - cum[i - 1]) / span
                return interpolate(geometry[i - 1], geometry[i], f)
        return geometry[-1]

    segments = []
    for i in range(n):
        s, e = i * seg_len, (i + 1) * seg_len
        mid = point_at((s + e) / 2)
        segments.append({
            "index": i, "start_km": s, "end_km": e, "length_km": seg_len,
            "lat": mid[0], "lon": mid[1],
            "path": [point_at(s), mid, point_at(e)],
        })
    return segments, total
