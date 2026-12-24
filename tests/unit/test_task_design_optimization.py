import os
from phybench.tasks import get_task
"""Regression checks for public solvability and compact, genuine evidence."""
import copy
import importlib
import tempfile
import unittest


class PublicLab:
    """Fail immediately if a reference policy tries to inspect hidden state."""
    def __init__(self, lab):
        object.__setattr__(self, '_wrapped', lab)

    def __getattr__(self, name):
        lab = object.__getattribute__(self, '_wrapped')
        allowed = set(lab.operations) | {'state_hypothesis', 'public_setup', 'submit',
                                         'visual_only', 'reference_readings'}
        if name not in allowed:
            raise AssertionError('Non-public reference access: ' + name)
        if name == 'reference_readings' and not lab.visual_only:
            raise AssertionError('Numeric reference must use tool-returned readings')
        return getattr(lab, name)


class DesignOptimizationTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)

    def test_column_reference_uses_only_public_observations(self):
        from phybench.tasks.column_chromatography_prep import robot_free as api
        from phybench.core.scoring import tool_calls
        for factory in (api.create_lab, api.create_visual_lab):
            for level in ('L1', 'L2', 'L3'):
                for seed in (11, 71):
                    lab = factory(seed=seed, difficulty=level, output_dir=self.directory.name)
                    api.reference_solve(PublicLab(lab))
                    result = api.evaluate_episode(lab, lab.submitted_answer)
                    self.assertTrue(result['passed'], (level, seed, result['failed_gates']))
                    self.assertLessEqual(len(tool_calls(lab)), 200)

    def test_column_sampling_preserves_mixing_but_transfer_invalidates(self):
        from phybench.tasks.column_chromatography_prep import robot_free as api
        lab = api.create_lab(seed=11, output_dir=self.directory.name)
        api.reference_solve(lab)
        self.assertTrue(lab.product_mixed)
        self.assertEqual(len(lab.samples), 2)
        self.assertEqual(lab.samples[0]['product_revision'], lab.samples[1]['product_revision'])
        self.assertAlmostEqual(lab.samples[0]['a_fraction'], lab.samples[1]['a_fraction'])

    def test_double_slit_compact_evidence_rejects_missing_pairs_and_fake_prediction(self):
        from phybench.tasks.double_slit_geometry_identification import robot_free as api
        lab = api.create_lab(seed=4, difficulty='L2', output_dir=self.directory.name)
        api.reference_solve(lab)
        answer = lab.submitted_answer
        self.assertEqual(len(answer['measurements']), len(lab.patterns)*30)
        self.assertTrue(api.evaluate_episode(lab, answer)['passed'])
        missing = copy.deepcopy(answer)
        missing['measurements'] = [r for r in missing['measurements'] if not
                                  (r['instrument'] in ('intensity', 'screen_position_mm')
                                   and abs(r.get('position_mm', r['value'])) <= .4)]
        self.assertFalse(next(c['passed'] for c in api.evaluate_episode(lab, missing)['outcome']['evidence_checks'] if c['id']=='complete_design'))
        missing = copy.deepcopy(answer)
        missing['measurements'] = [r for r in missing['measurements']
                                   if r['instrument'] != 'screen_position_mm']
        self.assertFalse(next(c['passed'] for c in api.evaluate_episode(lab, missing)['outcome']['evidence_checks'] if c['id']=='complete_design'))
        missing = copy.deepcopy(answer)
        final_id = lab.patterns[-1]['event_id']
        missing['measurements'] = [r for r in missing['measurements'] if not
                                  (r.get('event_id') == final_id and r['instrument'] == 'intensity'
                                   and abs(r['position_mm'] - lab._prediction['position_mm']) < .001)]
        self.assertFalse(next(c['passed'] for c in api.evaluate_episode(lab, missing)['outcome']['evidence_checks'] if c['id']=='prospective_validation'))
        fabricated = copy.deepcopy(answer)
        fabricated['measurements'] = [answer['measurements'][0]] * 120
        self.assertFalse(api.evaluate_episode(lab, fabricated)['passed'])

    def test_double_slit_off_grid_prediction_does_not_lock_state(self):
        from phybench.tasks.double_slit_geometry_identification import robot_free as api
        lab = api.create_lab(seed=0, output_dir=self.directory.name)
        lab.capture_pattern()
        lab.set_wavelength(600)
        lab.capture_pattern()
        response = lab.commit_prediction(650, 1.3, .51, .2)
        self.assertFalse(response['success'])
        self.assertIsNone(lab._prediction)


    def test_anomaly_variants_are_hidden_and_baseline_physics_is_unchanged(self):
        modules = ('acid_base_liquid_liquid_extraction',
                   'opamp_distortion_diagnosis', 'thermal_conductivity_identification')
        for name in modules:
            selected=[t for t in os.environ.get('PHYBENCH_CONFORMANCE_TASKS','').split(',') if t]
            if selected and name not in selected:continue
            api = importlib.import_module('phybench.tasks.' + name + '.robot_free')
            variants = set()
            for seed in range(30):
                labs = [api.create_lab(seed=seed, difficulty=level, output_dir=self.directory.name)
                        for level in get_task(name).metadata['difficulties']]
                self.assertEqual(labs[0].public_setup(), labs[1].public_setup())
                self.assertEqual(labs[0].public_setup(), labs[2].public_setup())
                a, b = labs[0]._model, labs[1]._model
                if name.startswith('acid'):
                    self.assertEqual((a.pka_a, a.pka_b, a.kd_a, a.kd_b),
                                     (b.pka_a, b.pka_b, b.kd_a, b.kd_b))
                    variants.add((b.anomaly_contact, b.anomaly_phase, b.anomaly_scale))
                elif name.startswith('thermal'):
                    self.assertEqual(a.temperature_profile(10), b.temperature_profile(10))
                    variants.add((b.anomaly_event, b.anomaly_gain))
                else:
                    if name.startswith('opamp'):
                        self.assertEqual(a.parameters, b.parameters)
                    else:
                        self.assertEqual(a.truth(), b.truth())
                    if name.startswith('opamp'):
                        for _ in range(15):labs[1].acquire_scope()
                        variants.add(tuple(b.anomalies))
                    else:variants.add((b.anomaly_index,b.anomaly_scale))
            self.assertGreaterEqual(len(variants), 4, name)


if __name__ == '__main__':
    unittest.main()
