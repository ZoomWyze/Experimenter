"""Native phybench_v2 prototype for `circuit` using LabKernel, ExperimentStreams, and DeliveryTracker."""

from __future__ import annotations

import math
from typing import Any

from phybench_v2.core.observation import (
    DeliveryTracker,
    DisplayChannel,
    DisplayEvent,
    build_result_only_outcome,
    evaluate_observation_review,
    review_problem,
    quantize_and_check_visibility,
    sparse_fault_schedule,
)
from phybench_v2.core.state import LabKernel, Port
from phybench_v2.core.streams import build_streams
from phybench_v2.tasks import require_allowed
from phybench_v2.tasks._native import NativeLab

TASK_ID = "circuit"
AMMETER_RESISTANCE_OHM = 0.1
RHEOSTAT_PORT = Port("rheostat_ohm", "ohm", 2.0, 20.0)
VOLT_STEP, VOLT_LOW, VOLT_HIGH = 0.01, 0.0, 3.0
CURR_STEP, CURR_LOW, CURR_HIGH = 0.002, 0.0, 0.6


class CircuitV2Lab(NativeLab):
    """Dry-cell EMF / internal-resistance identification (effective local nonlinear drop, zero random noise floor)."""

    def __init__(self, *, seed: int, difficulty: str = "L1", episode_id: str | None = None) -> None:
        require_allowed(TASK_ID)
        self.seed = int(seed)
        self.streams = build_streams(self.seed, TASK_ID, difficulty)
        self.difficulty = self.streams.difficulty
        self._init_identity(episode_id)
        self._emf_v = self.streams.base_rng.uniform(1.30, 1.62)
        self._r_ohm = self.streams.base_rng.uniform(0.60, 3.00)
        self._k_pol = (
            self.streams.mechanism_rng.uniform(4.0, 8.0)
            if self.difficulty in ("L3", "L4")
            else 0.0
        )
        self._anomaly_sign = self.streams.anomaly_rng.choice([-1.0, 1.0])
        self._anomaly_mag = self.streams.anomaly_rng.uniform(0.15, 0.22)
        self.kernel = LabKernel(
            episode_id=self.episode_id,
            task_id=TASK_ID,
            initial_state={"closed": False, "rheostat_ohm": 10.0, "loaded_count": 0},
        )
        self.tracker = DeliveryTracker()
        self._anomaly_targets: set[tuple[str, str]] = set()
        self._reading_ids: set[str] = set()

    def physics_truth(self) -> dict[str, float]:
        return {
            "emf_v": self._emf_v,
            "internal_resistance_ohm": self._r_ohm,
            "polarization_ohm_per_a": self._k_pol,
        }

    def true_pair(self, closed: bool, rheostat_ohm: float) -> tuple[float, float]:
        if not closed:
            return self._emf_v, 0.0
        total_r = float(rheostat_ohm) + self._r_ohm + AMMETER_RESISTANCE_OHM
        k = self._k_pol
        current = 2.0 * self._emf_v / (total_r + math.sqrt(total_r * total_r + 4.0 * k * self._emf_v))
        voltage = self._emf_v - current * self._r_ohm - k * current * current
        return voltage, current

    def set_rheostat(self, resistance_ohm: float) -> dict[str, Any]:
        def _op(state: dict[str, Any]) -> dict[str, Any]:
            val = RHEOSTAT_PORT.validate(resistance_ohm)
            state["rheostat_ohm"] = val
            return {"rheostat_ohm": val}

        return self.kernel.run_action("set_rheostat", _op, is_acquisition=False)

    def _acquire(self, *, closed: bool, action: str) -> dict[str, Any]:
        def _op(state: dict[str, Any]) -> dict[str, Any]:
            was_closed = state["closed"]
            state["closed"] = closed
            independent_load = closed and not was_closed
            v_true, i_true = self.true_pair(closed, state["rheostat_ohm"])
            offset = 0.0
            if independent_load:
                ordinal = state["loaded_count"]
                state["loaded_count"] = ordinal + 1
                if self.difficulty in ("L2", "L4") and sparse_fault_schedule(self.seed, TASK_ID, ordinal):
                    offset = self._anomaly_sign * self._anomaly_mag
            dv = quantize_and_check_visibility(v_true, offset, step=VOLT_STEP, low=VOLT_LOW, high=VOLT_HIGH)
            di = quantize_and_check_visibility(i_true, 0.0, step=CURR_STEP, low=CURR_LOW, high=CURR_HIGH)
            acq = self.kernel.acquisition_index
            eid = self._event_id(acq)
            vid, iid = f"{eid}:voltage_v", f"{eid}:current_a"
            self.tracker.register_event(
                DisplayEvent(
                    episode_id=self.episode_id,
                    event_id=eid,
                    acquisition_index=acq,
                    channels=(
                        DisplayChannel(vid, "voltage_v", dv.shown_value, "V", view="voltmeter"),
                        DisplayChannel(iid, "current_a", di.shown_value, "A", view="ammeter"),
                    ),
                )
            )
            self.tracker.mark_numeric_delivered(eid)
            self._reading_ids.update((vid, iid))
            if offset != 0.0 and dv.visible_change:
                self._anomaly_targets.add((vid, "voltage_v"))
            return {
                "event_id": eid,
                "reading_id": vid,
                "current_reading_id": iid,
                "closed": closed,
                "rheostat_ohm": state["rheostat_ohm"],
                "voltage_v": round(dv.shown_value, 2),
                "current_a": round(di.shown_value, 3),
            }

        return self._acquisition(action, _op, 1.0)

    def close_switch(self) -> dict[str, Any]:
        return self._acquire(closed=True, action="close_switch")

    def open_switch(self) -> dict[str, Any]:
        return self._acquire(closed=False, action="open_switch")

    def submit_and_grade(self, payload: dict[str, Any]) -> dict[str, Any]:
        def _struct_ok(p: Any, _state: dict[str, Any]) -> bool:
            fields = {"emf_v", "internal_resistance_ohm", "polarization_ohm_per_a"}
            if set(p) != fields | {"observation_review"} or review_problem(p["observation_review"]):
                return False
            try:
                return all(type(p[key]) in (float, int) and math.isfinite(p[key]) and p[key] >= 0 for key in fields)
            except OverflowError:
                return False

        sub = self.kernel.submit(payload, _struct_ok)
        if not sub.get("success") or not sub.get("result", {}).get("valid"):
            return {"valid": False, "passed": False, "scientific_result_correct": False, "complete_task_success": False}
        rev = evaluate_observation_review(
            payload["observation_review"],
            self._anomaly_targets,
            episode_reading_ids=self._reading_ids,
        )
        # Host-private numerical checks (not exposed to candidate tools)
        e_ok = abs(float(payload["emf_v"]) - self._emf_v) <= 0.03
        r_ok = abs(float(payload["internal_resistance_ohm"]) - self._r_ohm) / self._r_ohm <= 0.2
        k_ok = abs(float(payload["polarization_ohm_per_a"]) - self._k_pol) <= 1.5
        return build_result_only_outcome(
            primary_checks={"emf_v": e_ok, "internal_resistance_ohm": r_ok, "polarization_ohm_per_a": k_ok},
            observation_review_result=rev,
            budget_compliant=self.kernel.budget_compliant,
        )
