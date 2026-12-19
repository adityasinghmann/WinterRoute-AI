"""API Gateway (HTTP API, payload v2) entry point."""
import json
import os
import time
import uuid

from winterroute import geocode, store
from winterroute.explain import explain
from winterroute.planner import plan, route_cells

ALERT_TOPIC_ARN = os.environ.get("ALERT_TOPIC_ARN")
CORS = {"Access-Control-Allow-Origin": os.environ.get("ALLOWED_ORIGIN", "*"),
        "Access-Control-Allow-Headers": "content-type", "Access-Control-Allow-Methods": "GET,POST,OPTIONS"}


def _resp(status, body, request_id=None):
    headers = {"content-type": "application/json", **CORS}
    if request_id:
        headers["x-request-id"] = request_id
    return {"statusCode": status, "headers": headers, "body": json.dumps(body)}


def runtime_info(context):
    """Where this request ran; shown in the dashboard so the demo proves AWS is live."""
    fn = os.environ.get("AWS_LAMBDA_FUNCTION_NAME")
    return {"platform": "AWS Lambda" if fn else "local", "function": fn,
            "region": os.environ.get("AWS_REGION"),
            "request_id": getattr(context, "aws_request_id", None)}


def handle_plan(body, context=None):
    result = plan(body)
    lang = body.get("language", "en")
    result["explanation"] = explain(result, use_bedrock=body.get("explain", True),
                                    language=lang if lang in ("en", "hi") else "en")
    result["runtime"] = runtime_info(context)
    return result


def handle_commute(body):
    email = (body.get("email") or "").strip()
    if "@" not in email or len(email) > 254:
        raise ValueError("a valid email is required for alerts")
    if not str(body.get("deadline_local", "")).count(":") == 1:
        raise ValueError("deadline_local must be HH:MM")
    commute_id = uuid.uuid4().hex[:12]
    o, d = body["origin"], body["destination"]
    cells = route_cells((float(o["lat"]), float(o["lon"])), (float(d["lat"]), float(d["lon"])))
    item = {
        "commute_id": commute_id, "created_at": int(time.time()),
        "origin": body["origin"], "destination": body["destination"],
        "deadline_local": body["deadline_local"], "earliest_local": body.get("earliest_local", "05:30"),
        "usual_local": body.get("usual_local"), "tz_offset_min": int(body.get("tz_offset_min", 330)),
        "profile": body.get("profile", "car"), "tolerance": body.get("tolerance", "balanced"),
        "cells": [list(c) for c in cells],
        "language": body.get("language") if body.get("language") in ("en", "hi") else "en",
    }
    store.save_commute(item)
    if ALERT_TOPIC_ARN:
        import boto3
        boto3.client("sns").subscribe(
            TopicArn=ALERT_TOPIC_ARN, Protocol="email", Endpoint=email,
            Attributes={"FilterPolicy": json.dumps({"commute_id": [commute_id]})},
        )
    return {"commute_id": commute_id, "message": "Check your inbox to confirm the SNS subscription."}


def handler(event, context=None):
    method = event.get("requestContext", {}).get("http", {}).get("method", "GET")
    path = event.get("rawPath", "/")
    try:
        if method == "OPTIONS":
            return _resp(204, {})
        if path.endswith("/health"):
            return _resp(200, {"ok": True, "time": int(time.time())})
        if path.endswith("/geocode") and method == "GET":
            q = (event.get("queryStringParameters") or {}).get("q", "")
            if not q:
                raise ValueError("q is required")
            return _resp(200, {"results": geocode.search(q[:80])})
        body = json.loads(event.get("body") or "{}")
        if path.endswith("/plan") and method == "POST":
            return _resp(200, handle_plan(body, context), getattr(context, "aws_request_id", None))
        if path.endswith("/commutes") and method == "POST":
            return _resp(201, handle_commute(body))
        return _resp(404, {"error": "not found"})
    except (ValueError, KeyError) as exc:
        return _resp(400, {"error": str(exc)})
    except Exception as exc:  # upstream API failure etc.
        print("ERROR", repr(exc))
        return _resp(502, {"error": "upstream or internal error", "detail": str(exc)[:200]})
