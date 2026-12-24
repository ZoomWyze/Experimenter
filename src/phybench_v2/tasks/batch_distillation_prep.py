"""Native phybench_v2 implementation for `batch_distillation_prep`."""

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
from phybench_v2.materials.transactions import MaterialLedger
from phybench_v2.tasks import require_allowed
from phybench_v2.tasks._native import NativeLab

TASK_ID = "batch_distillation_prep"
ALPHA = math.exp(4000.0 * (1.0 / 350.0 - 1.0 / 365.0))
XA_PORT = Port("x_a", "frac", 0.0, 1.0)


class BatchDistillationV2Lab(NativeLab):
    """Single-stage batch distillation with optional Margules non-ideality (L3/L4)."""

    def __init__(self, *, seed: int, difficulty: str = "L1", episode_id: str | None = None) -> None:
        require_allowed(TASK_ID)
        self.seed = int(seed)
        self.streams = build_streams(self.seed, TASK_ID, difficulty)
        self.difficulty = self.streams.difficulty
        self._init_identity(episode_id)
        self._initial_x = self.streams.base_rng.uniform(0.35, 0.65)
        self._interaction = self.streams.mechanism_rng.uniform(0.8, 1.6) if self.difficulty in ("L3", "L4") else 0.0
        self._anom_sign = self.streams.anomaly_rng.choice([-1.0, 1.0])
        self._anom_mag = self.streams.anomaly_rng.uniform(0.04, 0.09)
        self.ledger = MaterialLedger(episode_id=self.episode_id)
        self.pot = self.ledger.create_lot(kind="vessel", volume_ml=100.0, capacity_ml=120.0, components_mol={"a": self._initial_x, "b": 1.0 - self._initial_x})
        self.kernel = LabKernel(episode_id=self.episode_id, task_id=TASK_ID, initial_state={"sample_count": 0})
        self.tracker = DeliveryTracker()
        self._anomaly_targets: set[tuple[str, str]] = set()
        self._reading_ids: set[str] = set()

    def physics_truth(self) -> dict[str, Any]:
        return {
            "initial_x": self._initial_x,
            "interaction": self._interaction,
            "model_class": "margules" if self._interaction > 0.0 else "ideal",
        }

    def sample_vapor(self, x_a: float) -> dict[str, Any]:
        def _op(state: dict[str, Any]) -> dict[str, Any]:
            x = XA_PORT.validate(x_a)
            ga = math.exp(self._interaction * ((1.0 - x) ** 2))
            gb = math.exp(self._interaction * (x ** 2))
            ya = (x * ALPHA * ga) / ((1.0 - x) * gb + x * ALPHA * ga)
            ordinal = state["sample_count"]
            state["sample_count"] = ordinal + 1
            offset = (
                self._anom_sign * self._anom_mag
                if self.difficulty in ("L2", "L4") and sparse_fault_schedule(self.seed, TASK_ID, ordinal)
                else 0.0
            )
            d = quantize_and_check_visibility(ya, offset, step=0.001, low=0.0, high=1.0)
            acq = self.kernel.acquisition_index
            eid = self._event_id(acq)
            rid = f"{eid}:y_a"
            self.tracker.register_event(DisplayEvent(self.episode_id, eid, acq, (DisplayChannel(rid, "y_a", d.shown_value, "frac", view="refractometer"),)))
            self.tracker.mark_numeric_delivered(eid)
            self._reading_ids.add(rid)
            if offset != 0.0 and d.visible_change:
                self._anomaly_targets.add((rid, "y_a"))
            return {"event_id": eid, "reading_id": rid, "x_a": x, "y_a": round(d.shown_value, 3)}

        return self._acquisition("sample_vapor", _op, 1.0, materials=True)

    def submit(self, answer: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(answer, dict):
            return self._invalid_action("submit")
        if answer.get("model_class") not in {"ideal", "margules"}:
            return self.kernel.run_action("submit", lambda _s: (_ for _ in ()).throw(ValueError("model_class is required")))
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
        ok = sub.get("model_class") == ("margules" if self._interaction > 0.0 else "ideal")
        return build_result_only_outcome(primary_checks={"model_class": ok}, observation_review_result=review, budget_compliant=self.kernel.budget_compliant)
