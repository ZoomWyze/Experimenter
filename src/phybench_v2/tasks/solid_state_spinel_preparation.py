"""Native phybench_v2 implementation for `solid_state_spinel_preparation`."""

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

TASK_ID = "solid_state_spinel_preparation"
MGO, ALUMINA, SPINEL = 40.304, 101.961, 142.265
TEMP_PORT = Port("temperature_c", "degC", 1100.0, 1500.0)
HOUR_PORT = Port("hours", "h", 0.5, 16.0)


class SolidStateSpinelV2Lab(NativeLab):
    """Mass-conserving MgAl2O4 solid-state calcination with optional product-layer barrier."""

    def __init__(self, *, seed: int, difficulty: str = "L1", episode_id: str | None = None) -> None:
        require_allowed(TASK_ID)
        self.seed = int(seed)
        self.streams = build_streams(self.seed, TASK_ID, difficulty)
        self.difficulty = self.streams.difficulty
        self._init_identity(episode_id)
        self._active = {"mgo": self.streams.base_rng.uniform(0.84, 0.98), "alumina": self.streams.base_rng.uniform(0.84, 0.98)}
        anchor = self.streams.base_rng.uniform(1250.0, 1375.0)
        duration = self.streams.base_rng.uniform(4.0, 7.0)
        self._ea = self.streams.base_rng.uniform(220000.0, 330000.0)
        self._ea_b = self.streams.base_rng.uniform(100000.0, 180000.0)
        barrier = self.streams.mechanism_rng.uniform(0.25, 0.55) if self.difficulty in ("L3", "L4") else 0.0
        tf = math.exp(-self._ea / 8.314462618 * (1.0 / (anchor + 273.15) - 1.0 / 1673.15))
        ab = barrier * math.exp(self._ea_b / 8.314462618 * (1.0 / (anchor + 273.15) - 1.0 / 1573.15))
        self._scale = (4.0 + ab * 16.0) / (duration * tf)
        self._barrier = barrier
        self._anom_sign = self.streams.anomaly_rng.choice([-1.0, 1.0])
        self._anom_mag = self.streams.anomaly_rng.uniform(0.06, 0.14)
        self.ledger = MaterialLedger(episode_id=self.episode_id)
        self.mgo = self.ledger.create_lot(kind="stock", volume_ml=6.0, capacity_ml=10.0, components_mol={"mgo": 6.0 / MGO})
        self.alumina = self.ledger.create_lot(kind="stock", volume_ml=6.0, capacity_ml=10.0, components_mol={"alumina": 6.0 / ALUMINA})
        self.kernel = LabKernel(episode_id=self.episode_id, task_id=TASK_ID, initial_state={"progress": 0.0, "xrd_count": 0})
        self.tracker = DeliveryTracker()
        self._anomaly_targets: set[tuple[str, str]] = set()
        self._reading_ids: set[str] = set()

    def physics_truth(self) -> dict[str, Any]:
        return {
            "transport_resistance": self._barrier,
            "model_class": "transport_limited" if self._barrier > 0.0 else "reaction_limited",
            "active_oxide_fraction": dict(self._active),
        }

    def calcine_and_measure(self, temperature_c: float = 1300.0, hours: float = 2.0) -> dict[str, Any]:
        def _op(state: dict[str, Any]) -> dict[str, Any]:
            t = TEMP_PORT.validate(temperature_c)
            h = HOUR_PORT.validate(hours)
            tf = math.exp(-self._ea / 8.314462618 * (1.0 / (t + 273.15) - 1.0 / 1673.15))
            b = self._barrier * math.exp(self._ea_b / 8.314462618 * (1.0 / (t + 273.15) - 1.0 / 1573.15))
            old = float(state["progress"])
            dose = old + b * old * old + self._scale * tf * h
            new = 2.0 * dose / (1.0 + math.sqrt(1.0 + 4.0 * b * dose))
            state["progress"] = new
            spinel_frac = -math.expm1(-new)
            ordinal = state["xrd_count"]
            state["xrd_count"] = ordinal + 1
            offset = (
                self._anom_sign * self._anom_mag
                if self.difficulty in ("L2", "L4") and sparse_fault_schedule(self.seed, TASK_ID, ordinal)
                else 0.0
            )
            d = quantize_and_check_visibility(spinel_frac, offset, step=0.001, low=0.0, high=1.0)
            acq = self.kernel.acquisition_index
            eid = self._event_id(acq)
            rid = f"{eid}:spinel_fraction"
            self.tracker.register_event(DisplayEvent(self.episode_id, eid, acq, (DisplayChannel(rid, "spinel_fraction", d.shown_value, "frac", view="xrd"),)))
            self.tracker.mark_numeric_delivered(eid)
            self._reading_ids.add(rid)
            if offset != 0.0 and d.visible_change:
                self._anomaly_targets.add((rid, "spinel_fraction"))
            return {"event_id": eid, "reading_id": rid, "spinel_fraction": round(d.shown_value, 3)}

        return self._acquisition("calcine_and_measure", _op, float(hours), materials=True)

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
        expected = "transport_limited" if self._barrier > 0.0 else "reaction_limited"
        return build_result_only_outcome(primary_checks={"model_class": sub.get("model_class") == expected}, observation_review_result=review, budget_compliant=self.kernel.budget_compliant)
