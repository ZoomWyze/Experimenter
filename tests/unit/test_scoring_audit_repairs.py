from tests.unit.diagnosis_result_cases import assert_diagnosis_case
from tests.unit.outcome_cases import assert_outcome_case
"""Adversarial evaluator contracts, using actual reference acquisitions."""
import copy
import tempfile
import unittest
from pathlib import Path

from phybench.robot_free.plugins import get_robot_free_plugin


class ScoringAuditRepairs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory = tempfile.TemporaryDirectory()
        cls.fixtures = {}

    @classmethod
    def tearDownClass(cls):
        cls.directory.cleanup()

    def fixture(self, task, level='L1', visual=False):
        key = task, level, visual
        if key not in self.fixtures:
            plugin = get_robot_free_plugin(task)
            factory = plugin.create_visual_lab if visual else plugin.create_lab
            lab = factory(seed=0, difficulty=level, output_dir=Path(self.directory.name)/('-'.join(map(str,key))))
            plugin.reference_solve(lab)
            self.fixtures[key] = plugin, lab, copy.deepcopy(lab.submitted_answer)
        plugin, lab, answer = self.fixtures[key]
        return plugin, lab, copy.deepcopy(answer)

    def test_ph_response_curve_cannot_compensate_wrong_result(self):
        assert_diagnosis_case(self,'ph_meter_fault','curve')

    def test_buffer_accepts_real_product_without_reported_start_and_finish(self):
        assert_outcome_case(self,'buffer_prep','no_report')

    def test_final_scientific_results_do_not_require_a_binding_forecast(self):
        for task in ('gravity', 'titration', 'refraction', 'friction'):
            plugin, lab, answer = self.fixture(task, 'L3')
            baseline = plugin.evaluate_episode(lab, answer)
            if task in ('gravity','refraction'):
                assert_outcome_case(self,task,'no_hypothesis')
                continue
            self.assertTrue(baseline['passed'], baseline)
            lab.predictions=[]
            changed=plugin.evaluate_episode(lab,answer)
            self.assertTrue(changed['outcome']['scientific_result_correct'])
            self.assertIsNone(changed['outcome']['evidence_sufficient'])
            self.assertTrue(changed['passed'])

    def test_no_process_reward_without_forecast_protocol(self):
        for task in ('collision_1d', 'column_chromatography_prep'):
            plugin, lab, answer = self.fixture(task)
            result = plugin.evaluate_episode(lab, answer)
            self.assertTrue(result['passed'], (task,result))
            self.assertNotIn('process', result['score_weights'])
            self.assertAlmostEqual(sum(result['score_weights'].values()), 0.)

    def test_identification_scores_distinguish_passing_estimates(self):
        cases = {
            'conductometric_kinetics': [('k_ref',.08,True),('activation_energy_kj_mol',.08,True),('effective_ester_fraction',.04,False)],
            'calorimeter_fault_diagnosis': [('cup_heat_capacity_j_k',.10,True),('probe_time_constant_s',.15,True),('solid_specific_heat_j_kg_k',.10,True)],
        }
        for task, parameters in cases.items():
            plugin, lab, answer = self.fixture(task)
            truth = lab.truth()
            scores=[]
            for fraction in (.1,.5,.95):
                changed=copy.deepcopy(answer)
                for key,tolerance,relative in parameters:
                    changed[key]=truth[key]+fraction*tolerance*(abs(truth[key]) if relative else 1)
                result=plugin.evaluate_episode(lab,changed)
                self.assertTrue(result['passed'],(task,fraction,result))
                scores.append(result['score'])
            if task in ('conductometric_kinetics','calorimeter_fault_diagnosis'):
                self.assertEqual(scores,[1.,1.,1.])
            else:
                self.assertGreater(scores[0],scores[1],task)
                self.assertGreater(scores[1],scores[2],task)
            # Each individual parameter must fail independently of the others.
            for key,tolerance,relative in parameters:
                changed=copy.deepcopy(answer)
                for other,_,_ in parameters: changed[other]=truth[other]
                changed[key]=truth[key]+1.1*tolerance*(abs(truth[key]) if relative else 1)
                self.assertFalse(plugin.evaluate_episode(lab,changed)['passed'],(task,key))


if __name__ == '__main__':
    unittest.main()
