"""Strict, first-commitment predictions from the existing hypothesis tool."""
import json

from . import scoring


def parse_prediction(prediction, fields, *, text_fields=()):
    """Parse an exact, finite commitment without accepting duplicate JSON fields."""
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate prediction field")
            result[key] = value
        return result

    try:
        value = json.loads(prediction, object_pairs_hook=unique)
    except (ValueError, TypeError):
        return None
    if isinstance(value, dict) and set(value) == set(fields) and all(
        (isinstance(v, str) and bool(v.strip())) if k in text_fields
        else (isinstance(v, (int, float)) and not isinstance(v, bool) and scoring.finite(v)) for k, v in value.items()
    ):
        return value
    return None


def first_prediction(lab, fields, *, text_fields=()):
    tool = getattr(lab, "prediction_tool", "state_hypothesis")
    for call in scoring.tool_calls(lab):
        if call["name"] != tool or not call["success"]:
            continue
        value = parse_prediction(call.get("arguments", {}).get("prediction", ""), fields, text_fields=text_fields)
        if value is not None:
            return call["sequence"], value
    return None, None


def acquisition_sequences(lab):
    """First delivery of each measured-lab record, equally available in both tracks."""
    result = {}
    for row in lab.transcript:
        if row.get("type") == "tool_result" and row.get("success"):
            for reading in (row.get("observation") or {}).get("readings", []):
                result.setdefault(reading["reading_id"], row["sequence"])
    return result
