"""Inclusive scientific limits must survive roundoff without widening tolerances."""
from tests.unit.current_contract_fixtures import evaluate_fixture
import copy
import importlib
import tempfile
import unittest

from phybench.tasks import get_task


CASES = (
    ('ammeter_calibration_fault', 'first', 'low_shunt_ohm', .05, True),
    ('gas_seal_diagnosis', 'next', 'initial_gas_amount_mol', .003, True),
    ('venturi_meter_fault_diagnosis', 'next', 'b_pa_per_l_min_squared', .5, False),
    ('ph_meter_fault', 'third', 'corrected_sample_ph', .05, False),
    ('rc_circuit_fault', 'third', 'resistance_ohm', .03, True),
)


class DiagnosisBoundaryTests(unittest.TestCase):
    def test_public_inclusive_limits_and_just_outside_on_all_registered_levels(self):
        for task, group, key, tolerance, relative in CASES:
            fixture = importlib.import_module('tests.unit.test_diagnosis_' + group + '_two_result_only')
            api = importlib.import_module('phybench.tasks.' + task + '.robot_free')
            for level in get_task(task).metadata['difficulties']:
                for seed in (0, 3, 17, 71):
                    with self.subTest(task=task, level=level, seed=seed), tempfile.TemporaryDirectory() as directory:
                        lab = api.create_lab(seed=seed, difficulty=level, output_dir=directory)
                        answer = fixture.answer_for(lab)
                        fixture.restore(lab)
                        for sign in (-1, 1):
                            for factor, expected in ((1., True), (1.000001, False)):
                                changed = copy.deepcopy(answer)
                                step = tolerance * factor * (answer[key] if relative else 1.)
                                changed[key] += sign * step
                                result = evaluate_fixture(lab, changed)
                                self.assertEqual(result['passed'], expected, result['outcome']['errors'])

    def test_roundoff_allowance_scales_with_units_including_tiny_conductance(self):
        for task, *_ in CASES:
            evaluator = importlib.import_module('phybench.tasks.' + task + '.evaluator')
            for limit in (1e-12, .003, .03, .5, 20.):
                self.assertTrue(evaluator.within(limit * (1 + 2e-15), limit))
                self.assertFalse(evaluator.within(limit * 1.000001, limit))

    def test_actual_seal_boundary_does_not_gain_an_absolute_slack(self):
        from phybench.tasks.gas_seal_diagnosis import robot_free as api
        from tests.unit.test_diagnosis_next_two_result_only import answer_for
        with tempfile.TemporaryDirectory() as directory:
            lab = api.create_lab(seed=3, difficulty='L4', output_dir=directory)
            answer = answer_for(lab)
            lab._model.beta = 0.
            lab._model.k = 1e-12
            self.assertTrue(evaluate_fixture(lab, answer)['passed'])
            lab._model.k = 1.000001e-12
            self.assertFalse(evaluate_fixture(lab, answer)['passed'])


if __name__ == '__main__':
    unittest.main()
