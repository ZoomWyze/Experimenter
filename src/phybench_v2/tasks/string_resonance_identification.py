"""Native phybench_v2 implementation for `string_resonance_identification`."""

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

TASK_ID = "string_resonance_identification"
LEN_PORT = Port("length_m", "m", 0.4, 1.2)
TENSION_PORT = Port("force_n", "N", 5.0, 40.0)


class StringResonanceV2Lab(NativeLab):
    """Fixed-node flexible string resonance with optional bending rigidity (L3/L4)."""

    def __init__(self, *, seed: int, difficulty: str = "L1", episode_id: str | None = None) -> None:
        require_allowed(TASK_ID)
        self.seed = int(seed)
        self.streams = build_streams(self.seed, TASK_ID, difficulty)
        self.difficulty = self.streams.difficulty
        self._init_identity(episode_id)
        self._mu = self.streams.base_rng.uniform(0.0012, 0.0032)
        self._damping = self.streams.base_rng.uniform(0.012, 0.030)
        self._bending = self.streams.mechanism_rng.uniform(0.003, 0.006) if self.difficulty in ("L3", "L4") else 0.0
        self._anom_sign = self.streams.anomaly_rng.choice([-1.0, 1.0])
        self._anom_mag = self.streams.anomaly_rng.uniform(1.5, 3.0)
        self.kernel = LabKernel(episode_id=self.episode_id, task_id=TASK_ID, initial_state={"measure_count": 0})
        self.tracker = DeliveryTracker()
        self._anomaly_targets: set[tuple[str, str]] = set()
        self._reading_ids: set[str] = set()

    def physics_truth(self) -> dict[str, Any]:
        return {
            "linear_density_kg_m": self._mu,
            "damping": self._damping,
            "bending_rigidity_nm2": self._bending,
        }

    def measure_mode(self, mode: int = 1, length_m: float = 0.8, force_n: float = 15.0) -> dict[str, Any]:
        def _op(state: dict[str, Any]) -> dict[str, Any]:
            n = int(mode)
            if not 1 <= n <= 6:
                raise ValueError("mode must be in 1..6")
            length = LEN_PORT.validate(length_m)
            force = TENSION_PORT.validate(force_n)
            f0 = math.sqrt(force / self._mu) / (2.0 * length)
            bend = self._bending * (math.pi ** 2) / (force * length * length)
            fn = f0 * math.sqrt(n * n + bend * (n ** 4))
            ordinal = state["measure_count"]
            state["measure_count"] = ordinal + 1
            offset = (
                self._anom_sign * self._anom_mag
                if self.difficulty in ("L2", "L4") and sparse_fault_schedule(self.seed, TASK_ID, ordinal)
                else 0.0
            )
            df = quantize_and_check_visibility(fn, offset, step=0.01, low=0.0, high=2000.0)
            acq = self.kernel.acquisition_index
            eid = self._event_id(acq)
            rid = f"{eid}:frequency_hz"
            self.tracker.register_event(DisplayEvent(self.episode_id, eid, acq, (DisplayChannel(rid, "frequency_hz", df.shown_value, "Hz", view="generator"),)))
            self.tracker.mark_numeric_delivered(eid)
            self._reading_ids.add(rid)
            if offset != 0.0 and df.visible_change:
                self._anomaly_targets.add((rid, "frequency_hz"))
            return {"event_id": eid, "reading_id": rid, "mode": n, "frequency_hz": round(df.shown_value, 2)}

        return self._acquisition("measure_mode", _op, 1.0)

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
        ok = isinstance(sub.get("linear_density_kg_m"), (int, float)) and abs(float(sub["linear_density_kg_m"]) - self._mu) / self._mu <= 0.08
        return build_result_only_outcome(primary_checks={"linear_density_kg_m": ok}, observation_review_result=review, budget_compliant=self.kernel.budget_compliant)
