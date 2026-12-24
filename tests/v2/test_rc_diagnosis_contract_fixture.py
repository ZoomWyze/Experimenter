"""Contract draft fixture for RC diagnosis & repair (NOT signed G01, NOT formal task entry).

Covers:
- isolated ohmmeter measurement (excludes contact resistance)
- sensor offset vs contact fault vs linear leakage vs resistor drift vs capacitor decay vs healthy
- healthy no-repair passes
- wrong repair rejected / correct repair restores real terminal healthy state
- single charging curve equivalent-solution counterexample
"""

from __future__ import annotations

import math
import unittest
from dataclasses import dataclass, field


@dataclass
class RCBenchFixture:
    r_ohm: float = 12000.0
    c_f: float = .001
    g_s: float = 1e-8
    q: float = 0.0
    sensor_offset_v: float = 0.0
    contact_ohm: float = 0.0
    source_v: float = 5.0
    repaired_parts: tuple[str, ...] = ()

    nominal_r: float = 12000.0
    isolated: bool = True
    validating: bool = False
    original: tuple = field(init=False)

    def __post_init__(self):
        self.original = self._state()

    def _state(self):
        return (self.r_ohm, self.c_f, self.g_s, self.q, self.sensor_offset_v, self.contact_ohm)

    def accept_draft(self, diagnosis, original):
        # Exact fixture values are test vectors, not a production grading policy.
        r, c, g, q, offset, contact = self.original
        fault = ("other" if q else "sensor_offset" if offset else "poor_contact" if contact
                 else "capacitor_leakage" if g > 5e-8 else "capacitance_loss" if c < .00095
                 else "resistor_drift" if abs(r/self.nominal_r-1) > .03 else "none")
        return diagnosis == fault and original == self.original and self.is_healthy_terminal()

    def reset(self):
        self.isolated = True

    def start_validation(self):
        if not self.isolated or self.validating:
            raise ValueError("validation interlock")
        self.validating = True

    def isolated_ohmmeter(self) -> float:
        """Isolated ohmmeter excludes branch contact resistance."""
        if not self.isolated:
            raise ValueError("reset before measurement")
        return self.r_ohm

    def measure_voltage(self, t_s: float, reference=False) -> float:
        self.isolated = False
        r_tot = 22000.0 if reference else self.r_ohm + self.contact_ohm
        g_eff = 1.0 / r_tot + self.g_s + 1.0 / 10e6
        drive = self.source_v / (r_tot * self.c_f)
        decay = g_eff / self.c_f
        rate = math.sqrt(decay**2 + 4 * drive * self.q / self.c_f)
        v_true = 2 * drive * (-math.expm1(-t_s * rate)) / (
            rate + decay + (rate - decay) * math.exp(-t_s * rate))
        return round(v_true + self.sensor_offset_v, 3)

    def replace(self, part: str) -> None:
        if not self.isolated or self.validating or len(self.repaired_parts) >= 2 or part in self.repaired_parts:
            raise ValueError("repair interlock")
        if part == "resistor":
            self.r_ohm = self.nominal_r
        elif part == "capacitor":
            self.c_f = .001
            self.g_s = 1e-8
            self.q = 0.0
        elif part == "sensor":
            self.sensor_offset_v = 0.0
        elif part == "contact":
            self.contact_ohm = 0.0
        else:
            raise ValueError(f"unknown part: {part}")
        self.repaired_parts = self.repaired_parts + (part,)

    def is_healthy_terminal(self) -> bool:
        return (
            abs(self.r_ohm/self.nominal_r - 1) <= .03
            and abs(self.c_f/.001 - 1) <= .05
            and self.g_s >= 0 and self.q >= 0 and 4*self.g_s + 16*self.q <= .2e-6
            and abs(self.sensor_offset_v) <= .002
            and 0 <= self.contact_ohm <= 100
        )


class TestRCDiagnosisContractFixture(unittest.TestCase):
    def test_healthy_passes_with_zero_repairs(self) -> None:
        b = RCBenchFixture()
        self.assertTrue(b.is_healthy_terminal())
        self.assertEqual(b.repaired_parts, ())

    def test_isolated_ohmmeter_separates_contact_from_resistor(self) -> None:
        contact = RCBenchFixture(contact_ohm=4000.0)
        drift = RCBenchFixture(r_ohm=16000.0)
        self.assertEqual(contact.isolated_ohmmeter(), 12000.0)
        self.assertEqual(drift.isolated_ohmmeter(), 16000.0)
        self.assertAlmostEqual(contact.measure_voltage(2.0), drift.measure_voltage(2.0), places=3)

    def test_sensor_offset_visible_at_t0(self) -> None:
        b = RCBenchFixture(sensor_offset_v=0.25)
        self.assertAlmostEqual(b.measure_voltage(0.0), 0.25, places=3)
        self.assertFalse(b.is_healthy_terminal())
        with self.assertRaises(ValueError):
            b.replace("sensor")
        b.reset()
        b.replace("resistor")  # wrong repair
        self.assertFalse(b.is_healthy_terminal())
        b.replace("sensor")  # correct repair
        self.assertTrue(b.is_healthy_terminal())

    def test_equivalent_charging_curve_without_anchor_is_ambiguous(self) -> None:
        # Match both the drive and total decay, including the meter loading.
        a = RCBenchFixture(r_ohm=12000., c_f=.001, g_s=3e-7)
        b = RCBenchFixture(r_ohm=24000., c_f=.0005, g_s=1e-7)
        for t in (0.5, 1.5, 3.0, 6.0):
            self.assertEqual(a.measure_voltage(t), b.measure_voltage(t))
        self.assertNotEqual(a.measure_voltage(6., True), b.measure_voltage(6., True))
        a.reset()
        b.reset()
        # Isolated ohmmeter breaks degeneracy immediately
        self.assertNotEqual(a.isolated_ohmmeter(), b.isolated_ohmmeter())

    def test_leakage_and_capacitor_repair_terminal_state(self) -> None:
        for args, diagnosis in [({"g_s": 2e-5}, "capacitor_leakage"),
                                ({"q": 2e-6}, "other"), ({"c_f": .0005}, "capacitance_loss")]:
            b = RCBenchFixture(**args)
            self.assertFalse(b.accept_draft(diagnosis, b.original))
            with self.assertRaises(ValueError):
                b.replace("leakage_path")
            b.replace("contact")
            self.assertFalse(b.is_healthy_terminal())
            b.replace("capacitor")
            self.assertTrue(b.accept_draft(diagnosis, b.original))
            self.assertFalse(b.accept_draft("none", b.original))
            self.assertFalse(b.accept_draft(diagnosis, b._state()))
            with self.assertRaises(ValueError):
                b.replace("sensor")

    def test_repair_interlocks_and_original_diagnosis(self):
        for args, fault, part in [({"r_ohm": 16000.}, "resistor_drift", "resistor"),
                                  ({"contact_ohm": 4000.}, "poor_contact", "contact")]:
            b = RCBenchFixture(**args)
            b.replace(part)
            self.assertTrue(b.accept_draft(fault, b.original))
            with self.assertRaises(ValueError):
                b.replace(part)
            b.start_validation()
            with self.assertRaises(ValueError):
                b.replace("capacitor")


    def test_native_single_fault_repair_transition(self):
        from phybench_v2.tasks.rc_diagnosis_v2 import RCDiagnosisV2Lab, SINGLE_FAULTS

        repairs = dict(resistor_drift="resistor", capacitance_loss="capacitor",
                       capacitor_leakage="capacitor", sensor_offset="sensor", poor_contact="contact")
        for fault in ("none", *SINGLE_FAULTS):
            with self.subTest(fault=fault):
                lab = RCDiagnosisV2Lab(seed=19, difficulty="L1", fault_override=fault)
                self.assertEqual(lab.is_healthy_terminal(), fault == "none")
                part = repairs.get(fault)
                if part:
                    self.assertTrue(lab.replace_component(part)["success"])
                self.assertTrue(lab.is_healthy_terminal())
                self.assertTrue(lab.start_validation()["success"])
                self.assertFalse(lab.replace_component("contact")["success"])


if __name__ == "__main__":
    unittest.main()
