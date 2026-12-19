"""End-to-end planning: routes -> segments -> forecast -> optimise -> explain."""
import time
from datetime import datetime, timedelta, timezone

from . import store
from .forecast import Forecast, fetch_open_meteo, simulated_forecast
from .geo import grid_key
from .optimizer import optimise
from .routing import get_routes
from .segment import segment_route

MAX_WINDOW_H = 8


def _ts(value):
    return int(datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp())


def _tz_offset_min(value):
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    off = dt.utcoffset()
    return int(off.total_seconds() // 60) if off is not None else 330


def load_forecast(points, mode, start_ts):
    keys = sorted({grid_key(lat, lon) for lat, lon in points})
    if mode == "simulated":
        return simulated_forecast(points, start=min(start_ts, time.time()))
    cached, oldest = store.get_cached_cells(keys)
    missing = [k for k in keys if k not in cached]
    if missing:
        fresh = fetch_open_meteo(missing)
        store.put_cached_cells(fresh.cells, fresh.fetched_at)
        cached.update(fresh.cells)
        oldest = min(oldest or fresh.fetched_at, fresh.fetched_at)
    return Forecast(cached, "open-meteo", fetched_at=oldest or int(time.time()))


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
    profile = req.get("profile", "car")
    tolerance = req.get("tolerance", "balanced")
    mode = req.get("mode", "live")
    step = int(req.get("step_min", 15))
    buffer_min = int(req.get("buffer_min", 10))

    routes = get_routes(origin, dest, "driving")
    seg_by_route = {}
    for r in routes:
        segs, geo_km = segment_route(r["geometry"], target_km=float(req.get("segment_km", 8)))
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

    points = [(s["lat"], s["lon"]) for segs in seg_by_route.values() for s in segs]
    forecast = load_forecast(points, mode, earliest)

    result = optimise(routes, seg_by_route, forecast, earliest_ts=earliest, latest_ts=latest,
                      deadline_ts=deadline, usual_ts=usual, profile=profile, tolerance=tolerance,
                      step_min=step, buffer_min=buffer_min)

    warnings = list(result["warnings"])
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

    return {
        "request": {**req, "profile": profile, "tolerance": tolerance, "mode": mode,
                    "deadline_local": (datetime.fromtimestamp(deadline, timezone.utc) + timedelta(minutes=tz)).strftime("%H:%M")
                    if deadline else None, "tz_offset_min": tz},
        "routes": [{"id": r["id"], "name": r["name"], "distance_km": round(r["distance_km"], 1),
                    "base_duration_min": round(r["base_duration_min"], 1), "synthetic": r.get("synthetic", False),
                    "segments": [s["path"] for s in seg_by_route[r["id"]]]} for r in routes],
        "recommended": result["recommended"],
        "baseline": result["baseline"],
        "pareto": result["pareto"],
        "departures": result["departures"],
        "grid": [{k: o[k] for k in ("route_id", "depart", "arrive", "travel_min", "risk", "risk_low", "risk_high",
                                    "risk_level", "feasible", "score", "segments")} for o in result["grid"]],
        "fog_layer": {"times": layer_times, "cells": layer},
        "freshness": {"source": forecast.source, "fetched_at": forecast.fetched_at,
                      "age_min": round(age_min), "lead_hours": round(lead_h, 1),
                      "aq_resolution_note": "Air quality from CAMS global (~45 km grid): regional, not street level."},
        "warnings": warnings,
        "generated_at": now,
    }
