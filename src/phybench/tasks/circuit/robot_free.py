"""Direct-intervention and RGB-only labs for measuring a cell's EMF and internal resistance."""

from __future__ import annotations

import math
import uuid
import copy
import os
from pathlib import Path
from typing import Any

import numpy as np

from phybench.agent.protocol import ToolResult
from phybench.robot_free.lab import SAFE_TAG, RobotFreeLab
from phybench.core.outcomes import OutcomeLabMixin
from phybench.robot_free.evidence_receipts import delivered_views

from .evaluator import evaluate_episode
from .contract import evidence_requirements, TASK_PROMPT
from .model import (
    AMMETER_FULL_SCALE_A,
    AMMETER_RESISTANCE_OHM,
    RHEOSTAT_RANGE_OHM,
    VOLTMETER_FULL_SCALE_V,
    CircuitModel,
    normalize_difficulty,
)

VISUAL_VIEWS = ("overview", "voltmeter", "ammeter", "rheostat", "meters")
METER_VIEWS = ("voltmeter", "ammeter")
DEFAULT_RHEOSTAT_OHM = 10.0


class CircuitLab(OutcomeLabMixin, RobotFreeLab):
    """Cell, knife switch, ammeter, rheostat, and a voltmeter across the cell."""
    def private_measurement_targets(self):
        from .measurement_targets import private_measurement_targets
        return private_measurement_targets(self)


    task_id = "circuit"
    visual_only = False

    def __init__(self, *, seed: int, output_dir: str | Path, difficulty: str | None = None):
        super().__init__(seed=seed, output_dir=output_dir)
        self._difficulty = normalize_difficulty(difficulty or os.environ.get("PHYBENCH_CIRCUIT_DIFFICULTY", "L1"))
        self._model = CircuitModel(seed=seed, difficulty=self._difficulty)
        self._rheostat_ohm = DEFAULT_RHEOSTAT_OHM
        self._closed = False
        self._episode_id = uuid.uuid4().hex
        self._received_meters = {}
        self._readings: list[dict[str, Any]] = []
        self._new_reading()

    @property
    def difficulty(self) -> str:
        return self._difficulty

    @property
    def readings(self) -> list[dict[str, Any]]:
        return [dict(row) for row in self._readings]

    def _new_reading(self, *, independent: bool = False) -> dict[str, Any]:
        rheostat = self._rheostat_ohm if self._closed else None
        voltage, current = self._model.displayed(rheostat, index=len(self._readings), independent=independent)
        row = {
            "index": len(self._readings),
            "reading_id": f"{self._episode_id}:{len(self._readings)}",
            "sequence": self._sequence,
            "closed": self._closed,
            "rheostat_ohm": float(self._rheostat_ohm),
            "voltage_v": voltage,
            "current_a": current,
            "independent": independent,
        }
        self._readings.append(row)
        return row

    def _public_help(self) -> dict[str, Any]:
        return {
            "tools": ["help", "state_hypothesis", "set_rheostat", "close_switch", "open_switch", "read_meters", "submit"],
            "goal": TASK_PROMPT,
            "evidence_requirements": evidence_requirements(),
            "circuit": (
                "cell -> knife switch -> ammeter -> rheostat -> cell; the voltmeter is connected across the cell terminals"
            ),
            "rheostat_range_ohm": list(RHEOSTAT_RANGE_OHM),
            "voltmeter_range_v": VOLTMETER_FULL_SCALE_V,
            "ammeter_range_a": AMMETER_FULL_SCALE_A,
            "ammeter_resistance_ohm": AMMETER_RESISTANCE_OHM,
            "parameter_definition": "V = E - r I - k I^2; report r at zero current and k in ohm/A (zero if unsupported by the readings)",
            "notes": "open the switch between readings so the cell is not drained",
            "robot_present": False,
        }

    def public_setup(self):
        from phybench.core.discovery_contract import help_observation
        return help_observation(self, {"tools":["help","state_hypothesis",*getattr(self,"operations",()),"observe" if self.visual_only else "read_instruments","submit"]})

    def help(self) -> dict[str, Any]:
        self._call("help", {})
        return self._result("help", ToolResult(True, "available circuit tools", self._public_help()))

    def set_rheostat(self, resistance_ohm: float) -> dict[str, Any]:
        args = {"resistance_ohm": float(resistance_ohm)}
        self._call("set_rheostat", args)
        low, high = RHEOSTAT_RANGE_OHM
        if not math.isfinite(args["resistance_ohm"]) or not low <= args["resistance_ohm"] <= high:
            return self._result("set_rheostat", ToolResult(False, f"resistance_ohm must be between {low:g} and {high:g}"))
        self._rheostat_ohm = args["resistance_ohm"]
        row = self._new_reading()
        return self._result("set_rheostat", ToolResult(True, "rheostat slider moved", self._observation(row)))

    def close_switch(self) -> dict[str, Any]:
        self._call("close_switch", {})
        independent = not self._closed
        self._closed = True
        row = self._new_reading(independent=independent)
        return self._result("close_switch", ToolResult(True, "switch closed; needles settled", self._observation(row)))

    def open_switch(self) -> dict[str, Any]:
        self._call("open_switch", {})
        self._closed = False
        row = self._new_reading()
        return self._result("open_switch", ToolResult(True, "switch opened; needles settled", self._observation(row)))

    def _observation(self, row: dict[str, Any]) -> dict[str, Any]:
        if not self.visual_only:
            self._received_meters[row["reading_id"]] = set(METER_VIEWS)
        return {
            "reading_id": row["reading_id"],
            "reading": int(row["index"]),
            "switch_closed": bool(row["closed"]),
            "rheostat_ohm": float(row["rheostat_ohm"]),
            "voltage_v": float(row["voltage_v"]),
            "current_a": float(row["current_a"]),
        }

    def canonical_measurement_observation(self, observation, quantity):
        """Accept consistent public reading context alongside the reading ID."""
        fields = {
            "reading_id": "reading_id",
            "reading": "index",
            "switch_closed": "closed",
            "rheostat_ohm": "rheostat_ohm",
        }
        if (quantity != "voltage_v" or not isinstance(observation, dict)
                or not observation or set(observation) - set(fields)):
            return None
        rows = [
            row for row in self._readings
            if all(row.get(fields[key]) == value for key, value in observation.items())
        ]
        if len(rows) != 1:
            return None
        return {"reading_id": rows[0]["reading_id"]}

    def read_meters(self) -> dict[str, Any]:
        self._call("read_meters", {})
        return self._result("read_meters", ToolResult(True, "meter readings", self._observation(self._readings[-1])))

    def submit(self, emf_v: float, internal_resistance_ohm: float, measurements: list[dict[str, Any]]=None, reasoning: str='', polarization_ohm_per_a: float=0.0) -> dict[str, Any]:
        args = dict(emf_v=emf_v, internal_resistance_ohm=internal_resistance_ohm,
                    measurements=measurements, reasoning=reasoning,
                    polarization_ohm_per_a=polarization_ohm_per_a)
        self._call("submit", args)
        from .evaluator import submission_problem
        problem = submission_problem(args)
        if problem:
            return self._result("submit", ToolResult(False, problem))
        self._submitted_answer = args
        return self._result("submit", ToolResult(True, "cell parameters submitted", args))

    def scene_state(self) -> dict[str, Any]:
        row = self._readings[-1]
        low, high = RHEOSTAT_RANGE_OHM
        return {
            "switch_closed": bool(row["closed"]),
            "rheostat_ohm": float(row["rheostat_ohm"]),
            "rheostat_fraction": (float(row["rheostat_ohm"]) - low) / (high - low),
            "voltage_v": float(row["voltage_v"]),
            "current_a": float(row["current_a"]),
            "reading": int(row["index"]),
        }

    def truth(self) -> dict[str, Any]:
        return self._model.truth()


class CircuitVisualLab(CircuitLab):
    """RGB-only track: meter values never enter model-visible results."""

    visual_only = True

    def help(self) -> dict[str, Any]:
        self._call("help", {})
        public = self._public_help()
        public["tools"] = ["help", "state_hypothesis", "set_rheostat", "close_switch", "open_switch", "observe", "submit"]
        public["measurement_source"] = (
            "Isaac RGB close-ups of the analog voltmeter and ammeter; switching and moving the slider return both automatically"
        )
        public["numeric_readings_available"] = False
        return self._result("help", ToolResult(True, "available visual circuit tools", public))

    def _observation(self, row):
        observation = super()._observation(row)
        observation.pop("voltage_v", None)
        observation.pop("current_a", None)
        observation["numeric_readings_available"] = False
        return observation

    def read_meters(self) -> dict[str, Any]:
        self._call("read_meters", {})
        return self._result("read_meters", ToolResult(False, "numeric meter readout is unavailable in the visual track; use observe"))

    def observe(self, view: str = "meters", tag: str = "circuit") -> dict[str, Any]:
        args = {"view": str(view), "tag": str(tag)}
        self._call("observe", args)
        if args["view"] not in VISUAL_VIEWS:
            return self._result("observe", ToolResult(False, f"view must be one of {', '.join(VISUAL_VIEWS)}"))
        if not SAFE_TAG.fullmatch(args["tag"]):
            return self._result("observe", ToolResult(False, "tag must be a safe filename"))
        return self._result(
            "observe",
            ToolResult(True, "Isaac circuit RGB observation requested", {"camera": args["view"], "reading_id": self._readings[-1]["reading_id"], "numeric_readings_available": False}),
        )

    def on_capture_prepared(self, name, arguments, observation):
        self._prepared_meter_capture = (name, copy.deepcopy(arguments),
            copy.deepcopy(observation), self._readings[-1]['reading_id'])

    def on_model_images_selected(self, name, arguments, selected_images):
        pending = getattr(self, '_prepared_meter_capture', None)
        self._prepared_meter_capture = None
        if pending is None or pending[0] != name or pending[1] != arguments:
            return
        selected = {str(Path(r['image_path']).resolve()) for r in selected_images}
        observation = pending[2]
        frames = [observation] + list(observation.get('frames', []))
        views = {r.get('view') or r.get('camera') for r in frames
                 if isinstance(r, dict) and r.get('image_path')
                 and str(Path(r['image_path']).resolve()) in selected} & set(METER_VIEWS)
        if views:
            if not hasattr(self, '_queued_meter_receipts'):
                self._queued_meter_receipts = []
            self._queued_meter_receipts.append((pending[3], views))

    def on_model_inputs_delivered(self):
        for identifier, views in getattr(self, '_queued_meter_receipts', []):
            self._received_meters.setdefault(identifier, set()).update(views)
        self._queued_meter_receipts = []

    def on_capture_succeeded(self, name, arguments, observation):
        views = delivered_views(observation) & set(METER_VIEWS)
        if views:
            row = self._readings[-1]
            self._received_meters.setdefault(row['reading_id'], set()).update(views)

    def capture_request(self, name, arguments, result):
        if not result.get("success"):
            return None
        row = self._readings[-1]
        if name in {"close_switch", "open_switch", "set_rheostat"}:
            return {"view": "meters", "views": list(METER_VIEWS), "tag": f"r{row['index']:02d}_{name}", "capture_mode": "views"}
        if name == "observe":
            view = str(arguments.get("view") or "meters")
            if view == "meters":
                return {"view": "meters", "views": list(METER_VIEWS), "tag": str(arguments.get("tag") or "meters"), "capture_mode": "views"}
            return {"view": view, "tag": str(arguments.get("tag") or view), "capture_mode": "single"}
        return None


def create_lab(*, seed: int, output_dir: str | Path, difficulty: str | None = None) -> CircuitLab:
    return CircuitLab(seed=seed, output_dir=output_dir, difficulty=difficulty)


def create_visual_lab(*, seed: int, output_dir: str | Path, difficulty: str | None = None) -> CircuitVisualLab:
    return CircuitVisualLab(seed=seed, output_dir=output_dir, difficulty=difficulty)


# ---------------------------------------------------------------------------
# Reference agent: repeat seven loads and open-circuit readings, then compare
# linear and quadratic fits. The visual reference uses privileged renderer inputs.


REFERENCE_LOADS_OHM = (2.0, 3.0, 5.0, 8.0, 12.0, 16.0, 20.0)


def reference_solve(lab: CircuitLab) -> dict[str, Any]:
    lab.state_hypothesis(
        "the cell behaves as an EMF in series with a constant internal resistance",
        "terminal voltage falls linearly with current, V = E - I r",
    )
    lab._display_oracle = bool(lab.visual_only)
    measurements, fitted, opened = [], [], []
    for load in REFERENCE_LOADS_OHM:
        lab.set_rheostat(load)
        repeated = []
        for _ in range(3):
            lab.close_switch()
            # Privileged reference-only readout: the two rendered needle positions.
            row = lab.readings[-1]
            lab._received_meters[row["reading_id"]] = set(METER_VIEWS)  # privileged CPU oracle
            pair = {key: row[key] for key in ("reading_id", "voltage_v", "current_a")}
            repeated.append(pair)
            measurements.append(pair)
            lab.open_switch()
            row = lab.readings[-1]
            opened.append(row["voltage_v"])
            lab._received_meters[row["reading_id"]] = set(METER_VIEWS)  # privileged CPU oracle
            measurements.append({key: row[key] for key in ("reading_id", "voltage_v", "current_a")})
        fitted.append({key: float(np.median([row[key] for row in repeated])) for key in ("voltage_v", "current_a")})
    from .evidence import fit_response
    obtained_ids = {r['reading_id'] for r in measurements}
    selected = [r for r in lab.readings if r['reading_id'] in obtained_ids]
    # Fit only obtained displays, using robust per-load medians; no hidden parameters.
    estimate = fit_response(selected, curved=True)
    if estimate[2] <= 1.5:
        estimate = fit_response(selected, curved=False)
    intercept, resistance, k = estimate
    open_circuit = float(np.median(opened))
    return lab.submit(
        emf_v=round(float(intercept), 4),
        internal_resistance_ohm=round(float(resistance), 4),
        measurements=measurements,
        polarization_ohm_per_a=round(k, 4),
        reasoning=f"repeated each load, retained every raw reading, fitted medians and checked the open-circuit voltage {open_circuit:.3f} V",
    )


__all__ = [
    "CircuitLab",
    "CircuitVisualLab",
    "create_lab",
    "create_visual_lab",
    "evaluate_episode",
    "reference_solve",
]


# Current developer reference: fitted displays, current public final submission.
from phybench.robot_free.current_reference import current_reference as _current_reference
reference_solve = _current_reference(reference_solve)
