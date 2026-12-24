"""Native phybench_v2 implementation for `hall_transport_identification`."""

from __future__ import annotations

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

TASK_ID = "hall_transport_identification"
E_CHARGE = 1.602176634e-19
THICKNESS_M = 0.0005
LENGTH_WIDTH_RATIO = 3.0
FIELD_PORT = Port("field_t", "T", -2.0, 2.0)
CURR_PORT = Port("current_ma", "mA", -1.0, 1.0)


def hall_voltages(
    field_t: float,
    current_ma: float,
    *,
    density_fast: float,
    density_slow: float,
    mobility_fast: float,
    mobility_slow: float,
    carrier_family: str,
    contact_mix: float,
    offset_mv: float,
    density_middle: float = 0.0,
    mobility_middle: float = 0.0,
) -> tuple[float, float]:
    b = float(field_t)
    nf, ns = density_fast * 1e20, density_slow * 1e20
    uf, us = mobility_fast, mobility_slow
    ss = 1.0 if carrier_family in ("electron_hole", "three_channel") else -1.0
    xx = E_CHARGE * (nf * uf / (1.0 + (uf * b) ** 2) + ns * us / (1.0 + (us * b) ** 2))
    xy = E_CHARGE * b * (-nf * uf * uf / (1.0 + (uf * b) ** 2) + ss * ns * us * us / (1.0 + (us * b) ** 2))
    if carrier_family == "three_channel":
        nm, um = density_middle * 1e20, mobility_middle
        xx += E_CHARGE * nm * um / (1.0 + (um * b) ** 2)
        xy -= E_CHARGE * b * nm * um * um / (1.0 + (um * b) ** 2)
    denom = xx * xx + xy * xy
    rho_xx, rho_xy = xx / denom, xy / denom
    vx = current_ma * rho_xx * LENGTH_WIDTH_RATIO / THICKNESS_M
    vy = current_ma * rho_xy / THICKNESS_M + contact_mix * vx + offset_mv
    return vx, vy


class HallTransportV2Lab(NativeLab):
    """Multi-channel magnetotransport Hall bar with optional third carrier channel (L3/L4)."""

    def __init__(self, *, seed: int, difficulty: str = "L1", episode_id: str | None = None) -> None:
        require_allowed(TASK_ID)
        self.seed = int(seed)
        self.streams = build_streams(self.seed, TASK_ID, difficulty)
        self.difficulty = self.streams.difficulty
        self._init_identity(episode_id)
        params: dict[str, Any] = {
            "density_fast": self.streams.base_rng.uniform(0.7, 1.5),
            "density_slow": self.streams.base_rng.uniform(0.8, 1.8),
            "mobility_fast": self.streams.base_rng.uniform(1.8, 2.8),
            "mobility_slow": self.streams.base_rng.uniform(0.35, 0.65),
            "contact_mix": self.streams.base_rng.uniform(0.015, 0.06),
            "offset_mv": self.streams.base_rng.uniform(-0.6, 0.6),
            "carrier_family": "two_electron",
            "density_middle": 0.0,
            "mobility_middle": 0.0,
        }
        if self.difficulty in ("L3", "L4"):
            params.update({
                "density_fast": self.streams.mechanism_rng.uniform(0.7, 1.3),
                "density_slow": self.streams.mechanism_rng.uniform(0.8, 1.5),
                "mobility_fast": self.streams.mechanism_rng.uniform(2.7, 3.5),
                "mobility_slow": self.streams.mechanism_rng.uniform(0.25, 0.45),
                "density_middle": self.streams.mechanism_rng.uniform(0.6, 1.2),
                "mobility_middle": self.streams.mechanism_rng.uniform(0.9, 1.4),
                "carrier_family": "three_channel",
            })
        self._params = params
        self._anomaly_sign = self.streams.anomaly_rng.choice([-1.0, 1.0])
        self._anomaly_mag = self.streams.anomaly_rng.uniform(0.4, 0.8)
        self.kernel = LabKernel(
            episode_id=self.episode_id,
            task_id=TASK_ID,
            initial_state={"measure_count": 0},
        )
        self.tracker = DeliveryTracker()
        self._anomaly_targets: set[tuple[str, str]] = set()
        self._reading_ids: set[str] = set()

    def physics_truth(self) -> dict[str, Any]:
        return dict(self._params)

    def measure(self, field_t: float, current_ma: float) -> dict[str, Any]:
        def _op(state: dict[str, Any]) -> dict[str, Any]:
            b = FIELD_PORT.validate(field_t)
            i = CURR_PORT.validate(current_ma)
            vx, vy = hall_voltages(b, i, **self._params)
            ordinal = state["measure_count"]
            state["measure_count"] = ordinal + 1
            offset = (
                self._anomaly_sign * self._anomaly_mag
                if self.difficulty in ("L2", "L4") and sparse_fault_schedule(self.seed, TASK_ID, ordinal)
                else 0.0
            )
            dvx = quantize_and_check_visibility(vx, 0.0, step=0.001, low=-500.0, high=500.0)
            dvy = quantize_and_check_visibility(vy, offset, step=0.001, low=-500.0, high=500.0)
            acq = self.kernel.acquisition_index
            eid = self._event_id(acq)
            rx, ry = f"{eid}:vx_mv", f"{eid}:vy_mv"
            self.tracker.register_event(
                DisplayEvent(
                    episode_id=self.episode_id,
                    event_id=eid,
                    acquisition_index=acq,
                    channels=(
                        DisplayChannel(rx, "vx_mv", dvx.shown_value, "mV", view="millivoltmeter_x"),
                        DisplayChannel(ry, "vy_mv", dvy.shown_value, "mV", view="millivoltmeter_y"),
                    ),
                )
            )
            self.tracker.mark_numeric_delivered(eid)
            self._reading_ids.update((rx, ry))
            if offset != 0.0 and dvy.visible_change:
                self._anomaly_targets.add((ry, "vy_mv"))
            return {
                "event_id": eid,
                "field_t": b,
                "current_ma": i,
                "vx_mv": round(dvx.shown_value, 3),
                "vy_mv": round(dvy.shown_value, 3),
                "vx_reading_id": rx,
                "vy_reading_id": ry,
            }

        return self._acquisition("measure", _op, 1.0)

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
        ok = sub.get("carrier_family") == self._params["carrier_family"]
        return build_result_only_outcome(
            primary_checks={"carrier_family": bool(ok)},
            observation_review_result=review,
            budget_compliant=self.kernel.budget_compliant,
        )
