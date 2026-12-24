"""Focus the response result on the law axis, preserving actual product quality."""
import tempfile
import unittest

from phybench.tasks.solid_state_spinel_preparation import robot_free as api


class SpinelPhaseContractTests(unittest.TestCase):
    def fixture(self, lab):
        from tests.unit.test_solid_state_spinel_preparation import SolidStateSpinelPreparationTests
        return SolidStateSpinelPreparationTests().unobserved_fixture(lab)

    def test_phase_only_response_still_requires_actual_product_surface(self):
        with tempfile.TemporaryDirectory() as directory:
            lab = api.create_lab(seed=7, difficulty='L3', output_dir=directory)
            answer = self.fixture(lab)
            answer['measurement_assessment'] = {'anomaly_detected': False, 'affected_readings': []}
            self.assertEqual(set(answer['response_model']['outputs']), {'spinel_fraction'})
            self.assertTrue(api.evaluate_episode(lab, answer)['passed'])
            lab.batches[answer['batch_id']]['growth_dose'] = 100.
            result = api.evaluate_episode(lab, answer)
            self.assertTrue(result['valid'])
            self.assertEqual(result['failed_gates'], ['specific_surface_area'])

    def test_real_product_cannot_replace_correct_phase_transfer(self):
        with tempfile.TemporaryDirectory() as directory:
            lab = api.create_lab(seed=7, difficulty='L3', output_dir=directory)
            answer = self.fixture(lab)
            answer['measurement_assessment'] = {'anomaly_detected': False, 'affected_readings': []}
            # Give the model its best single isothermal effective rate; it
            # remains order invariant and cannot represent temperature history.
            model = lab._model
            rate = model.reaction_extent_clock(model.rate(1300), 1300)
            answer['response_model'] = {
                'constants': {'rate': rate, 'activation': model.reaction_activation / 8.314462618},
                'outputs': {'spinel_fraction': '1-exp(-rate*(hours1*exp(activation*(1/1573.15-1/(temperature1_c+273.15)))+hours2*exp(activation*(1/1573.15-1/(temperature2_c+273.15)))))'}}
            result = api.evaluate_episode(lab, answer)
            self.assertTrue(result['valid'])
            self.assertEqual(result['failed_gates'], ['manufacturing_phase_response'])

    def test_optional_surface_note_cannot_change_correct_science(self):
        with tempfile.TemporaryDirectory() as directory:
            lab = api.create_lab(seed=7, difficulty='L1', output_dir=directory)
            answer = self.fixture(lab)
            answer['measurement_assessment'] = {'anomaly_detected': False, 'affected_readings': []}
            answer['measurements'] = [{'surface_area_prediction': -999, 'note': 'optional ungraded notebook'}]
            self.assertTrue(api.evaluate_episode(lab, answer)['passed'])

    def test_equal_thermal_doses_retain_phase_order_discrimination(self):
        from phybench.tasks.solid_state_spinel_preparation.model import SolidModel
        for seed in range(20):
            for level in ('L1', 'L3'):
                model = SolidModel(seed, level)
                forward = model.manufacturing_response(1200., 3., 1400., .75)['spinel_fraction']
                reverse = model.manufacturing_response(1400., .75, 1200., 3.)['spinel_fraction']
                if level == 'L1':
                    self.assertAlmostEqual(forward, reverse, places=12)
                else:
                    self.assertGreater(abs(forward - reverse), 1e-5)


if __name__ == '__main__':
    unittest.main()
