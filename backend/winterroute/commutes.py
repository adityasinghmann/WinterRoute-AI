"""Saved commutes: turn a daily schedule into the next concrete plan request."""
from datetime import datetime, timedelta, timezone


def next_request(c, now_ts):
    tz = timezone(timedelta(minutes=int(c.get("tz_offset_min", 330))))
    now = datetime.fromtimestamp(now_ts, tz)

    def at(day, hhmm):
        h, m = map(int, hhmm.split(":"))
        return day.replace(hour=h, minute=m, second=0, microsecond=0)

    day = now
    if at(day, c["deadline_local"]) <= now:
        day = now + timedelta(days=1)
    earliest = at(day, c.get("earliest_local", "05:30"))
    if earliest < now:
        earliest = datetime.fromtimestamp((now_ts // 900 + 1) * 900, tz)
    req = {
        "origin": c["origin"], "destination": c["destination"],
        "earliest": earliest.isoformat(),
        "deadline": at(day, c["deadline_local"]).isoformat(),
        "profile": c.get("profile", "car"), "tolerance": c.get("tolerance", "balanced"),
        "mode": c.get("mode", "live"),
    }
    if c.get("usual_local"):
        req["usual_departure"] = at(day, c["usual_local"]).isoformat()
    return req, day.strftime("%Y-%m-%d")


def should_alert(prev, cur):
    """Alert on first plan of the day, a risk-level jump, or a big departure shift."""
    if not prev or prev.get("date") != cur["date"]:
        return True, "daily plan"
    order = ["low", "moderate", "high", "severe"]
    if order.index(cur["risk_level"]) > order.index(prev["risk_level"]):
        return True, f"conditions worsened ({prev['risk_level']} to {cur['risk_level']})"
    if abs(cur["depart"] - prev["depart"]) >= 30 * 60:
        return True, "recommended departure changed by 30+ minutes"
    return False, ""
