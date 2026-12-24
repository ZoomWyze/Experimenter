"""Native phybench_v2 implementation for `calorimetry`."""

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

TASK_ID = "calorimetry"
ACID_ML, BASE_ML, CONC_M, SPECIFIC_HEAT = 50.0, 50.0, 1.0, 4.18
MIX_TAU_S = 8.0
TIME_PORT = Port("seconds", "s", 1.0, 600.0)


class CalorimetryV2Lab(NativeLab):
    """Calibrated 1:1 exothermic reaction enthalpy with optional slow kinetic fraction (L3/L4)."""

    def __init__(self, *, seed: int, difficulty: str = "L1", episode_id: str | None = None) -> None:
        require_allowed(TASK_ID)
        self.seed = int(seed)
        self.streams = build_streams(self.seed, TASK_ID, difficulty)
        self.difficulty = self.streams.difficulty
        self._init_identity(episode_id)
        self._room_c = self.streams.base_rng.uniform(16.0, 28.0)
        self._acid_c = self._room_c + self.streams.base_rng.uniform(-0.8, 0.8)
        self._base_c = self._room_c + self.streams.base_rng.uniform(-0.8, 0.8)
        self._delta_h = self.streams.base_rng.uniform(-64.0, -42.0)
        self._loss = self.streams.base_rng.uniform(0.0015, 0.0025)
        self._slow_frac = self.streams.mechanism_rng.uniform(0.30, 0.45) if self.difficulty in ("L3", "L4") else 0.0
        self._anom_sign = self.streams.anomaly_rng.choice([-1.0, 1.0])
        self._anom_mag = self.streams.anomaly_rng.uniform(1.1, 1.6)
        self.kernel = LabKernel(
            episode_id=self.episode_id,
            task_id=TASK_ID,
            initial_state={"mixed": False, "elapsed_s": 0.0, "measure_count": 0},
        )
        self.tracker = DeliveryTracker()
        self._anomaly_targets: set[tuple[str, str]] = set()
        self._reading_ids: set[str] = set()

    def physics_truth(self) -> dict[str, Any]:
        return {
            "delta_h_kj_per_mol": self._delta_h,
            "heat_loss_per_s": self._loss,
            "slow_fraction": self._slow_frac,
        }

    def _mixture_temp(self, t: float) -> float:
        moles = CONC_M * ACID_ML / 1000.0
        delta_t = (-self._delta_h * 1000.0 * moles) / ((ACID_ML + BASE_ML) * SPECIFIC_HEAT)
        mixed_init = 0.5 * (self._acid_c + self._base_c)
        k = self._loss
        cooling = math.exp(-k * t)
        fast = delta_t * (cooling - math.exp(-t / MIX_TAU_S)) / (1.0 - k * MIX_TAU_S)
        slow = delta_t * (cooling - math.exp(-t / 45.0)) / (1.0 - k * 45.0)
        rise = (1.0 - self._slow_frac) * fast + self._slow_frac * slow
        return self._room_c + (mixed_init - self._room_c) * cooling + rise

    def mix(self) -> dict[str, Any]:
        def _op(state: dict[str, Any]) -> dict[str, Any]:
            if state["mixed"]:
                raise ValueError("solutions are already mixed")
            state["mixed"] = True
            state["elapsed_s"] = 0.0
            return {"mixed": True, "temperature_c": round(0.5 * (self._acid_c + self._base_c), 2)}

        return self.kernel.run_action("mix", _op, is_acquisition=False)

    def read_temperature(self, seconds_after_mixing: float = 0.0) -> dict[str, Any]:
        def _op(state: dict[str, Any]) -> dict[str, Any]:
            if not state["mixed"]:
                raise ValueError("mix solutions before reading reaction temperature")
            t = TIME_PORT.validate(seconds_after_mixing) if seconds_after_mixing > 0 else 0.0
            state["elapsed_s"] = t
            raw = self._mixture_temp(t)
            ordinal = state["measure_count"]
            state["measure_count"] = ordinal + 1
            offset = (
                self._anom_sign * self._anom_mag
                if t > 0.0 and self.difficulty in ("L2", "L4") and sparse_fault_schedule(self.seed, TASK_ID, ordinal)
                else 0.0
            )
            d = quantize_and_check_visibility(raw, offset, step=0.01, low=10.0, high=50.0)
            acq = self.kernel.acquisition_index
            eid = self._event_id(acq)
            rid = f"{eid}:temperature_c"
            self.tracker.register_event(DisplayEvent(self.episode_id, eid, acq, (DisplayChannel(rid, "temperature_c", d.shown_value, "degC", view="thermometer"),)))
            self.tracker.mark_numeric_delivered(eid)
            self._reading_ids.add(rid)
            if offset != 0.0 and d.visible_change:
                self._anomaly_targets.add((rid, "temperature_c"))
            return {"event_id": eid, "reading_id": rid, "seconds_after_mixing": t, "temperature_c": round(d.shown_value, 2)}

        return self._acquisition("read_temperature", _op, 1.0)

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
        ok = isinstance(sub.get("delta_h_kj_per_mol"), (int, float)) and abs(float(sub["delta_h_kj_per_mol"]) - self._delta_h) <= 2.5
        return build_result_only_outcome(primary_checks={"delta_h_kj_per_mol": ok}, observation_review_result=review, budget_compliant=self.kernel.budget_compliant)
