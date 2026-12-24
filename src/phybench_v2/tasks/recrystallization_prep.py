"""Native phybench_v2 implementation for `recrystallization_prep`."""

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

TASK_ID = "recrystallization_prep"
SOLVENTS = ("methanol", "toluene")
TEMP_PORT = Port("temperature_c", "degC", 0.0, 80.0)


class RecrystallizationV2Lab(NativeLab):
    """Recrystallization solubility-curve and purity prep with optional quadratic log-solubility term."""

    def __init__(self, *, seed: int, difficulty: str = "L1", episode_id: str | None = None) -> None:
        require_allowed(TASK_ID)
        self.seed = int(seed)
        self.streams = build_streams(self.seed, TASK_ID, difficulty)
        self.difficulty = self.streams.difficulty
        self._init_identity(episode_id)
        self._s20 = {s: self.streams.base_rng.uniform(0.025, 0.055) for s in SOLVENTS}
        self._k = {s: self.streams.base_rng.uniform(0.055, 0.070) for s in SOLVENTS}
        self._curv = {
            s: (-self.streams.mechanism_rng.uniform(0.00020, 0.00035) if self.difficulty in ("L3", "L4") else 0.0)
            for s in SOLVENTS
        }
        self._target = self.streams.base_rng.uniform(0.85, 0.91)
        self._anom_sign = self.streams.anomaly_rng.choice([-1.0, 1.0])
        self._anom_mag = self.streams.anomaly_rng.uniform(0.05, 0.12)
        self.ledger = MaterialLedger(episode_id=self.episode_id)
        self.crude = self.ledger.create_lot(kind="stock", volume_ml=18.0, capacity_ml=25.0, components_mol={"solid": 2.0})
        self.kernel = LabKernel(episode_id=self.episode_id, task_id=TASK_ID, initial_state={"probe_count": 0})
        self.tracker = DeliveryTracker()
        self._anomaly_targets: set[tuple[str, str]] = set()
        self._reading_ids: set[str] = set()

    def physics_truth(self) -> dict[str, Any]:
        return {
            "target_fraction": self._target,
            "model_class": "curved" if any(v != 0.0 for v in self._curv.values()) else "exponential",
            "s20": dict(self._s20),
        }

    def measure_solubility(self, solvent: str = "methanol", temperature_c: float = 40.0) -> dict[str, Any]:
        def _op(state: dict[str, Any]) -> dict[str, Any]:
            if solvent not in SOLVENTS:
                raise ValueError(f"solvent must be one of {SOLVENTS}")
            t = TEMP_PORT.validate(temperature_c)
            dt = t - 20.0
            raw = self._s20[solvent] * math.exp(self._k[solvent] * dt + self._curv[solvent] * dt * dt)
            ordinal = state["probe_count"]
            state["probe_count"] = ordinal + 1
            offset = (
                self._anom_sign * self._anom_mag
                if self.difficulty in ("L2", "L4") and sparse_fault_schedule(self.seed, TASK_ID, ordinal)
                else 0.0
            )
            d = quantize_and_check_visibility(raw, offset, step=0.001, low=0.0, high=5.0)
            acq = self.kernel.acquisition_index
            eid = self._event_id(acq)
            rid = f"{eid}:solubility"
            self.tracker.register_event(DisplayEvent(self.episode_id, eid, acq, (DisplayChannel(rid, "solubility", d.shown_value, "g/mL", view="probe"),)))
            self.tracker.mark_numeric_delivered(eid)
            self._reading_ids.add(rid)
            if offset != 0.0 and d.visible_change:
                self._anomaly_targets.add((rid, "solubility"))
            return {"event_id": eid, "reading_id": rid, "solvent": solvent, "temperature_c": t, "solubility": round(d.shown_value, 3)}

        return self._acquisition("measure_solubility", _op, 1.0, materials=True)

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
        expected = "curved" if any(v != 0.0 for v in self._curv.values()) else "exponential"
        return build_result_only_outcome(primary_checks={"model_class": sub.get("model_class") == expected}, observation_review_result=review, budget_compliant=self.kernel.budget_compliant)
