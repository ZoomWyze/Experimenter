"""Native phybench_v2 implementation for `protein_working_solution_prep`."""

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

TASK_ID = "protein_working_solution_prep"
CONC_PORT = Port("concentration", "mg/mL", 0.0, 2.5)
MATRIX_PORT = Port("matrix_fraction", "frac", 0.0, 1.0)


class ProteinWorkingSolutionV2Lab(NativeLab):
    """BSA Bradford working-solution preparation with optional matrix interference (L3/L4)."""

    def __init__(self, *, seed: int, difficulty: str = "L1", episode_id: str | None = None) -> None:
        require_allowed(TASK_ID)
        self.seed = int(seed)
        self.streams = build_streams(self.seed, TASK_ID, difficulty)
        self.difficulty = self.streams.difficulty
        self._init_identity(episode_id)
        self._gain = self.streams.base_rng.uniform(0.90, 1.10)
        self._offset_ul = self.streams.base_rng.uniform(-3.0, 3.0)
        self._stock = self.streams.base_rng.uniform(1.4, 2.6)
        self._slope = self.streams.base_rng.uniform(0.70, 0.95)
        self._blank = self.streams.base_rng.uniform(0.015, 0.035)
        self._target = self.streams.base_rng.uniform(0.14, 0.26)
        self._beta = self.streams.mechanism_rng.uniform(2.0, 4.0) if self.difficulty in ("L3", "L4") else 0.0
        self._anom_sign = self.streams.anomaly_rng.choice([-1.0, 1.0])
        self._anom_mag = self.streams.anomaly_rng.uniform(0.06, 0.14)
        self.ledger = MaterialLedger(episode_id=self.episode_id)
        self.bsa_stock = self.ledger.create_lot(kind="stock", volume_ml=10.0, capacity_ml=20.0, components_mol={"bsa": self._stock * 10.0})
        self.kernel = LabKernel(episode_id=self.episode_id, task_id=TASK_ID, initial_state={"read_count": 0})
        self.tracker = DeliveryTracker()
        self._anomaly_targets: set[tuple[str, str]] = set()
        self._reading_ids: set[str] = set()

    def physics_truth(self) -> dict[str, Any]:
        return {
            "stock_mg_ml": self._stock,
            "target_concentration": self._target,
            "matrix_beta": self._beta,
        }

    def measure_bradford(self, concentration: float, matrix_fraction: float = 0.0) -> dict[str, Any]:
        def _op(state: dict[str, Any]) -> dict[str, Any]:
            c = CONC_PORT.validate(concentration)
            m = MATRIX_PORT.validate(matrix_fraction)
            raw = self._blank + self._slope * c / (1.0 + self._beta * m)
            ordinal = state["read_count"]
            state["read_count"] = ordinal + 1
            offset = (
                self._anom_sign * self._anom_mag
                if self.difficulty in ("L2", "L4") and sparse_fault_schedule(self.seed, TASK_ID, ordinal)
                else 0.0
            )
            d = quantize_and_check_visibility(raw, offset, step=0.001, low=0.0, high=3.0)
            acq = self.kernel.acquisition_index
            eid = self._event_id(acq)
            rid = f"{eid}:absorbance"
            self.tracker.register_event(DisplayEvent(self.episode_id, eid, acq, (DisplayChannel(rid, "absorbance", d.shown_value, "AU", view="spectrophotometer"),)))
            self.tracker.mark_numeric_delivered(eid)
            self._reading_ids.add(rid)
            if offset != 0.0 and d.visible_change:
                self._anomaly_targets.add((rid, "absorbance"))
            return {"event_id": eid, "reading_id": rid, "absorbance": round(d.shown_value, 3)}

        return self._acquisition("measure_bradford", _op, 1.0, materials=True)

    def submit(self, answer: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(answer, dict):
            return self._invalid_action("submit")
        if not isinstance(answer.get("stock_mg_ml"), (int, float)) or isinstance(answer.get("stock_mg_ml"), bool):
            return self.kernel.run_action("submit", lambda _s: (_ for _ in ()).throw(ValueError("stock_mg_ml is required")))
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
        ok = isinstance(sub.get("stock_mg_ml"), (int, float)) and abs(float(sub["stock_mg_ml"]) - self._stock) <= 0.15
        return build_result_only_outcome(primary_checks={"stock_mg_ml": ok}, observation_review_result=review, budget_compliant=self.kernel.budget_compliant)
