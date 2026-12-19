"""Route candidates.

Primary source: OSRM HTTP API (public demo server by default, configurable via
OSRM_URL). Fallback: synthetic straight-line routes with a road-detour factor so the
engine still works offline (marked `synthetic: true`).
"""
import json
import os
import urllib.parse
import urllib.request

from .geo import haversine_km, interpolate

OSRM_URL = os.environ.get("OSRM_URL", "https://router.project-osrm.org")
USER_AGENT = "WinterRouteAI/0.1 (hackathon prototype)"


def _get_json(url, timeout=10):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode())


def osrm_routes(origin, dest, profile="driving", max_alternatives=3):
    coords = f"{origin[1]},{origin[0]};{dest[1]},{dest[0]}"
    q = urllib.parse.urlencode({"alternatives": "true", "overview": "full", "geometries": "geojson", "steps": "true"})
    data = _get_json(f"{OSRM_URL}/route/v1/{profile}/{coords}?{q}")
    if data.get("code") != "Ok":
        raise RuntimeError(f"OSRM error: {data.get('code')}")
    routes = []
    for i, r in enumerate(data["routes"][:max_alternatives]):
        routes.append({
            "id": f"r{i}",
            "name": ("via " + r["legs"][0]["summary"]) if r.get("legs") and r["legs"][0].get("summary") else f"Route {i + 1}",
            "distance_km": r["distance"] / 1000.0,
            "base_duration_min": r["duration"] / 60.0,
            # GeoJSON is [lon, lat]; engine uses (lat, lon)
            "geometry": [(c[1], c[0]) for c in r["geometry"]["coordinates"]],
            "synthetic": False,
        })
    seen = {}
    for r in routes:  # make duplicate summaries distinguishable
        if r["name"] in seen:
            r["name"] = f"{r['name']} (alt, {r['distance_km']:.0f} km)"
        seen[r["name"]] = True
    return routes


def synthetic_routes(origin, dest):
    """Three plausible alternatives: direct, and two bowed detours."""
    d = haversine_km(origin, dest)
    mid = interpolate(origin, dest, 0.5)
    # perpendicular offset in degrees (~8% of distance)
    dlat, dlon = dest[0] - origin[0], dest[1] - origin[1]
    off = 0.08
    variants = [
        ("Direct highway", 0.0, 1.25, 75.0),
        ("Northern bypass", off, 1.38, 70.0),
        ("Southern state road", -off, 1.32, 55.0),
    ]
    routes = []
    for i, (name, k, detour, speed) in enumerate(variants):
        via = (mid[0] - dlon * k, mid[1] + dlat * k)
        pts = [interpolate(origin, via, t / 10) for t in range(10)] + \
              [interpolate(via, dest, t / 10) for t in range(11)]
        dist = d * detour
        routes.append({
            "id": f"r{i}", "name": name, "distance_km": dist,
            "base_duration_min": dist / speed * 60.0,
            "geometry": pts, "synthetic": True,
        })
    return routes


def get_routes(origin, dest, profile="driving"):
    try:
        return osrm_routes(origin, dest, profile)
    except Exception as exc:  # network blocked, rate-limited, etc.
        routes = synthetic_routes(origin, dest)
        for r in routes:
            r["fallback_reason"] = str(exc)[:200]
        return routes
