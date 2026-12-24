"""Event-based instrument records for laboratories with several calibrated instruments.

No physics or task routing lives here. Visual replies expose record identities only;
the renderer consumes scene_state privately. The reference hook is for trusted CPU
contract tests, never an advertised candidate tool or a claim of pixel recognition.
"""
from __future__ import annotations

import copy
import math

from phybench.agent.protocol import ToolResult
from phybench.core import scoring
from phybench.robot_free.lab import RobotFreeLab, SAFE_TAG


def number(value, low, high, name):
    if isinstance(value, bool):
        raise ValueError(f"{name} must be a finite number")
    try:
        value = float(value)
    except (TypeError, ValueError, OverflowError):
        raise ValueError(f"{name} must be a finite number") from None
    if not math.isfinite(value) or not low <= value <= high:
        raise ValueError(f"{name} must be between {low} and {high}")
    return value


class MeasuredLab(RobotFreeLab):
    visual_only = False
    # Tasks opt into additional implemented levels; legacy labs retain their
    # existing configuration contract.
    difficulties = ("L1", "L2", "L3")
    views = ("overview", "instruments")
    operations = ()
    measurement_units = {}
    measurement_views = {}
    accepts_equivalent_observation_ids = False
    review_observation_fields = None

    def __init__(self, *, seed, output_dir, difficulty=None):
        super().__init__(seed=seed, output_dir=output_dir)
        self._difficulty = str(difficulty or "L1").upper()
        if self._difficulty not in self.difficulties:
            raise ValueError("unsupported experiment configuration")
        self._displayed = []
        self._latest = {}

    @property
    def _calls(self):
        # Discovery rolls back the audit trail; it must also roll back the budget.
        return sum(row['type'] == 'tool_call' for row in self._transcript)

    @property
    def difficulty(self):
        return self._difficulty

    def _record(self, instrument, value, unit, **condition):
        row = {"reading_id": str(len(self._displayed)), "instrument": instrument,
               "value": float(value), "unit": unit, **condition}
        self._displayed.append(row)
        self._latest[instrument] = row
        return row

    def canonical_measurement_observation(self, observation, quantity):
        """Resolve a reported reading and verify any redundant public identifiers."""
        if not self.accepts_equivalent_observation_ids:
            return observation
        aliases = {
            "reading_id": ("reading_id",),
            "event_id": ("event_id", "event"),
            "emission_id": ("emission_id",),
            "sample_id": ("sample_id",),
            "reading_index": ("reading_index", "point"),
            "point": ("point",),
            "specimen_id": ("specimen_id",),
            "value": ("value",),
        }
        if self.review_observation_fields is not None:
            aliases = self.review_observation_fields
            if not isinstance(observation, dict) or "reading_id" not in observation:
                return None
        if (not isinstance(observation, dict) or not observation
                or set(observation) - set(aliases)):
            return None

        def matches(row, report_key, value):
            if self.review_observation_fields is not None:
                key, = aliases[report_key]
                if key not in row:
                    return False
                recorded = row[key]
                same_type = type(recorded) is type(value)
                both_numeric = type(recorded) in (int, float) and type(value) in (int, float)
                return (same_type or both_numeric) and recorded == value
            if report_key == "value":
                return row.get("value") == value
            return any(
                key in row and str(row[key]) == str(value)
                for key in aliases[report_key] if key != "value"
            )

        rows = [
            row for row in self._displayed
            if row.get("instrument") == quantity
            and all(matches(row, key, value) for key, value in observation.items())
        ]
        if len(rows) != 1:
            return None
        return {"reading_id": rows[0]["reading_id"]}

    def _operation(self, name, arguments, action):
        self._call(name, arguments)
        if self._submitted_answer is not None:
            return self._result(name, ToolResult(False, "the submitted experiment is closed"))
        if self._calls > 200:
            return self._result(name, ToolResult(False, "the experiment tool budget is exhausted"))
        first = len(self._displayed)
        try:
            extra = action() or {}
        except (ValueError, TypeError, KeyError, OverflowError) as exc:
            # Task methods validate before mutation; only task-authored errors are used.
            return self._result(name, ToolResult(False, str(exc)))
        rows = self._displayed[first:]
        result = {**extra, "readings": self._public_rows(rows)}
        return self._result(name, ToolResult(True, "operation completed", result))

    def _public_rows(self, rows):
        if self.visual_only:
            return [{k: v for k, v in row.items() if k != "value"} for row in rows]
        return copy.deepcopy(rows)

    def help(self):
        def action():
            tools = ["help", "state_hypothesis", *self.operations,
                     "observe" if self.visual_only else "read_instruments", "submit"]
            return {**self.public_setup(), "tools": tools,
                    "measurement_units": dict(self.measurement_units),
                    "numeric_readings_available": not self.visual_only}
        return self._operation("help", {}, action)

    def state_hypothesis(self, statement, prediction=""):
        def action():
            if not isinstance(statement, str) or not statement.strip():
                raise ValueError("a nonempty hypothesis is required")
            self._hypotheses.append({"statement": statement, "prediction": str(prediction),
                                     "revision": len(self._hypotheses) + 1})
            return {"revision": len(self._hypotheses)}
        return self._operation("state_hypothesis", {"statement": statement, "prediction": prediction}, action)

    def read_instruments(self):
        def action():
            if self.visual_only:
                raise ValueError("use observe to read the instrument image")
            return {"current": self._public_rows(list(self._latest.values()))}
        return self._operation("read_instruments", {}, action)

    def observe(self, view="instruments", tag="observation"):
        def action():
            if view not in self.views:
                raise ValueError("unknown instrument view")
            if not isinstance(tag, str) or not SAFE_TAG.fullmatch(tag):
                raise ValueError("invalid observation tag")
            return {"view": view, "numeric_readings_available": False}
        return self._operation("observe", {"view": view, "tag": tag}, action)

    def capture_request(self, name, arguments, result):
        if not self.visual_only or not result.get("success"):
            return None
        if name == "observe":
            view = arguments.get("view", "instruments")
            views = list(self.instrument_views) if view == "instruments" else [view]
        elif name in self.operations:
            rows = result.get("observation", {}).get("readings", [])
            views = list(dict.fromkeys(self.measurement_views[row["instrument"]] for row in rows))
            if not views:
                return None
        else:
            return None
        request = {"view": views[0], "capture_mode": "single", "tag": arguments.get("tag", name)}
        if len(views) > 1:
            request.update(capture_mode="views", views=views)
        return request

    def reference_readings(self):
        """Privileged CPU contract oracle: recorded display values, never model truth."""
        return copy.deepcopy(self._displayed)

    @classmethod
    def measurement_schema(cls):
        return {"type": "object", "properties": {
            "reading_id": {"type": "string"},
            "instrument": {"type": "string", "enum": list(cls.measurement_units)},
            "value": {"type": "number"}, "unit": {"type": "string"}},
            "required": ["reading_id", "instrument", "value", "unit"],
            "additionalProperties": False}

    def validate_measurements(self, rows):
        # Shared lab boundary: enforced for Studio and the isolated numerical broker.
        if not isinstance(rows, list):
            raise ValueError("measurements must be an array")
        for row in rows:
            if not isinstance(row, dict):
                raise ValueError("each measurement must be an object")
            instrument = row.get("instrument")
            if not isinstance(instrument, str) or instrument not in self.measurement_units:
                raise ValueError("instrument must be one of: " + ", ".join(self.measurement_units))
            if not isinstance(row.get("reading_id"), str):
                raise ValueError("reading_id must be a string copied from the tool result")
            if row.get("unit") != self.measurement_units[instrument]:
                raise ValueError("unit must be " + self.measurement_units[instrument] + " for " + instrument)
            if isinstance(row.get("value"), bool) or not isinstance(row.get("value"), (int, float)) or not math.isfinite(row["value"]):
                raise ValueError("measurement value must be a finite number")

    def _accept(self, name, answer):
        def action():
            self.validate_measurements(answer.get("measurements"))
            self._submitted_answer = copy.deepcopy(answer)
            return {"submitted": True}
        return self._operation(name, answer, action)


def reading_evidence(lab, answer, tolerances):
    """Match submitted records; task evaluators separately require complete scientific evidence."""
    supplied = answer.get("measurements", [])
    if not isinstance(supplied, list):
        supplied = []
    known = all(isinstance(r, dict) and r.get("instrument") in tolerances for r in supplied)
    matched_ids, gates, summaries = set(), [], {}
    for instrument, tolerance in tolerances.items():
        reported = [r for r in supplied if isinstance(r, dict) and r.get("instrument") == instrument]
        shown = [r for r in lab._displayed if r["instrument"] == instrument]
        if not shown and not reported:
            continue
        match = scoring.match_readings(reported, shown, {"value": tolerance},
                                       exact=("reading_id", "instrument", "unit"))
        matched_ids.update(shown[p["displayed_index"]]["reading_id"] for p in match.within)
        covered = bool(match.within)
        gate = scoring.reading_gate(match, covered=covered, coverage="local instrument matches; task gates enforce key evidence coverage")
        gate["id"] = "reading_" + instrument
        gates.append(gate)
        summaries[instrument] = match.summary()
    gates.append(scoring.gate("reading_format", "reading", known and bool(supplied),
                               "all submitted readings name a known instrument"))
    return matched_ids, gates, summaries
