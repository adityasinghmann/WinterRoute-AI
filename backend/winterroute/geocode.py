"""Place search via the Open-Meteo geocoding API (GeoNames data, CC BY 4.0)."""
import json
import os
import urllib.parse
import urllib.request

GEOCODE_URL = os.environ.get("OPEN_METEO_GEOCODE_URL", "https://geocoding-api.open-meteo.com/v1/search")


def search(name, country="IN", count=5):
    q = urllib.parse.urlencode({"name": name, "count": count, "language": "en", "format": "json",
                                **({"countryCode": country} if country else {})})
    req = urllib.request.Request(f"{GEOCODE_URL}?{q}", headers={"User-Agent": "WinterRouteAI/0.1"})
    with urllib.request.urlopen(req, timeout=8) as resp:
        data = json.loads(resp.read().decode())
    return [{"name": r["name"], "admin1": r.get("admin1"), "country": r.get("country"),
             "lat": r["latitude"], "lon": r["longitude"]} for r in data.get("results", [])]
