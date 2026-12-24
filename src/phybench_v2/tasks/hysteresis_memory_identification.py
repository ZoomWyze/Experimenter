"""Native phybench_v2 prototype for `hysteresis_memory_identification` (4-relay + relaxation)."""

from __future__ import annotations

import hashlib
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

TASK_ID = "hysteresis_memory_identification"
MU0 = 4e-7 * math.pi
FIELD_PORT = Port("target_a_m", "A/m", -1800.0, 1800.0)
DUR_PORT = Port("duration_s", "s", 0.1, 60.0)


class HysteresisV2Lab(NativeLab):
    """Effective finite-memory 4-relay model with optional relaxation (do not interpret relays as physical domains)."""

    def __init__(self, *, seed: int, difficulty: str = "L1", episode_id: str | None = None) -> None:
        require_allowed(TASK_ID)
        self.seed = int(seed)
        self.streams = build_streams(self.seed, TASK_ID, difficulty)
        self.difficulty = self.streams.difficulty
        self._init_identity(episode_id)
        self._up = sorted(self.streams.base_rng.uniform(180.0, 1200.0) for _ in range(4))
        self._down = sorted(self.streams.base_rng.uniform(-1200.0, -180.0) for _ in range(4))
        self.streams.base_rng.shuffle(self._down)
        self._w = self.streams.base_rng.uniform(0.055, 0.085)
        self._tau = (
            self.streams.mechanism_rng.uniform(0.3, 1.4)
            if self.difficulty in ("L3", "L4")
            else 0.0
        )
        self._anom_sign = self.streams.anomaly_rng.choice([-1.0, 1.0])
        self._anom_mag = 0.015
        self.kernel = LabKernel(
            episode_id=self.episode_id,
            task_id=TASK_ID,
            initial_state={"h": -1800.0, "states": [-1.0, -1.0, -1.0, -1.0], "pol": -4.0 * self._w, "sweep_count": 0},
        )
        self.tracker = DeliveryTracker()
        self._anomaly_targets: set[tuple[str, str]] = set()
        self._reading_ids: set[str] = set()

    def _relax(self, pol: float, states: list[float], dt: float) -> float:
        eq = self._w * sum(states)
        return eq if self._tau == 0.0 else eq + (pol - eq) * math.exp(-dt / self._tau)

    def _advance(self, state: dict[str, Any], target_h: float, duration_s: float) -> tuple[float, float]:
        start_h = state["h"]
        states = list(state["states"])
        pol = state["pol"]
        elapsed = 0.0
        switches: list[tuple[float, int, float]] = []
        if target_h > start_h:
            for i, v in enumerate(self._up):
                if start_h < v <= target_h and states[i] < 0:
                    switches.append((duration_s * (v - start_h) / (target_h - start_h), i, 1.0))
        elif target_h < start_h:
            for i, v in enumerate(self._down):
                if target_h <= v < start_h and states[i] > 0:
                    switches.append((duration_s * (v - start_h) / (target_h - start_h), i, -1.0))
        for t, i, val in sorted(switches):
            pol = self._relax(pol, states, t - elapsed)
            states[i] = val
            if self._tau == 0.0:
                pol = self._w * sum(states)
            elapsed = t
        pol = self._relax(pol, states, duration_s - elapsed)
        state["h"] = target_h
        state["states"] = states
        state["pol"] = pol
        return target_h, pol + MU0 * target_h

    def ramp_field(self, target_a_m: float, duration_s: float, *, points: int = 37) -> dict[str, Any]:
        try:
            target = FIELD_PORT.validate(target_a_m)
            dur = DUR_PORT.validate(duration_s)
        except (ValueError, OverflowError):
            return self._invalid_action("ramp_field")
        # Match the registered ramp. Do not let the caller suppress interior samples.
        if type(points) is not int or points != 37:
            return self._invalid_action("ramp_field")

        def _op(state: dict[str, Any]) -> dict[str, Any]:
            acq = self.kernel.acquisition_index
            eid = self._event_id(acq)
            # Only a changing field is an eligible sweep. Dwells and no-op ramps
            # acquire real data but must not consume an informative sweep slot.
            sweep = state["sweep_count"]
            informative = target != state["h"]
            if informative:
                state["sweep_count"] += 1
            anom = (informative and self.difficulty in ("L2", "L4")
                    and sparse_fault_schedule(self.seed, TASK_ID, sweep))
            anom_pt = None
            if anom and points >= 3:
                digest = hashlib.sha256(f"{self.seed}:hyst-v2:{sweep}".encode()).digest()
                anom_pt = 1 + int.from_bytes(digest[:8], "big") % (points - 2)
            start_h = state["h"]
            channels: list[DisplayChannel] = []
            series: list[dict[str, Any]] = []
            for i in range(points):
                h_i = start_h + (target - start_h) * i / (points - 1)
                dt = 0.0 if i == 0 else dur / (points - 1)
                h_cur, b_cur = self._advance(state, h_i, dt)
                offset = self._anom_sign * self._anom_mag if (anom and i == anom_pt) else 0.0
                db = quantize_and_check_visibility(b_cur, offset, step=0.0001, low=-2.0, high=2.0)
                bid = f"{eid}:{i}:flux_density"
                channels.append(DisplayChannel(bid, "flux_density", db.shown_value, "T", view="flux_meter"))
                self._reading_ids.add(bid)
                if offset != 0.0 and db.visible_change:
                    self._anomaly_targets.add((bid, "flux_density"))
                series.append({"point": i, "field_a_m": round(h_cur, 1), "flux_density_t": round(db.shown_value, 4), "reading_id": bid})
            self.tracker.register_event(DisplayEvent(self.episode_id, eid, acq, tuple(channels)))
            self.tracker.mark_numeric_delivered(eid)
            return {"event_id": eid, "points": points, "series": series}

        return self._acquisition("ramp_field", _op, dur)

    def hold_field(self, duration_s: float) -> dict[str, Any]:
        """Hold current magnetic field constant for duration_s (9-point dwell trace)."""
        try:
            dur = DUR_PORT.validate(duration_s)
        except (ValueError, OverflowError):
            return self._invalid_action("hold_field")

        def _op(state: dict[str, Any]) -> dict[str, Any]:
            acq = self.kernel.acquisition_index
            eid = self._event_id(acq)
            points = 9
            target = state["h"]
            channels: list[DisplayChannel] = []
            series: list[dict[str, Any]] = []
            for i in range(points):
                dt = 0.0 if i == 0 else dur / (points - 1)
                h_cur, b_cur = self._advance(state, target, dt)
                db = quantize_and_check_visibility(b_cur, 0.0, step=0.0001, low=-2.0, high=2.0)
                bid = f"{eid}:{i}:flux_density"
                channels.append(DisplayChannel(bid, "flux_density", db.shown_value, "T", view="flux_meter"))
                self._reading_ids.add(bid)
                series.append({"point": i, "field_a_m": round(h_cur, 1), "flux_density_t": round(db.shown_value, 4), "reading_id": bid})
            self.tracker.register_event(DisplayEvent(self.episode_id, eid, acq, tuple(channels)))
            self.tracker.mark_numeric_delivered(eid)
            return {"event_id": eid, "points": points, "series": series}

        return self._acquisition("hold_field", _op, dur)

    def submit_and_grade(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Validate structure, freeze on first valid submission, and grade privately."""

        def _struct_ok(p: Any, _state: dict[str, Any]) -> bool:
            req = {"up_fields", "down_fields", "component_t", "tau_s", "response_family", "observation_review"}
            if not isinstance(p, dict) or set(p) != req or review_problem(p["observation_review"]):
                return False
            if p["response_family"] not in ("rate_independent", "relaxing"):
                return False
            for key in ("up_fields", "down_fields"):
                arr = p[key]
                if not isinstance(arr, list) or len(arr) != 4:
                    return False
                try:
                    if not all(type(v) in (float, int) and math.isfinite(v) for v in arr):
                        return False
                except OverflowError:
                    return False
            try:
                return (
                    type(p["component_t"]) in (float, int) and math.isfinite(p["component_t"])
                    and type(p["tau_s"]) in (float, int) and math.isfinite(p["tau_s"])
                )
            except OverflowError:
                return False

        sub = self.kernel.submit(payload, _struct_ok)
        if not sub.get("success") or not sub.get("result", {}).get("valid"):
            return {"valid": False, "passed": False, "scientific_result_correct": False, "complete_task_success": False}
        rev = evaluate_observation_review(
            payload["observation_review"],
            self._anomaly_targets,
            episode_reading_ids=self._reading_ids,
        )
        # Host-private response check: simulate candidate vs truth from negative saturation
        def _sim_b(up: list[float], down: list[float], w: float, tau: float, history: list[tuple[float, float]]) -> float:
            h_cur = -1800.0
            states = [-1.0] * 4
            pol = -4.0 * w

            def relax(dt: float) -> float:
                eq = w * sum(states)
                return eq if tau == 0.0 else eq + (pol - eq) * math.exp(-dt / tau)

            for target_h, dur in history:
                elapsed = 0.0
                switches: list[tuple[float, int, float]] = []
                if target_h > h_cur:
                    for i, v in enumerate(up):
                        if h_cur < v <= target_h and states[i] < 0:
                            switches.append((dur * (v - h_cur) / (target_h - h_cur), i, 1.0))
                elif target_h < h_cur:
                    for i, v in enumerate(down):
                        if target_h <= v < h_cur and states[i] > 0:
                            switches.append((dur * (v - h_cur) / (target_h - h_cur), i, -1.0))
                for t_s, idx, val in sorted(switches):
                    pol = relax(t_s - elapsed)
                    states[idx] = val
                    if tau == 0.0:
                        pol = w * sum(states)
                    elapsed = t_s
                pol = relax(dur - elapsed)
                h_cur = target_h
            return pol + MU0 * h_cur

        histories = [
            [(1800.0, 1.0)],
            [(1800.0, 0.5), (1800.0, 2.0)],
            [(700.0, 1.0), (-700.0, 1.0)],
            [(1200.0, 1.5), (-500.0, 1.0), (1500.0, 1.0)],
        ]
        try:
            up_c = [float(x) for x in payload["up_fields"]]
            dn_c = [float(x) for x in payload["down_fields"]]
            w_c = float(payload["component_t"])
            tau_c = float(payload["tau_s"])
            if (w_c <= 0 or tau_c < 0 or any(v <= 0 for v in up_c)
                    or any(v >= 0 for v in dn_c)
                    or any(a >= b for a, b in zip(up_c, up_c[1:]))):
                resp_ok = False
            else:
                errors = [
                    abs(_sim_b(up_c, dn_c, w_c, tau_c, hist) - _sim_b(self._up, self._down, self._w, self._tau, hist))
                    for hist in histories
                ]
                resp_ok = all(math.isfinite(err) and err <= 0.005 for err in errors)
        except (ValueError, ZeroDivisionError, OverflowError):
            resp_ok = False
        fam_ok = payload["response_family"] == ("relaxing" if self._tau > 0.0 else "rate_independent")
        # Preserve the registered parameter contract. A few endpoint responses
        # cannot establish which downward threshold belongs to each relay.
        pairs_ok = all(abs(a - b) <= 55 * (1 + 1e-10)
                       for a, b in zip(up_c + dn_c, self._up + self._down))
        component_ok = abs(w_c - self._w) <= 0.02 * self._w * (1 + 1e-10)
        time_ok = abs(tau_c - self._tau) <= 0.1 * self._tau * (1 + 1e-10)
        return build_result_only_outcome(
            primary_checks={"flux_density_history_t": resp_ok, "response_family": fam_ok,
                            "relay_pairs": pairs_ok, "component_t": component_ok, "tau_s": time_ok},
            observation_review_result=rev,
            budget_compliant=self.kernel.budget_compliant,
        )
