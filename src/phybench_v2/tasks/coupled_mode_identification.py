"""Native phybench_v2 implementation for `coupled_mode_identification`."""

from __future__ import annotations

import math
from typing import Any
import numpy as np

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

def stiffness(parameters):
    k1, k2, k12, k23, k3 = parameters
    return np.array([[k1 + k12, -k12, 0.0], [-k12, k2 + k12 + k23, -k23], [0.0, -k23, k3 + k23]])

def response(parameters, frequency, drive, force, added_mass=0.0):
    masses = np.asarray(MASSES, dtype=float).copy()
    masses[0] += added_mass
    w = 2 * np.pi * frequency
    matrix = stiffness(parameters) - np.diag(w * w * masses) + 1j * w * DAMPING_RATE * np.diag(masses)
    excitation = np.zeros(3)
    excitation[drive] = force
    return np.linalg.solve(matrix, excitation)[:2] * 1000.0

TASK_ID = "coupled_mode_identification"
MASSES = (0.25, 0.30, 0.18)
DAMPING_RATE = 0.1
FREQ_PORT = Port("frequency_hz", "Hz", 0.3, 3.0)
FORCE_PORT = Port("force_n", "N", 0.01, 0.5)


class CoupledModeV2Lab(NativeLab):
    """Coupled oscillator network (two visible modes vs attached hidden third mass L3/L4)."""

    def __init__(self, *, seed: int, difficulty: str = "L1", episode_id: str | None = None) -> None:
        require_allowed(TASK_ID)
        self.seed = int(seed)
        self.streams = build_streams(self.seed, TASK_ID, difficulty)
        self.difficulty = self.streams.difficulty
        self._init_identity(episode_id)
        k1 = self.streams.base_rng.uniform(14.0, 22.0)
        k2 = self.streams.base_rng.uniform(17.0, 26.0)
        k12 = self.streams.base_rng.uniform(5.0, 10.0)
        if self.difficulty in ("L3", "L4"):
            self._family = "coupled_attachment"
            k23 = self.streams.mechanism_rng.uniform(4.0, 8.0)
            k3 = self.streams.mechanism_rng.uniform(7.0, 13.0)
        else:
            self._family = "two_visible_modes"
            k23, k3 = 0.0, 10.0
        self._params = (k1, k2, k12, k23, k3)
        self._anom_sign = self.streams.anomaly_rng.choice([-1.0, 1.0])
        self._anom_mag = self.streams.anomaly_rng.uniform(0.10, 0.20)
        self.kernel = LabKernel(episode_id=self.episode_id, task_id=TASK_ID, initial_state={"measure_count": 0})
        self.tracker = DeliveryTracker()
        self._anomaly_targets: set[tuple[str, str]] = set()
        self._reading_ids: set[str] = set()

    def physics_truth(self) -> dict[str, Any]:
        k1, k2, k12, k23, k3 = self._params
        return {
            "response_family": self._family,
            "k1_n_m": k1,
            "k2_n_m": k2,
            "k12_n_m": k12,
            "k23_n_m": k23,
            "k3_n_m": k3 if k23 else 0.0,
        }

    def measure_response(self, frequency_hz: float, drive: int = 0, force_n: float = 0.1, added_mass_kg: float = 0.0) -> dict[str, Any]:
        def _op(state: dict[str, Any]) -> dict[str, Any]:
            freq = FREQ_PORT.validate(frequency_hz)
            force = FORCE_PORT.validate(force_n)
            if drive not in (0, 1):
                raise ValueError("drive must be 0 or 1")
            import numpy as np

            disp = response(list(self._params), freq, int(drive), force, float(added_mass_kg))
            x1_re, x2_re = float(disp[0].real), float(disp[1].real)
            ordinal = state["measure_count"]
            state["measure_count"] = ordinal + 1
            offset = (
                self._anom_sign * self._anom_mag
                if self.difficulty in ("L2", "L4") and sparse_fault_schedule(self.seed, TASK_ID, ordinal)
                else 0.0
            )
            d1 = quantize_and_check_visibility(x1_re, 0.0, step=0.001, low=-100.0, high=100.0)
            d2 = quantize_and_check_visibility(x2_re, offset, step=0.001, low=-100.0, high=100.0)
            acq = self.kernel.acquisition_index
            eid = self._event_id(acq)
            r1, r2 = f"{eid}:x1_in_phase", f"{eid}:x2_in_phase"
            self.tracker.register_event(DisplayEvent(self.episode_id, eid, acq, (
                DisplayChannel(r1, "x1_in_phase", d1.shown_value, "mm", view="probe_1"),
                DisplayChannel(r2, "x2_in_phase", d2.shown_value, "mm", view="probe_2"),
            )))
            self.tracker.mark_numeric_delivered(eid)
            self._reading_ids.update((r1, r2))
            if offset != 0.0 and d2.visible_change:
                self._anomaly_targets.add((r2, "x2_in_phase"))
            return {"event_id": eid, "x1_in_phase": round(d1.shown_value, 3), "x2_in_phase": round(d2.shown_value, 3), "x1_reading_id": r1, "x2_reading_id": r2}

        return self._acquisition("measure_response", _op, 1.0)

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
        ok = sub.get("response_family") == self._family
        return build_result_only_outcome(primary_checks={"response_family": ok}, observation_review_result=review, budget_compliant=self.kernel.budget_compliant)
