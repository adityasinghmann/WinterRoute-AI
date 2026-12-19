"""Natural-language explanation of a recommendation via Amazon Bedrock.

Uses the Bedrock Converse API so the model is swappable via BEDROCK_MODEL_ID.
Only structured facts computed by the engine are sent; the model is told not to
introduce new numbers. Falls back to a deterministic template if Bedrock is not
configured or fails.
"""
import json
import os

from .optimizer import fmt_local

MODEL_ID = os.environ.get("BEDROCK_MODEL_ID", "")
HAZARD_WORDS = {"visibility": "dense fog", "ice": "frost or black ice", "air": "very poor air quality",
                "cold": "severe wind chill", "rain": "rain"}


def facts(plan, tz_offset_min=330):
    rec, base = plan["recommended"], plan["baseline"]
    names = {r["id"]: r["name"] for r in plan["routes"]}
    return {
        "profile": plan["request"]["profile"],
        "deadline_local": plan["request"].get("deadline_local"),
        "recommended": {
            "depart": fmt_local(rec["depart"], tz_offset_min), "arrive": fmt_local(rec["arrive"], tz_offset_min),
            "route": names[rec["route_id"]], "risk": rec["risk"], "risk_range": [rec["risk_low"], rec["risk_high"]],
            "travel_min": rec["travel_min"], "fog_delay_min": rec["fog_delay_min"],
            "main_hazards": [HAZARD_WORDS[h] for h in rec["main_hazards"]],
            "min_visibility_m": min(s["visibility_m"] for s in rec["segments"]),
        },
        "usual_departure": {
            "depart": fmt_local(base["depart"], tz_offset_min), "route": names[base["route_id"]],
            "risk": base["risk"], "travel_min": base["travel_min"],
            "main_hazards": [HAZARD_WORDS[h] for h in base["main_hazards"]],
            "min_visibility_m": min(s["visibility_m"] for s in base["segments"]),
        },
        "data_source": plan["freshness"]["source"],
        "warnings": plan["warnings"],
    }


def template_explanation(f):
    r, b = f["recommended"], f["usual_departure"]
    parts = [f"Leave at {r['depart']} via {r['route']} to arrive around {r['arrive']} "
             f"(risk {r['risk']:.0f}/100, about {r['travel_min']:.0f} min)."]
    if b["depart"] != r["depart"] or b["route"] != r["route"]:
        why = ", ".join(b["main_hazards"]) or "higher combined hazard"
        parts.append(f"Leaving at {b['depart']} instead would score {b['risk']:.0f}/100 because of {why} "
                     f"(lowest visibility about {b['min_visibility_m']} m).")
    if r["main_hazards"]:
        parts.append(f"Still expect {', '.join(r['main_hazards'])} on parts of the route; drive with low beams and keep distance.")
    if r["risk_range"][1] - r["risk_range"][0] > 20:
        parts.append("Fog forecasts are uncertain, so check again before you leave.")
    return " ".join(parts + f["warnings"])


LANG_NAMES = {"en": "English", "hi": "Hindi (Devanagari script)"}


def bedrock_explanation(f, language="en"):
    import boto3
    client = boto3.client("bedrock-runtime")
    system = ("You explain winter commute recommendations to Indian commuters. Use ONLY the numbers in the JSON. "
              "Write 3 short sentences, plain language, no markdown: what to do, why it is safer than the usual "
              "departure, and one practical safety tip for the main hazard. Mention uncertainty if the risk range is wide. "
              "Never claim street-level air-quality precision. "
              f"Answer in {LANG_NAMES.get(language, 'English')}; keep times as HH:MM digits.")
    resp = client.converse(
        modelId=MODEL_ID,
        system=[{"text": system}],
        messages=[{"role": "user", "content": [{"text": json.dumps(f)}]}],
        inferenceConfig={"maxTokens": 220, "temperature": 0.3},
    )
    blocks = resp["output"]["message"]["content"]
    return next(b["text"] for b in blocks if "text" in b).strip()


def explain(plan, use_bedrock=True, language="en"):
    """Bedrock explanation when configured; deterministic English template otherwise."""
    f = facts(plan)
    if use_bedrock and MODEL_ID:
        try:
            return {"text": bedrock_explanation(f, language), "source": f"bedrock:{MODEL_ID}",
                    "language": language}
        except Exception as exc:
            return {"text": template_explanation(f), "source": "template", "bedrock_error": str(exc)[:200]}
    return {"text": template_explanation(f), "source": "template"}
