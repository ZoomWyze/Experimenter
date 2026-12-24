"""Regression for a real submitted model that missed a coupled history regime."""
import tempfile
import unittest

from phybench.core.response_expression import Program
from phybench.tasks.battery_polarization_diagnosis import robot_free as api


class BatteryHistoryCoverageTests(unittest.TestCase):
    def test_simplified_recovery_with_observable_error_is_rejected(self):
        # Actual 1.7 seed137 L3 answer, reduced to its scientific fields. This
        # models slow recovery by one exponential; it must not pass merely
        # because independent random coordinates miss the relevant interaction.
        response = {
            "constants": {"ocv": 3.7669, "bulk": .0642, "fast_scale": .107,
                          "fast_current_scale": .35, "fast_tau0": .27,
                          "fast_tau_current": .34, "slow_resistance": .0301,
                          "slow_tau": 12., "rest_slow_tau": 20., "rest_fast_tau": .27},
            "steps": [
                {"name": "fast_c_eq", "expression": "fast_scale*log(conditioning_a/fast_current_scale+sqrt(1+(conditioning_a/fast_current_scale)**2))"},
                {"name": "fast_t_eq", "expression": "fast_scale*log(current_a/fast_current_scale+sqrt(1+(current_a/fast_current_scale)**2))"},
                {"name": "fast_c_tau", "expression": "fast_tau0/sqrt(1+(conditioning_a/fast_tau_current)**2)"},
                {"name": "fast_t_tau", "expression": "fast_tau0/sqrt(1+(current_a/fast_tau_current)**2)"},
                {"name": "fast_initial", "expression": "fast_c_eq*(1-exp(-conditioning_s/fast_c_tau))*exp(-rest_s/rest_fast_tau)"},
                {"name": "slow_initial", "expression": "slow_resistance*conditioning_a*(1-exp(-conditioning_s/slow_tau))*exp(-rest_s/rest_slow_tau)"},
                {"name": "fast_test", "expression": "fast_t_eq+(fast_initial-fast_t_eq)*exp(-time_s/fast_t_tau)"},
                {"name": "slow_test", "expression": "slow_resistance*current_a+(slow_initial-slow_resistance*current_a)*exp(-time_s/slow_tau)"}],
            "outputs": {"voltage_v": "ocv-current_a*bulk-fast_test-slow_test"}}
        values = dict(current_a=1.5, time_s=.3, conditioning_a=1.5, conditioning_s=30., rest_s=10.)
        with tempfile.TemporaryDirectory() as folder:
            lab = api.create_lab(seed=137, difficulty="L3", output_dir=folder)
            predicted = float(Program(response, tuple(values)).run(values)["voltage_v"])
            actual = float(lab._model.voltage(1.5, .3, conditioning_a=1.5, conditioning_s=30., rest_s=10., original=True))
            self.assertGreater(abs(predicted-actual), .013)
            self.assertTrue(lab.replace_module("cell")["success"])
            self.assertTrue(lab.submit(fault="cell", response_model=response,
                                      measurement_assessment={"anomaly_detected": False, "affected_readings": []})["success"])
            result = api.evaluate_episode(lab, lab.submitted_answer)
            self.assertTrue(result["valid"])
            self.assertFalse(result["passed"])
            self.assertEqual(result["failed_gates"], ["initial_voltage_response"])


if __name__ == "__main__":
    unittest.main()
