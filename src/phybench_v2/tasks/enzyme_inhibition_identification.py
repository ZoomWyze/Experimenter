"""Native phybench_v2 implementation for `enzyme_inhibition_identification`."""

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

TASK_ID = "enzyme_inhibition_identification"
SUB_PORT = Port("substrate_mm", "mM", 0.05, 5.0)
INH_PORT = Port("inhibitor_mm", "mM", 0.0, 2.0)
TIME_PORT = Port("seconds", "s", 10.0, 3600.0)


class EnzymeInhibitionV2Lab(NativeLab):
    """Integrated reversible enzyme inhibition (competitive vs partial competitive L3/L4)."""

    def __init__(self, *, seed: int, difficulty: str = "L1", episode_id: str | None = None) -> None:
        require_allowed(TASK_ID)
        self.seed = int(seed)
        self.streams = build_streams(self.seed, TASK_ID, difficulty)
        self.difficulty = self.streams.difficulty
        self._init_identity(episode_id)
        self._vmax = self.streams.base_rng.uniform(0.012, 0.028)
        self._km = self.streams.base_rng.uniform(0.25, 0.75)
        self._ki = self.streams.base_rng.uniform(0.25, 0.75)
        self._gain = self.streams.base_rng.uniform(8.0, 12.0)
        self._blank = self.streams.base_rng.uniform(0.01, 0.03)
        self._ks = self.streams.base_rng.uniform(0.7, 3.0)
        self._rho = self.streams.mechanism_rng.uniform(0.2, 0.5) if self.difficulty in ("L3", "L4") else 0.0
        self._anom_sign = self.streams.anomaly_rng.choice([-1.0, 1.0])
        self._anom_mag = self.streams.anomaly_rng.uniform(0.15, 0.30)
        self.ledger = MaterialLedger(episode_id=self.episode_id)
        self.enzyme = self.ledger.create_lot(kind="stock", volume_ml=50.0, capacity_ml=50.0, components_mol={"enzyme": 0.001})
        self.kernel = LabKernel(episode_id=self.episode_id, task_id=TASK_ID, initial_state={"measure_count": 0})
        self.tracker = DeliveryTracker()
        self._anomaly_targets: set[tuple[str, str]] = set()
        self._reading_ids: set[str] = set()

    def physics_truth(self) -> dict[str, Any]:
        return {
            "model_class": "partial_competitive" if self._rho > 0.0 else "competitive",
            "vmax": self._vmax,
            "km": self._km,
            "ki": self._ki,
            "rho": self._rho,
            "ks": self._ks,
        }

    def measure_absorbance(self, substrate_mm: float, inhibitor_mm: float = 0.0, seconds: float = 600.0) -> dict[str, Any]:
        def _op(state: dict[str, Any]) -> dict[str, Any]:
            s = SUB_PORT.validate(substrate_mm)
            inh = INH_PORT.validate(inhibitor_mm)
            t = TIME_PORT.validate(seconds) / 60.0
            a = self._km * (1.0 + inh / self._ki) / (1.0 + self._rho * inh / self._ki)
            lo, hi = 0.0, s
            for _ in range(45):
                p = 0.5 * (lo + hi)
                elapsed = a * math.log(s / max(s - p, 1e-15)) + p + (s * p - 0.5 * p * p) / self._ks
                if elapsed < self._vmax * t:
                    lo = p
                else:
                    hi = p
            prod = 0.5 * (lo + hi)
            raw = self._blank + self._gain * prod
            ordinal = state["measure_count"]
            state["measure_count"] = ordinal + 1
            offset = (
                self._anom_sign * self._anom_mag
                if self.difficulty in ("L2", "L4") and sparse_fault_schedule(self.seed, TASK_ID, ordinal)
                else 0.0
            )
            d = quantize_and_check_visibility(raw, offset, step=0.001, low=0.0, high=20.0)
            acq = self.kernel.acquisition_index
            eid = self._event_id(acq)
            rid = f"{eid}:absorbance"
            self.tracker.register_event(DisplayEvent(self.episode_id, eid, acq, (DisplayChannel(rid, "absorbance", d.shown_value, "AU", view="spectrophotometer"),)))
            self.tracker.mark_numeric_delivered(eid)
            self._reading_ids.add(rid)
            if offset != 0.0 and d.visible_change:
                self._anomaly_targets.add((rid, "absorbance"))
            return {"event_id": eid, "reading_id": rid, "absorbance": round(d.shown_value, 3)}

        return self._acquisition("measure_absorbance", _op, 1.0, materials=True)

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
        ok = sub.get("model_class") == ("partial_competitive" if self._rho > 0.0 else "competitive")
        return build_result_only_outcome(primary_checks={"model_class": ok}, observation_review_result=review, budget_compliant=self.kernel.budget_compliant)
