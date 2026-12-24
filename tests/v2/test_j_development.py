"""Development kernel deployment and J diagnostics. No model or GPU."""
import unittest
from tools.repository.j_kernel_server import run
from tools.repository.j_native_check import controls, episode, LEVELS
from tools.repository.j01_render import project, scan_projection


class DevelopmentChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = controls()

    def test_reject_privileged_and_formal_inputs(self):
        request = dict(task="circuit", seed=0, level="L1")
        for changes in (dict(seed=True), dict(seed=1000), dict(level="L5"), dict(extra=1),
                        dict(actions=[["true_pair", {}]]), dict(actions=[["submit", {}]]),
                        dict(actions=[["close_switch", {}]]*201)):
            with self.assertRaises(ValueError):
                run({**request, **changes}, self.plan)

    def test_native_interface_freezes_after_submission(self):
        submission = dict(emf_v=1.5, internal_resistance_ohm=1., polarization_ohm_per_a=0.,
                          observation_review={"status":"consistent", "readings":[]})
        request = dict(task="circuit", seed=0, level="L1", actions=[["submit", submission]])
        self.assertEqual(run(request, self.plan)["history"], [dict(action="submit", submitted=True)])
        request["actions"].append(["close_switch", {}])
        with self.assertRaises(ValueError):
            run(request, self.plan)

    def test_review_controls(self):
        for level in LEVELS:
            for wrong in (False, True):
                task = "calorimetry"
                row = episode(task, self.plan[task], level, 0, wrong)
                self.assertEqual(bool(row["targets"]), level in ("L2","L4"))

    def test_xrd_pages_never_change_acquisition(self):
        task = "powder_lattice_identification"
        entry = run(dict(task=task, level="L3", seed=0), self.plan, profile="prototype")["history"][0]
        peaks = entry["result"]["peaks_deg"]
        args = self.plan[task]["actions"][0][1]
        pages = [project(task, entry, args, i) for i in range((len(peaks)+23)//24)]
        self.assertEqual([row["value"] for p in pages for row in p["displayed"]], peaks)
        self.assertTrue(all(len(p["displayed"]) <= 24 for p in pages))
        with self.assertRaises(ValueError):
            project(task, entry, args, len(pages))

    def test_native_panel_units(self):
        for task, unit in (("calorimeter_fault_diagnosis", "degC"),
                           ("photoelectric_effect_identification", "rel")):
            args = self.plan[task]["actions"][0][1]
            for level in LEVELS:
                entry = run(dict(task=task, level=level, seed=0), self.plan, profile="prototype")["history"][0]
                panel = project(task, entry, args)
                self.assertEqual(panel["unit"], unit)
                if unit == "degC":
                    self.assertEqual(set(panel), {"temperature_c", "seconds", "power_w", "unit"})
                    self.assertEqual(panel["temperature_c"], entry["result"]["temperature_c"])
                else:
                    self.assertEqual(panel["displayed"][-1]["value"], entry["result"]["photocurrent"])
                entry["display"]["channels"][0]["unit"] = "nA"
                with self.assertRaises(ValueError):
                    project(task, entry, args)

    def test_double_slit_requires_distinct_ordered_samples(self):
        steps = [["measure_intensity", dict(wavelength_nm=500, distance_m=1., y_mm=i/5)] for i in range(-40,41)]
        history = run(dict(task="double_slit_geometry_identification", seed=0, level="L4", actions=steps),
                      self.plan, profile="prototype")["history"]
        state, aliases = scan_projection(history)
        self.assertEqual(len(state["displayed"]), 164)
        self.assertEqual(len(aliases), 81)
        with self.assertRaises(ValueError):
            scan_projection(history[1:])
        with self.assertRaises(ValueError):
            scan_projection(history[::-1])
