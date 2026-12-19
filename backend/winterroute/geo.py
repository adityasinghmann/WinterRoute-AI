"""Small geodesy helpers (pure stdlib)."""
import math

EARTH_KM = 6371.0088


def haversine_km(a, b):
    """Distance in km between (lat, lon) tuples."""
    lat1, lon1 = map(math.radians, a)
    lat2, lon2 = map(math.radians, b)
    dlat, dlon = lat2 - lat1, lon2 - lon1
    h = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 2 * EARTH_KM * math.asin(math.sqrt(h))


def interpolate(a, b, f):
    return (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)


def grid_key(lat, lon, res=0.1):
    """Snap a point to a ~11 km grid cell so nearby segments share one forecast."""
    return (round(round(lat / res) * res, 4), round(round(lon / res) * res, 4))
