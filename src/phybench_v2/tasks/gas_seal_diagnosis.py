"""Native phybench_v2 implementation for `gas_seal_diagnosis`."""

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
from phybench_v2.tasks import require_allowed
from phybench_v2.tasks._native import NativeLab

TASK_ID = "gas_seal_diagnosis"
R_GAS = 8.314462618
TEMP_K = 303.15
AMBIENT_PA = 101325.0
VOL_PORT = Port("total_volume_ml", "mL", 15.0, 120.0)
TIME_PORT = Port("seconds", "s", 0.0, 600.0)


class GasSealDiagnosisV2Lab(NativeLab):
    """Isothermal ideal-gas seal leak diagnosis with optional pressure-dependent conductance."""

    def __init__(self, *, seed: int, difficulty: str = "L1", episode_id: str | None = None) -> None:
        require_allowed(TASK_ID)
        self.seed = int(seed)
        self.streams = build_streams(self.seed, TASK_ID, difficulty)
        self.difficulty = self.streams.difficulty
        self._init_identity(episode_id)
        self._n = self.streams.base_rng.uniform(0.0025, 0.0055)
        leaking = bool(self.streams.base_rng.randint(0, 1))
        base_k = self.streams.base_rng.uniform(2e-9, 8e-9)
        if self.difficulty in ("L3", "L4"):
            self._k = base_k
            self._beta = self.streams.mechanism_rng.uniform(0.8, 2.2)
        else:
            self._k = base_k if leaking else 0.0
            self._beta = 0.0
        self._initial_k = self._k
        self._initial_beta = self._beta
        self._opt_comp = self.streams.base_rng.uniform(0.4, 0.8)
        self._anom_sign = self.streams.anomaly_rng.choice([-1.0, 1.0])
        self._anom_mag = self.streams.anomaly_rng.uniform(6.0, 12.0)
        self.kernel = LabKernel(
            episode_id=self.episode_id,
            task_id=TASK_ID,
            initial_state={"volume_ml": 30.0, "n_mol": self._n, "measure_count": 0},
        )
        self.tracker = DeliveryTracker()
        self._anomaly_targets: set[tuple[str, str]] = set()
        self._reading_ids: set[str] = set()

    def physics_truth(self) -> dict[str, Any]:
        return {
            "leaking": self._initial_k > 0.0,
            "initial_k": self._initial_k,
            "initial_beta": self._initial_beta,
            "optimal_compression": self._opt_comp,
        }

    def measure_pressure(self, total_volume_ml: float = 30.0, seconds: float = 10.0) -> dict[str, Any]:
        def _op(state: dict[str, Any]) -> dict[str, Any]:
            vol_ml = VOL_PORT.validate(total_volume_ml)
            dt = TIME_PORT.validate(seconds)
            vol = vol_ml * 1e-6
            p_cur = state["n_mol"] * R_GAS * TEMP_K / vol
            excess = p_cur - AMBIENT_PA
            decay = math.exp(-self._k * R_GAS * TEMP_K * dt / vol)
            p_new = AMBIENT_PA + excess * decay / (1.0 + self._beta * abs(excess) / AMBIENT_PA * (1.0 - decay))
            state["n_mol"] = p_new * vol / (R_GAS * TEMP_K)
            state["volume_ml"] = vol_ml
            p_kpa = p_new / 1000.0
            ordinal = state["measure_count"]
            state["measure_count"] = ordinal + 1
            offset = (
                self._anom_sign * self._anom_mag
                if self.difficulty in ("L2", "L4") and sparse_fault_schedule(self.seed, TASK_ID, ordinal)
                else 0.0
            )
            d = quantize_and_check_visibility(p_kpa, offset, step=0.1, low=0.0, high=1000.0)
            acq = self.kernel.acquisition_index
            eid = self._event_id(acq)
            rid = f"{eid}:pressure_kpa"
            self.tracker.register_event(DisplayEvent(self.episode_id, eid, acq, (DisplayChannel(rid, "pressure_kpa", d.shown_value, "kPa", view="gauge"),)))
            self.tracker.mark_numeric_delivered(eid)
            self._reading_ids.add(rid)
            if offset != 0.0 and d.visible_change:
                self._anomaly_targets.add((rid, "pressure_kpa"))
            return {"event_id": eid, "reading_id": rid, "pressure_kpa": round(d.shown_value, 1)}

        return self._acquisition("measure_pressure", _op, float(seconds) if seconds > 0 else 1.0)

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
        ok = bool(sub.get("leaking")) == (self._initial_k > 0.0)
        return build_result_only_outcome(primary_checks={"leaking": ok}, observation_review_result=review, budget_compliant=self.kernel.budget_compliant)
