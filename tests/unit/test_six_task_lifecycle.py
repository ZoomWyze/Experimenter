"""Public experiment lifecycle and evidence isolation for the six continuation tasks."""
import importlib
import json
from pathlib import Path
import tempfile
import unittest

import numpy as np

from phybench.robot_free.isolation import public_tools


TASKS = (
    "powder_lattice_identification", "competitive_adsorption_identification",
    "hall_transport_identification", "resistivity_interface_identification",
    "membrane_transport_identification", "enzyme_fractionation_prep",
)


def scientific_state(lab):
    # Audit records/call counts may change on a rejected call; physical state may not.
    def encode(value):
        if isinstance(value, set):
            return sorted(value)
        if isinstance(value, np.ndarray):
            return value.tolist()
        if isinstance(value, Path):
            return str(value)
        return vars(value)
    return json.dumps({k: v for k, v in vars(lab).items()
                       if k not in {"_sequence", "_transcript", "_model"}},
                      default=encode, sort_keys=True, allow_nan=False)


class SixTaskLifecycleTests(unittest.TestCase):
    def labs(self):
        for task in TASKS:
            api = importlib.import_module(f"phybench.tasks.{task}.robot_free")
            for level in ("L1", "L2", "L3"):
                for visual in (False, True):
                    with tempfile.TemporaryDirectory() as directory:
                        factory = api.create_visual_lab if visual else api.create_lab
                        yield task, level, visual, factory(seed=7, difficulty=level, output_dir=directory)

    def acquire(self, task, lab):
        self.assertTrue(lab.state_hypothesis("Independent measurements test this explanation.")["success"])
        if task == "competitive_adsorption_identification":
            self.assertTrue(lab.replace_cartridge()["success"])
            result = lab.acquire(6.)
        elif task == "membrane_transport_identification":
            self.assertTrue(lab.install_coupon()["success"])
            self.assertTrue(lab.load_feed(0.)["success"])
            result = lab.acquire(.5)
        elif task == "enzyme_fractionation_prep":
            sample = lab.take_sample("feed")["observation"]["sample_id"]
            result = lab.assay(sample)
        else:
            result = lab.acquire()
        self.assertTrue(result["success"], result)
        return result

    def test_observing_and_tool_discovery_do_not_create_evidence(self):
        for task, level, visual, lab in self.labs():
            with self.subTest(task=task, level=level, visual=visual):
                result = self.acquire(task, lab)
                self.assertTrue(lab.reference_readings())
                before = scientific_state(lab)
                calls, transcript = lab._calls, list(lab.transcript)
                tools = public_tools(lab)
                self.assertEqual(lab._calls, calls)
                self.assertEqual(lab.transcript, transcript)
                self.assertTrue({"truth", "scene_state", "reference_readings", "public_setup"}.isdisjoint(tools))
                for _ in range(2):
                    self.assertTrue(lab.observe(lab.views[0])["success"])
                    read = lab.read_instruments()
                    self.assertEqual(read["success"], not visual)
                self.assertEqual(scientific_state(lab), before)
                if visual:
                    self.assertTrue(all("value" not in row for row in result["observation"]["readings"]))

    def test_invalid_controls_and_malformed_submissions_are_atomic(self):
        for task, level, visual, lab in self.labs():
            with self.subTest(task=task, level=level, visual=visual):
                self.acquire(task, lab)
                if task in ('hall_transport_identification','competitive_adsorption_identification','membrane_transport_identification'):lab.reference_readings()
                if task=='membrane_transport_identification':
                    self.assertTrue(lab.commit_prediction('stationary',[2.,.3,20.,0.,0.],[1.,.1,1.,.1])['success'])
                before, calls = scientific_state(lab), lab._calls
                if task == "powder_lattice_identification":
                    invalid = lab.set_scan(30., 70., "fine")
                elif task == "competitive_adsorption_identification":
                    invalid = lab.set_feed(.7, float("nan"))
                elif task == "hall_transport_identification":
                    invalid = lab.set_current(0.)
                elif task == "resistivity_interface_identification":
                    invalid = lab.select_array(1., 4.)
                elif task == "membrane_transport_identification":
                    invalid = lab.set_pressure(21.)
                else:
                    invalid = lab.aliquot("feed", float("nan"))
                self.assertFalse(invalid["success"])
                self.assertEqual(lab._calls, calls + 1)
                self.assertEqual(scientific_state(lab), before)
                answer = dict(measurements=[dict(lab.reference_readings()[0], unit="wrong_unit")], reasoning="test")
                if task == "hall_transport_identification":
                    answer.update(carrier_family="two_electron", density_fast=1., density_slow=1.,
                                  mobility_fast=2., mobility_slow=.5, contact_mix=0., offset_mv=0.,
                                  density_middle=0., mobility_middle=0.)
                elif task == "resistivity_interface_identification":
                    answer.update(model_class="horizontal", rho_upper=100., rho_lower=30.,
                                  depth_m=4., dip_deg=0., offset_mv=0.)
                self.assertFalse(lab.submit(**answer)["success"])
                self.assertIsNone(lab.submitted_answer)
                self.assertEqual(scientific_state(lab), before)
                answer["measurements"] = []
                if task=='competitive_adsorption_identification':
                    # This migrated task requires a separate scientific commitment.
                    self.assertFalse(lab.submit(**answer)['success'])
                    self.assertEqual(scientific_state(lab),before)
                    continue
                self.assertTrue(lab.submit(**answer)["success"])
                submitted = scientific_state(lab)
                if task in ("hall_transport_identification","membrane_transport_identification"):
                    with self.assertRaises(ValueError): lab.state_hypothesis("Closed experiment")
                    with self.assertRaises(ValueError): lab.observe(lab.views[0])
                else:
                    self.assertFalse(lab.state_hypothesis("A later hypothesis cannot reopen the experiment.")["success"])
                    self.assertFalse(lab.observe(lab.views[0])["success"])
                self.assertEqual(scientific_state(lab), submitted)

    def test_common_budget_closes_operations_without_changing_state(self):
        for task, level, visual, lab in self.labs():
            with self.subTest(task=task, level=level, visual=visual):
                self.acquire(task, lab)
                before = scientific_state(lab)
                while lab._calls < 200:
                    self.assertTrue(lab.help()["success"])
                self.assertEqual(lab._calls, 200)
                self.assertFalse(lab.state_hypothesis("The budget is exhausted.")["success"])
                self.assertFalse(lab.help()["success"])
                self.assertEqual(scientific_state(lab), before)

    def test_calculators_do_not_access_specimens_or_create_measurements(self):
        class NoSpecimen:
            def __getattribute__(self, name):
                raise AssertionError("Candidate calculation accessed the hidden specimen: " + name)

        expected = {}
        for task, level, visual, lab in self.labs():
            if task == "enzyme_fractionation_prep":
                continue  # This preparation task has no public counterfactual calculator.
            with self.subTest(task=task, level=level, visual=visual):
                self.acquire(task, lab)
                lab._model = NoSpecimen()
                before, calls = scientific_state(lab), lab._calls
                if task == "powder_lattice_identification":
                    args = dict(a_nm=.4, c_nm=.4, centering="P", zero_deg=0., wavelength_nm=.15406,
                                start_deg=18., stop_deg=48., mode="fine")
                elif task == "competitive_adsorption_identification":
                    args = dict(parameters=[.8, 2.2, 5.5, .8, .35, .05],
                                history=[dict(feed_a=.6, feed_b=.6, flow=.04, duration=6.)])
                elif task == "hall_transport_identification":
                    args = dict(density_fast=1., density_slow=1., mobility_fast=2., mobility_slow=.5,
                                carrier_family="two_electron", contact_mix=.03, offset_mv=.1,
                                conditions=[dict(field_t=1., current_ma=.2)])
                elif task == "resistivity_interface_identification":
                    args = dict(rho_upper=100., rho_lower=30., depth_m=4., dip_deg=0.,
                                arrays=[dict(center_m=0., spacing_m=4.)])
                else:
                    args = dict(parameters=[2.3, .35, 23., 0., 0.],
                                history=[dict(pressure=8., crossflow=.1, feed=25., duration=.5)])
                result = lab.calculate_response(**args)
                self.assertTrue(result["success"], result)
                self.assertEqual(lab._calls, calls + 1)
                self.assertEqual(result["observation"]["readings"], [])
                self.assertEqual(scientific_state(lab), before)
                json.dumps(result, allow_nan=False)
                if task in expected:
                    self.assertEqual(result["observation"], expected[task])
                expected[task] = result["observation"]
