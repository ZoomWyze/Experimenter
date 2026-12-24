"""Native phybench_v2 implementation for `acid_base_liquid_liquid_extraction`."""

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
from phybench_v2.materials.transactions import MaterialLedger
from phybench_v2.tasks import require_allowed
from phybench_v2.tasks._native import NativeLab

TASK_ID = "acid_base_liquid_liquid_extraction"
PH_PORT = Port("ph", "pH", 2.0, 8.0)
VOL_PORT = Port("volume_ml", "mL", 1.0, 30.0)


class AcidBaseExtractionV2Lab(NativeLab):
    """Neutral-species liquid-liquid extraction with optional second protonation equilibrium."""

    def __init__(self, *, seed: int, difficulty: str = "L1", episode_id: str | None = None) -> None:
        require_allowed(TASK_ID)
        self.seed = int(seed)
        self.streams = build_streams(self.seed, TASK_ID, difficulty)
        self.difficulty = self.streams.difficulty
        self._init_identity(episode_id)
        self._kd_a = self.streams.base_rng.uniform(7.0, 11.0)
        self._kd_b = self.streams.base_rng.uniform(3.0, 5.0)
        shift = self.streams.base_rng.uniform(-0.8, 0.8)
        self._pka_a = 4.8 + self.streams.base_rng.uniform(-0.08, 0.08) + shift
        self._pka_b = 7.4 + self.streams.base_rng.uniform(-0.08, 0.08) + shift
        self._second_pka_a: float | None = (
            self.streams.mechanism_rng.uniform(5.0, 5.4) + shift if self.difficulty in ("L3", "L4") else None
        )
        self._anom_sign = self.streams.anomaly_rng.choice([-1.0, 1.0])
        self._anom_mag = self.streams.anomaly_rng.uniform(8.0, 16.0)
        self.ledger = MaterialLedger(episode_id=self.episode_id)
        self.feed = self.ledger.create_lot(kind="stock", volume_ml=20.0, capacity_ml=50.0, components_mol={"a": 100.0, "b": 100.0})
        self.kernel = LabKernel(episode_id=self.episode_id, task_id=TASK_ID, initial_state={"measure_count": 0})
        self.tracker = DeliveryTracker()
        self._anomaly_targets: set[tuple[str, str]] = set()
        self._reading_ids: set[str] = set()

    def physics_truth(self) -> dict[str, Any]:
        return {
            "kd_a": self._kd_a,
            "kd_b": self._kd_b,
            "pka_a": self._pka_a,
            "pka_b": self._pka_b,
            "second_pka_a": self._second_pka_a,
            "model_class": "diprotic_a" if self._second_pka_a is not None else "monoprotic",
        }

    def assay_contact(self, ph: float, volume_ml: float = 10.0) -> dict[str, Any]:
        def _op(state: dict[str, Any]) -> dict[str, Any]:
            p = PH_PORT.validate(ph)
            v = VOL_PORT.validate(volume_ml)
            extra = 10.0 ** (self._pka_a + self._second_pka_a - 2.0 * p) if self._second_pka_a is not None else 0.0
            da = self._kd_a / (1.0 + 10.0 ** (self._pka_a - p) + extra)
            org_a = 100.0 * (da * v / (20.0 + da * v))
            ordinal = state["measure_count"]
            state["measure_count"] = ordinal + 1
            offset = (
                self._anom_sign * self._anom_mag
                if self.difficulty in ("L2", "L4") and sparse_fault_schedule(self.seed, TASK_ID, ordinal)
                else 0.0
            )
            d = quantize_and_check_visibility(org_a, offset, step=0.1, low=0.0, high=100.0)
            acq = self.kernel.acquisition_index
            eid = self._event_id(acq)
            rid = f"{eid}:organic_a"
            self.tracker.register_event(DisplayEvent(self.episode_id, eid, acq, (DisplayChannel(rid, "organic_a", d.shown_value, "mg", view="analyzer"),)))
            self.tracker.mark_numeric_delivered(eid)
            self._reading_ids.add(rid)
            if offset != 0.0 and d.visible_change:
                self._anomaly_targets.add((rid, "organic_a"))
            return {"event_id": eid, "reading_id": rid, "ph": p, "volume_ml": v, "organic_a": round(d.shown_value, 1)}

        return self._acquisition("assay_contact", _op, 1.0, materials=True)

    def submit(self, answer: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(answer, dict):
            return self._invalid_action("submit")
        if answer.get("model_class") not in {"monoprotic", "diprotic_a"}:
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
        ok = sub.get("model_class") == ("diprotic_a" if self._second_pka_a is not None else "monoprotic")
        return build_result_only_outcome(primary_checks={"model_class": ok}, observation_review_result=review, budget_compliant=self.kernel.budget_compliant)
