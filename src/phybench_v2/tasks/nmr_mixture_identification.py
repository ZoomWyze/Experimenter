"""Native phybench_v2 implementation for `nmr_mixture_identification`."""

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

TASK_ID = "nmr_mixture_identification"
B_PORT = Port("b_value", "s/mm^2", 0.0, 2.0)


class NmrMixtureV2Lab(NativeLab):
    """Overlapping NMR mixture diffusion/T1 identification (uniform vs distinct diffusion)."""

    def __init__(self, *, seed: int, difficulty: str = "L1", episode_id: str | None = None) -> None:
        require_allowed(TASK_ID)
        self.seed = int(seed)
        self.streams = build_streams(self.seed, TASK_ID, difficulty)
        self.difficulty = self.streams.difficulty
        self._init_identity(episode_id)
        weights = [self.streams.base_rng.uniform(0.2, 0.5) for _ in range(3)]
        s = sum(weights)
        self._fractions = [w / s for w in weights]
        if self.difficulty in ("L3", "L4"):
            self._diffusion = [
                self.streams.mechanism_rng.uniform(0.35, 0.50),
                self.streams.mechanism_rng.uniform(0.70, 0.85),
                self.streams.mechanism_rng.uniform(1.05, 1.20),
            ]
        else:
            common = self.streams.base_rng.uniform(0.65, 0.85)
            self._diffusion = [common, common, common]
        self._anom_sign = self.streams.anomaly_rng.choice([-1.0, 1.0])
        self._anom_mag = self.streams.anomaly_rng.uniform(80.0, 160.0)
        self.ledger = MaterialLedger(episode_id=self.episode_id)
        self.tube = self.ledger.create_lot(kind="sample", volume_ml=0.6, capacity_ml=1.0, components_mol={"mix": 0.001})
        self.kernel = LabKernel(episode_id=self.episode_id, task_id=TASK_ID, initial_state={"acquire_count": 0})
        self.tracker = DeliveryTracker()
        self._anomaly_targets: set[tuple[str, str]] = set()
        self._reading_ids: set[str] = set()

    def physics_truth(self) -> dict[str, Any]:
        distinct = len({round(d, 6) for d in self._diffusion}) > 1
        return {
            "fractions": list(self._fractions),
            "diffusion": list(self._diffusion),
            "model_class": "multi_diffusion" if distinct else "single_diffusion",
        }

    def acquire(self, b_value: float = 0.0) -> dict[str, Any]:
        def _op(state: dict[str, Any]) -> dict[str, Any]:
            b = B_PORT.validate(b_value)
            raw = 1000.0 * sum(f * math.exp(-d * b) for f, d in zip(self._fractions, self._diffusion))
            ordinal = state["acquire_count"]
            state["acquire_count"] = ordinal + 1
            offset = (
                self._anom_sign * self._anom_mag
                if self.difficulty in ("L2", "L4") and sparse_fault_schedule(self.seed, TASK_ID, ordinal)
                else 0.0
            )
            d = quantize_and_check_visibility(raw, offset, step=0.1, low=0.0, high=2000.0)
            acq = self.kernel.acquisition_index
            eid = self._event_id(acq)
            rid = f"{eid}:signal"
            self.tracker.register_event(DisplayEvent(self.episode_id, eid, acq, (DisplayChannel(rid, "signal", d.shown_value, "au", view="nmr"),)))
            self.tracker.mark_numeric_delivered(eid)
            self._reading_ids.add(rid)
            if offset != 0.0 and d.visible_change:
                self._anomaly_targets.add((rid, "signal"))
            return {"event_id": eid, "reading_id": rid, "b_value": b, "signal": round(d.shown_value, 1)}

        return self._acquisition("acquire", _op, 1.0, materials=True)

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
        distinct = len({round(d, 6) for d in self._diffusion}) > 1
        ok = sub.get("model_class") == ("multi_diffusion" if distinct else "single_diffusion")
        return build_result_only_outcome(primary_checks={"model_class": ok}, observation_review_result=review, budget_compliant=self.kernel.budget_compliant)
