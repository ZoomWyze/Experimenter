"""Native phybench_v2 implementation for `viscoelastic_recovery_identification`."""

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

TASK_ID = "viscoelastic_recovery_identification"
LENGTH_MM = 50.0
STRESS_PORT = Port("stress_mpa", "MPa", 0.0, 20.0)
TIME_PORT = Port("seconds", "s", 0.1, 240.0)


class ViscoelasticRecoveryV2Lab(NativeLab):
    """Linear viscoelastic creep/recovery (single recovery vs slow recovery / terminal flow)."""

    def __init__(self, *, seed: int, difficulty: str = "L1", episode_id: str | None = None) -> None:
        require_allowed(TASK_ID)
        self.seed = int(seed)
        self.streams = build_streams(self.seed, TASK_ID, difficulty)
        self.difficulty = self.streams.difficulty
        self._init_identity(episode_id)
        self._j0 = self.streams.base_rng.uniform(0.012, 0.022)
        self._j1 = self.streams.base_rng.uniform(0.025, 0.045)
        self._tau1 = self.streams.base_rng.uniform(1.4, 3.5)
        self._j2 = self._tau2 = self._fluidity = 0.0
        self._family = "single_recovery"
        if self.difficulty in ("L3", "L4"):
            if self.streams.mechanism_rng.randint(0, 1):
                self._family = "slow_recovery"
                self._j2 = self.streams.mechanism_rng.uniform(0.018, 0.032)
                self._tau2 = self.streams.mechanism_rng.uniform(18.0, 38.0)
            else:
                self._family = "terminal_flow"
                self._fluidity = self.streams.mechanism_rng.uniform(0.00018, 0.00032)
        self.kernel = LabKernel(
            episode_id=self.episode_id,
            task_id=TASK_ID,
            initial_state={"stress": 0.0, "q1": 0.0, "q2": 0.0, "flow": 0.0, "measure_count": 0},
        )
        self.tracker = DeliveryTracker()
        self._anomaly_targets: set[tuple[str, str]] = set()
        self._reading_ids: set[str] = set()

    def physics_truth(self) -> dict[str, Any]:
        return {
            "response_family": self._family,
            "j0_per_mpa": self._j0,
            "j1_per_mpa": self._j1,
            "tau1_s": self._tau1,
            "j2_per_mpa": self._j2,
            "tau2_s": self._tau2,
            "fluidity_per_mpa_s": self._fluidity,
        }

    def creep_step(self, stress_mpa: float, seconds: float) -> dict[str, Any]:
        def _op(state: dict[str, Any]) -> dict[str, Any]:
            s = STRESS_PORT.validate(stress_mpa)
            dt = TIME_PORT.validate(seconds)
            q1 = self._j1 * s + (state["q1"] - self._j1 * s) * math.exp(-dt / self._tau1)
            q2 = (
                self._j2 * s + (state["q2"] - self._j2 * s) * math.exp(-dt / self._tau2)
                if self._tau2 > 0.0
                else 0.0
            )
            flow = state["flow"] + self._fluidity * s * dt
            state.update({"stress": s, "q1": q1, "q2": q2, "flow": flow})
            raw = LENGTH_MM * (self._j0 * s + q1 + q2 + flow)
            ordinal = state["measure_count"]
            state["measure_count"] = ordinal + 1
            offset = 0.012 if s > 0.0 and self.difficulty in ("L2", "L4") and sparse_fault_schedule(self.seed, TASK_ID, ordinal) else 0.0
            d = quantize_and_check_visibility(raw, offset, step=0.001, low=0.0, high=200.0)
            acq = self.kernel.acquisition_index
            eid = self._event_id(acq)
            rid = f"{eid}:displacement_mm"
            self.tracker.register_event(DisplayEvent(self.episode_id, eid, acq, (DisplayChannel(rid, "displacement_mm", d.shown_value, "mm", view="dial"),)))
            self.tracker.mark_numeric_delivered(eid)
            self._reading_ids.add(rid)
            if offset != 0.0 and d.visible_change:
                self._anomaly_targets.add((rid, "displacement_mm"))
            return {"event_id": eid, "reading_id": rid, "stress_mpa": s, "displacement_mm": round(d.shown_value, 3)}

        return self._acquisition("creep_step", _op, float(seconds))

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
        ok = sub.get("response_family") == self._family
        return build_result_only_outcome(primary_checks={"response_family": ok}, observation_review_result=review, budget_compliant=self.kernel.budget_compliant)
