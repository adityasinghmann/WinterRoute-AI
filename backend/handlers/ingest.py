"""EventBridge schedule: pre-fetch forecasts for every saved commute into DynamoDB.

Saved commutes store the grid cells their routes pass through, so this job only
calls Open-Meteo (batched) and never re-routes.
"""
import time

from winterroute import store
from winterroute.planner import load_forecast, route_cells


def handler(event, context=None):
    now = int(time.time())
    cells = set()
    commutes = store.list_commutes()
    for c in commutes:
        stored = c.get("cells")
        if not stored:  # commutes saved before cells were stored
            o, d = c["origin"], c["destination"]
            stored = route_cells((o["lat"], o["lon"]), (d["lat"], d["lon"]))
        cells.update((float(lat), float(lon)) for lat, lon in stored)
    stats = {"cells": 0, "fetched": 0, "from_cache": 0}
    if cells:
        _, stats = load_forecast(sorted(cells), "live", now)
    print(f"commutes={len(commutes)} cells={stats['cells']} fetched={stats['fetched']} cached={stats['from_cache']}")
    return {"commutes": len(commutes), **stats}
