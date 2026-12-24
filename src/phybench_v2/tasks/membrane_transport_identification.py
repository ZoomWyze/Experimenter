"""Native phybench_v2 implementation for `membrane_transport_identification`."""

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

TASK_ID = "membrane_transport_identification"
AREA = 0.01
PRESS_PORT = Port("pressure_bar", "bar", 1.0, 25.0)
FLOW_PORT = Port("crossflow_l_min", "L/min", 0.05, 0.5)


def _steady(params: tuple[float, float, float, float, float], z: float, pressure: float, crossflow: float, feed: float) -> tuple[float, float]:
    a, b, k, _, _ = params
    a *= math.exp(-z)
    b *= math.exp(-0.5 * z)
    k *= math.sqrt(crossflow / 0.1)
    if feed == 0.0:
        return a * pressure, 0.0
    lo, hi = 0.0, a * pressure
    for _ in range(38):
        j = 0.5 * (lo + hi)
        ex = math.exp(j / k)
        cp = b * feed * ex / (j + b * ex)
        cm = feed * ex * (j + b) / (j + b * ex)
        if j > a * (pressure - 0.04956 * (cm - cp)):
            hi = j
        else:
            lo = j
    j = 0.5 * (lo + hi)
    ex = math.exp(j / k)
    return j, b * feed * ex / (j + b * ex)


class MembraneTransportV2Lab(NativeLab):
    """Solution-diffusion membrane with optional irreversible compaction history (L3/L4)."""

    def __init__(self, *, seed: int, difficulty: str = "L1", episode_id: str | None = None) -> None:
        require_allowed(TASK_ID)
        self.seed = int(seed)
        self.streams = build_streams(self.seed, TASK_ID, difficulty)
        self.difficulty = self.streams.difficulty
        self._init_identity(episode_id)
        a0 = self.streams.base_rng.uniform(1.8, 2.8)
        b0 = self.streams.base_rng.uniform(0.25, 0.45)
        k0 = self.streams.base_rng.uniform(16.0, 30.0)
        if self.difficulty in ("L3", "L4"):
            chi = self.streams.mechanism_rng.uniform(0.025, 0.045)
            tau = self.streams.mechanism_rng.uniform(0.35, 0.75)
        else:
            chi, tau = 0.0, 0.0
        self._params = (a0, b0, k0, chi, tau)
        self._anom_sign = self.streams.anomaly_rng.choice([-1.0, 1.0])
        self._anom_mag = self.streams.anomaly_rng.uniform(0.14, 0.24)
        self.kernel = LabKernel(episode_id=self.episode_id, task_id=TASK_ID, initial_state={"z": 0.0, "measure_count": 0})
        self.tracker = DeliveryTracker()
        self._anomaly_targets: set[tuple[str, str]] = set()
        self._reading_ids: set[str] = set()

    def physics_truth(self) -> dict[str, Any]:
        return {
            "A0": self._params[0],
            "B0": self._params[1],
            "k0": self._params[2],
            "chi": self._params[3],
            "tau": self._params[4],
            "mechanism": "history_dependent" if self._params[3] > 0.0 else "stationary",
        }

    def collect_permeate(self, pressure_bar: float, crossflow_l_min: float = 0.1, feed: float = 2.0, duration_min: float = 0.5) -> dict[str, Any]:
        def _op(state: dict[str, Any]) -> dict[str, Any]:
            p = PRESS_PORT.validate(pressure_bar)
            cf = FLOW_PORT.validate(crossflow_l_min)
            chi, tau = self._params[3], self._params[4]
            target = chi * max(p - 8.0, 0.0)
            z = float(state["z"])
            n = max(8, int(math.ceil(float(duration_min) / 0.025)))
            dt = float(duration_min) / n
            water = salt = 0.0
            for _ in range(n):
                mid = target - (target - z) * math.exp(-dt / (2.0 * tau)) if tau > 0.0 and target > z else z
                j, cp = _steady(self._params, mid, p, cf, float(feed))
                dv = j * AREA * 1000.0 * dt / 60.0
                water += dv
                salt += dv * cp
                if tau > 0.0 and target > z:
                    z = target - (target - z) * math.exp(-dt / tau)
            state["z"] = z
            cond = 0.12 * salt / water if water > 0.0 else 0.0
            ordinal = state["measure_count"]
            state["measure_count"] = ordinal + 1
            offset = (
                self._anom_sign * self._anom_mag
                if self.difficulty in ("L2", "L4") and sparse_fault_schedule(self.seed, TASK_ID, ordinal)
                else 0.0
            )
            dc = quantize_and_check_visibility(cond, offset, step=0.001, low=0.0, high=20.0)
            acq = self.kernel.acquisition_index
            eid = self._event_id(acq)
            rid = f"{eid}:conductivity"
            self.tracker.register_event(DisplayEvent(self.episode_id, eid, acq, (DisplayChannel(rid, "conductivity", dc.shown_value, "mS/cm", view="conductivity"),)))
            self.tracker.mark_numeric_delivered(eid)
            self._reading_ids.add(rid)
            if offset != 0.0 and dc.visible_change:
                self._anomaly_targets.add((rid, "conductivity"))
            return {"event_id": eid, "reading_id": rid, "permeate_ml": round(water, 3), "conductivity": round(dc.shown_value, 3)}

        return self._acquisition("collect_permeate", _op, 1.0)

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
        ok = sub.get("mechanism") == ("history_dependent" if self._params[3] > 0.0 else "stationary")
        return build_result_only_outcome(primary_checks={"mechanism": ok}, observation_review_result=review, budget_compliant=self.kernel.budget_compliant)
