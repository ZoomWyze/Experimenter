"""Native phybench_v2 implementation for `photoelectric_effect_identification`."""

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

TASK_ID = "photoelectric_effect_identification"
FREQUENCIES_HZ = (5.0e14, 5.75e14, 6.5e14, 7.25e14, 8.0e14)
VOLT_PORT = Port("voltage_v", "V", 0.0, 3.6)
INTENSITY_PORT = Port("intensity", "rel", 0.25, 1.0)


class PhotoelectricEffectV2Lab(NativeLab):
    """Monotone photoemission curve with optional space-charge shift (L3/L4)."""

    def __init__(self, *, seed: int, difficulty: str = "L1", episode_id: str | None = None) -> None:
        require_allowed(TASK_ID)
        self.seed = int(seed)
        self.streams = build_streams(self.seed, TASK_ID, difficulty)
        self.difficulty = self.streams.difficulty
        self._init_identity(episode_id)
        self._h_over_e = self.streams.base_rng.uniform(3.8e-15, 4.5e-15)
        self._phi_ev = self.streams.base_rng.uniform(1.1, 1.4)
        self._width = self.streams.base_rng.uniform(0.08, 0.14)
        self._exponent = self.streams.base_rng.uniform(0.8, 1.6)
        self._space_charge = (
            self.streams.mechanism_rng.uniform(0.18, 0.32) if self.difficulty in ("L3", "L4") else 0.0
        )
        self._anom_sign = self.streams.anomaly_rng.choice([-1.0, 1.0])
        self._anom_mag = self.streams.anomaly_rng.uniform(0.10, 0.22)
        self.kernel = LabKernel(episode_id=self.episode_id, task_id=TASK_ID, initial_state={"measure_count": 0})
        self.tracker = DeliveryTracker()
        self._anomaly_targets: set[tuple[str, str]] = set()
        self._reading_ids: set[str] = set()

    def physics_truth(self) -> dict[str, Any]:
        return {
            "model_class": "space_charge" if self._space_charge > 0.0 else "nominal",
            "h_over_e": self._h_over_e,
            "phi_eV": self._phi_ev,
            "space_charge": self._space_charge,
        }

    def measure_current(self, frequency_hz: float, voltage_v: float, intensity: float = 1.0) -> dict[str, Any]:
        def _op(state: dict[str, Any]) -> dict[str, Any]:
            freq = float(frequency_hz)
            if not any(abs(freq - f) < 1e9 for f in FREQUENCIES_HZ):
                raise ValueError("unsupported frequency_hz")
            v = VOLT_PORT.validate(voltage_v)
            inten = INTENSITY_PORT.validate(intensity)
            v_stop = self._h_over_e * freq - self._phi_ev - self._space_charge * math.sqrt(inten)
            frac = min(1.0, max(0.0, (v_stop - v) / self._width))
            raw = inten * (frac ** self._exponent)
            ordinal = state["measure_count"]
            state["measure_count"] = ordinal + 1
            offset = (
                self._anom_sign * self._anom_mag
                if self.difficulty in ("L2", "L4") and sparse_fault_schedule(self.seed, TASK_ID, ordinal)
                else 0.0
            )
            d = quantize_and_check_visibility(raw, offset, step=0.001, low=0.0, high=2.0)
            acq = self.kernel.acquisition_index
            eid = self._event_id(acq)
            rid = f"{eid}:photocurrent"
            self.tracker.register_event(DisplayEvent(self.episode_id, eid, acq, (DisplayChannel(rid, "photocurrent", d.shown_value, "rel", view="ammeter"),)))
            self.tracker.mark_numeric_delivered(eid)
            self._reading_ids.add(rid)
            if offset != 0.0 and d.visible_change:
                self._anomaly_targets.add((rid, "photocurrent"))
            return {"event_id": eid, "reading_id": rid, "frequency_hz": freq, "voltage_v": v, "intensity": inten, "photocurrent": round(d.shown_value, 3)}

        return self._acquisition("measure_current", _op, 1.0)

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
        ok = sub.get("model_class") == ("space_charge" if self._space_charge > 0.0 else "nominal")
        return build_result_only_outcome(primary_checks={"model_class": ok}, observation_review_result=review, budget_compliant=self.kernel.budget_compliant)
