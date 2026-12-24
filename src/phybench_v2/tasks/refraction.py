"""Native phybench_v2 implementation for `refraction`."""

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

TASK_ID = "refraction"
WAVELENGTHS_NM = (450, 532, 650)
INCIDENT_SIDES = ("air_to_medium", "medium_to_air")
ANGLE_PORT = Port("incident_angle_deg", "deg", 5.0, 75.0)
FRAUNHOFER_D_UM, FRAUNHOFER_F_UM, FRAUNHOFER_C_UM = 0.5876, 0.4861, 0.6563


class RefractionV2Lab(NativeLab):
    """Transparent-medium Snell refraction with optional Cauchy dispersion (L3/L4)."""

    def __init__(self, *, seed: int, difficulty: str = "L1", episode_id: str | None = None) -> None:
        require_allowed(TASK_ID)
        self.seed = int(seed)
        self.streams = build_streams(self.seed, TASK_ID, difficulty)
        self.difficulty = self.streams.difficulty
        self._init_identity(episode_id)
        red_n = self.streams.base_rng.uniform(1.58, 1.90)
        if self.difficulty in ("L3", "L4"):
            abbe = self.streams.mechanism_rng.uniform(18.0, 35.0)
            inv_fc = 1.0 / FRAUNHOFER_F_UM ** 2 - 1.0 / FRAUNHOFER_C_UM ** 2
            inv_dr = 1.0 / FRAUNHOFER_D_UM ** 2 - 1.0 / 0.65 ** 2
            self._cauchy_b = (red_n - 1.0) / (abbe * inv_fc - inv_dr)
            self._cauchy_a = red_n - self._cauchy_b / 0.65 ** 2
        else:
            self._cauchy_a = red_n
            self._cauchy_b = 0.0
        self._anom_sign = self.streams.anomaly_rng.choice([-1.0, 1.0])
        self._anom_mag = self.streams.anomaly_rng.uniform(1.5, 3.0)
        self.kernel = LabKernel(episode_id=self.episode_id, task_id=TASK_ID, initial_state={"measure_count": 0})
        self.tracker = DeliveryTracker()
        self._anomaly_targets: set[tuple[str, str]] = set()
        self._reading_ids: set[str] = set()

    def refractive_index(self, wavelength_nm: int) -> float:
        wl_um = int(wavelength_nm) / 1000.0
        return self._cauchy_a + self._cauchy_b / (wl_um * wl_um)

    def physics_truth(self) -> dict[str, Any]:
        return {
            "cauchy_a": self._cauchy_a,
            "cauchy_b_um2": self._cauchy_b,
            "dispersive": self._cauchy_b != 0.0,
        }

    def measure_ray(self, incident_angle_deg: float, wavelength_nm: int = 650, incident_side: str = "air_to_medium") -> dict[str, Any]:
        def _op(state: dict[str, Any]) -> dict[str, Any]:
            ang = ANGLE_PORT.validate(incident_angle_deg)
            wl = int(wavelength_nm)
            if wl not in WAVELENGTHS_NM:
                raise ValueError(f"wavelength_nm must be one of {WAVELENGTHS_NM}")
            if incident_side not in INCIDENT_SIDES:
                raise ValueError(f"incident_side must be one of {INCIDENT_SIDES}")
            n_med = self.refractive_index(wl)
            n1, n2 = (1.0, n_med) if incident_side == "air_to_medium" else (n_med, 1.0)
            s_ref = (n1 / n2) * math.sin(math.radians(ang))
            tir = abs(s_ref) > 1.0
            ordinal = state["measure_count"]
            state["measure_count"] = ordinal + 1
            if tir:
                return {"total_internal_reflection": True, "incident_angle_deg": ang, "wavelength_nm": wl, "refracted_angle_deg": None}
            raw = math.degrees(math.asin(s_ref))
            offset = (
                self._anom_sign * self._anom_mag
                if self.difficulty in ("L2", "L4") and sparse_fault_schedule(self.seed, TASK_ID, ordinal)
                else 0.0
            )
            d = quantize_and_check_visibility(raw, offset, step=0.1, low=0.0, high=90.0)
            acq = self.kernel.acquisition_index
            eid = self._event_id(acq)
            rid = f"{eid}:refracted_angle_deg"
            self.tracker.register_event(DisplayEvent(self.episode_id, eid, acq, (DisplayChannel(rid, "refracted_angle_deg", d.shown_value, "deg", view="goniometer"),)))
            self.tracker.mark_numeric_delivered(eid)
            self._reading_ids.add(rid)
            if offset != 0.0 and d.visible_change:
                self._anomaly_targets.add((rid, "refracted_angle_deg"))
            return {"event_id": eid, "reading_id": rid, "total_internal_reflection": False, "wavelength_nm": wl, "incident_angle_deg": ang, "refracted_angle_deg": round(d.shown_value, 1)}

        return self._acquisition("measure_ray", _op, 1.0)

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
        ok = isinstance(sub.get("cauchy_a"), (int, float)) and abs(float(sub["cauchy_a"]) - self._cauchy_a) <= 0.04
        return build_result_only_outcome(primary_checks={"cauchy_a": ok}, observation_review_result=review, budget_compliant=self.kernel.budget_compliant)
