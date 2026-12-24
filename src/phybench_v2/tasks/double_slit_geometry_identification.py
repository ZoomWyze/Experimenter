"""Native phybench_v2 implementation for `double_slit_geometry_identification`."""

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

TASK_ID = "double_slit_geometry_identification"
WAVELENGTHS_NM = (500, 600, 650)
DIST_PORT = Port("distance_m", "m", 0.9, 1.3)
POS_PORT = Port("y_mm", "mm", -8.0, 8.0)


def double_slit_intensity(
    y_mm: float, wavelength_nm: int, distance_m: float, slit_separation_mm: float, slit_width_mm: float, phase_offset_rad: float = 0.0
) -> float:
    wl_m = float(wavelength_nm) * 1e-9
    y_m = float(y_mm) * 0.001
    sin_theta = y_m / math.sqrt(float(distance_m) ** 2 + y_m ** 2)
    phase = math.pi * slit_separation_mm * 0.001 * sin_theta / wl_m
    env_phase = math.pi * slit_width_mm * 0.001 * sin_theta / wl_m
    envelope = 1.0 if abs(env_phase) < 1e-12 else (math.sin(env_phase) / env_phase) ** 2
    return float(envelope * (math.cos(phase + phase_offset_rad) ** 2))


class DoubleSlitGeometryV2Lab(NativeLab):
    """Far-field double-slit interference with optional achromatic phase offset (L3/L4)."""

    def __init__(self, *, seed: int, difficulty: str = "L1", episode_id: str | None = None) -> None:
        require_allowed(TASK_ID)
        self.seed = int(seed)
        self.streams = build_streams(self.seed, TASK_ID, difficulty)
        self.difficulty = self.streams.difficulty
        self._init_identity(episode_id)
        self._slit_width_mm = self.streams.base_rng.uniform(0.105, 0.145)
        self._ratio = int(self.streams.base_rng.randint(4, 6))
        self._slit_sep_mm = self._slit_width_mm * self._ratio
        self._phase_offset = (
            self.streams.mechanism_rng.uniform(0.6, 1.0) if self.difficulty in ("L3", "L4") else 0.0
        )
        self._anom_sign = self.streams.anomaly_rng.choice([-1.0, 1.0])
        self._anom_mag = self.streams.anomaly_rng.uniform(0.12, 0.25)
        self.kernel = LabKernel(episode_id=self.episode_id, task_id=TASK_ID, initial_state={"measure_count": 0})
        self.tracker = DeliveryTracker()
        self._anomaly_targets: set[tuple[str, str]] = set()
        self._reading_ids: set[str] = set()

    def physics_truth(self) -> dict[str, Any]:
        return {
            "slit_separation_mm": self._slit_sep_mm,
            "slit_width_mm": self._slit_width_mm,
            "separation_to_width_ratio": self._ratio,
            "phase_offset_rad": self._phase_offset,
        }

    def measure_intensity(self, wavelength_nm: int, distance_m: float, y_mm: float) -> dict[str, Any]:
        def _op(state: dict[str, Any]) -> dict[str, Any]:
            wl = int(wavelength_nm)
            if wl not in WAVELENGTHS_NM:
                raise ValueError(f"wavelength_nm must be one of {WAVELENGTHS_NM}")
            dist = DIST_PORT.validate(distance_m)
            y = POS_PORT.validate(y_mm)
            raw = double_slit_intensity(y, wl, dist, self._slit_sep_mm, self._slit_width_mm, self._phase_offset)
            ordinal = state["measure_count"]
            state["measure_count"] = ordinal + 1
            offset = (
                self._anom_sign * self._anom_mag
                if self.difficulty in ("L2", "L4") and sparse_fault_schedule(self.seed, TASK_ID, ordinal)
                else 0.0
            )
            d = quantize_and_check_visibility(raw, offset, step=0.001, low=0.0, high=1.0)
            acq = self.kernel.acquisition_index
            eid = self._event_id(acq)
            rid = f"{eid}:intensity"
            self.tracker.register_event(DisplayEvent(self.episode_id, eid, acq, (DisplayChannel(rid, "intensity", d.shown_value, "rel", view="screen"),)))
            self.tracker.mark_numeric_delivered(eid)
            self._reading_ids.add(rid)
            if offset != 0.0 and d.visible_change:
                self._anomaly_targets.add((rid, "intensity"))
            return {"event_id": eid, "reading_id": rid, "wavelength_nm": wl, "distance_m": dist, "y_mm": y, "intensity": round(d.shown_value, 3)}

        return self._acquisition("measure_intensity", _op, 1.0)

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
        d_ok = isinstance(sub.get("slit_separation_mm"), (int, float)) and abs(float(sub["slit_separation_mm"]) - self._slit_sep_mm) <= 0.02
        a_ok = isinstance(sub.get("slit_width_mm"), (int, float)) and abs(float(sub["slit_width_mm"]) - self._slit_width_mm) <= 0.01
        return build_result_only_outcome(primary_checks={"slit_separation_mm": d_ok, "slit_width_mm": a_ok}, observation_review_result=review, budget_compliant=self.kernel.budget_compliant)
