"""Time-dependent hazard model for one road segment.

All weights are hand-tuned heuristics (documented in docs/RISK_MODEL.md), not a
trained or validated crash model. Outputs are 0..100 risk scores for comparing
options, not probabilities of an accident.
"""
import math

G_DRY, G_ICE = 4.5, 2.0  # comfortable braking deceleration, m/s^2

PROFILES = {
    # weights per hazard; reaction time (s); max cruise speed (km/h)
    "car":         {"visibility": 0.85, "ice": 0.60, "air": 0.15, "cold": 0.00, "rain": 0.30,
                    "reaction_s": 2.0, "vmax": 90},
    "two_wheeler": {"visibility": 0.95, "ice": 0.85, "air": 0.45, "cold": 0.40, "rain": 0.50,
                    "reaction_s": 2.0, "vmax": 60},
    "bus":         {"visibility": 0.80, "ice": 0.50, "air": 0.25, "cold": 0.05, "rain": 0.25,
                    "reaction_s": 2.2, "vmax": 70},
}


def clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))


def safe_speed_kmh(visibility_m, reaction_s, decel):
    """Highest speed at which a driver can stop within the usable sight distance.

    Solves v*t_r + v^2/(2a) = d with d = half the reported visibility (a driver
    must perceive and identify an obstacle, not merely see the end of the fog).
    """
    d = max(10.0, visibility_m * 0.5)
    v = decel * (-reaction_s + math.sqrt(reaction_s ** 2 + 2 * d / decel))
    return v * 3.6


def wind_chill_c(temp_c, wind_kmh):
    if temp_c > 10 or wind_kmh < 4.8:
        return temp_c
    w = wind_kmh ** 0.16
    return 13.12 + 0.6215 * temp_c - 11.37 * w + 0.3965 * temp_c * w


def hazards(wx, profile, ride_speed_kmh=40):
    """Return individual hazard intensities 0..1 for one forecast sample."""
    vis = wx.get("visibility")
    vis = 20000.0 if vis is None else max(1.0, vis)
    temp = wx.get("temperature_2m", 10.0) or 10.0
    rh = wx.get("relative_humidity_2m", 60.0) or 60.0
    precip = wx.get("precipitation", 0.0) or 0.0
    aqi = wx.get("us_aqi")
    wind = wx.get("wind_speed_10m", 5.0) or 5.0

    h = {}
    # Fog: log-scale between 2 km (no effect) and 40 m (near zero visibility)
    h["visibility"] = clamp((math.log(2000) - math.log(vis)) / (math.log(2000) - math.log(40)))
    # Ice/frost: near or below freezing plus moisture
    moisture = clamp((rh - 75) / 20) if precip < 0.1 else 1.0
    h["ice"] = clamp((2.0 - temp) / 4.0) * moisture
    # Air quality exposure (US AQI): none <=100, saturates at 400
    h["air"] = 0.0 if aqi is None else clamp((aqi - 100) / 300)
    # Cold exposure for open vehicles: wind chill including riding speed
    chill = wind_chill_c(temp, wind + (ride_speed_kmh if profile == "two_wheeler" else 0))
    h["cold"] = clamp((8 - chill) / 18)
    h["rain"] = clamp(precip / 5.0)
    return h, vis, temp


def segment_risk(wx, profile_name, vis_scale=1.0):
    """Combine hazards into a 0..100 score and a safe travel speed (km/h).

    vis_scale lets the optimiser test optimistic/pessimistic visibility for the
    uncertainty band.
    """
    p = PROFILES[profile_name]
    wx = dict(wx)
    if wx.get("visibility") is not None:
        wx["visibility"] = wx["visibility"] * vis_scale
    h, vis, temp = hazards(wx, profile_name)
    survive = 1.0
    for k, intensity in h.items():
        survive *= 1.0 - p[k] * intensity
    risk = 100.0 * (1.0 - survive)
    decel = G_ICE if h["ice"] > 0.3 else G_DRY
    vsafe = safe_speed_kmh(vis, p["reaction_s"], decel)
    dominant = max(h, key=lambda k: p[k] * h[k])
    return {"risk": risk, "safe_speed": vsafe, "hazards": h, "dominant": dominant,
            "visibility_m": vis, "temperature_c": temp, "aqi": wx.get("us_aqi")}
