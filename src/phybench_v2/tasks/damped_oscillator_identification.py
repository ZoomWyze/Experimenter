"""Native phybench_v2 implementation for `damped_oscillator_identification`."""

from __future__ import annotations

import cmath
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

TASK_ID = "damped_oscillator_identification"
FREQ_PORT = Port("frequency_hz", "Hz", 2.0, 5.0)
DRIVE_PORT = Port("drive_mm", "mm", 0.1, 0.3)


class DampedOscillatorV2Lab(NativeLab):
    """Linear damped oscillator with optional elastic feedthrough (L3/L4)."""

    def __init__(self, *, seed: int, difficulty: str = "L1", episode_id: str | None = None) -> None:
        require_allowed(TASK_ID)
        self.seed = int(seed)
        self.streams = build_streams(self.seed, TASK_ID, difficulty)
        self.difficulty = self.streams.difficulty
        self._init_identity(episode_id)
        self._fn = self.streams.base_rng.uniform(2.45, 4.35)
        self._zeta = self.streams.base_rng.uniform(0.055, 0.12)
        self._feedthrough = self.streams.mechanism_rng.uniform(0.4, 0.7) if self.difficulty in ("L3", "L4") else 0.0
        self._anom_sign = self.streams.anomaly_rng.choice([-1.0, 1.0])
        self._anom_mag = self.streams.anomaly_rng.uniform(0.12, 0.22)
        self.kernel = LabKernel(episode_id=self.episode_id, task_id=TASK_ID, initial_state={"measure_count": 0})
        self.tracker = DeliveryTracker()
        self._anomaly_targets: set[tuple[str, str]] = set()
        self._reading_ids: set[str] = set()

    def physics_truth(self) -> dict[str, Any]:
        return {
            "natural_frequency_hz": self._fn,
            "damping_ratio": self._zeta,
            "feedthrough": self._feedthrough,
            "damping_regime": "elastic_feedthrough" if self._feedthrough > 0.0 else "baseline",
        }

    def measure_driven(self, frequency_hz: float, drive_mm: float = 0.2) -> dict[str, Any]:
        def _op(state: dict[str, Any]) -> dict[str, Any]:
            freq = FREQ_PORT.validate(frequency_hz)
            drive = DRIVE_PORT.validate(drive_mm)
            r = freq / self._fn
            transfer = 1.0 / complex(1.0 - r * r, 2.0 * self._zeta * r) + self._feedthrough
            amp = drive * abs(transfer)
            phase = math.degrees(-cmath.phase(transfer))
            ordinal = state["measure_count"]
            state["measure_count"] = ordinal + 1
            offset = (
                self._anom_sign * self._anom_mag
                if self.difficulty in ("L2", "L4") and sparse_fault_schedule(self.seed, TASK_ID, ordinal)
                else 0.0
            )
            da = quantize_and_check_visibility(amp, offset, step=0.001, low=0.0, high=20.0)
            dp = quantize_and_check_visibility(phase, 0.0, step=0.1, low=-180.0, high=180.0)
            acq = self.kernel.acquisition_index
            eid = self._event_id(acq)
            ra, rp = f"{eid}:amplitude_mm", f"{eid}:phase_deg"
            self.tracker.register_event(DisplayEvent(self.episode_id, eid, acq, (
                DisplayChannel(ra, "amplitude_mm", da.shown_value, "mm", view="sensor"),
                DisplayChannel(rp, "phase_deg", dp.shown_value, "deg", view="sensor"),
            )))
            self.tracker.mark_numeric_delivered(eid)
            self._reading_ids.update((ra, rp))
            if offset != 0.0 and da.visible_change:
                self._anomaly_targets.add((ra, "amplitude_mm"))
            return {"event_id": eid, "amplitude_mm": round(da.shown_value, 3), "phase_deg": round(dp.shown_value, 1), "amplitude_reading_id": ra, "phase_reading_id": rp}

        return self._acquisition("measure_driven", _op, 1.0)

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
        fn_ok = isinstance(sub.get("natural_frequency_hz"), (int, float)) and abs(float(sub["natural_frequency_hz"]) - self._fn) <= 0.1
        z_ok = isinstance(sub.get("damping_ratio"), (int, float)) and abs(float(sub["damping_ratio"]) - self._zeta) <= 0.02
        return build_result_only_outcome(primary_checks={"natural_frequency_hz": fn_ok, "damping_ratio": z_ok}, observation_review_result=review, budget_compliant=self.kernel.budget_compliant)
