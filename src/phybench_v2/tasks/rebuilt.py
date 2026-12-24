"""P0 engineering models for the eight pending tasks. No scientific sign-off implied."""
from __future__ import annotations

import inspect
import math

from phybench_v2.core.observation import (
    DeliveryTracker,
    DisplayChannel,
    DisplayEvent,
    build_result_only_outcome,
    evaluate_observation_review,
    is_finite_number,
    quantize_and_check_visibility,
    review_problem,
    sparse_fault_schedule,
)
from phybench_v2.core.state import LabKernel
from phybench_v2.core.streams import build_streams
from phybench_v2.materials.transactions import MaterialLedger
from phybench_v2.registry import MATERIAL_LEDGER_TASKS
from ._native import NativeLab


def bounded(x, lo, hi):
    if not is_finite_number(x) or not lo <= x <= hi:
        raise ValueError("outside apparatus range")
    return float(x)


def reading(fn):
    fn.acquires = True
    return fn


class Apparatus(NativeLab):
    """Actions update a draft. Only a committed acquisition consumes a schedule position."""

    fields = {}
    choices = {}

    def __init__(self, task, seed, difficulty, episode_id):
        self.task_id, self.seed = task, seed
        self._init_identity(episode_id)
        self.streams = build_streams(seed, task, difficulty)
        self.tracker = DeliveryTracker()
        self._reading_ids, self._anomaly_targets = set(), set()
        self._sparse = difficulty in ("L2", "L4")
        self._complex = difficulty in ("L3", "L4")
        self._direction = self.streams.anomaly_rng.choice((-1, 1))
        if task in MATERIAL_LEDGER_TASKS:
            self.ledger = MaterialLedger(episode_id=episode_id)
        state = self._setup(self.streams.base_rng, self.streams.mechanism_rng)
        self.kernel = LabKernel(episode_id=episode_id, task_id=task, initial_state=state)
        self._operations = tuple(
            sorted(
                [n for n in vars(type(self)) if not n.startswith("_") and callable(getattr(self, n))]
                + ["help", "submit"]
            )
        )

    def _help(self):
        return {
            "instructions": self.instructions,
            "fields": {k: v.__name__ for k, v in self.fields.items()},
            "choices": self.choices,
            "review": "observation_review with status and readings. "
            "Use observation.reading_id and quantity for each questioned value.",
            "operations": {
                k: str(inspect.signature(getattr(self, k))).replace("(s, ", "(").replace("(s)", "()")
                for k in self._operations
                if k not in ("help", "submit")
            },
        }

    def _invoke(self, name, args, kwargs):
        if name == "help":
            return self.kernel.run_action("help", lambda s: self._help())
        fn = getattr(self, name)

        def op(state):
            return fn(state, *args, **kwargs)

        if getattr(fn, "acquires", False):
            dt = 0.0
            if name in ("wait", "collect", "measure_fringes", "measure_pressure"):
                try:
                    params = inspect.signature(fn).bind(None, *args, **kwargs)
                    params.apply_defaults()
                    if name == "measure_fringes":
                        dt = bounded(params.arguments["hold_s"], 0, 60)
                    else:
                        dt = bounded(params.arguments["seconds"], 0.05, 60)
                except (TypeError, ValueError):
                    return self._invalid_action(name)
            return self._acquisition(name, op, dt, materials=hasattr(self, "ledger"))
        return self._atomic(lambda: self.kernel.run_action(name, op), materials=hasattr(self, "ledger"))

    def _display(self, *rows):
        i = self.kernel.acquisition_index
        event = self._event_id(i)
        bad = self._sparse and sparse_fault_schedule(self.seed, self.task_id, i)
        channels, output = [], {"event_id": event, "readings": []}
        for key, value, unit, resolution, lo, hi, shift in rows:
            offset = self._direction * shift if bad else 0.0
            # Fraction balances stay in range even for nearly empty receivers.
            # An optically saturated channel, in contrast, must retain its limit.
            if key in {"a_mg", "fraction_a"} and not lo <= value + offset <= hi:
                offset = -offset
            delta = quantize_and_check_visibility(
                value,
                offset,
                step=resolution,
                low=lo,
                high=hi,
                status_fn=(lambda v: "HIGH" if v >= hi else "LOW" if v <= lo else None)
                if key == "absorbance"
                else None,
            )
            rid = event + ":" + key
            channels.append(DisplayChannel(rid, key, delta.shown_value, unit, delta.shown_status))
            self._reading_ids.add(rid)
            if delta.visible_change:
                self._anomaly_targets.add((rid, key))
            output[key] = delta.shown_value
            output["readings"].append(
                dict(reading_id=rid, quantity=key, unit=unit, status=delta.shown_status)
            )
        self.tracker.register_event(DisplayEvent(self.episode_id, event, i, tuple(channels)))
        self.tracker.mark_numeric_delivered(event)
        return output

    def submit_and_grade(self, payload):
        def valid(p, state):
            return (
                set(p) == set(self.fields) | {"observation_review"}
                and review_problem(p.get("observation_review")) is None
                and all(
                    (is_finite_number(p.get(k)) if t is float else type(p.get(k)) is t)
                    for k, t in self.fields.items()
                )
                and all(p[k] in values for k, values in self.choices.items())
            )

        res = self._atomic(lambda: self.kernel.submit(
            payload, valid, finalize=getattr(self, "_deliver", None)
        ), materials=hasattr(self, "ledger"))
        if not res.get("result", {}).get("valid"):
            return {"valid": False, "passed": False}
        review = evaluate_observation_review(
            payload["observation_review"], self._anomaly_targets, episode_reading_ids=self._reading_ids
        )
        return build_result_only_outcome(
            primary_checks=self._checks(self.kernel.snapshot_state(), payload),
            observation_review_result=review,
            budget_compliant=self.kernel.budget_compliant,
        )


class Gravity(Apparatus):
    instructions = (
        "Estimate g and effective damping rate k from independent releases from rest at 0.55 to 2.25 m "
        "in a magnetic braking guide. Positive axis down. Report zero for absent damping. "
        "Timer resolution 0.0001 s."
    )
    fields = {"g_m_s2": float, "k_per_s": float}

    def _setup(self, b, m):
        self.g = b.uniform(9.72, 9.88)
        self.k = m.uniform(0.55, 1.1) if self._complex else 0.0
        return {}

    def _distance(self, t):
        return (
            self.g * (self.k * t + math.expm1(-self.k * t)) / self.k**2
            if self.k
            else 0.5 * self.g * t * t
        )

    @reading
    def release_drop(self, s, height_m):
        height = bounded(height_m, 0.55, 2.25)
        lo, hi = 0.0, 2.0
        for _ in range(48):
            mid = (lo + hi) / 2
            if self._distance(mid) < height:
                lo = mid
            else:
                hi = mid
        return self._display(("time_s", hi, "s", 0.0001, 0, 2, 0.032))

    def _checks(self, s, p):
        return {"g": abs(p["g_m_s2"] - self.g) < 0.04, "drag": abs(p["k_per_s"] - self.k) < 0.03}


class Collision(Apparatus):
    instructions = (
        "Estimate restitution and impulse applied by a rail-mounted voice coil to cart A "
        "at a 10 mm separation gap. Trigger switches a 10 ms rectangular current pulse "
        "in the positive direction. Masses 0.1 to 1 kg, initial velocity A > B, both in "
        "[-2, 2] m/s. Speeds are sampled at pulse end, before any further contact."
    )
    fields = {"restitution": float, "impulse_ns": float}

    def _setup(self, b, m):
        self.e = b.uniform(0.62, 0.95)
        # Ideal impulse approximation. 5 N/A force constant, equal pulse across loads.
        current_a = m.uniform(0.7, 1.5) if self._complex else 0.0
        self.impulse = 5.0 * current_a * 0.010
        return {}

    @reading
    def run_collision(self, s, mass_a_kg, mass_b_kg, velocity_a, velocity_b, trigger=True):
        a, b = bounded(mass_a_kg, 0.1, 1), bounded(mass_b_kg, 0.1, 1)
        u, v = bounded(velocity_a, -2, 2), bounded(velocity_b, -2, 2)
        if u <= v or type(trigger) is not bool:
            raise ValueError("invalid collision")
        j = (1 + self.e) * (u - v) * a * b / (a + b)
        return self._display(
            ("velocity_a", u - j / a + self.impulse * trigger / a, "m/s", 0.001, -6, 6, 0.08),
            ("velocity_b", v + j / b, "m/s", 0.001, -6, 6, 0.0),
        )

    def _checks(self, s, p):
        return {
            "restitution": abs(p["restitution"] - self.e) < 0.01,
            "impulse": abs(p["impulse_ns"] - self.impulse) < 0.003,
        }


class Michelson(Apparatus):
    instructions = (
        "Each trial starts from dry air at 100 kPa absolute and 293.15 K. Rapid compression "
        "raises pressure by pressure_kpa (0 to 100 kPa). A regulator maintains this pressure "
        "for hold_s (0 to 60 s) before the double-pass 632.8 nm fringe count (0.01 fringe). "
        "Refractivity is proportional to density. The initial temperature excess, if present, "
        "is 35% of the isentropic rise (gamma=1.4) and relaxes to ambient with a single "
        "time constant. Report the equilibrium fringe shift at +100 kPa and the thermal "
        "time constant in seconds (zero for isothermal operation)."
    )
    fields = {"linear_fringes": float, "thermal_tau_s": float}

    def _setup(self, base, m):
        # Double pass, nominal dry-air refractivity at the reset state.
        self.a = 2 * base.uniform(0.087, 0.108) * 2.70e-4 / 632.8e-9
        self.tau = m.uniform(2.0, 8.0) if self._complex else 0.0
        return {}

    @reading
    def measure_fringes(self, s, pressure_kpa, hold_s=0.0):
        ratio = 1 + bounded(pressure_kpa, 0, 100) / 100
        excess = 0.35 * (ratio ** (2 / 7) - 1) if self.tau else 0.0
        if self.tau:
            excess *= math.exp(-hold_s / self.tau)
        shift = self.a * (ratio / (1 + excess) - 1)
        return dict(pressure_kpa=pressure_kpa, hold_s=hold_s, **self._display(
            ("fringe_count", shift, "fringe", 0.01, -10.0, 120.0, 0.92)
        ))

    def _checks(self, s, p):
        return {
            "linear": abs(p["linear_fringes"] - self.a) < 0.12,
            "relaxation": (abs(p["thermal_tau_s"] - self.tau) < 0.05
                           and (p["thermal_tau_s"] == 0 if not self.tau else p["thermal_tau_s"] > 0)),
        }


class Ammeter(Apparatus):
    instructions = (
        "Diagnose initial fault and restore both ranges. Disconnect before service. "
        "Ranges low and high are 0.1 and 0.3 A. Reference resistor 1 ohm. "
        "Common movement is 1 mA, 100 ohm, 100 divisions. Inspect for a nonuniform "
        "magnetic gap, zero shift, shunt drift or steady self-heating. Either set current_a "
        "directly or use source_v (0 to 3 V, 9.1 ohm series ballast plus the reference, "
        "current limited to the selected range). The initial range is low."
    )
    fields = {"initial_fault": str}
    choices = {
        "initial_fault": [
            "none",
            "zero",
            "low_drift",
            "high_drift",
            "movement_nonlinearity",
            "low_heating",
            "high_heating",
        ]
    }

    def _setup(self, b, m):
        self.fault = (
            m.choice(self.choices["initial_fault"][4:])
            if self._complex
            else b.choice(self.choices["initial_fault"][:4])
        )
        self.gain = m.uniform(0.008, 0.018)
        return {"fault": self.fault, "connected": False, "locked": False, "serviced": [], "range": "low"}

    def _coil_fraction(self, fault, r, i):
        limit = {"low": 0.1, "high": 0.3}[r]
        shunt = 0.1 / (limit - 0.001)
        if fault == r + "_heating":
            shunt *= 1 + self.gain * (i / limit) ** 2
        if fault == r + "_drift":
            shunt *= 1.08
        return i * shunt / (100 + shunt) / 0.001

    def _deflection(self, fault, r, i):
        u = self._coil_fraction(fault, r, i)
        # Linear hair spring, gap field B(y)/B(0)=1+gain*y. Torque balance y=u*B(y)/B(0).
        y = u / (1 - self.gain * u) if fault == "movement_nonlinearity" else u
        return 100 * y + (4 if fault == "zero" else 0)

    def set_range(self, s, range_name):
        if range_name not in ("low", "high"):
            raise ValueError("invalid range")
        s["range"] = range_name
        return {"range": range_name}

    @reading
    def measure(self, s, range_name=None, current_a=None, *, source_v=None):
        if (current_a is None) == (source_v is None):
            raise ValueError("select a single drive")
        if range_name is None:
            range_name = s["range"]
        limit = {"low": 0.1, "high": 0.3}[range_name]
        if source_v is None:
            i = bounded(current_a, 0, limit)
        else:
            voltage = bounded(source_v, 0, 3)
            lo, hi = 0.0, limit
            for _ in range(48):
                mid = (lo + hi) / 2
                if 10.1 * mid + 0.1 * self._coil_fraction(s["fault"], range_name, mid) < voltage:
                    lo = mid
                else:
                    hi = mid
            i = lo
        s["range"] = range_name
        s["connected"] = True
        return self._display(
            ("deflection_div", self._deflection(s["fault"], range_name, i), "div", 0.01, 0, 110, 3.5),
            ("reference_v", i, "V", 0.00001, 0, 0.4, 0),
        )

    def disconnect_source(self, s):
        s["connected"] = False
        return {"connected": False}

    def _service(self, s, part, clears):
        if s["connected"] or s["locked"] or part in s["serviced"] or len(s["serviced"]) >= 2:
            raise ValueError("service interlock")
        s["serviced"].append(part)
        if s["fault"] in clears:
            s["fault"] = "none"
        return {"serviced": part}

    def replace_movement(self, s):
        return self._service(s, "movement", ["movement_nonlinearity"])

    def adjust_zero(self, s):
        return self._service(s, "zero", ["zero"])

    def replace_shunt(self, s, range_name):
        if range_name not in ("low", "high"):
            raise ValueError("invalid range")
        return self._service(s, range_name, [range_name + "_heating", range_name + "_drift"])

    def start_validation(self, s):
        s["locked"] = True
        return {"locked": True}

    def _checks(self, s, p):
        return {"initial": p["initial_fault"] == self.fault, "restored": s["fault"] == "none"}


class Electrode(Apparatus):
    instructions = (
        "Measure certified buffers from pH 3 to 12 or the unknown sample ('sample') "
        "at 25 C. The sample and reference buffers have sodium activity 0.1. "
        "Matched buffers allow sodium_activity from 0 to 0.1. For a sodium-sensitive glass "
        "electrode c scales with sodium activity. Report c at 0.1. "
        "Estimate zero, slope and effective sodium interference c in "
        "7 + zero + slope*(-log10(10^-pH + c)-7), then recover sample pH."
    )
    fields = {"zero": float, "slope": float, "interference": float, "sample_ph": float}

    def _setup(self, b, m):
        self.zero, self.slope, self.sample = (
            b.uniform(-0.18, 0.18),
            b.uniform(0.93, 1.03),
            b.uniform(5.0, 11.0),
        )
        self.c = m.uniform(1e-11, 5e-11) if self._complex else 0.0
        return {}

    def _response(self, ph, activity=0.1):
        return 7 + self.zero + self.slope * (-math.log10(10 ** (-ph) + self.c * activity / 0.1) - 7)

    @reading
    def measure_ph(self, s, solution="buffer_7", sodium_activity=0.1):
        activity = bounded(sodium_activity, 0, 0.1)
        if solution == "sample":
            if activity != 0.1:
                raise ValueError("fixed sample matrix")
            ph = self.sample
        elif isinstance(solution, str):
            ph = {f"buffer_{i}": i for i in range(3, 13)}[solution]
        else:
            ph = bounded(solution, 3.0, 12.0)
        return self._display(("ph", self._response(ph, activity), "pH", 0.001, 0, 14, 0.23))

    def _checks(self, s, p):
        return {
            "sample": abs(p["sample_ph"] - self.sample) < 0.04,
            "zero": abs(p["zero"] - self.zero) < 0.01,
            "slope": abs(p["slope"] - self.slope) < 0.005,
            "interference": abs(p["interference"] - self.c) < 2e-12 and p["interference"] >= 0,
        }


class Venturi(Apparatus):
    instructions = (
        "Estimate initial pressure coefficient, time constant and fault. Flow q is 0 to 10 L/min. "
        "Reference P=K*q^2 Pa. A leaking impulse line bleeds at a rate proportional to "
        "sensor differential D, with a quadratic inlet pressure drop. In equilibrium "
        "P=D+loss*D^2/(3500 Pa), reading D+zero. The recorder has a first-order lag. "
        "Zero at no flow, replace the line at no flow, collect independently in mL. "
        "Wait or collect for 0.05 to 60 seconds."
    )
    fields = {"initial_fault": str, "k_pa": float, "tau_s": float, "loss": float, "zero_pa": float}
    choices = {"initial_fault": ["none", "offset", "line_loss"]}

    def _setup(self, b, m):
        self.k, self.tau = b.uniform(25, 35), b.uniform(0.7, 2.2)
        self.fault = "line_loss" if self._complex else b.choice(["none", "offset"])
        self.loss = m.uniform(0.12, 0.25) if self._complex else 0.0
        self.zero = b.uniform(45, 95) if self.fault == "offset" else 0.0
        return {
            "loss": self.loss,
            "zero": self.zero,
            "q": 0.0,
            "p": self.zero,
            "locked": False,
            "services": [],
        }

    def set_flow(self, s, flow_l_min):
        s["q"] = bounded(flow_l_min, 0, 10)
        return {"flow_l_min": s["q"]}

    def _evolve(self, s, seconds):
        t = bounded(seconds, 0.05, 60.0)
        p = self.k * s["q"] ** 2
        # Positive root of P = D + loss*D^2/P_ref, stable at zero flow or zero leak.
        target = 2 * p / (1 + math.sqrt(1 + 4 * s["loss"] * p / 3500)) + s["zero"]
        s["p"] = target + (s["p"] - target) * math.exp(-t / self.tau)
        return p

    @reading
    def measure_pressure(self, s, flow_l_min, seconds=5.0):
        self.set_flow(s, flow_l_min)
        return self.wait(s, seconds)

    @reading
    def wait(self, s, seconds):
        p = self._evolve(s, seconds)
        return self._display(
            ("pressure_pa", s["p"], "Pa", 0.1, -200.0, 4000.0, 115.0),
            ("reference_pa", p, "Pa", 0.1, 0, 4000, 0),
        )

    @reading
    def collect(self, s, seconds):
        t = bounded(seconds, 0.05, 60.0)
        self._evolve(s, t)
        return self._display(("volume_ml", s["q"] * 1000 * t / 60, "mL", 0.1, 0, 10100, 12))

    def _repair(self, s, field):
        if s["locked"] or s["q"] or field in s["services"]:
            raise ValueError("interlock")
        s["services"].append(field)
        s[field] = 0.0
        return {"service": field}

    def zero_meter(self, s):
        return self._repair(s, "zero")

    def replace_line(self, s):
        return self._repair(s, "loss")

    def lock_repair(self, s):
        s["locked"] = True
        return {"locked": True}

    def _checks(self, s, p):
        return {
            "initial": self.fault == p["initial_fault"],
            "restored": s["loss"] == s["zero"] == 0,
            "flow": abs(self.k - p["k_pa"]) < 0.1,
            "dynamics": abs(self.tau - p["tau_s"]) < 0.06,
            "transfer": abs(self.loss - p["loss"]) < 0.01 and abs(self.zero - p["zero_pa"]) < 1.0,
        }
