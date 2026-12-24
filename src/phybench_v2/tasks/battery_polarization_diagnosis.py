"""Native phybench_v2 implementation for `battery_polarization_diagnosis`."""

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

TASK_ID = "battery_polarization_diagnosis"
CURRENT_PORT = Port("current_a", "A", 0.0, 1.5)
TIME_PORT = Port("time_s", "s", 0.0, 60.0)


class BatteryPolarizationV2Lab(NativeLab):
    """Fixed-SOC module with connector vs cell fault and optional nonlinear/slow relaxation (L3/L4)."""

    def __init__(self, *, seed: int, difficulty: str = "L1", episode_id: str | None = None) -> None:
        require_allowed(TASK_ID)
        self.seed = int(seed)
        self.streams = build_streams(self.seed, TASK_ID, difficulty)
        self.difficulty = self.streams.difficulty
        self._init_identity(episode_id)
        self._fault = str(self.streams.base_rng.choice(["connector", "cell"]))
        self._ocv = self.streams.base_rng.uniform(3.65, 3.95)
        self._cell_bulk = self.streams.base_rng.uniform(0.015, 0.070)
        self._healthy_connector = self.streams.base_rng.uniform(0.015, 0.030)
        self._connector = (
            self.streams.base_rng.uniform(0.04, 0.10) if self._fault == "connector" else self._healthy_connector
        )
        self._replacement_bulk = self.streams.base_rng.uniform(0.015, 0.030)
        self._healthy_rs = self._cell_bulk + self._healthy_connector
        self._healthy_rp = self.streams.base_rng.uniform(0.08, 0.12)
        self._rs = self._cell_bulk + self._connector
        self._rp = self.streams.base_rng.uniform(0.24, 0.34) if self._fault == "cell" else self._healthy_rp
        self._tau = self.streams.base_rng.uniform(0.18, 0.55)
        self._tau_slow = self.streams.base_rng.uniform(7.0, 16.0)
        if self.difficulty in ("L3", "L4"):
            self._rq = self.streams.mechanism_rng.uniform(0.025, 0.050)
            self._current_scale: float | None = self.streams.mechanism_rng.uniform(0.18, 0.35)
            self._relax_power = self.streams.mechanism_rng.uniform(0.55, 0.80)
        else:
            self._rq = 0.0
            self._current_scale = None
            self._relax_power = 1.0
        self._anomaly_sign = self.streams.anomaly_rng.choice([-1.0, 1.0])
        self._anomaly_mag = self.streams.anomaly_rng.uniform(0.025, 0.050)
        self.kernel = LabKernel(
            episode_id=self.episode_id,
            task_id=TASK_ID,
            initial_state={"replacement": None, "pulse_count": 0},
        )
        self.tracker = DeliveryTracker()
        self._anomaly_targets: set[tuple[str, str]] = set()
        self._reading_ids: set[str] = set()

    def physics_truth(self) -> dict[str, Any]:
        return {
            "fault": self._fault,
            "ocv_v": self._ocv,
            "rs_ohm": self._rs,
            "rp_ohm": self._rp,
            "tau_s": self._tau,
            "rq_ohm": self._rq,
            "tau_slow_s": self._tau_slow,
            "current_scale_a": self._current_scale,
            "relaxation_power": self._relax_power,
        }

    def voltage(self, current_a: float, time_s: float, *, replacement: str | None = None) -> float:
        rs, rp, rq = self._rs, self._rp, self._rq
        if replacement == "connector":
            rs = self._healthy_rs
        elif replacement == "cell":
            rs = self._connector + self._replacement_bulk
            rp = self._healthy_rp
            rq = 0.0
        if self._current_scale is None:
            drive, speed = current_a, 1.0
        else:
            drive = self._current_scale * math.asinh(current_a / self._current_scale)
            speed = math.sqrt(1.0 + (current_a / self._current_scale) ** 2)
        fast = rp * drive * (-math.expm1(-time_s * speed / self._tau))
        slow = rq * current_a * (-math.expm1(-((time_s / self._tau_slow) ** self._relax_power))) if time_s > 0 else 0.0
        return self._ocv - current_a * rs - fast - slow

    def measure_pulse(self, current_a: float, time_s: float) -> dict[str, Any]:
        def _op(state: dict[str, Any]) -> dict[str, Any]:
            i = CURRENT_PORT.validate(current_a)
            t = TIME_PORT.validate(time_s)
            v_true = self.voltage(i, t, replacement=state["replacement"])
            ordinal = state["pulse_count"]
            state["pulse_count"] = ordinal + 1
            offset = (
                self._anomaly_sign * self._anomaly_mag
                if self.difficulty in ("L2", "L4") and sparse_fault_schedule(self.seed, TASK_ID, ordinal)
                else 0.0
            )
            dv = quantize_and_check_visibility(v_true, offset, step=0.0001, low=0.0, high=5.0)
            acq = self.kernel.acquisition_index
            eid = self._event_id(acq)
            rid = f"{eid}:voltage_v"
            self.tracker.register_event(
                DisplayEvent(
                    episode_id=self.episode_id,
                    event_id=eid,
                    acquisition_index=acq,
                    channels=(DisplayChannel(rid, "voltage_v", dv.shown_value, "V", view="voltmeter"),),
                )
            )
            self.tracker.mark_numeric_delivered(eid)
            self._reading_ids.add(rid)
            if offset != 0.0 and dv.visible_change:
                self._anomaly_targets.add((rid, "voltage_v"))
            return {
                "event_id": eid,
                "reading_id": rid,
                "current_a": i,
                "time_s": t,
                "voltage_v": round(dv.shown_value, 4),
            }

        return self._acquisition("measure_pulse", _op, 1.0)

    def replace_component(self, target: str) -> dict[str, Any]:
        def _op(state: dict[str, Any]) -> dict[str, Any]:
            if state["replacement"] is not None:
                raise ValueError("only one replacement is permitted")
            if target not in ("connector", "cell"):
                raise ValueError("target must be connector or cell")
            state["replacement"] = target
            return {"replacement": target}

        return self.kernel.run_action("replace_component", _op, is_acquisition=False)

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
        review = evaluate_observation_review(
            sub.get("observation_review"),
            self._anomaly_targets,
            episode_reading_ids=self._reading_ids,
        )
        ok = sub.get("fault") == self._fault
        return build_result_only_outcome(
            primary_checks={"fault": bool(ok)},
            observation_review_result=review,
            budget_compliant=self.kernel.budget_compliant,
        )
