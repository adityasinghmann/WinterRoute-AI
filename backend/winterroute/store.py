"""DynamoDB persistence: forecast cache (per grid cell) and saved commutes.

Everything degrades to a no-op when table names are not configured, so the engine
runs locally without AWS.
"""
import json
import os
import time
from decimal import Decimal

FORECAST_TABLE = os.environ.get("FORECAST_TABLE")
COMMUTES_TABLE = os.environ.get("COMMUTES_TABLE")
CACHE_TTL_S = int(os.environ.get("FORECAST_CACHE_TTL_S", "3600"))

_ddb = None


def _table(name):
    global _ddb
    if _ddb is None:
        import boto3  # available in the Lambda runtime
        _ddb = boto3.resource("dynamodb")
    return _ddb.Table(name)


def cell_id(key, source):
    return f"{source}#{key[0]:.4f},{key[1]:.4f}"


def get_cached_cells(keys, source="open-meteo"):
    if not FORECAST_TABLE or not keys:
        return {}, None
    _table(FORECAST_TABLE)  # initialise resource
    out, oldest = {}, None
    now = int(time.time())
    for start in range(0, len(keys), 100):
        chunk = keys[start:start + 100]
        resp = _ddb.batch_get_item(RequestItems={FORECAST_TABLE: {
            "Keys": [{"cell": cell_id(k, source)} for k in chunk]}})
        for item in resp.get("Responses", {}).get(FORECAST_TABLE, []):
            if int(item["expires_at"]) < now:
                continue
            lat, lon = map(float, item["cell"].split("#")[1].split(","))
            out[(round(lat, 4), round(lon, 4))] = json.loads(item["data"])
            fa = int(item["fetched_at"])
            oldest = fa if oldest is None else min(oldest, fa)
    return out, oldest


def put_cached_cells(cells, fetched_at, source="open-meteo"):
    if not FORECAST_TABLE:
        return
    table = _table(FORECAST_TABLE)
    with table.batch_writer() as batch:
        for key, data in cells.items():
            batch.put_item(Item={
                "cell": cell_id(key, source), "data": json.dumps(data),
                "fetched_at": fetched_at, "expires_at": fetched_at + CACHE_TTL_S,
            })


def _plain(obj):
    if isinstance(obj, list):
        return [_plain(x) for x in obj]
    if isinstance(obj, dict):
        return {k: _plain(v) for k, v in obj.items()}
    if isinstance(obj, Decimal):
        return int(obj) if obj == int(obj) else float(obj)
    return obj


def _ddb_safe(obj):
    return json.loads(json.dumps(obj), parse_float=Decimal)


def save_commute(item):
    _table(COMMUTES_TABLE).put_item(Item=_ddb_safe(item))


def list_commutes():
    table = _table(COMMUTES_TABLE)
    items, kwargs = [], {}
    while True:
        resp = table.scan(**kwargs)
        items += resp.get("Items", [])
        if "LastEvaluatedKey" not in resp:
            return [_plain(i) for i in items]
        kwargs["ExclusiveStartKey"] = resp["LastEvaluatedKey"]


def update_commute_state(commute_id, state):
    _table(COMMUTES_TABLE).update_item(
        Key={"commute_id": commute_id},
        UpdateExpression="SET last_state = :s",
        ExpressionAttributeValues={":s": _ddb_safe(state)},
    )
