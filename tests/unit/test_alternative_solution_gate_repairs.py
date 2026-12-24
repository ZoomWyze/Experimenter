"""Alternative acquisitions preserve current scientific-result acceptance."""
import copy
import importlib
import tempfile
import unittest

from tests.unit.current_contract_fixtures import evaluate_fixture
from tools.evaluation.audit_identification_result_only import truth_answer


class AlternativeSolutionGateRepairs(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def lab(self, task, level, visual):
        api = importlib.import_module('phybench.tasks.' + task + '.robot_free')
        factory = api.create_visual_lab if visual else api.create_lab
        return factory(seed=0, difficulty=level, output_dir=self.tmp.name)

    def test_extra_standards_and_optional_reports_do_not_gate_identification(self):
        for level in ('L1', 'L2', 'L3', 'L4'):
            for visual in (False, True):
                with self.subTest(level=level, visual=visual):
                    lab = self.lab('conductometric_kinetics', level, visual)
                    self.assertTrue(lab.measure_standard(1.41)['success'])
                    answer = truth_answer(lab)
                    answer.pop('measurement_assessment', None)
                    baseline = evaluate_fixture(lab, answer)
                    self.assertTrue(baseline['passed'], baseline['reason'])
                    answer['measurements'] = []
                    answer['reasoning'] = {'optional': 'ungraded'}
                    result = evaluate_fixture(lab, answer)
                    self.assertTrue(result['passed'], result['reason'])
                    self.assertIsNone(result['outcome']['evidence_sufficient'])
                    bad = copy.deepcopy(answer)
                    bad['k_ref'] = 0
                    self.assertFalse(evaluate_fixture(lab, bad)['passed'])

    def test_extra_product_assays_do_not_replace_actual_product_or_review(self):
        for level in ('L1', 'L2', 'L3', 'L4'):
            for visual in (False, True):
                with self.subTest(level=level, visual=visual):
                    lab = self.lab('column_chromatography_prep', level, visual)
                    # Privileged fixture sets the retained product; the evaluator
                    # still reads the actual state, never the submitted notes.
                    lab.product_a, lab.product_b = 50., 1.
                    self.assertTrue(lab.mix_product()['success'])
                    self.assertTrue(lab.take_product_sample()['success'])
                    self.assertTrue(lab.assay_product(0)['success'])
                    self.assertTrue(lab.assay_product(0)['success'])
                    answer = {'measurements': []}
                    result = evaluate_fixture(lab, answer)
                    self.assertTrue(result['passed'], result['reason'])
                    self.assertIsNone(result['outcome']['evidence_sufficient'])
                    wrong_review = dict(answer, measurement_assessment={
                        'anomaly_detected': True, 'affected_readings': []})
                    self.assertFalse(evaluate_fixture(lab, wrong_review)['passed'])
                    lab.product_mixed = False
                    self.assertFalse(evaluate_fixture(lab, answer)['passed'])


if __name__ == '__main__':
    unittest.main()
