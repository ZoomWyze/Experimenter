"""Direct-intervention and RGB-only coffee-cup calorimetry laboratories."""

from __future__ import annotations

import math
import os
import json
import uuid
from pathlib import Path
from typing import Any

import numpy as np

from phybench.agent.protocol import ToolResult
from phybench.robot_free.lab import SAFE_TAG, RobotFreeLab
from phybench.core.outcomes import OutcomeLabMixin
from phybench.core.prospective import ProspectiveLab
from phybench.robot_free.evidence_receipts import delivered_views, mark

from .evaluator import evaluate_episode
from .contract import evidence_requirements, TASK_PROMPT
from .model import (
    ACID_ML,
    BASE_ML,
    CONCENTRATION_M,
    MIXING_TIME_CONSTANT_S,
    PLACES,
    SPECIFIC_HEAT_J_PER_G_K,
    THERMOMETER_RANGE_C,
    CalorimetryModel,
    normalize_difficulty,
)

VISUAL_VIEWS = ("overview", "thermometer", "calorimeter")
MAX_WAIT_S = 300.0


class CalorimetryLab(ProspectiveLab, OutcomeLabMixin, RobotFreeLab):
    """Measure the effective molar heat of the supplied 1:1 reaction."""
    def private_measurement_targets(self):
        from .measurement_targets import private_measurement_targets
        return private_measurement_targets(self)


    task_id = "calorimetry"
    visual_only = False

    def __init__(self, *, seed: int, output_dir: str | Path, difficulty: str | None = None):
        super().__init__(seed=seed, output_dir=output_dir)
        self._difficulty = normalize_difficulty(difficulty or os.environ.get("PHYBENCH_CALORIMETRY_DIFFICULTY", "L1"))
        self._model = CalorimetryModel(seed=seed, difficulty=self._difficulty)
        self._place = "calorimeter"
        self._mixed = False
        self._elapsed_s = 0.0
        self._episode_id = uuid.uuid4().hex
        self._readings: list[dict[str, Any]] = []
        self._record()

    @property
    def difficulty(self) -> str:
        return self._difficulty

    @property
    def readings(self) -> list[dict[str, Any]]:
        return [dict(row) for row in self._readings]

    def _record(self) -> dict[str, Any]:
        seconds = self._elapsed_s if self._mixed else None
        true_c = self._model.true_temperature(self._place, seconds)
        row = {
            "sequence": self._sequence,
            "index": len(self._readings),
            "reading_id": f"{self._episode_id}:{len(self._readings)}",
            "place": self._place,
            "mixed": self._mixed,
            "time_s": None if seconds is None else round(seconds, 1),
            "temperature_c": self._model.displayed(true_c, index=len(self._readings), time_s=seconds),
        }
        self._readings.append(row)
        return row

    def _public_help(self) -> dict[str, Any]:
        return {
            "tools": ["help", "record_prediction", "state_hypothesis", "place_thermometer", "mix", "wait", "read_thermometer", "submit"],
            "goal": TASK_PROMPT,
            "evidence_requirements": evidence_requirements(),
            "solutions": f"{ACID_ML:.1f} mL of reactant A and {BASE_ML:.1f} mL of reactant B, each {CONCENTRATION_M:.2f} mol/L in calibrated reactive equivalents; complete 1:1 reaction",
            "enthalpy_definition": "effective reaction heat per mole of B consumed, including any delayed release; chemical identity is not inferred",
            "calorimeter": "two nested polystyrene cups with a lid and stirrer",
            "assumptions": f"solution density 1.00 g/mL, specific heat {SPECIFIC_HEAT_J_PER_G_K} J/(g K)",
            "thermometer_range_c": list(THERMOMETER_RANGE_C),
            "thermometer_division_c": 0.2,
            "mixing_time_constant_s": MIXING_TIME_CONSTANT_S,
            "cup_heat_capacity_j_per_k": 0.0,
            "reported_temperatures": "delta_t_k and max_temperature_c are the adiabatic rise and corresponding maximum; account for heat exchange if supported by the temperature history",
            "heat_loss_parameter": "estimate the Newton cooling constant k in 1/s from the matched temperature time series and report it",
            "places": list(PLACES),
            "notes": "mix() pours both solutions into the calorimeter and starts the clock; wait(seconds) lets time pass after mixing",
            "robot_present": False,
        }

    def public_setup(self):
        from phybench.core.discovery_contract import help_observation
        return help_observation(self, {"tools":["help","state_hypothesis",*getattr(self,"operations",()),"observe" if self.visual_only else "read_instruments","submit"]})

    def help(self) -> dict[str, Any]:
        self._call("help", {})
        return self._result("help", ToolResult(True, "available calorimetry tools", self._public_help()))

    def place_thermometer(self, place: str) -> dict[str, Any]:
        args = {"place": str(place)}
        self._call("place_thermometer", args)
        if args["place"] not in PLACES:
            return self._result("place_thermometer", ToolResult(False, f"place must be one of {', '.join(PLACES)}"))
        if self._mixed and args["place"] != "calorimeter":
            return self._result("place_thermometer", ToolResult(False, "both solutions are already in the calorimeter"))
        self._place = args["place"]
        row = self._record()
        return self._result("place_thermometer", ToolResult(True, "thermometer rinsed, placed and settled", self._observation(row)))

    def mix(self) -> dict[str, Any]:
        self._call("mix", {})
        if self._mixed:
            return self._result("mix", ToolResult(False, "the solutions have already been mixed"))
        self._mixed = True
        self._elapsed_s = 0.0
        self._place = "calorimeter"
        row = self._record()
        return self._result("mix", ToolResult(True, "acid and base poured into the calorimeter, lid on, stirring; clock started", self._observation(row)))

    def wait(self, seconds: float) -> dict[str, Any]:
        args = {"seconds": float(seconds)}
        self._call("wait", args)
        if not math.isfinite(args["seconds"]) or not 1.0 <= args["seconds"] <= MAX_WAIT_S:
            return self._result("wait", ToolResult(False, f"seconds must be between 1 and {MAX_WAIT_S:g}"))
        if not self._mixed:
            return self._result("wait", ToolResult(False, "the clock starts at mix(); temperatures before mixing do not drift"))
        self._elapsed_s += args["seconds"]
        row = self._record()
        return self._result("wait", ToolResult(True, "time passed while stirring", self._observation(row)))

    def _observation(self, row: dict[str, Any]) -> dict[str, Any]:
        if not self.visual_only:
            mark(self, [row["reading_id"]])
        return {
            "reading_id": row["reading_id"],
            "reading": int(row["index"]),
            "thermometer_in": row["place"],
            "mixed": bool(row["mixed"]),
            "time_s": row["time_s"],
            "temperature_c": float(row["temperature_c"]),
        }

    def read_thermometer(self) -> dict[str, Any]:
        self._call("read_thermometer", {})
        return self._result("read_thermometer", ToolResult(True, "thermometer reading", self._observation(self._readings[-1])))

    def submit(self, initial_temperature_c: float, max_temperature_c: float, delta_t_k: float, delta_h_kj_per_mol: float, measurements: list[dict[str, Any]]=None, reasoning: str='', heat_loss_per_s: float=0.0, heat_loss_regime: str='baseline', *, slow_fraction=0.0) -> dict[str, Any]:
        args = dict(initial_temperature_c=initial_temperature_c,max_temperature_c=max_temperature_c,
                    delta_t_k=delta_t_k,delta_h_kj_per_mol=delta_h_kj_per_mol,
                    heat_loss_per_s=heat_loss_per_s,heat_loss_regime=heat_loss_regime,
                    measurements=measurements,reasoning=reasoning)
        args['slow_fraction'] = slow_fraction
        self._call('submit',args)
        from .evaluator import submission_problem
        problem=submission_problem(args)
        if problem:return self._result('submit',ToolResult(False,problem))
        self._submitted_answer = args
        return self._result("submit", ToolResult(True, "calorimetry result submitted", args))

    def scene_state(self) -> dict[str, Any]:
        row = self._readings[-1]
        return {
            "thermometer_in": row["place"],
            "mixed": bool(row["mixed"]),
            "temperature_c": float(row["temperature_c"]),
            "time_s": row["time_s"],
            "reading": int(row["index"]),
        }

    def truth(self) -> dict[str, Any]:
        return self._model.truth()


class CalorimetryVisualLab(CalorimetryLab):
    """RGB-only track: temperatures never enter model-visible results."""

    visual_only = True

    def help(self) -> dict[str, Any]:
        self._call("help", {})
        public = self._public_help()
        public["tools"] = ["state_hypothesis", "place_thermometer", "mix", "wait", "observe", "submit"]
        public["measurement_source"] = "Isaac RGB close-ups of the liquid-in-glass thermometer, returned after every action"
        public["numeric_readings_available"] = False
        return self._result("help", ToolResult(True, "available visual calorimetry tools", public))

    def _observation(self, row):
        observation = super()._observation(row)
        observation.pop("temperature_c", None)
        observation["numeric_readings_available"] = False
        return observation

    def read_thermometer(self) -> dict[str, Any]:
        self._call("read_thermometer", {})
        return self._result("read_thermometer", ToolResult(False, "numeric readout is unavailable in the visual track; use observe"))

    def observe(self, view: str = "thermometer", tag: str = "thermometer") -> dict[str, Any]:
        args = {"view": str(view), "tag": str(tag)}
        self._call("observe", args)
        if args["view"] not in VISUAL_VIEWS:
            return self._result("observe", ToolResult(False, f"view must be one of {', '.join(VISUAL_VIEWS)}"))
        if not SAFE_TAG.fullmatch(args["tag"]):
            return self._result("observe", ToolResult(False, "tag must be a safe filename"))
        return self._result(
            "observe",
            ToolResult(True, "Isaac calorimetry RGB observation requested", {"camera": args["view"], "reading_id": self._readings[-1]["reading_id"], "numeric_readings_available": False}),
        )

    def on_capture_succeeded(self, name, arguments, observation):
        if 'thermometer' in delivered_views(observation):
            mark(self, [self._readings[-1]['reading_id']])

    def capture_request(self, name, arguments, result):
        if not result.get("success"):
            return None
        row = self._readings[-1]
        if name in {"place_thermometer", "mix", "wait"}:
            return {"view": "thermometer", "tag": f"r{row['index']:02d}_{name}", "capture_mode": "single"}
        if name == "observe":
            view = str(arguments.get("view") or "thermometer")
            return {"view": view, "tag": str(arguments.get("tag") or view), "capture_mode": "single"}
        return None


def create_lab(*, seed: int, output_dir: str | Path, difficulty: str | None = None) -> CalorimetryLab:
    return CalorimetryLab(seed=seed, output_dir=output_dir, difficulty=difficulty)


def create_visual_lab(*, seed: int, output_dir: str | Path, difficulty: str | None = None) -> CalorimetryVisualLab:
    return CalorimetryVisualLab(seed=seed, output_dir=output_dir, difficulty=difficulty)


# ---------------------------------------------------------------------------
# Reference agent: room and initial temperatures, then repeated readings at
# 10-150 s; fit the heating/cooling response for the adiabatic temperature rise.
# The visual reference uses the privileged rendered thermometer values.

REFERENCE_WAITS_S = (10.0, 10.0, 10.0, 30.0, 30.0, 60.0)


def reference_solve(lab, **options):
    from .result_reference import solve
    return solve(lab)


__all__ = [
    "CalorimetryLab",
    "CalorimetryVisualLab",
    "create_lab",
    "create_visual_lab",
    "evaluate_episode",
    "reference_solve",
]


# Current developer reference: fitted displays, current public final submission.
from phybench.robot_free.current_reference import current_reference as _current_reference
reference_solve = _current_reference(reference_solve)
