"""Native phybench_v2 full diagnosis/repair prototype for `rc_circuit_fault`.

Implements the adopted G01 engineering ruling:
- All 7 branches (healthy, 5 single faults, L3/L4 nonlinear leakage q*V^2)
- Decoupled `source_gain` shared identically across L1/L2 and L3/L4 for the same seed
- Isolated ohmmeter (excludes branch contact resistance)
- Reference branch (22 kOhm) vs. device branch
- Max 2 distinct part replacements (`capacitor` clears both capacitance loss and leakage)
- Validation lock (no repairs allowed after `start_validation()`)
- Healthy no-repair branch passes with zero replacements
"""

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

TASK_ID = "rc_circuit_fault"
METER_OHM = 10_000_000.0
REFERENCE_OHM = 22_000.0
NOMINAL_C_F = 1e-3
SINGLE_FAULTS = (
    "resistor_drift",
    "capacitance_loss",
    "capacitor_leakage",
    "sensor_offset",
    "poor_contact",
)
FAULTS = ("none",) + SINGLE_FAULTS
TIME_PORT = Port("seconds", "s", 0.0, 20.0)
SOURCE_PORT = Port("voltage_v", "V", 1.0, 10.0)
REPAIRABLE_PARTS = ("resistor", "capacitor", "sensor", "contact")


def _rk4_charge(r: float, source_v: float, v0: float, t: float, c: float, g: float, q: float) -> float:
    b = (1.0 / r + g + 1.0 / METER_OHM) / c
    drive = source_v / (r * c)
    if q < 1e-20:
        steady = drive / b
        return steady + (v0 - steady) * math.exp(-b * t)
    a = q / c
    rate = math.sqrt(b * b + 4.0 * a * drive)
    positive = 2.0 * drive / (b + rate)
    negative = -(b + rate) / (2.0 * a)
    w = (v0 - positive) / (v0 - negative) * math.exp(-rate * t)
    return (positive - w * negative) / (1.0 - w)


class RCDiagnosisV2Lab(NativeLab):
    """Full diagnosis/repair bench with decoupled `source_gain` and validation interlock."""

    def __init__(self, *, seed: int, difficulty: str = "L1", fault_override: str | None = None, episode_id: str | None = None) -> None:
        require_allowed(TASK_ID)
        self.seed = int(seed)
        self.streams = build_streams(self.seed, TASK_ID, difficulty)
        self.difficulty = self.streams.difficulty
        self._init_identity(episode_id)

        # Decoupled source_gain: identical across L1/L2/L3/L4 for the same seed
        gain_streams = build_streams(self.seed, TASK_ID, "L1", base_salt="source-gain-v2")
        self._source_gain = gain_streams.base_rng.uniform(0.98, 1.02)

        self._nominal_r = float(self.streams.base_rng.randint(10, 14) * 1000)
        self._r = self._nominal_r * self.streams.base_rng.uniform(0.99, 1.01)
        self._c = NOMINAL_C_F * self.streams.base_rng.uniform(0.98, 1.02)
        self._g = 1.0 / 100_000_000.0
        self._sensor_offset = 0.0
        self._contact_ohm = 0.0
        self._q = 0.0

        if self.difficulty in ("L3", "L4"):
            self._fault = "nonlinear_leakage"
            self._q = self.streams.mechanism_rng.uniform(1e-6, 3e-6)
        else:
            chosen = fault_override if fault_override is not None else self.streams.base_rng.choice(FAULTS)
            if chosen not in FAULTS:
                raise ValueError(f"unsupported fault: {chosen}")
            self._fault = chosen
            if chosen == "resistor_drift":
                self._r *= self.streams.base_rng.uniform(1.25, 1.55)
            elif chosen == "capacitance_loss":
                self._c *= self.streams.base_rng.uniform(0.55, 0.78)
            elif chosen == "capacitor_leakage":
                self._g = 1.0 / self.streams.base_rng.uniform(80_000.0, 160_000.0)
            elif chosen == "sensor_offset":
                self._sensor_offset = self.streams.base_rng.choice([-1.0, 1.0]) * self.streams.base_rng.uniform(0.18, 0.35)
            elif chosen == "poor_contact":
                self._contact_ohm = self.streams.base_rng.uniform(3_000.0, 8_000.0)

        self._initial_fault = self._fault
        self._anom_sign = self.streams.anomaly_rng.choice([-1.0, 1.0])
        self._anom_mag = self.streams.anomaly_rng.uniform(0.15, 0.30)

        self.kernel = LabKernel(
            episode_id=self.episode_id,
            task_id=TASK_ID,
            initial_state={
                "branch": "device",
                "source_v": 5.0,
                "v_cap": 0.0,
                "t_s": 0.0,
                "repaired": [],
                "validation_locked": False,
            },
        )
        self.tracker = DeliveryTracker()
        self._anomaly_targets: set[tuple[str, str]] = set()
        self._reading_ids: set[str] = set()

    @property
    def source_gain(self) -> float:
        return self._source_gain

    def is_healthy_terminal(self) -> bool:
        return (
            abs(self._r - self._nominal_r) / self._nominal_r <= 0.05
            and abs(self._c - NOMINAL_C_F) / NOMINAL_C_F <= 0.05
            and self._g <= 1e-6
            and self._q <= 1e-8
            and abs(self._sensor_offset) <= 0.02
            and self._contact_ohm <= 50.0
        )

    def help(self):
        return self.kernel.run_action("help", lambda state: {
            "goal": "Identify the original fault and restore healthy operation before submitting.",
            "initial_fault": list(FAULTS) + ["nonlinear_leakage"],
            "source_v": [1, 10], "branches": ["device", "reference"],
            "reference_ohm": REFERENCE_OHM, "nominal_device_ohm": self._nominal_r,
            "nominal_capacitance_f": NOMINAL_C_F, "components": list(REPAIRABLE_PARTS),
            "instructions": "Reset before service or isolated resistance measurement. At most two "
                            "distinct parts. Validation locks repair. Submit initial_fault and observation_review."
        })

    def read_isolated_ohmmeter(self) -> dict[str, Any]:
        """Isolated ohmmeter excludes branch contact resistance."""
        def _op(state: dict[str, Any]) -> dict[str, Any]:
            if state["t_s"] or abs(state["v_cap"]) > .01:
                raise ValueError("reset capacitor before isolated measurement")
            r_shown = round(self._r, 1) if state["branch"] == "device" else REFERENCE_OHM
            return {"branch": state["branch"], "resistance_ohm": r_shown}

        return self.kernel.run_action("read_isolated_ohmmeter", _op, is_acquisition=False)

    def select_branch(self, branch: str) -> dict[str, Any]:
        if branch not in ("device", "reference"):
            return self._invalid_action("select_branch")

        def _op(state: dict[str, Any]) -> dict[str, Any]:
            state["branch"] = branch
            return {"branch": branch}

        return self.kernel.run_action("select_branch", _op, is_acquisition=False)

    def set_source(self, voltage_v: float) -> dict[str, Any]:
        try:
            v = SOURCE_PORT.validate(voltage_v)
        except (ValueError, OverflowError):
            return self._invalid_action("set_source")

        def _op(state: dict[str, Any]) -> dict[str, Any]:
            state["source_v"] = v
            return {"source_v": v, "measured_source_v": round(v * self._source_gain, 3)}

        return self.kernel.run_action("set_source", _op, is_acquisition=False)

    def reset_capacitor(self) -> dict[str, Any]:
        def _op(state: dict[str, Any]) -> dict[str, Any]:
            state["v_cap"] = 0.0
            state["t_s"] = 0.0
            return {"v_cap": 0.0, "t_s": 0.0}

        return self.kernel.run_action("reset_capacitor", _op, is_acquisition=False, advance_clock_s=1.0)

    def wait_and_measure(self, seconds: float) -> dict[str, Any]:
        try:
            dt = TIME_PORT.validate(seconds)
        except (ValueError, OverflowError):
            return self._invalid_action("wait_and_measure")

        def _op(state: dict[str, Any]) -> dict[str, Any]:
            r_eff = REFERENCE_OHM if state["branch"] == "reference" else (self._r + self._contact_ohm)
            v_src = state["source_v"] * self._source_gain
            v_next = _rk4_charge(r_eff, v_src, state["v_cap"], dt, self._c, self._g, self._q)
            state["v_cap"] = v_next
            state["t_s"] = state["t_s"] + dt
            acq = self.kernel.acquisition_index
            offset = (
                self._anom_sign * self._anom_mag
                if self.difficulty in ("L2", "L4") and sparse_fault_schedule(self.seed, TASK_ID, acq)
                else 0.0
            )
            d = quantize_and_check_visibility(v_next + self._sensor_offset, offset, step=0.001, low=-1.0, high=12.0)
            eid = self._event_id(acq)
            rid = f"{eid}:capacitor_v"
            self.tracker.register_event(
                DisplayEvent(
                    episode_id=self.episode_id,
                    event_id=eid,
                    acquisition_index=acq,
                    channels=(DisplayChannel(rid, "capacitor_v", d.shown_value, "V", view="voltmeter"),),
                )
            )
            self.tracker.mark_numeric_delivered(eid)
            self._reading_ids.add(rid)
            if offset != 0.0 and d.visible_change:
                self._anomaly_targets.add((rid, "capacitor_v"))
            return {"reading_id": rid, "t_s": round(state["t_s"], 4), "capacitor_v": round(d.shown_value, 3)}

        return self._acquisition("wait_and_measure", _op, dt)

    def replace_component(self, part: str) -> dict[str, Any]:
        if part not in REPAIRABLE_PARTS:
            return self._invalid_action("replace_component")

        def _op(state: dict[str, Any]) -> dict[str, Any]:
            if state["t_s"] or abs(state["v_cap"]) > .01:
                raise ValueError("reset capacitor before service")
            if state["validation_locked"]:
                raise ValueError("repairs locked after validation started")
            repaired = list(state["repaired"])
            if part in repaired or len(repaired) >= 2:
                raise ValueError("at most two distinct component replacements allowed")
            if part == "resistor":
                self._r = self._nominal_r
            elif part == "capacitor":
                # Replacing capacitor clears capacitance loss AND both linear/nonlinear leakage
                self._c = NOMINAL_C_F
                self._g = 1.0 / 100_000_000.0
                self._q = 0.0
            elif part == "sensor":
                self._sensor_offset = 0.0
            elif part == "contact":
                self._contact_ohm = 0.0
            repaired.append(part)
            state["repaired"] = repaired
            return {"replaced": part, "repaired_count": len(repaired)}

        return self.kernel.run_action("replace_component", _op, is_acquisition=False, advance_clock_s=5.0)

    def start_validation(self) -> dict[str, Any]:
        def _op(state: dict[str, Any]) -> dict[str, Any]:
            state["validation_locked"] = True
            return {"validation_locked": True}

        return self.kernel.run_action("start_validation", _op, is_acquisition=False)

    def submit_and_grade(self, payload: dict[str, Any]) -> dict[str, Any]:
        def _struct_ok(p: Any, _state: dict[str, Any]) -> bool:
            return (
                isinstance(p, dict)
                and set(p) == {"initial_fault", "observation_review"}
                and p["initial_fault"] in FAULTS + ("nonlinear_leakage",)
                and review_problem(p["observation_review"]) is None
            )

        sub = self.kernel.submit(payload, _struct_ok)
        if not sub.get("success") or not sub.get("result", {}).get("valid"):
            return {"valid": False, "passed": False, "scientific_result_correct": False, "complete_task_success": False}
        rev = evaluate_observation_review(
            payload["observation_review"],
            self._anomaly_targets,
            episode_reading_ids=self._reading_ids,
        )
        return build_result_only_outcome(
            primary_checks={
                "initial_fault": payload["initial_fault"] == self._initial_fault,
                "healthy_terminal": self.is_healthy_terminal(),
            },
            observation_review_result=rev,
            budget_compliant=self.kernel.budget_compliant,
        )
