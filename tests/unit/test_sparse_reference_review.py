"""Current public-submit regressions for paired sparse-fault references."""
import tempfile
import unittest

from phybench.core.measurement_diagnosis import correct
from phybench.robot_free.plugins import get_robot_free_plugin


class SparseReferenceReviewTests(unittest.TestCase):
    def test_membrane_reference_reports_all_l2_and_l4_faults(self):
        plugin = get_robot_free_plugin('membrane_transport_identification')
        for level in ('L2', 'L4'):
            with self.subTest(level=level), tempfile.TemporaryDirectory() as directory:
                lab = plugin.create_lab(seed=7, difficulty=level, output_dir=directory)
                plugin.reference_solve(lab)
                answer = lab.submitted_answer
                self.assertIn('response_model', lab._reference_public_submission)
                self.assertTrue(correct(lab, answer))
                result = plugin.evaluate_episode(lab, answer)
                self.assertTrue(result['passed'], result['failed_gates'])

    def test_enzyme_reference_reports_all_l2_and_l4_faults_within_budget(self):
        plugin = get_robot_free_plugin('enzyme_inhibition_identification')
        for level in ('L2', 'L4'):
            with self.subTest(level=level), tempfile.TemporaryDirectory() as directory:
                lab = plugin.create_lab(seed=7, difficulty=level, output_dir=directory)
                plugin.reference_solve(lab)
                answer = lab.submitted_answer
                self.assertIn('response_model', lab._reference_public_submission)
                self.assertTrue(correct(lab, answer))
                result = plugin.evaluate_episode(lab, answer)
                self.assertTrue(result['passed'], result['failed_gates'])
                requests = sum(row.get('type') == 'tool_call' for row in lab._transcript)
                self.assertLessEqual(requests, 200)


if __name__ == '__main__':
    unittest.main()
