"""Forecast access: Open-Meteo weather + air quality, with a simulated fallback.

Open-Meteo (https://open-meteo.com) is free for non-commercial use, no key needed;
data is CC BY 4.0 and must be attributed. Air-quality data (CAMS global) is coarse
(~40-45 km), so pollution values are regional, not street level.
"""
import bisect
import json
import math
import os
import time
import urllib.parse
import urllib.request

from .geo import grid_key

WEATHER_URL = os.environ.get("OPEN_METEO_URL", "https://api.open-meteo.com/v1/forecast")
AQ_URL = os.environ.get("OPEN_METEO_AQ_URL", "https://air-quality-api.open-meteo.com/v1/air-quality")
WEATHER_VARS = ["visibility", "temperature_2m", "relative_humidity_2m", "dew_point_2m",
                "precipitation", "wind_speed_10m", "weather_code"]
AQ_VARS = ["pm2_5", "pm10", "us_aqi"]
BATCH = 50  # locations per Open-Meteo request


class Forecast:
    """Hourly forecasts for a set of grid cells; values interpolated in time."""

    def __init__(self, cells, source, fetched_at=None):
        self.cells = cells  # {(lat, lon): {"time": [unix], var: [values]}}
        self.source = source
        self.fetched_at = fetched_at or int(time.time())

    def sample(self, lat, lon, t):
        cell = self.cells.get(grid_key(lat, lon))
        if cell is None:  # nearest cell
            key = min(self.cells, key=lambda k: (k[0] - lat) ** 2 + (k[1] - lon) ** 2)
            cell = self.cells[key]
        times = cell["time"]
        i = bisect.bisect_right(times, t)
        i0, i1 = max(0, i - 1), min(len(times) - 1, i)
        f = 0.0 if i0 == i1 else (t - times[i0]) / (times[i1] - times[i0])
        f = min(1.0, max(0.0, f))
        out = {}
        for var, vals in cell.items():
            if var == "time":
                continue
            a, b = vals[i0], vals[i1]
            if a is None or b is None:
                out[var] = a if b is None else b
            elif var == "weather_code":
                out[var] = a if f < 0.5 else b
            else:
                out[var] = a + (b - a) * f
        out["lead_hours"] = (t - self.fetched_at) / 3600.0
        return out

    def to_json(self):
        return {"source": self.source, "fetched_at": self.fetched_at,
                "cells": [{"lat": k[0], "lon": k[1], **v} for k, v in self.cells.items()]}

    @classmethod
    def from_json(cls, data):
        cells = {(c["lat"], c["lon"]): {k: v for k, v in c.items() if k not in ("lat", "lon")}
                 for c in data["cells"]}
        return cls(cells, data["source"], data["fetched_at"])


def _get_json(url, timeout=15):
    req = urllib.request.Request(url, headers={"User-Agent": "WinterRouteAI/0.1"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode())


def _fetch(url, keys, variables, days):
    out = {}
    for start in range(0, len(keys), BATCH):
        chunk = keys[start:start + BATCH]
        q = urllib.parse.urlencode({
            "latitude": ",".join(str(k[0]) for k in chunk),
            "longitude": ",".join(str(k[1]) for k in chunk),
            "hourly": ",".join(variables), "timeformat": "unixtime",
            "timezone": "GMT", "forecast_days": days, "past_hours": 2,
        })
        data = _get_json(f"{url}?{q}")
        if isinstance(data, dict):
            data = [data]
        for key, loc in zip(chunk, data):
            out[key] = loc["hourly"]
    return out


def fetch_open_meteo(points, days=2):
    keys = sorted({grid_key(lat, lon) for lat, lon in points})
    weather = _fetch(WEATHER_URL, keys, WEATHER_VARS, days)
    try:
        aq = _fetch(AQ_URL, keys, AQ_VARS, min(days, 5))
    except Exception:
        aq = {}
    cells = {}
    for k in keys:
        cell = dict(weather[k])
        if k in aq:
            aq_by_t = dict(zip(aq[k]["time"], zip(*[aq[k][v] for v in AQ_VARS])))
            for j, v in enumerate(AQ_VARS):
                cell[v] = [aq_by_t.get(t, (None,) * len(AQ_VARS))[j] for t in cell["time"]]
        cells[k] = cell
    return Forecast(cells, "open-meteo")


def simulated_forecast(points, start=None, hours=36, seed=7):
    """Deterministic winter-morning scenario (dense radiation fog at dawn lifting
    mid-morning, worse in low-lying cells). Used for offline demos and tests and
    always labelled `simulated` in API output."""
    start = int(start or time.time()) // 3600 * 3600 - 2 * 3600
    keys = sorted({grid_key(lat, lon) for lat, lon in points})
    cells = {}
    for k in keys:
        # spatial "fog-proneness" 0..1 from a smooth pseudo-random field
        prone = 0.5 + 0.5 * math.sin(k[0] * 9.1 + seed) * math.cos(k[1] * 7.3 + seed)
        series = {v: [] for v in WEATHER_VARS + AQ_VARS}
        series["time"] = []
        for h in range(hours):
            t = start + h * 3600
            ist_hour = ((t / 3600) + 5.5) % 24  # local time in India
            # fog density peaks ~06:30 local, lifts by ~10:00
            fogginess = max(0.0, math.cos((ist_hour - 6.5) / 24 * 2 * math.pi)) ** 3
            fogginess *= 0.8 + 0.2 * prone
            vis = 20000 * (1 - fogginess) ** 2.8 + 40
            temp = 9 + 8 * math.sin((ist_hour - 9) / 24 * 2 * math.pi) - 2 * prone
            rh = min(100, 70 + 30 * fogginess)
            aqi = 160 + 140 * fogginess + 40 * prone
            series["time"].append(t)
            series["visibility"].append(round(vis))
            series["temperature_2m"].append(round(temp, 1))
            series["relative_humidity_2m"].append(round(rh))
            series["dew_point_2m"].append(round(temp - (100 - rh) / 5, 1))
            series["precipitation"].append(0.0)
            series["wind_speed_10m"].append(round(3 + 6 * (1 - fogginess), 1))
            series["weather_code"].append(45 if vis < 1000 else 3)
            series["us_aqi"].append(round(aqi))
            series["pm2_5"].append(round(aqi * 0.6, 1))
            series["pm10"].append(round(aqi * 1.0, 1))
        cells[k] = series
    return Forecast(cells, "simulated", fetched_at=start + 2 * 3600)


def get_forecast(points, mode="live"):
    if mode == "simulated":
        return simulated_forecast(points)
    return fetch_open_meteo(points)
