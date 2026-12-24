"""Native phybench_v2 implementation for `opamp_distortion_diagnosis`."""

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

TASK_ID = "opamp_distortion_diagnosis"
FAULTS = ("normal", "slow_opamp", "feedback", "supply", "frequency_dependent_feedback")
FREQ_PORT = Port("frequency_hz", "Hz", 100.0, 500000.0)
AMP_PORT = Port("amplitude_v", "V", 0.02, 2.0)


class OpampDistortionV2Lab(NativeLab):
    """Single-pole closed-loop op-amp with slew/rail limits and optional extra feedback pole."""

    def __init__(self, *, seed: int, difficulty: str = "L1", episode_id: str | None = None) -> None:
        require_allowed(TASK_ID)
        self.seed = int(seed)
        self.streams = build_streams(self.seed, TASK_ID, difficulty)
        self.difficulty = self.streams.difficulty
        self._init_identity(episode_id)
        self._nominal: dict[str, float] = {
            "gain": self.streams.base_rng.uniform(10.9, 11.1),
            "ft": self.streams.base_rng.uniform(800000.0, 1200000.0),
            "sr": self.streams.base_rng.uniform(0.4, 0.6),
            "positive": 12.0,
            "negative": -12.0,
            "extra_pole_hz": 0.0,
        }
        self._source_gain = self.streams.base_rng.uniform(0.98, 1.02)
        base_fault = str(self.streams.base_rng.choice(list(FAULTS[:4])))
        params = dict(self._nominal)
        if self.difficulty in ("L3", "L4"):
            self._fault = "frequency_dependent_feedback"
            params["extra_pole_hz"] = self.streams.mechanism_rng.uniform(6000.0, 10000.0)
        else:
            self._fault = base_fault
            if base_fault == "slow_opamp":
                params["ft"] = self.streams.base_rng.uniform(150000.0, 250000.0)
                params["sr"] = self.streams.base_rng.uniform(0.08, 0.12)
            elif base_fault == "feedback":
                params["gain"] = self.streams.base_rng.uniform(15.0, 19.0)
            elif base_fault == "supply":
                params["positive"] = self.streams.base_rng.uniform(5.0, 7.0)
        self._initial_params = dict(params)
        self._params = dict(params)
        self._anomaly_sign = self.streams.anomaly_rng.choice([-1.0, 1.0])
        self._anomaly_mag = self.streams.anomaly_rng.uniform(0.04, 0.08)
        self.kernel = LabKernel(
            episode_id=self.episode_id,
            task_id=TASK_ID,
            initial_state={"measure_count": 0, "replaced": []},
        )
        self.tracker = DeliveryTracker()
        self._anomaly_targets: set[tuple[str, str]] = set()
        self._reading_ids: set[str] = set()

    def physics_truth(self) -> dict[str, Any]:
        return {
            "fault": self._fault,
            "initial_parameters": dict(self._initial_params),
            "parameters": dict(self._params),
        }

    def measure_sweep(self, frequency_hz: float, amplitude_v: float) -> dict[str, Any]:
        def _op(state: dict[str, Any]) -> dict[str, Any]:
            freq = FREQ_PORT.validate(frequency_hz)
            amp = AMP_PORT.validate(amplitude_v)
            p = self._params
            tau = p["gain"] / (2.0 * math.pi * p["ft"])
            tau2 = 1.0 / (2.0 * math.pi * p["extra_pole_hz"]) if p["extra_pole_hz"] > 0.0 else 0.0
            transfer = p["gain"] / complex(1.0, 2.0 * math.pi * freq * tau) / complex(1.0, 2.0 * math.pi * freq * tau2)
            vin = amp * self._source_gain
            linear_peak = vin * abs(transfer)
            rail_limit = min(p["positive"] - 2.0, abs(p["negative"] + 2.0))
            slew_peak = (p["sr"] * 1e6) / (2.0 * math.pi * freq)
            peak_true = min(linear_peak, rail_limit, slew_peak)
            phase_deg = math.degrees(cmath.phase(transfer))
            ordinal = state["measure_count"]
            state["measure_count"] = ordinal + 1
            offset = (
                self._anomaly_sign * self._anomaly_mag
                if self.difficulty in ("L2", "L4") and sparse_fault_schedule(self.seed, TASK_ID, ordinal)
                else 0.0
            )
            dp = quantize_and_check_visibility(peak_true, offset, step=0.001, low=0.0, high=20.0)
            dph = quantize_and_check_visibility(phase_deg, 0.0, step=0.1, low=-180.0, high=180.0)
            acq = self.kernel.acquisition_index
            eid = self._event_id(acq)
            rid_v, rid_ph = f"{eid}:output_fundamental_v", f"{eid}:phase_deg"
            self.tracker.register_event(
                DisplayEvent(
                    episode_id=self.episode_id,
                    event_id=eid,
                    acquisition_index=acq,
                    channels=(
                        DisplayChannel(rid_v, "output_fundamental_v", dp.shown_value, "V", view="scope"),
                        DisplayChannel(rid_ph, "phase_deg", dph.shown_value, "deg", view="scope"),
                    ),
                )
            )
            self.tracker.mark_numeric_delivered(eid)
            self._reading_ids.update((rid_v, rid_ph))
            if offset != 0.0 and dp.visible_change:
                self._anomaly_targets.add((rid_v, "output_fundamental_v"))
            return {
                "event_id": eid,
                "frequency_hz": freq,
                "amplitude_v": amp,
                "input_peak_v": round(vin, 3),
                "output_fundamental_v": round(dp.shown_value, 3),
                "phase_deg": round(dph.shown_value, 1),
                "reading_id": rid_v,
                "phase_reading_id": rid_ph,
            }

        return self._acquisition("measure_sweep", _op, 1.0)

    def step_response(self) -> dict[str, Any]:
        def _op(_state: dict[str, Any]) -> dict[str, Any]:
            p = self._params
            tau = p["gain"] / (2.0 * math.pi * p["ft"])
            return {
                "step_slew_v_per_us": round(min(p["sr"], 2.0 * p["gain"] / tau / 1e6), 3),
                "positive_clip_v": round(min(2.0 * p["gain"], p["positive"] - 2.0), 3),
                "negative_clip_v": round(max(-2.0 * p["gain"], p["negative"] + 2.0), 3),
            }

        return self.kernel.run_action("step_response", _op, is_acquisition=False)

    def replace_module(self, module: str) -> dict[str, Any]:
        mapping = {
            "opamp": ("ft", "sr"),
            "feedback": ("gain", "extra_pole_hz"),
            "supply": ("positive", "negative"),
        }

        def _op(state: dict[str, Any]) -> dict[str, Any]:
            if module not in mapping:
                raise ValueError("module must be opamp, feedback, or supply")
            for k in mapping[module]:
                self._params[k] = self._nominal[k]
            state["replaced"] = [*state["replaced"], module]
            return {"replaced": module}

        return self.kernel.run_action("replace_module", _op, is_acquisition=False)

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
        review = evaluate_observation_review(
            sub.get("observation_review"),
            self._anomaly_targets,
            episode_reading_ids=self._reading_ids,
        )
        ok = sub.get("fault") == self._fault
        return build_result_only_outcome(
            primary_checks={"fault": bool(ok)},
            observation_review_result=review,
            budget_compliant=self.kernel.budget_compliant,
        )
