"""Native phybench_v2 implementation for `restriction_map_identification`."""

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
from phybench_v2.core.state import LabKernel
from phybench_v2.core.streams import build_streams
from phybench_v2.materials.transactions import MaterialLedger
from phybench_v2.tasks import require_allowed
from phybench_v2.tasks._native import NativeLab

TASK_ID = "restriction_map_identification"


class RestrictionMapV2Lab(NativeLab):
    """Circular DNA restriction-map identification (reuses canonical digest model)."""

    def __init__(self, *, seed: int, difficulty: str = "L1", episode_id: str | None = None) -> None:
        require_allowed(TASK_ID)
        self.seed = int(seed)
        self.streams = build_streams(self.seed, TASK_ID, difficulty)
        self.difficulty = self.streams.difficulty
        self._init_identity(episode_id)
        from phybench_v2.tasks.restriction_model_v2 import RestrictionModel

        self._raw_model = RestrictionModel(self.seed, self.difficulty)
        self._length = float(self._raw_model.scale_bp * self._raw_model.length_units)
        self._sites_a = tuple(float(x) * float(self._raw_model.scale_bp) for x in self._raw_model.a)
        self._sites_b = tuple(float(x) * float(self._raw_model.scale_bp) for x in self._raw_model.b)
        self._anom_sign = self.streams.anomaly_rng.choice([-1.0, 1.0])
        self._anom_mag = self.streams.anomaly_rng.uniform(0.5, 1.1)
        self.ledger = MaterialLedger(episode_id=self.episode_id)
        self.dna_pool = self.ledger.create_lot(kind="stock", volume_ml=12.0, capacity_ml=20.0, components_mol={"dna": 1.0})
        self.kernel = LabKernel(episode_id=self.episode_id, task_id=TASK_ID, initial_state={"lane_count": 0})
        self.tracker = DeliveryTracker()
        self._anomaly_targets: set[tuple[str, str]] = set()
        self._reading_ids: set[str] = set()

    def physics_truth(self) -> dict[str, Any]:
        return {
            "length_bp": self._length,
            "sites_a": list(self._sites_a),
            "sites_b": list(self._sites_b),
            "num_sites_a": len(self._sites_a),
            "num_sites_b": len(self._sites_b),
        }

    def run_digest(self, enzymes: str = "AB") -> dict[str, Any]:
        def _op(state: dict[str, Any]) -> dict[str, Any]:
            from phybench_v2.tasks.restriction_model_v2 import circular_digest, spectrum

            enz = tuple(sorted({c for c in str(enzymes).upper() if c in ("A", "B")}))
            if not enz:
                raise ValueError("enzymes must include A and/or B")
            spec = spectrum(circular_digest(self._length, self._sites_a, self._sites_b, enz))
            first_len = float(spec[0][0]) if spec else 0.0
            ordinal = state["lane_count"]
            state["lane_count"] = ordinal + 1
            offset = (
                self._anom_sign * self._anom_mag
                if self.difficulty in ("L2", "L4") and sparse_fault_schedule(self.seed, TASK_ID, ordinal)
                else 0.0
            )
            d = quantize_and_check_visibility(first_len, offset * 100.0, step=1.0, low=0.0, high=20000.0)
            acq = self.kernel.acquisition_index
            eid = self._event_id(acq)
            rid = f"{eid}:first_band_bp"
            self.tracker.register_event(DisplayEvent(self.episode_id, eid, acq, (DisplayChannel(rid, "first_band_bp", d.shown_value, "bp", view="gel"),)))
            self.tracker.mark_numeric_delivered(eid)
            self._reading_ids.add(rid)
            if offset != 0.0 and d.visible_change:
                self._anomaly_targets.add((rid, "first_band_bp"))
            bands = [round(d.shown_value, 0), *[round(float(b[0]), 0) for b in spec[1:]]]
            return {"event_id": eid, "reading_id": rid, "enzymes": "".join(enz), "bands_bp": bands}

        return self._acquisition("run_digest", _op, 1.0, materials=True)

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
        ok = sub.get("num_sites_a") == len(self._sites_a) and sub.get("num_sites_b") == len(self._sites_b)
        return build_result_only_outcome(primary_checks={"site_counts": ok}, observation_review_result=review, budget_compliant=self.kernel.budget_compliant)
