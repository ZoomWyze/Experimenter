"""Native phybench_v2 implementation for `conductometric_kinetics`."""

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

TASK_ID = "conductometric_kinetics"
STOCK_M = 0.05
VOL_PORT = Port("volume_ml", "mL", 10.0, 40.0)
TEMP_PORT = Port("temperature_c", "degC", 20.0, 40.0)
TIME_PORT = Port("seconds", "s", 0.0, 1200.0)


def _dual_ester_conductivity(t: float, ester_ml: float, base_ml: float, temp_c: float, f: float, rho: float, k_ref: float, ea1: float, ea2: float, offset: float) -> float:
    a0 = STOCK_M * ester_ml / (ester_ml + base_ml)
    b0 = STOCK_M * base_ml / (ester_ml + base_ml)
    inv_t = 1.0 / 298.15 - 1.0 / (temp_c + 273.15)
    k1 = k_ref * math.exp(ea1 * 1000.0 / 8.314 * inv_t)
    k2 = rho * k_ref * math.exp(ea2 * 1000.0 / 8.314 * inv_t)
    e1, e2, b = f * a0, (1.0 - f) * a0, b0
    if t > 0.0:
        n = max(60, int(math.ceil(t / 10.0)))
        dt = t / n
        for _ in range(n):
            k1_e1, k1_e2 = -k1 * e1 * b, -k2 * e2 * b
            k1_b = k1_e1 + k1_e2
            e1_2, e2_2, b_2 = e1 + 0.5 * dt * k1_e1, e2 + 0.5 * dt * k1_e2, b + 0.5 * dt * k1_b
            k2_e1, k2_e2 = -k1 * e1_2 * b_2, -k2 * e2_2 * b_2
            k2_b = k2_e1 + k2_e2
            e1_3, e2_3, b_3 = e1 + 0.5 * dt * k2_e1, e2 + 0.5 * dt * k2_e2, b + 0.5 * dt * k2_b
            k3_e1, k3_e2 = -k1 * e1_3 * b_3, -k2 * e2_3 * b_3
            k3_b = k3_e1 + k3_e2
            e1_4, e2_4, b_4 = e1 + dt * k3_e1, e2 + dt * k3_e2, b + dt * k3_b
            k4_e1, k4_e2 = -k1 * e1_4 * b_4, -k2 * e2_4 * b_4
            k4_b = k4_e1 + k4_e2
            e1 += (dt / 6.0) * (k1_e1 + 2.0 * k2_e1 + 2.0 * k3_e1 + k4_e1)
            e2 += (dt / 6.0) * (k1_e2 + 2.0 * k2_e2 + 2.0 * k3_e2 + k4_e2)
            b += (dt / 6.0) * (k1_b + 2.0 * k2_b + 2.0 * k3_b + k4_b)
    extent = b0 - b
    return (248.6 * b0 - 157.6 * extent) * (1.0 + 0.02 * (temp_c - 25.0)) + offset


class ConductometricKineticsV2Lab(NativeLab):
    """Second-order ester saponification with optional dual-ester competition (L3/L4)."""

    def __init__(self, *, seed: int, difficulty: str = "L1", episode_id: str | None = None) -> None:
        require_allowed(TASK_ID)
        self.seed = int(seed)
        self.streams = build_streams(self.seed, TASK_ID, difficulty)
        self.difficulty = self.streams.difficulty
        self._init_identity(episode_id)
        self._k_ref = self.streams.base_rng.uniform(0.08, 0.16)
        self._ea1 = self.streams.base_rng.uniform(35.0, 55.0)
        self._offset = self.streams.base_rng.uniform(-0.04, 0.04)
        if self.difficulty in ("L3", "L4"):
            self._fast_frac = self.streams.mechanism_rng.uniform(0.45, 0.65)
            self._rho = self.streams.mechanism_rng.uniform(0.08, 0.22)
            self._ea2 = self._ea1 + self.streams.mechanism_rng.uniform(15.0, 25.0)
        else:
            self._fast_frac, self._rho, self._ea2 = 1.0, 1.0, self._ea1
        self.ledger = MaterialLedger(episode_id=self.episode_id)
        self.stock_ester = self.ledger.create_lot(kind="stock", volume_ml=200.0, capacity_ml=200.0, components_mol={"ester": 0.01})
        self.stock_base = self.ledger.create_lot(kind="stock", volume_ml=200.0, capacity_ml=200.0, components_mol={"base": 0.01})
        self.kernel = LabKernel(episode_id=self.episode_id, task_id=TASK_ID, initial_state={"standard_count": 0})
        self.tracker = DeliveryTracker()
        self._anomaly_targets: set[tuple[str, str]] = set()
        self._reading_ids: set[str] = set()

    def physics_truth(self) -> dict[str, Any]:
        return {
            "k_ref": self._k_ref,
            "activation_energy_kj_mol": self._ea1,
            "fast_ester_fraction": self._fast_frac,
            "slow_rate_ratio": self._rho,
            "slow_activation_energy_kj_mol": self._ea2,
            "model_class": "dual_ester" if self._rho < 1.0 else "single_ester",
        }

    def measure_standard(self) -> dict[str, Any]:
        def _op(state: dict[str, Any]) -> dict[str, Any]:
            ordinal = state["standard_count"]
            state["standard_count"] = ordinal + 1
            offset = 0.25 if self.difficulty in ("L2", "L4") and sparse_fault_schedule(self.seed, TASK_ID, ordinal) else 0.0
            d = quantize_and_check_visibility(1.41 + self._offset, offset, step=0.01, low=0.0, high=20.0)
            acq = self.kernel.acquisition_index
            eid = self._event_id(acq)
            rid = f"{eid}:conductivity"
            self.tracker.register_event(DisplayEvent(self.episode_id, eid, acq, (DisplayChannel(rid, "conductivity", d.shown_value, "mS/cm", view="conductivity_meter"),)))
            self.tracker.mark_numeric_delivered(eid)
            self._reading_ids.add(rid)
            if offset != 0.0 and d.visible_change:
                self._anomaly_targets.add((rid, "conductivity"))
            return {"event_id": eid, "reading_id": rid, "conductivity": round(d.shown_value, 2)}

        return self._acquisition("measure_standard", _op, 1.0, materials=True)

    def measure_reaction(self, ester_ml: float = 25.0, base_ml: float = 25.0, temperature_c: float = 25.0, seconds: float = 120.0) -> dict[str, Any]:
        def _op(_state: dict[str, Any]) -> dict[str, Any]:
            e = VOL_PORT.validate(ester_ml)
            b = VOL_PORT.validate(base_ml)
            temp = TEMP_PORT.validate(temperature_c)
            t = TIME_PORT.validate(seconds)
            raw = _dual_ester_conductivity(t, e, b, temp, self._fast_frac, self._rho, self._k_ref, self._ea1, self._ea2, self._offset)
            d = quantize_and_check_visibility(raw, 0.0, step=0.01, low=0.0, high=50.0)
            acq = self.kernel.acquisition_index
            eid = self._event_id(acq)
            rid = f"{eid}:conductivity"
            self.tracker.register_event(DisplayEvent(self.episode_id, eid, acq, (DisplayChannel(rid, "conductivity", d.shown_value, "mS/cm", view="conductivity_meter"),)))
            self.tracker.mark_numeric_delivered(eid)
            self._reading_ids.add(rid)
            return {"event_id": eid, "reading_id": rid, "conductivity": round(d.shown_value, 2)}

        return self._acquisition("measure_reaction", _op, 1.0, materials=True)

    def submit(self, answer: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(answer, dict):
            return self._invalid_action("submit")
        if answer.get("model_class") not in {"single_ester", "dual_ester"}:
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
        ok = sub.get("model_class") == ("dual_ester" if self._rho < 1.0 else "single_ester")
        return build_result_only_outcome(primary_checks={"model_class": ok}, observation_review_result=review, budget_compliant=self.kernel.budget_compliant)
