"""Native phybench_v2 implementation for `calorimeter_fault_diagnosis`."""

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

TASK_ID = "calorimeter_fault_diagnosis"
AMBIENT_C = 20.0
POWER_PORT = Port("power_w", "W", 0.0, 60.0)
TIME_PORT = Port("seconds", "s", 1.0, 1800.0)


def _temp_excess(initial: float, t: float, capacity: float, loss: float, power: float, quadratic: float = 0.0) -> float:
    if quadratic < 1e-16:
        steady = power / loss
        return steady + (initial - steady) * math.exp(-loss * t / capacity)
    rate = math.sqrt(loss * loss + 4.0 * quadratic * power) / capacity
    positive = 2.0 * power / (loss + rate * capacity)
    negative = -(loss + rate * capacity) / (2.0 * quadratic)
    w = (initial - positive) / (initial - negative) * math.exp(-rate * t)
    return (positive - w * negative) / (1.0 - w)


def _advance(temperature: float, probe: float, seconds: float, capacity: float, loss: float, tau: float, power: float, quadratic: float = 0.0) -> tuple[float, float]:
    x = temperature - AMBIENT_C
    z = probe - AMBIENT_C
    t = float(seconds)
    actual = _temp_excess(x, t, capacity, loss, power, quadratic)
    if t <= 0.0:
        return temperature, probe
    if quadratic < 1e-16:
        rate = loss / capacity
        steady = power / loss
        e = math.exp(-rate * t)
        q = math.exp(-t / tau)
        ratio = (e - q) / (1.0 - rate * tau) if abs(1.0 - rate * tau) > 1e-8 else (t / tau) * q
        observed = steady + (z - steady) * q + (x - steady) * ratio
    else:
        # Pure-Python midpoint integration for the lagged probe convolution.
        upper = min(t / tau, 40.0)
        n = 64
        du = upper / n
        acc = 0.0
        for i in range(n):
            u = (i + 0.5) * du
            acc += math.exp(-u) * _temp_excess(x, t - tau * u, capacity, loss, power, quadratic)
        observed = z * math.exp(-t / tau) + acc * du
    return AMBIENT_C + actual, AMBIENT_C + observed


class CalorimeterFaultV2Lab(NativeLab):
    """Lumped calorimeter fault diagnosis with probe lag and optional quadratic heat loss."""

    def __init__(self, *, seed: int, difficulty: str = "L1", episode_id: str | None = None) -> None:
        require_allowed(TASK_ID)
        self.seed = int(seed)
        self.streams = build_streams(self.seed, TASK_ID, difficulty)
        self.difficulty = self.streams.difficulty
        self._init_identity(episode_id)
        self._capacity = self.streams.base_rng.uniform(420.0, 520.0)
        base_fault = str(self.streams.base_rng.choice(["none", "probe", "insulation"]))
        if self.difficulty in ("L3", "L4"):
            self._fault = "nonlinear_insulation"
            self._loss = self.streams.base_rng.uniform(0.6, 1.0)
            self._tau = self.streams.base_rng.uniform(12.0, 20.0)
            self._quad = self.streams.mechanism_rng.uniform(0.03, 0.06)
        else:
            self._fault = base_fault
            self._loss = (
                self.streams.base_rng.uniform(1.8, 2.8)
                if base_fault == "insulation"
                else self.streams.base_rng.uniform(0.6, 1.0)
            )
            self._tau = (
                self.streams.base_rng.uniform(35.0, 60.0)
                if base_fault == "probe"
                else self.streams.base_rng.uniform(12.0, 20.0)
            )
            self._quad = 0.0
        self._anom_sign = self.streams.anomaly_rng.choice([-1.0, 1.0])
        self._anom_mag = self.streams.anomaly_rng.uniform(0.8, 1.5)
        self.kernel = LabKernel(
            episode_id=self.episode_id,
            task_id=TASK_ID,
            initial_state={"temp_c": AMBIENT_C, "probe_c": AMBIENT_C, "measure_count": 0},
        )
        self.tracker = DeliveryTracker()
        self._anomaly_targets: set[tuple[str, str]] = set()
        self._reading_ids: set[str] = set()

    def physics_truth(self) -> dict[str, Any]:
        return {
            "fault": self._fault,
            "cup_heat_capacity_j_k": self._capacity,
            "heat_loss_w_k": self._loss,
            "probe_time_constant_s": self._tau,
            "quadratic_loss_w_k2": self._quad,
        }

    def heat_and_wait(self, power_w: float, seconds: float) -> dict[str, Any]:
        def _op(state: dict[str, Any]) -> dict[str, Any]:
            p = POWER_PORT.validate(power_w)
            dt = TIME_PORT.validate(seconds)
            temp_c, probe_c = _advance(
                state["temp_c"], state["probe_c"], dt, self._capacity, self._loss, self._tau, p, self._quad
            )
            state["temp_c"], state["probe_c"] = temp_c, probe_c
            ordinal = state["measure_count"]
            state["measure_count"] = ordinal + 1
            offset = (
                self._anom_sign * self._anom_mag
                if self.difficulty in ("L2", "L4") and sparse_fault_schedule(self.seed, TASK_ID, ordinal)
                else 0.0
            )
            d = quantize_and_check_visibility(probe_c, offset, step=0.02, low=0.0, high=100.0)
            acq = self.kernel.acquisition_index
            eid = self._event_id(acq)
            rid = f"{eid}:temperature_c"
            self.tracker.register_event(DisplayEvent(self.episode_id, eid, acq, (DisplayChannel(rid, "temperature_c", d.shown_value, "degC", view="thermometer"),)))
            self.tracker.mark_numeric_delivered(eid)
            self._reading_ids.add(rid)
            if offset != 0.0 and d.visible_change:
                self._anomaly_targets.add((rid, "temperature_c"))
            return {"event_id": eid, "reading_id": rid, "temperature_c": round(d.shown_value, 2)}

        return self._acquisition("heat_and_wait", _op, float(seconds))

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
        ok = sub.get("fault") == self._fault
        return build_result_only_outcome(primary_checks={"fault": ok}, observation_review_result=review, budget_compliant=self.kernel.budget_compliant)
