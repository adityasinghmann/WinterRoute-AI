"""End-to-end planning: routes -> segments -> forecast -> optimise -> explain."""
import time
from datetime import datetime, timedelta, timezone

from . import store
from .forecast import Forecast, fetch_open_meteo, simulated_forecast
from .geo import grid_key, haversine_km
from .optimizer import optimise
from .routing import get_routes
from .segment import segment_route

MAX_WINDOW_H = 8
MAX_LEAD_DAYS = 3  # Open-Meteo forecast_days requested in forecast.py


def _clamp(value, lo, hi, default):
    try:
        return max(lo, min(hi, type(default)(value)))
    except (TypeError, ValueError):
        return default


def _ts(value):
    return int(datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp())


def _tz_offset_min(value):
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    off = dt.utcoffset()
    return int(off.total_seconds() // 60) if off is not None else 330


def load_forecast(points, mode, start_ts):
    """Return (forecast, cache_stats). Live data is read through the DynamoDB cache."""
    keys = sorted({grid_key(lat, lon) for lat, lon in points})
    if mode == "simulated":
        return simulated_forecast(points, start=min(start_ts, time.time())), \
            {"cells": len(keys), "from_cache": 0, "fetched": 0, "cache_enabled": False}
    cached, oldest = store.get_cached_cells(keys)
    hits = len(cached)
    missing = [k for k in keys if k not in cached]
    if missing:
        fresh = fetch_open_meteo(missing)
        store.put_cached_cells(fresh.cells, fresh.fetched_at)
        cached.update(fresh.cells)
        oldest = min(oldest or fresh.fetched_at, fresh.fetched_at)
    stats = {"cells": len(keys), "from_cache": hits, "fetched": len(missing),
             "cache_enabled": bool(store.FORECAST_TABLE)}
    return Forecast(cached, "open-meteo", fetched_at=oldest or int(time.time())), stats


def route_cells(origin, dest, segment_km=8.0):
    """Grid cells a commute passes through (stored with saved commutes for ingestion)."""
    cells = set()
    for r in get_routes(origin, dest, "driving"):
        segs, _ = segment_route(r["geometry"], segment_km)
        cells.update(grid_key(s["lat"], s["lon"]) for s in segs)
    return sorted(cells)


def validate(req):
    for k in ("origin", "destination"):
        p = req.get(k) or {}
        if not (-90 <= float(p.get("lat", 999)) <= 90 and -180 <= float(p.get("lon", 999)) <= 180):
            raise ValueError(f"{k} needs valid lat/lon")


def plan(req, now=None):
    validate(req)
    now = int(now or time.time())
    origin = (float(req["origin"]["lat"]), float(req["origin"]["lon"]))
    dest = (float(req["destination"]["lat"]), float(req["destination"]["lon"]))
    t_start = time.time()
    profile = req.get("profile", "car")
    tolerance = req.get("tolerance", "balanced")
    mode = req.get("mode", "live")
    if mode not in ("live", "simulated"):
        raise ValueError("mode must be live or simulated")
    step = _clamp(req.get("step_min", 15), 5, 60, 15)
    buffer_min = _clamp(req.get("buffer_min", 10), 0, 120, 10)
    segment_km = _clamp(req.get("segment_km", 8), 2.0, 50.0, 8.0)
    if haversine_km(origin, dest) > 400:
        raise ValueError("WinterRoute plans daily commutes up to 400 km")

    routes = get_routes(origin, dest, "driving")
    seg_by_route = {}
    for r in routes:
        segs, geo_km = segment_route(r["geometry"], target_km=segment_km)
        scale = r["distance_km"] / geo_km if geo_km else 1.0  # road length vs polyline length
        for s in segs:
            s["length_km"] *= scale
        seg_by_route[r["id"]] = segs

    tz = _tz_offset_min(req.get("deadline") or req.get("earliest") or "2000-01-01T00:00:00+05:30")
    earliest = _ts(req["earliest"]) if req.get("earliest") else (now // 900 + 1) * 900
    deadline = _ts(req["deadline"]) if req.get("deadline") else None
    fastest = min(r["base_duration_min"] for r in routes)
    if req.get("latest"):
        latest = _ts(req["latest"])
    elif deadline:
        latest = deadline - int(fastest * 60) - buffer_min * 60
    else:
        latest = earliest + 4 * 3600
    latest = max(earliest, min(latest, earliest + MAX_WINDOW_H * 3600))
    usual = _ts(req["usual_departure"]) if req.get("usual_departure") else None
    if deadline and deadline <= earliest:
        raise ValueError("deadline must be after the earliest departure")
    if mode == "live" and not (now - 3600 <= earliest <= now + (MAX_LEAD_DAYS - 1) * 86400):
        raise ValueError("live forecasts cover departures from now up to 2 days ahead")

    points = [(s["lat"], s["lon"]) for segs in seg_by_route.values() for s in segs]
    forecast, cache_stats = load_forecast(points, mode, earliest)

    opt = optimise(routes, seg_by_route, forecast, earliest_ts=earliest, latest_ts=latest,
                      deadline_ts=deadline, usual_ts=usual, profile=profile, tolerance=tolerance,
                      step_min=step, buffer_min=buffer_min)

    warnings = list(opt["warnings"])
    if any(r.get("synthetic") for r in routes):
        warnings.append("Road routing service unavailable: routes are approximate straight-line estimates.")
    if mode == "simulated":
        warnings.append("Simulated weather scenario for demonstration, not a real forecast.")
    age_min = (now - forecast.fetched_at) / 60
    lead_h = (earliest - forecast.fetched_at) / 3600

    # Compact fog layer for the animated map: visibility & AQI per cell per hour
    t0, t1 = earliest - 3600, latest + 4 * 3600
    layer = []
    for (lat, lon), c in forecast.cells.items():
        idx = [i for i, t in enumerate(c["time"]) if t0 <= t <= t1]
        layer.append({"lat": lat, "lon": lon,
                      "visibility": [c["visibility"][i] for i in idx],
                      "aqi": [c.get("us_aqi", [None] * len(c["time"]))[i] for i in idx]})
    layer_times = [t for t in next(iter(forecast.cells.values()))["time"] if t0 <= t <= t1]

    result = {
        "request": {**req, "profile": profile, "tolerance": tolerance, "mode": mode,
                    "deadline_local": (datetime.fromtimestamp(deadline, timezone.utc) + timedelta(minutes=tz)).strftime("%H:%M")
                    if deadline else None, "tz_offset_min": tz},
        "routes": [{"id": r["id"], "name": r["name"], "distance_km": round(r["distance_km"], 1),
                    "base_duration_min": round(r["base_duration_min"], 1), "synthetic": r.get("synthetic", False),
                    "segments": [s["path"] for s in seg_by_route[r["id"]]]} for r in routes],
        "recommended": opt["recommended"],
        "baseline": opt["baseline"],
        "pareto": opt["pareto"],
        "departures": opt["departures"],
        "grid": [{k: o[k] for k in ("route_id", "depart", "arrive", "travel_min", "risk", "risk_low", "risk_high",
                                    "risk_level", "feasible", "score", "segments")} for o in opt["grid"]],
        "fog_layer": {"times": layer_times, "cells": layer},
        "freshness": {"source": forecast.source, "fetched_at": forecast.fetched_at,
                      "age_min": round(age_min), "lead_hours": round(lead_h, 1),
                      "aq_resolution_note": "Air quality from CAMS global (~45 km grid): regional, not street level.",
                      "cache": cache_stats},
        "warnings": warnings,
        "generated_at": now,
    }
    result["compute_ms"] = round((time.time() - t_start) * 1000)
    return result
