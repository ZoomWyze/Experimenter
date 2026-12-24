"""Native phybench_v2 prototype for `rc_circuit_fault` (RC charging + optional nonlinear leakage)."""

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

TASK_ID = "rc_circuit_fault"
R_METER = 10e6
TIME_PORT = Port("seconds", "s", 0.0, 10.0)


class RCCircuitFaultV2Lab(NativeLab):
    """RC charging bench with L1/L2 linear leakage and L3/L4 quadratic leakage (q*V^2)."""

    def __init__(self, *, seed: int, difficulty: str = "L1", episode_id: str | None = None) -> None:
        require_allowed(TASK_ID)
        self.seed = int(seed)
        self.streams = build_streams(self.seed, TASK_ID, difficulty)
        self.difficulty = self.streams.difficulty
        self._init_identity(episode_id)
        self._r_ohm = self.streams.base_rng.uniform(18000.0, 26000.0)
        self._c_f = self.streams.base_rng.uniform(80e-6, 120e-6)
        self._g_s = self.streams.base_rng.uniform(0.0, 5e-6)
        self._q_a_v2 = (
            self.streams.mechanism_rng.uniform(1e-6, 3e-6)
            if self.difficulty in ("L3", "L4")
            else 0.0
        )
        self._source_v = 5.0
        self._anom_sign = self.streams.anomaly_rng.choice([-1.0, 1.0])
        self._anom_mag = self.streams.anomaly_rng.uniform(0.20, 0.35)
        self.kernel = LabKernel(
            episode_id=self.episode_id,
            task_id=TASK_ID,
            initial_state={"v_cap": 0.0, "t_s": 0.0},
        )
        self.tracker = DeliveryTracker()
        self._anomaly_targets: set[tuple[str, str]] = set()
        self._reading_ids: set[str] = set()

    def _integrate(self, v0: float, dt: float) -> float:
        steps = max(1, int(math.ceil(dt / 0.02)))
        h = dt / steps
        v = v0
        for _ in range(steps):
            def f(val: float) -> float:
                return ((self._source_v - val) / self._r_ohm - self._g_s * val - val / R_METER - self._q_a_v2 * val * val) / self._c_f

            k1 = f(v)
            k2 = f(v + 0.5 * h * k1)
            k3 = f(v + 0.5 * h * k2)
            k4 = f(v + h * k3)
            v = v + (h / 6.0) * (k1 + 2.0 * k2 + 2.0 * k3 + k4)
        return v

    def reset_capacitor(self) -> dict[str, Any]:
        def _op(state: dict[str, Any]) -> dict[str, Any]:
            state["v_cap"] = 0.0
            state["t_s"] = 0.0
            return {"v_cap": 0.0, "t_s": 0.0}

        return self.kernel.run_action("reset_capacitor", _op, is_acquisition=False, advance_clock_s=1.0)

    def wait_and_measure(self, seconds: float) -> dict[str, Any]:
        try:
            dt = TIME_PORT.validate(seconds)
        except (ValueError, OverflowError):
            return self._invalid_action("wait_and_measure")

        def _op(state: dict[str, Any]) -> dict[str, Any]:
            v_next = self._integrate(state["v_cap"], dt)
            state["v_cap"] = v_next
            state["t_s"] = state["t_s"] + dt
            acq = self.kernel.acquisition_index
            offset = (
                self._anom_sign * self._anom_mag
                if self.difficulty in ("L2", "L4") and sparse_fault_schedule(self.seed, TASK_ID, acq)
                else 0.0
            )
            d = quantize_and_check_visibility(v_next, offset, step=0.01, low=0.0, high=10.0)
            eid = self._event_id(acq)
            rid = f"{eid}:capacitor_v"
            self.tracker.register_event(
                DisplayEvent(
                    episode_id=self.episode_id,
                    event_id=eid,
                    acquisition_index=acq,
                    channels=(DisplayChannel(rid, "capacitor_v", d.shown_value, "V", view="voltmeter"),),
                )
            )
            self.tracker.mark_numeric_delivered(eid)
            self._reading_ids.add(rid)
            if offset != 0.0 and d.visible_change:
                self._anomaly_targets.add((rid, "capacitor_v"))
            return {"reading_id": rid, "t_s": round(state["t_s"], 4), "capacitor_v": round(d.shown_value, 2)}

        return self._acquisition("wait_and_measure", _op, dt)

    def submit_and_grade(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Validate structure, freeze on first valid submission, and grade privately."""

        def _struct_ok(p: Any, _state: dict[str, Any]) -> bool:
            fields = {"r_ohm", "c_f", "g_s", "q_a_v2"}
            if not isinstance(p, dict) or set(p) != fields | {"observation_review"} or review_problem(p["observation_review"]):
                return False
            try:
                return all(type(p[k]) in (float, int) and math.isfinite(p[k]) for k in fields)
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
        # Host-private response check across fixed charging durations
        def _pred(r_o: float, c_o: float, g_o: float, q_o: float, t_s: float) -> float:
            steps = max(1, int(math.ceil(t_s / 0.02)))
            h = t_s / steps
            v = 0.0
            for _ in range(steps):
                def f(val: float) -> float:
                    return ((self._source_v - val) / r_o - g_o * val - val / R_METER - q_o * val * val) / c_o
                k1 = f(v)
                k2 = f(v + 0.5 * h * k1)
                k3 = f(v + 0.5 * h * k2)
                k4 = f(v + h * k3)
                v += (h / 6.0) * (k1 + 2.0 * k2 + 2.0 * k3 + k4)
            return v

        try:
            if (payload["r_ohm"] <= 0 or payload["c_f"] <= 0
                    or payload["g_s"] < 0 or payload["q_a_v2"] < 0):
                raise ValueError("nonphysical passive component")
            errors = [
                abs(_pred(float(payload["r_ohm"]), float(payload["c_f"]), float(payload["g_s"]), float(payload["q_a_v2"]), t)
                    - self._integrate(0.0, t))
                for t in (0.5, 1.5, 3.0, 5.0, 8.0)
            ]
            resp_ok = all(math.isfinite(err) and err <= 0.04 for err in errors)
        except (ZeroDivisionError, OverflowError, ValueError):
            resp_ok = False
        outcome = build_result_only_outcome(
            primary_checks={"charging_response_v": resp_ok},
            observation_review_result=rev,
            budget_compliant=self.kernel.budget_compliant,
        )
        # This prototype has no fault classification or actual repair state yet.
        outcome["scope"] = "charging_response_only"
        outcome["formal_task_eligible"] = False
        return outcome
