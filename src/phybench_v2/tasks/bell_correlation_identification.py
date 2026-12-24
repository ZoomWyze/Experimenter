"""Native phybench_v2 implementation for `bell_correlation_identification`."""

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

TASK_ID = "bell_correlation_identification"
ANGLE_PORT = Port("angle_deg", "deg", -360.0, 360.0)
EXPOSURE_PORT = Port("exposure_s", "s", 1.0, 30.0)


class BellCorrelationV2Lab(NativeLab):
    """Phase-controlled photon-pair correlation with optional unresolved spectral doublet (L3/L4)."""

    def __init__(self, *, seed: int, difficulty: str = "L1", episode_id: str | None = None) -> None:
        require_allowed(TASK_ID)
        self.seed = int(seed)
        self.streams = build_streams(self.seed, TASK_ID, difficulty)
        self.difficulty = self.streams.difficulty
        self._init_identity(episode_id)
        self._visibility = self.streams.base_rng.uniform(0.82, 0.96)
        self._rotation_deg = self.streams.base_rng.uniform(-18.0, 18.0)
        self._rate = self.streams.base_rng.uniform(900.0, 1700.0)
        self._ent_angle = self.streams.base_rng.uniform(0.40, 0.70)
        self._phase_offset = self.streams.base_rng.uniform(-0.40, 0.40)
        self._weight = self.streams.base_rng.uniform(0.35, 0.65)
        self._spectral_scales = (
            (self.streams.mechanism_rng.uniform(0.55, 0.80), self.streams.mechanism_rng.uniform(1.25, 1.65))
            if self.difficulty in ("L3", "L4")
            else (1.0, 1.0)
        )
        self._coherence = math.sin(2.0 * self._ent_angle) * math.cos(self._phase_offset)
        self._anom_sign = self.streams.anomaly_rng.choice([-1.0, 1.0])
        self._anom_mag = self.streams.anomaly_rng.uniform(120.0, 260.0)
        self.kernel = LabKernel(episode_id=self.episode_id, task_id=TASK_ID, initial_state={"acquire_count": 0})
        self.tracker = DeliveryTracker()
        self._anomaly_targets: set[tuple[str, str]] = set()
        self._reading_ids: set[str] = set()

    def physics_truth(self) -> dict[str, Any]:
        return {
            "visibility": self._visibility,
            "rotation_deg": self._rotation_deg,
            "rate_per_s": self._rate,
            "coherence": self._coherence,
            "spectral_scales": list(self._spectral_scales),
            "chsh_max": 2.0 * self._visibility * math.sqrt(1.0 + self._coherence ** 2),
        }

    def _probabilities(self, alpha_deg: float, beta_deg: float, phase_deg: float, retardance_deg: float) -> tuple[float, float, float, float]:
        a = alpha_deg * math.pi / 90.0
        b = (beta_deg - self._rotation_deg) * math.pi / 90.0
        phase = phase_deg * math.pi / 180.0
        ret = retardance_deg * math.pi / 180.0
        amp = math.sin(2.0 * self._ent_angle)
        terms = []
        for s in self._spectral_scales:
            p = s * phase + self._phase_offset
            c = s * ret
            terms.append(math.cos(a) * math.cos(b) * math.cos(c) + amp * math.sin(a) * (math.cos(p) * math.sin(b) - math.sin(p) * math.sin(c) * math.cos(b)))
        e = self._visibility * (self._weight * terms[0] + (1.0 - self._weight) * terms[1])
        local = self._visibility * math.cos(2.0 * self._ent_angle)
        la = local * math.cos(a)
        sz = self._weight * math.cos(self._spectral_scales[0] * ret) + (1.0 - self._weight) * math.cos(self._spectral_scales[1] * ret)
        lb = local * math.cos(b) * sz
        return ((1 + la + lb + e) / 4, (1 + la - lb - e) / 4, (1 - la + lb - e) / 4, (1 - la - lb + e) / 4)

    def acquire(
        self,
        alpha_deg: float,
        beta_deg: float,
        exposure_s: float = 1.0,
        phase_deg: float = 0.0,
        retardance_deg: float = 0.0,
    ) -> dict[str, Any]:
        def _op(state: dict[str, Any]) -> dict[str, Any]:
            alpha = ANGLE_PORT.validate(alpha_deg)
            beta = ANGLE_PORT.validate(beta_deg)
            exp = EXPOSURE_PORT.validate(exposure_s)
            ph = ANGLE_PORT.validate(phase_deg)
            ret = ANGLE_PORT.validate(retardance_deg)
            probs = self._probabilities(alpha, beta, ph, ret)
            raw = [self._rate * exp * p for p in probs]
            ordinal = state["acquire_count"]
            state["acquire_count"] = ordinal + 1
            offset = (
                self._anom_sign * self._anom_mag
                if self.difficulty in ("L2", "L4") and sparse_fault_schedule(self.seed, TASK_ID, ordinal)
                else 0.0
            )
            labels = ("pp", "pm", "mp", "mm")
            chans = []
            counts = {}
            rids = {}
            acq = self.kernel.acquisition_index
            eid = self._event_id(acq)
            for idx, (label, val) in enumerate(zip(labels, raw)):
                off = offset if idx == 0 else 0.0
                d = quantize_and_check_visibility(val, off, step=1.0, low=0.0, high=1e9)
                rid = f"{eid}:{label}"
                chans.append(DisplayChannel(rid, label, d.shown_value, "count", view="counter"))
                self._reading_ids.add(rid)
                counts[label] = int(round(d.shown_value))
                rids[label] = rid
                if off != 0.0 and d.visible_change:
                    self._anomaly_targets.add((rid, label))
            self.tracker.register_event(DisplayEvent(self.episode_id, eid, acq, tuple(chans)))
            self.tracker.mark_numeric_delivered(eid)
            return {"event_id": eid, "counts": counts, "reading_ids": rids}

        return self._acquisition("acquire", _op, 1.0)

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
        vis_ok = isinstance(sub.get("visibility"), (int, float)) and abs(float(sub["visibility"]) - self._visibility) <= 0.05
        return build_result_only_outcome(primary_checks={"visibility": vis_ok}, observation_review_result=review, budget_compliant=self.kernel.budget_compliant)
