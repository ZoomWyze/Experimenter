"""Current public NMR contract and two-track reference regression."""
import copy
import tempfile
import unittest
from pathlib import Path

from phybench.core.execution import MAX_TOOL_REQUESTS, request_count
from phybench.tasks.nmr_mixture_identification import robot_free as api


class ContractTests(unittest.TestCase):
    def test_reference_both_interfaces(self):
        for factory in (api.create_lab, api.create_visual_lab):
            for level in ('L1', 'L2', 'L3', 'L4'):
                for seed in range(20):
                    with self.subTest(track=factory.__name__, level=level, seed=seed), tempfile.TemporaryDirectory() as tmp:
                        lab = factory(seed=seed, difficulty=level, output_dir=Path(tmp))
                        api.reference_solve(lab)
                        result = api.evaluate_episode(lab, lab.submitted_answer)
                        self.assertTrue(result['passed'], result['failed_gates'])
                        self.assertLessEqual(request_count(lab), MAX_TOOL_REQUESTS)

    def test_reference_alternative_controls(self):
        for factory in (api.create_lab, api.create_visual_lab):
            for level in ('L1', 'L2', 'L3', 'L4'):
                with self.subTest(track=factory.__name__, level=level), tempfile.TemporaryDirectory() as tmp:
                    lab = factory(seed=21, difficulty=level, output_dir=tmp)
                    api.reference_solve(lab, alternative=True)
                    result = api.evaluate_episode(lab, lab.submitted_answer)
                    self.assertTrue(result['passed'], result['failed_gates'])
                    self.assertLessEqual(request_count(lab), MAX_TOOL_REQUESTS)

    def test_fault_changes_only_one_window_and_is_stable_on_reopen(self):
        for ideal, disturbed in (('L1', 'L2'), ('L3', 'L4')):
            with self.subTest(level=disturbed), tempfile.TemporaryDirectory() as tmp:
                clean = api.create_lab(seed=19, difficulty=ideal, output_dir=tmp)
                noisy = api.create_lab(seed=19, difficulty=disturbed, output_dir=tmp)
                self.assertEqual(clean.public_setup(), noisy.public_setup())
                self.assertEqual(clean.truth(), noisy.truth())
                changed = []
                for sample in range(3):
                    a = clean.acquire()['observation']['readings']
                    b = noisy.acquire()['observation']['readings']
                    changed.extend((sample, x['window']) for x, y in zip(a, b) if x['value'] != y['value'])
                    saved = copy.deepcopy(noisy._displayed)
                    self.assertEqual(noisy.read_instruments()['observation']['current'], b)
                    self.assertEqual(noisy._displayed, saved)
                self.assertEqual(len(changed), 1)
                self.assertEqual(changed[0][1], 2)
