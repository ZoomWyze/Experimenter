"""Native phybench_v2 implementation for `powder_lattice_identification`."""

from __future__ import annotations

import itertools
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

TASK_ID = "powder_lattice_identification"
_HKL = tuple(x for x in itertools.product(range(-5, 6), repeat=3) if any(x))
START_PORT = Port("start_deg", "deg", 10.0, 120.0)
STOP_PORT = Port("stop_deg", "deg", 12.0, 125.0)


def _reflection_peaks(a_nm: float, c_nm: float, centering: str, wavelength_nm: float = 0.15406) -> list[float]:
    seen: dict[float, int] = {}
    for h, k, l in _HKL:
        if centering == "I" and (h + k + l) % 2 != 0:
            continue
        invd2 = (h * h + k * k) / (a_nm * a_nm) + (l * l) / (c_nm * c_nm)
        sine = wavelength_nm * math.sqrt(invd2) / 2.0
        if 0.0 < sine < 1.0:
            ang = 2.0 * math.degrees(math.asin(sine))
            if 10.0 < ang < 125.0:
                key = round(ang, 6)
                seen[key] = seen.get(key, 0) + 1
    return sorted(seen.keys())


class PowderLatticeV2Lab(NativeLab):
    """Single-phase kinematic powder XRD (cubic vs tetragonal L3/L4)."""

    def __init__(self, *, seed: int, difficulty: str = "L1", episode_id: str | None = None) -> None:
        require_allowed(TASK_ID)
        self.seed = int(seed)
        self.streams = build_streams(self.seed, TASK_ID, difficulty)
        self.difficulty = self.streams.difficulty
        self._init_identity(episode_id)
        self._a = self.streams.base_rng.uniform(0.38, 0.43)
        self._c = (
            self._a * self.streams.mechanism_rng.uniform(1.035, 1.075)
            if self.difficulty in ("L3", "L4")
            else self._a
        )
        self._centering = ("P", "I")[self.seed % 2]
        self._zero_deg = self.streams.base_rng.uniform(-0.12, 0.12)
        self._anom_sign = self.streams.anomaly_rng.choice([-1.0, 1.0])
        self._anom_mag = self.streams.anomaly_rng.uniform(0.25, 0.55)
        self.kernel = LabKernel(episode_id=self.episode_id, task_id=TASK_ID, initial_state={"scan_count": 0})
        self.tracker = DeliveryTracker()
        self._anomaly_targets: set[tuple[str, str]] = set()
        self._reading_ids: set[str] = set()

    def physics_truth(self) -> dict[str, Any]:
        return {
            "a_nm": self._a,
            "c_nm": self._c,
            "centering": self._centering,
            "symmetry": "tetragonal" if self._a != self._c else "cubic",
            "zero_deg": self._zero_deg,
        }

    def scan(self, start_deg: float = 20.0, stop_deg: float = 90.0) -> dict[str, Any]:
        def _op(state: dict[str, Any]) -> dict[str, Any]:
            s = START_PORT.validate(start_deg)
            e = STOP_PORT.validate(stop_deg)
            if e <= s:
                raise ValueError("stop_deg must exceed start_deg")
            peaks = [p + self._zero_deg for p in _reflection_peaks(self._a, self._c, self._centering) if s <= p + self._zero_deg <= e]
            first_peak = peaks[0] if peaks else 0.0
            ordinal = state["scan_count"]
            state["scan_count"] = ordinal + 1
            offset = (
                self._anom_sign * self._anom_mag
                if peaks and self.difficulty in ("L2", "L4") and sparse_fault_schedule(self.seed, TASK_ID, ordinal)
                else 0.0
            )
            d = quantize_and_check_visibility(first_peak, offset, step=0.01, low=0.0, high=130.0)
            acq = self.kernel.acquisition_index
            eid = self._event_id(acq)
            rid = f"{eid}:first_peak_deg"
            self.tracker.register_event(DisplayEvent(self.episode_id, eid, acq, (DisplayChannel(rid, "first_peak_deg", d.shown_value, "deg", view="xrd"),)))
            self.tracker.mark_numeric_delivered(eid)
            self._reading_ids.add(rid)
            if offset != 0.0 and d.visible_change:
                self._anomaly_targets.add((rid, "first_peak_deg"))
            shown_peaks = [round(d.shown_value, 2), *[round(p, 2) for p in peaks[1:]]] if peaks else []
            return {"event_id": eid, "reading_id": rid, "peaks_deg": shown_peaks}

        return self._acquisition("scan", _op, 1.0)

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
        ok = sub.get("symmetry") == ("tetragonal" if self._a != self._c else "cubic")
        return build_result_only_outcome(primary_checks={"symmetry": ok}, observation_review_result=review, budget_compliant=self.kernel.budget_compliant)
