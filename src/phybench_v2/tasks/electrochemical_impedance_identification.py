"""Native phybench_v2 implementation for `electrochemical_impedance_identification`."""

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

TASK_ID = "electrochemical_impedance_identification"
FREQ_PORT = Port("frequency_hz", "Hz", 0.01, 10000.0)
STD_OHM = 100.0
OHM_STEP, OHM_LOW, OHM_HIGH = 0.1, -5000.0, 5000.0


def randles_impedance(
    frequency_hz: float, rs: float, rct: float, capacitance_uf: float, sigma: float, tau: float = 0.0
) -> complex:
    w = 2.0 * math.pi * float(frequency_hz)
    zw = sigma * complex(1.0, -1.0) / math.sqrt(w)
    if tau > 0.0:
        arg = cmath.sqrt(complex(0.0, w * tau))
        zw = zw * cmath.tanh(complex(min(arg.real, 20.0), arg.imag))
    return rs + 1.0 / (complex(0.0, w * capacitance_uf * 1e-6) + 1.0 / (rct + zw))


class ElectrochemicalImpedanceV2Lab(NativeLab):
    """Planar-electrode small-signal impedance with optional finite Warburg diffusion (L3/L4)."""

    def __init__(self, *, seed: int, difficulty: str = "L1", episode_id: str | None = None) -> None:
        require_allowed(TASK_ID)
        self.seed = int(seed)
        self.streams = build_streams(self.seed, TASK_ID, difficulty)
        self.difficulty = self.streams.difficulty
        self._init_identity(episode_id)
        self._rs = self.streams.base_rng.uniform(12.0, 35.0)
        self._rct = self.streams.base_rng.uniform(130.0, 350.0)
        self._c_uf = self.streams.base_rng.uniform(25.0, 90.0)
        self._sigma = self.streams.base_rng.uniform(70.0, 160.0)
        self._tau = (
            self.streams.mechanism_rng.uniform(0.6, 4.0)
            if self.difficulty in ("L3", "L4")
            else 0.0
        )
        self._anomaly_sign = self.streams.anomaly_rng.choice([-1.0, 1.0])
        self._anomaly_mag = self.streams.anomaly_rng.uniform(12.0, 22.0)
        self.kernel = LabKernel(
            episode_id=self.episode_id,
            task_id=TASK_ID,
            initial_state={"connected": "cell", "acquire_count": 0},
        )
        self.tracker = DeliveryTracker()
        self._anomaly_targets: set[tuple[str, str]] = set()
        self._reading_ids: set[str] = set()

    def physics_truth(self) -> dict[str, Any]:
        return {
            "rs": self._rs,
            "rct": self._rct,
            "capacitance_uf": self._c_uf,
            "sigma": self._sigma,
            "tau": self._tau,
            "model_class": "finite_transmissive" if self._tau > 0.0 else "semi_infinite",
        }

    def connect_standard(self) -> dict[str, Any]:
        return self.kernel.run_action(
            "connect_standard",
            lambda state: (state.__setitem__("connected", "standard_100_ohm") or {"connected": "standard_100_ohm"}),
            is_acquisition=False,
        )

    def connect_cell(self) -> dict[str, Any]:
        return self.kernel.run_action(
            "connect_cell",
            lambda state: (state.__setitem__("connected", "cell") or {"connected": "cell"}),
            is_acquisition=False,
        )

    def acquire(self, frequency_hz: float) -> dict[str, Any]:
        def _op(state: dict[str, Any]) -> dict[str, Any]:
            freq = FREQ_PORT.validate(frequency_hz)
            if state["connected"] == "standard_100_ohm":
                z = complex(STD_OHM, 0.0)
                offset = 0.0
            else:
                ordinal = state["acquire_count"]
                state["acquire_count"] = ordinal + 1
                z = randles_impedance(freq, self._rs, self._rct, self._c_uf, self._sigma, self._tau)
                offset = (
                    self._anomaly_sign * self._anomaly_mag
                    if self.difficulty in ("L2", "L4") and sparse_fault_schedule(self.seed, TASK_ID, ordinal)
                    else 0.0
                )
            d_re = quantize_and_check_visibility(z.real, offset, step=OHM_STEP, low=OHM_LOW, high=OHM_HIGH)
            d_im = quantize_and_check_visibility(z.imag, 0.0, step=OHM_STEP, low=OHM_LOW, high=OHM_HIGH)
            acq = self.kernel.acquisition_index
            eid = self._event_id(acq)
            rid_re, rid_im = f"{eid}:z_real_ohm", f"{eid}:z_imag_ohm"
            self.tracker.register_event(
                DisplayEvent(
                    episode_id=self.episode_id,
                    event_id=eid,
                    acquisition_index=acq,
                    channels=(
                        DisplayChannel(rid_re, "z_real_ohm", d_re.shown_value, "ohm", view="impedance_meter"),
                        DisplayChannel(rid_im, "z_imag_ohm", d_im.shown_value, "ohm", view="impedance_meter"),
                    ),
                )
            )
            self.tracker.mark_numeric_delivered(eid)
            self._reading_ids.update((rid_re, rid_im))
            if offset != 0.0 and d_re.visible_change:
                self._anomaly_targets.add((rid_re, "z_real_ohm"))
            return {
                "event_id": eid,
                "connected": state["connected"],
                "frequency_hz": freq,
                "z_real_ohm": round(d_re.shown_value, 1),
                "z_imag_ohm": round(d_im.shown_value, 1),
                "z_real_reading_id": rid_re,
                "z_imag_reading_id": rid_im,
            }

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
        review = evaluate_observation_review(
            sub.get("observation_review"),
            self._anomaly_targets,
            episode_reading_ids=self._reading_ids,
        )
        ok = all(
            isinstance(sub.get(k), (int, float)) and not isinstance(sub.get(k), bool) and math.isfinite(float(sub[k]))
            for k in ("rs", "rct", "capacitance_uf", "sigma")
        )
        if ok:
            ok = (
                abs(float(sub["rs"]) - self._rs) <= max(2.0, 0.08 * self._rs)
                and abs(float(sub["rct"]) - self._rct) <= 0.08 * self._rct
                and abs(float(sub["capacitance_uf"]) - self._c_uf) <= 0.10 * self._c_uf
                and abs(float(sub["sigma"]) - self._sigma) <= 0.10 * self._sigma
                and (self._tau == 0.0 or abs(float(sub.get("tau", 0.0)) - self._tau) <= max(0.3, 0.20 * self._tau))
            )
        return build_result_only_outcome(
            primary_checks={"impedance_fit": bool(ok)},
            observation_review_result=review,
            budget_compliant=self.kernel.budget_compliant,
        )
