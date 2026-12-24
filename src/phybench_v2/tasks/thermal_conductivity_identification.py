"""Native phybench_v2 implementation for `thermal_conductivity_identification`."""

from __future__ import annotations

import math
from typing import Any

from phybench_v2.core.observation import (
    DeliveryTracker,
    DisplayChannel,
    DisplayEvent,
    build_result_only_outcome,
    evaluate_observation_review,
    quantize_and_check_visibility,
    review_problem,
    sparse_fault_schedule,
)
from phybench_v2.core.state import LabKernel, Port
from phybench_v2.core.streams import build_streams
from phybench_v2.tasks import require_allowed
from phybench_v2.tasks._native import NativeLab

TASK_ID = "thermal_conductivity_identification"
ROD_AREA_M2 = math.pi * (0.01 ** 2)
POSITIONS_MM = (0.0, 50.0, 100.0, 150.0, 200.0)
POWER_PORT = Port("power_w", "W", 5.0, 15.0)


class ThermalConductivityV2Lab(NativeLab):
    """Steady-state 1-D Fourier conduction (uniform, composite, or temperature-dependent kappa)."""

    def __init__(self, *, seed: int, difficulty: str = "L1", episode_id: str | None = None) -> None:
        require_allowed(TASK_ID)
        self.seed = int(seed)
        self.streams = build_streams(self.seed, TASK_ID, difficulty)
        self.difficulty = self.streams.difficulty
        self._init_identity(episode_id)
        self._kappa = self.streams.base_rng.uniform(100.0, 250.0)
        self._alpha = 0.0
        self._kappa_1: float | None = None
        self._kappa_2: float | None = None
        self._model_class = "uniform"
        if self.difficulty in ("L3", "L4"):
            if self.streams.mechanism_rng.randint(0, 1):
                self._model_class = "temperature_dependent"
                self._kappa = self.streams.mechanism_rng.uniform(100.0, 180.0)
                self._alpha = self.streams.mechanism_rng.uniform(0.008, 0.016)
            else:
                self._model_class = "composite"
                self._kappa_1 = self.streams.mechanism_rng.uniform(80.0, 150.0)
                self._kappa_2 = self.streams.mechanism_rng.uniform(200.0, 350.0)
        self._anom_sign = self.streams.anomaly_rng.choice([-1.0, 1.0])
        self._anom_mag = self.streams.anomaly_rng.uniform(3.0, 6.0)
        self.kernel = LabKernel(episode_id=self.episode_id, task_id=TASK_ID, initial_state={"measure_count": 0})
        self.tracker = DeliveryTracker()
        self._anomaly_targets: set[tuple[str, str]] = set()
        self._reading_ids: set[str] = set()

    def physics_truth(self) -> dict[str, Any]:
        if self._model_class == "composite":
            return {"model_class": self._model_class, "kappa_1": self._kappa_1, "kappa_2": self._kappa_2}
        return {"model_class": self._model_class, "kappa": self._kappa, "alpha": self._alpha}

    def measure_profile(self, power_w: float) -> dict[str, Any]:
        def _op(state: dict[str, Any]) -> dict[str, Any]:
            p = POWER_PORT.validate(power_w)
            raw_vals = []
            for x in POSITIONS_MM:
                dist = (200.0 - x) * 0.001
                if self._model_class == "composite":
                    theta = (p / ROD_AREA_M2) * (min(dist, 0.1) / float(self._kappa_2) + max(0.0, dist - 0.1) / float(self._kappa_1))
                else:
                    pot = p * dist / (ROD_AREA_M2 * self._kappa)
                    theta = 2.0 * pot / (1.0 + math.sqrt(1.0 + 2.0 * self._alpha * pot))
                raw_vals.append(20.0 + theta)
            ordinal = state["measure_count"]
            state["measure_count"] = ordinal + 1
            offset = (
                self._anom_sign * self._anom_mag
                if self.difficulty in ("L2", "L4") and sparse_fault_schedule(self.seed, TASK_ID, ordinal)
                else 0.0
            )
            acq = self.kernel.acquisition_index
            eid = self._event_id(acq)
            chans = []
            shown = []
            rids = []
            for idx, raw in enumerate(raw_vals):
                off = offset if idx == 0 else 0.0
                d = quantize_and_check_visibility(raw, off, step=0.1, low=0.0, high=150.0)
                rid = f"{eid}:t_{idx}"
                chans.append(DisplayChannel(rid, f"t_{idx}", d.shown_value, "degC", view="thermocouple"))
                self._reading_ids.add(rid)
                shown.append(round(d.shown_value, 1))
                rids.append(rid)
                if off != 0.0 and d.visible_change:
                    self._anomaly_targets.add((rid, f"t_{idx}"))
            self.tracker.register_event(DisplayEvent(self.episode_id, eid, acq, tuple(chans)))
            self.tracker.mark_numeric_delivered(eid)
            return {"event_id": eid, "power_w": p, "temperatures_c": shown, "reading_ids": rids}

        return self._acquisition("measure_profile", _op, 1.0)

    def submit(self, answer: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(answer, dict):
            return self._invalid_action("submit")
        problem = review_problem(answer.get("observation_review"))
        if problem:
            return self.kernel.run_action("submit", lambda _s: (_ for _ in ()).throw(ValueError(problem)))
        res = self.kernel.submit(answer, lambda p, _s: isinstance(p, dict) and not review_problem(p.get("observation_review")))
        if res.get("success") and res.get("result", {}).get("valid"):
            self._submitted_answer = dict(answer)
        return res

    def evaluate_submission(self, answer: dict[str, Any] | None = None) -> dict[str, Any]:
        sub = getattr(self, "_submitted_answer", None) if answer is None else answer
        if not isinstance(sub, dict) or review_problem(sub.get("observation_review")):
            return {"valid": False, "passed": False, "scientific_result_correct": False, "complete_task_success": False}
        review = evaluate_observation_review(sub.get("observation_review"), self._anomaly_targets, episode_reading_ids=self._reading_ids)
        ok = sub.get("model_class") == self._model_class
        return build_result_only_outcome(primary_checks={"model_class": ok}, observation_review_result=review, budget_compliant=self.kernel.budget_compliant)
