"""Native phybench_v2 implementation for `cantilever_elasticity_identification`."""

from __future__ import annotations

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

TASK_ID = "cantilever_elasticity_identification"
WIDTH_MM = 20.0
LENGTHS_MM = (100.0, 140.0, 180.0, 220.0)
LOAD_PORT = Port("load_n", "N", 0.5, 1.5)


class CantileverElasticityV2Lab(NativeLab):
    """Euler-Bernoulli cantilever beam with optional rotational clamp compliance (L3/L4)."""

    def __init__(self, *, seed: int, difficulty: str = "L1", episode_id: str | None = None) -> None:
        require_allowed(TASK_ID)
        self.seed = int(seed)
        self.streams = build_streams(self.seed, TASK_ID, difficulty)
        self.difficulty = self.streams.difficulty
        self._init_identity(episode_id)
        self._e_gpa = self.streams.base_rng.uniform(60.0, 90.0)
        self._thickness_mm = self.streams.base_rng.uniform(1.8, 2.2)
        self._clamp = self.streams.mechanism_rng.uniform(70.0, 130.0) if self.difficulty in ("L3", "L4") else 1e30
        self.kernel = LabKernel(episode_id=self.episode_id, task_id=TASK_ID, initial_state={"measure_count": 0})
        self.tracker = DeliveryTracker()
        self._anomaly_targets: set[tuple[str, str]] = set()
        self._reading_ids: set[str] = set()

    def physics_truth(self) -> dict[str, Any]:
        return {
            "young_modulus_gpa": self._e_gpa,
            "thickness_mm": self._thickness_mm,
            "clamp_stiffness_nm_per_rad": self._clamp,
        }

    def measure_deflection(self, load_n: float, length_mm: float) -> dict[str, Any]:
        def _op(state: dict[str, Any]) -> dict[str, Any]:
            p = LOAD_PORT.validate(load_n)
            l_mm = float(length_mm)
            if l_mm not in LENGTHS_MM:
                raise ValueError(f"length_mm must be one of {LENGTHS_MM}")
            length = l_mm / 1000.0
            inertia = (WIDTH_MM / 1000.0) * ((self._thickness_mm / 1000.0) ** 3) / 12.0
            elastic = p * (length ** 3) / (3.0 * (self._e_gpa * 1e9) * inertia)
            clamp = p * (length ** 2) / self._clamp
            raw = 1000.0 * (elastic + clamp)
            ordinal = state["measure_count"]
            state["measure_count"] = ordinal + 1
            offset = 0.08 if self.difficulty in ("L2", "L4") and sparse_fault_schedule(self.seed, TASK_ID, ordinal) else 0.0
            d = quantize_and_check_visibility(raw, offset, step=0.01, low=0.0, high=12.0)
            acq = self.kernel.acquisition_index
            eid = self._event_id(acq)
            rid = f"{eid}:deflection_mm"
            self.tracker.register_event(DisplayEvent(self.episode_id, eid, acq, (DisplayChannel(rid, "deflection_mm", d.shown_value, "mm", view="dial"),)))
            self.tracker.mark_numeric_delivered(eid)
            self._reading_ids.add(rid)
            if offset != 0.0 and d.visible_change:
                self._anomaly_targets.add((rid, "deflection_mm"))
            return {"event_id": eid, "reading_id": rid, "load_n": p, "length_mm": l_mm, "deflection_mm": round(d.shown_value, 2)}

        return self._acquisition("measure_deflection", _op, 1.0)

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
        ok = isinstance(sub.get("young_modulus_gpa"), (int, float)) and abs(float(sub["young_modulus_gpa"]) - self._e_gpa) <= 4.0
        return build_result_only_outcome(primary_checks={"young_modulus_gpa": ok}, observation_review_result=review, budget_compliant=self.kernel.budget_compliant)
