"""Native phybench_v2 implementation for `friction`."""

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

TASK_ID = "friction"
GRAVITY_M_S2 = 9.81
ANGLE_PORT = Port("angle_deg", "deg", 5.0, 60.0)


class FrictionV2Lab(NativeLab):
    """Inclined-plane static and kinetic friction identification."""

    def __init__(self, *, seed: int, difficulty: str = "L1", episode_id: str | None = None) -> None:
        require_allowed(TASK_ID)
        self.seed = int(seed)
        self.streams = build_streams(self.seed, TASK_ID, difficulty)
        self.difficulty = self.streams.difficulty
        self._init_identity(episode_id)
        mu_s = self.streams.base_rng.uniform(0.32, 0.62)
        self._mu_s = mu_s
        self._mu_k = mu_s * self.streams.base_rng.uniform(0.55, 0.85)
        self._mu_0 = mu_s * self.streams.base_rng.uniform(0.50, 0.80)
        self._vel_c = self.streams.mechanism_rng.uniform(0.05, 0.18) if self.difficulty in ("L3", "L4") else 0.0
        self._anom_sign = self.streams.anomaly_rng.choice([-1.0, 1.0])
        self._anom_mag = self.streams.anomaly_rng.uniform(0.08, 0.15)
        self.kernel = LabKernel(episode_id=self.episode_id, task_id=TASK_ID, initial_state={"measure_count": 0})
        self.tracker = DeliveryTracker()
        self._anomaly_targets: set[tuple[str, str]] = set()
        self._reading_ids: set[str] = set()

    def physics_truth(self) -> dict[str, Any]:
        return {
            "mu_s": self._mu_s,
            "mu_k": self._mu_k,
            "mu_0": self._mu_0,
            "velocity_coefficient_s_per_m": self._vel_c,
        }

    def run_incline(self, angle_deg: float, mass_g: float = 200.0) -> dict[str, Any]:
        def _op(state: dict[str, Any]) -> dict[str, Any]:
            ang = ANGLE_PORT.validate(angle_deg)
            rad = math.radians(ang)
            slips = math.tan(rad) > self._mu_s
            accel = max(0.0, GRAVITY_M_S2 * (math.sin(rad) - self._mu_k * math.cos(rad))) if slips else 0.0
            ordinal = state["measure_count"]
            state["measure_count"] = ordinal + 1
            offset = (
                self._anom_sign * self._anom_mag
                if self.difficulty in ("L2", "L4") and sparse_fault_schedule(self.seed, TASK_ID, ordinal)
                else 0.0
            )
            da = quantize_and_check_visibility(accel, offset, step=0.001, low=0.0, high=10.0)
            acq = self.kernel.acquisition_index
            eid = self._event_id(acq)
            rid = f"{eid}:acceleration_m_s2"
            self.tracker.register_event(DisplayEvent(self.episode_id, eid, acq, (DisplayChannel(rid, "acceleration_m_s2", da.shown_value, "m/s^2", view="motion"),)))
            self.tracker.mark_numeric_delivered(eid)
            self._reading_ids.add(rid)
            if offset != 0.0 and da.visible_change:
                self._anomaly_targets.add((rid, "acceleration_m_s2"))
            return {"event_id": eid, "reading_id": rid, "angle_deg": ang, "mass_g": float(mass_g), "slips": slips, "acceleration_m_s2": round(da.shown_value, 3)}

        return self._acquisition("run_incline", _op, 1.0)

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
        ms = isinstance(sub.get("mu_s"), (int, float)) and abs(float(sub["mu_s"]) - self._mu_s) <= 0.04
        mk = isinstance(sub.get("mu_k"), (int, float)) and abs(float(sub["mu_k"]) - self._mu_k) <= 0.04
        return build_result_only_outcome(primary_checks={"mu_s": ms, "mu_k": mk}, observation_review_result=review, budget_compliant=self.kernel.budget_compliant)
