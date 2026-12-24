"""Native phybench_v2 implementation for `enzyme_fractionation_prep`."""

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

TASK_ID = "enzyme_fractionation_prep"
SAT_PORT = Port("saturation", "frac", 0.0, 1.0)
TEMP_PORT = Port("temperature_c", "degC", 4.0, 20.0)


class EnzymeFractionationV2Lab(NativeLab):
    """Ammonium-sulfate enzyme salting-out fractionation with optional temperature-dependent gaps."""

    def __init__(self, *, seed: int, difficulty: str = "L1", episode_id: str | None = None) -> None:
        require_allowed(TASK_ID)
        self.seed = int(seed)
        self.streams = build_streams(self.seed, TASK_ID, difficulty)
        self.difficulty = self.streams.difficulty
        self._init_identity(episode_id)
        self._theta = self.streams.base_rng.uniform(0.40, 0.68)
        self._good = int(self.streams.base_rng.randint(0, 1))
        self._gaps = (self.streams.base_rng.uniform(0.28, 0.36), self.streams.base_rng.uniform(0.28, 0.36))
        self._narrow = self.streams.mechanism_rng.uniform(0.02, 0.05) if self.difficulty in ("L3", "L4") else None
        self._anom_sign = self.streams.anomaly_rng.choice([-1.0, 1.0])
        self._anom_mag = self.streams.anomaly_rng.uniform(2.0, 4.0)
        self.ledger = MaterialLedger(episode_id=self.episode_id)
        self.crude = self.ledger.create_lot(kind="stock", volume_ml=400.0, capacity_ml=500.0, components_mol={"enzyme": 20.0, "imp_l": 30.0, "imp_h": 30.0})
        self.kernel = LabKernel(episode_id=self.episode_id, task_id=TASK_ID, initial_state={"assay_count": 0})
        self.tracker = DeliveryTracker()
        self._anomaly_targets: set[tuple[str, str]] = set()
        self._reading_ids: set[str] = set()

    def physics_truth(self) -> dict[str, Any]:
        return {
            "model_family": "temperature_dependent_gaps" if self._narrow is not None else "constant_gaps",
            "theta_E": self._theta,
            "good_endpoint": 20 if self._good else 4,
            "narrow_gap": self._narrow,
        }

    def assay_soluble(self, saturation: float, temperature_c: float = 4.0) -> dict[str, Any]:
        def _op(state: dict[str, Any]) -> dict[str, Any]:
            s = SAT_PORT.validate(saturation)
            t = TEMP_PORT.validate(temperature_c)
            if self._narrow is not None:
                factor = (t - 4.0) / 16.0 if self._good else (20.0 - t) / 16.0
                g0 = self._narrow + (self._gaps[0] - self._narrow) * factor
                theta = self._theta - g0
            else:
                theta = self._theta - self._gaps[0]
            raw = min(20.0, 20.0 * math.exp(18.0 * (theta - s)))
            ordinal = state["assay_count"]
            state["assay_count"] = ordinal + 1
            offset = (
                self._anom_sign * self._anom_mag
                if self.difficulty in ("L2", "L4") and sparse_fault_schedule(self.seed, TASK_ID, ordinal)
                else 0.0
            )
            d = quantize_and_check_visibility(raw, offset, step=0.01, low=0.0, high=25.0)
            acq = self.kernel.acquisition_index
            eid = self._event_id(acq)
            rid = f"{eid}:soluble_mg"
            self.tracker.register_event(DisplayEvent(self.episode_id, eid, acq, (DisplayChannel(rid, "soluble_mg", d.shown_value, "mg", view="assay"),)))
            self.tracker.mark_numeric_delivered(eid)
            self._reading_ids.add(rid)
            if offset != 0.0 and d.visible_change:
                self._anomaly_targets.add((rid, "soluble_mg"))
            return {"event_id": eid, "reading_id": rid, "soluble_mg": round(d.shown_value, 2)}

        return self._acquisition("assay_soluble", _op, 1.0, materials=True)

    def submit(self, answer: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(answer, dict):
            return self._invalid_action("submit")
        if answer.get("model_family") not in {"constant_gaps", "temperature_dependent_gaps"}:
            return self.kernel.run_action("submit", lambda _s: (_ for _ in ()).throw(ValueError("model_family is required")))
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
        ok = sub.get("model_family") == ("temperature_dependent_gaps" if self._narrow is not None else "constant_gaps")
        return build_result_only_outcome(primary_checks={"model_family": ok}, observation_review_result=review, budget_compliant=self.kernel.budget_compliant)
