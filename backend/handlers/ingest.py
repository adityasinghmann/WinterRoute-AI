"""EventBridge schedule: pre-fetch forecasts for every saved commute into DynamoDB."""
import time

from winterroute import store
from winterroute.geo import grid_key
from winterroute.planner import load_forecast
from winterroute.routing import get_routes
from winterroute.segment import segment_route


def handler(event, context=None):
    now = int(time.time())
    points = set()
    commutes = store.list_commutes()
    for c in commutes:
        o, d = c["origin"], c["destination"]
        for r in get_routes((o["lat"], o["lon"]), (d["lat"], d["lon"])):
            segs, _ = segment_route(r["geometry"], 8)
            points.update(grid_key(s["lat"], s["lon"]) for s in segs)
    if points:
        load_forecast(sorted(points), "live", now)
    print(f"warmed {len(points)} grid cells for {len(commutes)} commutes")
    return {"cells": len(points), "commutes": len(commutes)}

