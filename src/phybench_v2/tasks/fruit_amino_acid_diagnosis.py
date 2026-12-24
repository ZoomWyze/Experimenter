"""Native phybench_v2 implementation for `fruit_amino_acid_diagnosis`."""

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

TASK_ID = "fruit_amino_acid_diagnosis"
PEAK_RESPONSE = 800.0
BLANK_AREA = 12.0
CONC_PORT = Port("concentration", "mmol/L", 0.0, 5.0)


class FruitAminoAcidV2Lab(NativeLab):
    """Fruit amino acid extraction/SPE/matrix-suppression diagnosis."""

    def __init__(self, *, seed: int, difficulty: str = "L1", episode_id: str | None = None) -> None:
        require_allowed(TASK_ID)
        self.seed = int(seed)
        self.streams = build_streams(self.seed, TASK_ID, difficulty)
        self.difficulty = self.streams.difficulty
        self._init_identity(episode_id)
        self._analyte = self.streams.base_rng.uniform(92.0, 108.0)
        self._extraction = self.streams.base_rng.uniform(0.96, 0.98)
        self._retention = self.streams.base_rng.uniform(0.015, 0.035)
        self._pigment_pass = self.streams.base_rng.uniform(0.025, 0.045)
        self._beta = self.streams.base_rng.uniform(4.0, 6.0)
        if self.difficulty in ("L3", "L4"):
            self._family = "nonlinear_matrix_response"
            self._pigment_pass = self.streams.mechanism_rng.uniform(0.65, 0.85)
            self._gamma = self.streams.mechanism_rng.uniform(25.0, 45.0)
        else:
            self._family = str(self.streams.base_rng.choice(["baseline", "extraction_loss", "unwanted_retention", "matrix_suppression"]))
            self._gamma = 0.0
            if self._family == "extraction_loss":
                self._extraction = self.streams.base_rng.uniform(0.48, 0.62)
            elif self._family == "unwanted_retention":
                self._retention = self.streams.base_rng.uniform(0.35, 0.48)
            elif self._family == "matrix_suppression":
                self._pigment_pass = self.streams.base_rng.uniform(0.65, 0.85)
        self._anom_sign = self.streams.anomaly_rng.choice([-1.0, 1.0])
        self._anom_mag = self.streams.anomaly_rng.uniform(40.0, 90.0)
        self.ledger = MaterialLedger(episode_id=self.episode_id)
        self.sample = self.ledger.create_lot(kind="sample", volume_ml=50.0, capacity_ml=100.0, components_mol={"analyte": 0.001})
        self.kernel = LabKernel(episode_id=self.episode_id, task_id=TASK_ID, initial_state={"measure_count": 0})
        self.tracker = DeliveryTracker()
        self._anomaly_targets: set[tuple[str, str]] = set()
        self._reading_ids: set[str] = set()

    def physics_truth(self) -> dict[str, Any]:
        return {"family": self._family, "extraction_fraction": self._extraction, "gamma": self._gamma}

    def measure_peak(self, concentration: float = 0.5, pigment_conc: float = 0.1) -> dict[str, Any]:
        def _op(state: dict[str, Any]) -> dict[str, Any]:
            c = CONC_PORT.validate(concentration)
            p = float(pigment_conc)
            factor = 1.0 / (1.0 + self._beta * p + self._gamma * p * p)
            raw = BLANK_AREA + PEAK_RESPONSE * c * factor
            ordinal = state["measure_count"]
            state["measure_count"] = ordinal + 1
            offset = (
                self._anom_sign * self._anom_mag
                if self.difficulty in ("L2", "L4") and sparse_fault_schedule(self.seed, TASK_ID, ordinal)
                else 0.0
            )
            d = quantize_and_check_visibility(raw, offset, step=1.0, low=0.0, high=10000.0)
            acq = self.kernel.acquisition_index
            eid = self._event_id(acq)
            rid = f"{eid}:peak_area"
            self.tracker.register_event(DisplayEvent(self.episode_id, eid, acq, (DisplayChannel(rid, "peak_area", d.shown_value, "area", view="analyzer"),)))
            self.tracker.mark_numeric_delivered(eid)
            self._reading_ids.add(rid)
            if offset != 0.0 and d.visible_change:
                self._anomaly_targets.add((rid, "peak_area"))
            return {"event_id": eid, "reading_id": rid, "peak_area": round(d.shown_value, 0)}

        return self._acquisition("measure_peak", _op, 1.0, materials=True)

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
        ok = sub.get("family") == self._family
        return build_result_only_outcome(primary_checks={"family": ok}, observation_review_result=review, budget_compliant=self.kernel.budget_compliant)
