"""EventBridge schedule: re-plan each saved commute and push SNS alerts on change."""
import json
import os
import time

from winterroute import store
from winterroute.commutes import next_request, should_alert
from winterroute.explain import explain
from winterroute.optimizer import fmt_local
from winterroute.planner import plan

ALERT_TOPIC_ARN = os.environ.get("ALERT_TOPIC_ARN")


def handler(event, context=None):
    import boto3
    sns = boto3.client("sns")
    now = int(time.time())
    sent = 0
    for c in store.list_commutes():
        try:
            req, date = next_request(c, now)
            result = plan(req, now=now)
            rec = result["recommended"]
            cur = {"date": date, "depart": rec["depart"], "risk": rec["risk"], "risk_level": rec["risk_level"],
                   "route_id": rec["route_id"]}
            alert, reason = should_alert(c.get("last_state"), cur)
            if alert and ALERT_TOPIC_ARN:
                tz = c.get("tz_offset_min", 330)
                text = explain(result, language=c.get("language", "en"))["text"]
                sns.publish(
                    TopicArn=ALERT_TOPIC_ARN,
                    Subject=f"WinterRoute: leave at {fmt_local(rec['depart'], tz)} ({rec['risk_level']} risk)"[:99],
                    Message=f"{reason.capitalize()}.\n\n{text}\n\nForecast data: Open-Meteo.com (CC BY 4.0).",
                    MessageAttributes={"commute_id": {"DataType": "String", "StringValue": c["commute_id"]}},
                )
                sent += 1
            store.update_commute_state(c["commute_id"], cur)
        except Exception as exc:
            print("commute failed", c.get("commute_id"), repr(exc))
    print(json.dumps({"alerts_sent": sent}))
    return {"alerts_sent": sent}
