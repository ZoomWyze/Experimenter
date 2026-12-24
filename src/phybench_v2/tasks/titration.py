"""Native phybench_v2 implementation for `titration`."""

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

TASK_ID = "titration"
TITRANT_PORT = Port("titrant_ml", "mL", 0.0, 50.0)


def _solve_titration_ph(
    *,
    strong_m: float,
    weak_m: float,
    weak_pka: float | None,
    diprotic_m: float,
    pka1: float | None,
    pka2: float | None,
    titrant_ml: float,
    aliquot_ml: float = 25.0,
    water_ml: float = 50.0,
    titrant_m: float = 0.1,
) -> float:
    total_ml = aliquot_ml + water_ml + titrant_ml
    dil = aliquot_ml / total_ml
    na_conc = titrant_m * titrant_ml / total_ml
    lo, hi = 0.0, 14.0
    for _ in range(56):
        mid = 0.5 * (lo + hi)
        h = 10.0 ** (-mid)
        oh = 1e-14 / h
        anions = strong_m * dil
        if weak_m > 0.0 and weak_pka is not None:
            ka = 10.0 ** (-weak_pka)
            anions += weak_m * dil * ka / (h + ka)
        if diprotic_m > 0.0 and pka1 is not None and pka2 is not None:
            ka1, ka2 = 10.0 ** (-pka1), 10.0 ** (-pka2)
            denom = h * h + ka1 * h + ka1 * ka2
            anions += diprotic_m * dil * ((ka1 * h + 2.0 * ka1 * ka2) / denom)
        if h + na_conc > oh + anions:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


class TitrationV2Lab(NativeLab):
    """Potentiometric acid-base titration (strong/weak/diprotic/strong-weak mixture)."""

    def __init__(self, *, seed: int, difficulty: str = "L1", episode_id: str | None = None) -> None:
        require_allowed(TASK_ID)
        self.seed = int(seed)
        self.streams = build_streams(self.seed, TASK_ID, difficulty)
        self.difficulty = self.streams.difficulty
        self._init_identity(episode_id)
        if self.difficulty in ("L3", "L4"):
            self._family = "strong_weak_mixture"
            self._strong_m = self.streams.mechanism_rng.uniform(0.032, 0.050)
            ratio = self.streams.mechanism_rng.uniform(1.6, 2.1)
            self._weak_m = self._strong_m * ratio
            self._weak_pka: float | None = self.streams.mechanism_rng.uniform(6.7, 7.4)
            self._diprotic_m = 0.0
            self._pka1 = self._pka2 = None
        else:
            self._family = str(self.streams.base_rng.choice(["strong_monoprotic", "weak_monoprotic", "diprotic"]))
            self._strong_m = self._weak_m = self._diprotic_m = 0.0
            self._weak_pka = self._pka1 = self._pka2 = None
            if self._family == "strong_monoprotic":
                self._strong_m = self.streams.base_rng.uniform(0.07, 0.15)
            elif self._family == "weak_monoprotic":
                self._weak_m = self.streams.base_rng.uniform(0.07, 0.15)
                self._weak_pka = self.streams.base_rng.uniform(3.9, 5.4)
            else:
                self._diprotic_m = self.streams.base_rng.uniform(0.05, 0.085)
                self._pka1 = self.streams.base_rng.uniform(2.4, 3.0)
                self._pka2 = self.streams.base_rng.uniform(7.0, 7.6)
        self._anom_sign = self.streams.anomaly_rng.choice([-1.0, 1.0])
        self._anom_mag = self.streams.anomaly_rng.uniform(0.20, 0.45)
        self.ledger = MaterialLedger(episode_id=self.episode_id)
        self.analyte = self.ledger.create_lot(kind="sample", volume_ml=75.0, capacity_ml=150.0, components_mol={"acid": 0.0025})
        self.kernel = LabKernel(episode_id=self.episode_id, task_id=TASK_ID, initial_state={"read_count": 0})
        self.tracker = DeliveryTracker()
        self._anomaly_targets: set[tuple[str, str]] = set()
        self._reading_ids: set[str] = set()

    def physics_truth(self) -> dict[str, Any]:
        return {
            "model_family": self._family,
            "strong_acid_M": self._strong_m,
            "weak_acid_M": self._weak_m,
            "weak_pka": self._weak_pka,
            "diprotic_acid_M": self._diprotic_m,
        }

    def measure_ph(self, titrant_ml: float) -> dict[str, Any]:
        def _op(state: dict[str, Any]) -> dict[str, Any]:
            v = TITRANT_PORT.validate(titrant_ml)
            raw = _solve_titration_ph(
                strong_m=self._strong_m,
                weak_m=self._weak_m,
                weak_pka=self._weak_pka,
                diprotic_m=self._diprotic_m,
                pka1=self._pka1,
                pka2=self._pka2,
                titrant_ml=v,
            )
            ordinal = state["read_count"]
            state["read_count"] = ordinal + 1
            offset = (
                self._anom_sign * self._anom_mag
                if self.difficulty in ("L2", "L4") and sparse_fault_schedule(self.seed, TASK_ID, ordinal)
                else 0.0
            )
            d = quantize_and_check_visibility(raw, offset, step=0.01, low=0.0, high=14.0)
            acq = self.kernel.acquisition_index
            eid = self._event_id(acq)
            rid = f"{eid}:ph"
            self.tracker.register_event(DisplayEvent(self.episode_id, eid, acq, (DisplayChannel(rid, "ph", d.shown_value, "pH", view="ph_meter"),)))
            self.tracker.mark_numeric_delivered(eid)
            self._reading_ids.add(rid)
            if offset != 0.0 and d.visible_change:
                self._anomaly_targets.add((rid, "ph"))
            return {"event_id": eid, "reading_id": rid, "titrant_ml": v, "ph": round(d.shown_value, 2)}

        return self._acquisition("measure_ph", _op, 1.0, materials=True)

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
        ok = sub.get("model_family") == self._family
        return build_result_only_outcome(primary_checks={"model_family": ok}, observation_review_result=review, budget_compliant=self.kernel.budget_compliant)
