"""Multi-objective departure-time x route optimisation.

For every candidate departure (default every 15 min) and every route we simulate
the trip segment by segment: each segment is evaluated with the forecast for the
moment the commuter is expected to be there, its speed is capped at a
visibility-based safe speed, and that slower speed pushes later segments further
in time. This is the "spatiotemporal" part: the same route can be safe at 09:30
and dangerous at 07:00, and fog slowing you down changes which hour you meet
further along the road.
"""
from datetime import datetime, timedelta, timezone

from .risk import PROFILES, segment_risk

TOLERANCE_WEIGHTS = {  # (risk weight, time weight, idle-wait weight)
    "cautious": (1.0, 0.25, 0.10),
    "balanced": (0.75, 0.5, 0.15),
    "fast":     (0.45, 0.9, 0.20),
}
RISK_LEVELS = [(30, "low"), (55, "moderate"), (75, "high"), (101, "severe")]


def risk_level(score):
    for limit, name in RISK_LEVELS:
        if score < limit:
            return name
    return "severe"


def _uncertainty_scale(lead_hours):
    # fog visibility forecasts are notoriously uncertain; widen with lead time
    return min(2.5, 1.4 + 0.03 * max(0.0, lead_hours))


def simulate(route, segments, forecast, depart_ts, profile, detail=False):
    p = PROFILES[profile]
    route_speed = min(p["vmax"], route["distance_km"] / (route["base_duration_min"] / 60))
    t = float(depart_ts)
    seg_out, weighted, worst, lo_w, hi_w = [], 0.0, 0.0, 0.0, 0.0
    dominant_count = {}
    for seg in segments:
        wx = forecast.sample(seg["lat"], seg["lon"], t)
        r = segment_risk(wx, profile)
        unc = _uncertainty_scale(wx.get("lead_hours", 0))
        r_pess = segment_risk(wx, profile, vis_scale=1 / unc)["risk"]
        r_opt = segment_risk(wx, profile, vis_scale=unc)["risk"]
        speed = max(8.0, min(route_speed, r["safe_speed"]))
        minutes = seg["length_km"] / speed * 60
        weighted += r["risk"] * minutes
        lo_w += r_opt * minutes
        hi_w += r_pess * minutes
        worst = max(worst, r["risk"])
        if r["risk"] >= 20:
            dominant_count[r["dominant"]] = dominant_count.get(r["dominant"], 0) + minutes
        if detail:
            seg_out.append({
                "index": seg["index"], "path": seg["path"], "eta": int(t),
                "risk": round(r["risk"]), "speed_kmh": round(speed),
                "visibility_m": round(r["visibility_m"]), "temperature_c": round(r["temperature_c"], 1),
                "aqi": None if r["aqi"] is None else round(r["aqi"]), "dominant": r["dominant"],
            })
        else:
            seg_out.append(round(r["risk"]))
        t += minutes * 60
    total_min = (t - depart_ts) / 60
    mean = weighted / total_min
    score = 0.65 * mean + 0.35 * worst  # exposure-weighted + worst-stretch penalty
    lo = 0.65 * lo_w / total_min + 0.35 * min(worst, lo_w / total_min * 1.5)
    hi = 0.65 * hi_w / total_min + 0.35 * max(worst, hi_w / total_min)
    return {
        "route_id": route["id"], "depart": int(depart_ts), "arrive": int(t),
        "travel_min": round(total_min, 1), "fog_delay_min": round(total_min - route["distance_km"] / route_speed * 60, 1),
        "risk": round(score, 1), "risk_low": round(min(lo, score), 1), "risk_high": round(max(hi, score), 1),
        "risk_level": risk_level(score), "worst_segment_risk": round(worst),
        "main_hazards": sorted(dominant_count, key=dominant_count.get, reverse=True)[:2],
        "segments": seg_out,
    }


def objective(option, best_base_min, deadline_ts, buffer_min, tolerance, usual_ts=None):
    wr, wt, wi = TOLERANCE_WEIGHTS[tolerance]
    time_pct = (option["travel_min"] - best_base_min) / best_base_min * 100
    slack = (deadline_ts - option["arrive"]) / 60 if deadline_ts else 0
    idle = max(0.0, slack - buffer_min) / 60 * 10  # 10 pts per idle hour
    late = max(0.0, -slack) * 5 if deadline_ts else 0
    # small preference for the commuter's usual time, so calm days keep their routine
    shift = abs(option["depart"] - usual_ts) / 3600 * 3 if usual_ts else 0
    return wr * option["risk"] + wt * time_pct + wi * idle + late + shift


def optimise(routes, route_segments, forecast, *, earliest_ts, latest_ts, deadline_ts=None,
             usual_ts=None, profile="car", tolerance="balanced", step_min=15, buffer_min=10):
    if profile not in PROFILES:
        raise ValueError(f"unknown profile {profile}")
    if tolerance not in TOLERANCE_WEIGHTS:
        raise ValueError(f"unknown tolerance {tolerance}")
    departures = []
    t = earliest_ts
    while t <= latest_ts:
        departures.append(t)
        t += step_min * 60
    if usual_ts and usual_ts not in departures:
        departures.append(usual_ts)
        departures.sort()

    best_base = min(r["base_duration_min"] for r in routes)
    grid = []
    for dep in departures:
        for r in routes:
            opt = simulate(r, route_segments[r["id"]], forecast, dep, profile)
            opt["feasible"] = deadline_ts is None or opt["arrive"] <= deadline_ts - buffer_min * 60
            opt["score"] = round(objective(opt, best_base, deadline_ts, buffer_min, tolerance, usual_ts), 2)
            grid.append(opt)

    feasible = [o for o in grid if o["feasible"]]
    pool = feasible or grid
    best = min(pool, key=lambda o: o["score"])
    warnings = []
    if not feasible:
        warnings.append("No departure in the window arrives before the deadline with the safety buffer; "
                        "showing the least-bad option. Consider leaving earlier or rescheduling.")

    # Pareto front on (risk, travel time) among feasible options
    pareto = []
    for o in sorted(pool, key=lambda o: (o["risk"], o["travel_min"])):
        if not pareto or o["travel_min"] < pareto[-1]["travel_min"]:
            pareto.append(o)

    by_route = {r["id"]: r for r in routes}

    def full(o):
        detailed = simulate(by_route[o["route_id"]], route_segments[o["route_id"]], forecast,
                            o["depart"], profile, detail=True)
        detailed.update(feasible=o["feasible"], score=o["score"])
        return detailed

    baseline_ts = usual_ts or earliest_ts
    baseline = min((o for o in grid if o["depart"] == baseline_ts), key=lambda o: o["travel_min"])
    return {
        "recommended": full(best),
        "baseline": full(baseline),
        "pareto": [{k: o[k] for k in ("route_id", "depart", "risk", "travel_min", "arrive")} for o in pareto],
        "grid": grid,
        "departures": departures,
        "warnings": warnings,
    }


def fmt_local(ts, tz_offset_min=330):
    return (datetime.fromtimestamp(ts, timezone.utc) + timedelta(minutes=tz_offset_min)).strftime("%H:%M")
