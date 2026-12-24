"""Public-submit regressions for the 2026-11-13 scientific scoring review."""
import ast
import copy
from pathlib import Path
import tempfile
import unittest

from phybench.robot_free.plugins import get_robot_free_plugin


from phybench.robot_free.isolation import dispatch, public_tools
from tools.evaluation.audit_identification_result_only import public_truth_answer, truth_answer


class ReviewRegressionTests(unittest.TestCase):
    def lab(self, task, visual=False, level='L1'):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        plugin = get_robot_free_plugin(task)
        factory = plugin.create_visual_lab if visual else plugin.create_lab
        return plugin, factory(seed=0, difficulty=level, output_dir=Path(folder.name))

    def test_calorimetry_rejects_each_incorrect_scientific_output(self):
        for visual in (False, True):
            for level in ('L1', 'L2', 'L3', 'L4'):
                for output in ('temperature_c', 'enthalpy_kj_mol'):
                    with self.subTest(visual=visual, level=level, output=output):
                        plugin, lab = self.lab('calorimetry', visual, level)
                        answer = public_truth_answer(lab)
                        outputs = answer['response_model']['outputs']
                        outputs[output] = f'({outputs[output]}) + 10'
                        reply = dispatch(public_tools(lab), dict(name='submit', args=[], kwargs=answer))
                        self.assertTrue(reply['success'], reply)
                        result = plugin.evaluate_episode(lab, lab.submitted_answer)
                        self.assertTrue(result['valid'])
                        self.assertFalse(result['passed'])
                        self.assertEqual(result['failed_gates'], [f'quantitative_relationship_{output}'])

    def test_calorimetry_temperature_boundary_and_missing_output(self):
        plugin, lab = self.lab('calorimetry')
        answer = public_truth_answer(lab)
        malformed = copy.deepcopy(answer)
        del malformed['response_model']['outputs']['temperature_c']
        reply = dispatch(public_tools(lab), dict(name='submit', args=[], kwargs=malformed))
        self.assertFalse(reply['success'])
        self.assertIsNone(lab.submitted_answer)

        reply = dispatch(public_tools(lab), dict(name='submit', args=[], kwargs=answer))
        self.assertTrue(reply['success'], reply)
        self.assertTrue(plugin.evaluate_episode(lab, lab.submitted_answer)['passed'])
        for offset, expected in ((.09999, True), (.10001, False)):
            with self.subTest(offset=offset):
                candidate = copy.deepcopy(lab.submitted_answer)
                outputs = candidate['response_model']['outputs']
                outputs['temperature_c'] = f"({outputs['temperature_c']}) + {offset}"
                self.assertEqual(plugin.evaluate_episode(lab, candidate)['passed'], expected)

    def test_qualifying_extraction_products_have_binary_success(self):
        for visual in (False, True):
            for level in ('L1', 'L2', 'L3', 'L4'):
                with self.subTest(visual=visual, level=level):
                    plugin, lab = self.lab('acid_base_liquid_liquid_extraction', visual, level)
                    plugin.reference_solve(lab)
                    result = plugin.evaluate_episode(lab, lab.submitted_answer)
                    self.assertTrue(result['passed'], result['failed_gates'])
                    self.assertEqual(result['score'], 1.)
                    self.assertEqual(result['score_components'], {})
                    self.assertEqual(result['score_weights'], {})
                    self.assertTrue(result['outcome']['scientific_result_correct'])
                    self.assertIsNone(result['outcome']['evidence_sufficient'])

    def test_optional_measurements_and_predictions_do_not_change_scientific_acceptance(self):
        for task in ('coupled_mode_identification', 'viscoelastic_recovery_identification'):
            for visual in (False, True):
                for level in ('L1', 'L2', 'L3', 'L4'):
                    with self.subTest(task=task, visual=visual, level=level):
                        plugin, lab = self.lab(task, visual, level)
                        public_answer = public_truth_answer(lab, truth_answer(lab))
                        reply = dispatch(public_tools(lab), dict(name='submit', args=[], kwargs=public_answer))
                        self.assertTrue(reply['success'], reply)
                        answer = lab.submitted_answer
                        self.assertTrue(plugin.evaluate_episode(lab, answer)['passed'])
                        optional = dict(answer, measurements=[{'reading_id': 'invented'}],
                                        predictions=[{'value': -123.}])
                        result = plugin.evaluate_episode(lab, optional)
                        self.assertTrue(result['passed'])
                        self.assertIsNone(result['outcome']['evidence_sufficient'])

def reserved_lab_seeds(source):
    """Check literal lab episode seeds, allowing independent RNG-stream constants."""
    failures = []
    for node in ast.walk(ast.parse(source)):
        if not isinstance(node, ast.Call):
            continue
        name = node.func.id if isinstance(node.func, ast.Name) else getattr(node.func, 'attr', '')
        if not (name.endswith('_lab') or name == 'factory'):
            continue
        for kw in node.keywords:
            if kw.arg == 'seed' and isinstance(kw.value, ast.Constant):
                seed = kw.value.value
                if isinstance(seed, int) and seed >= 1000:
                    failures.append((node.lineno, seed))
    return failures


class DevelopmentSeedPolicyTests(unittest.TestCase):
    def test_guard_detects_reserved_lab_seeds_without_restricting_rng_streams(self):
        self.assertEqual(reserved_lab_seeds('create_lab(seed=1000)'), [(1,1000)])
        self.assertEqual(reserved_lab_seeds('module.create_visual_lab(seed=10000)'), [(1,10000)])
        self.assertEqual(reserved_lab_seeds('factory(seed=17)\nrandom.Random(seed=10000)'), [])

    def test_development_unit_tests_do_not_construct_reserved_seed_episodes(self):
        folder = Path(__file__).resolve().parent
        for path in folder.glob('*.py'):
            with self.subTest(file=path.name):
                self.assertEqual(reserved_lab_seeds(path.read_text(encoding='utf-8-sig')), [])
