"""Native phybench_v2 implementation for `isopentyl_acetate_prep`."""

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

TASK_ID = "isopentyl_acetate_prep"
TIME_PORT = Port("minutes", "min", 1.0, 180.0)


class IsopentylAcetateV2Lab(NativeLab):
    """Fischer esterification synthesis prep with equilibrium conversion & GC display."""

    def __init__(self, *, seed: int, difficulty: str = "L1", episode_id: str | None = None) -> None:
        require_allowed(TASK_ID)
        self.seed = int(seed)
        self.streams = build_streams(self.seed, TASK_ID, difficulty)
        self.difficulty = self.streams.difficulty
        self._init_identity(episode_id)
        self._keq = self.streams.mechanism_rng.uniform(2.0, 3.2) if self.difficulty in ("L3", "L4") else self.streams.base_rng.uniform(3.6, 4.4)
        self._tau_min = self.streams.base_rng.uniform(18.0, 32.0)
        self._anom_sign = self.streams.anomaly_rng.choice([-1.0, 1.0])
        self._anom_mag = self.streams.anomaly_rng.uniform(0.06, 0.12)
        self.ledger = MaterialLedger(episode_id=self.episode_id)
        self.reactor = self.ledger.create_lot(kind="vessel", volume_ml=50.0, capacity_ml=100.0, components_mol={"acid": 0.15, "alcohol": 0.10, "ester": 0.0, "water": 0.0})
        self.kernel = LabKernel(episode_id=self.episode_id, task_id=TASK_ID, initial_state={"elapsed_min": 0.0, "gc_count": 0})
        self.tracker = DeliveryTracker()
        self._anomaly_targets: set[tuple[str, str]] = set()
        self._reading_ids: set[str] = set()

    def physics_truth(self) -> dict[str, Any]:
        return {"keq": self._keq, "tau_min": self._tau_min}

    def sample_gc(self, minutes: float = 30.0) -> dict[str, Any]:
        def _op(state: dict[str, Any]) -> dict[str, Any]:
            dt = TIME_PORT.validate(minutes)
            state["elapsed_min"] += dt
            a, b = 0.15, 0.10
            lo, hi = 0.0, min(a, b)
            for _ in range(50):
                x = 0.5 * (lo + hi)
                if x * x > self._keq * (a - x) * (b - x):
                    hi = x
                else:
                    lo = x
            xeq = 0.5 * (lo + hi)
            ester_frac = (xeq * (-math.expm1(-state["elapsed_min"] / self._tau_min))) / b
            ordinal = state["gc_count"]
            state["gc_count"] = ordinal + 1
            offset = (
                self._anom_sign * self._anom_mag
                if self.difficulty in ("L2", "L4") and sparse_fault_schedule(self.seed, TASK_ID, ordinal)
                else 0.0
            )
            d = quantize_and_check_visibility(ester_frac, offset, step=0.001, low=0.0, high=1.0)
            acq = self.kernel.acquisition_index
            eid = self._event_id(acq)
            rid = f"{eid}:ester_fraction"
            self.tracker.register_event(DisplayEvent(self.episode_id, eid, acq, (DisplayChannel(rid, "ester_fraction", d.shown_value, "frac", view="gc"),)))
            self.tracker.mark_numeric_delivered(eid)
            self._reading_ids.add(rid)
            if offset != 0.0 and d.visible_change:
                self._anomaly_targets.add((rid, "ester_fraction"))
            return {"event_id": eid, "reading_id": rid, "elapsed_min": state["elapsed_min"], "ester_fraction": round(d.shown_value, 3)}

        return self._acquisition("sample_gc", _op, 1.0, materials=True)

    def submit(self, answer: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(answer, dict):
            return self._invalid_action("submit")
        if not isinstance(answer.get("keq"), (int, float)) or isinstance(answer.get("keq"), bool):
            return self.kernel.run_action("submit", lambda _s: (_ for _ in ()).throw(ValueError("keq is required")))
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
        ok = isinstance(sub.get("keq"), (int, float)) and abs(float(sub["keq"]) - self._keq) <= 0.4
        return build_result_only_outcome(primary_checks={"keq": ok}, observation_review_result=review, budget_compliant=self.kernel.budget_compliant)
