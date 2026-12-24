from tests.unit.outcome_cases import assert_outcome_case
"""Behavioral regressions for reviewed evidence chains and result persistence."""
import copy
import importlib
import inspect
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from phybench.core.evaluator_freeze import normalize
from phybench.core.execution import atomic_json
from phybench.robot_free.plugins import get_robot_free_plugin


class JsonResultTests(unittest.TestCase):
    def test_nested_nonfinite_diagnostics_keep_failure_and_do_not_mutate_inputs(self):
        candidate = {'x/y': [float('nan'), float('inf'), -float('inf')]}
        original = {'valid': True, 'passed': False, 'score': .85,
                    'hard_gates': [{'passed': False, 'detail': float('inf')}],
                    'candidate_answer': candidate, 'truth': {'missing': float('nan')}}
        result = normalize(original)
        self.assertEqual(result['status'], 'failed')
        self.assertEqual(result['score'], .85)
        self.assertFalse(result['hard_gates'][0]['passed'])
        self.assertEqual(result['candidate_answer']['x/y'], [None, None, None])
        self.assertIn('/candidate_answer/x~1y/0', {r['path'] for r in result['non_finite_values']})
        self.assertEqual(len(result['non_finite_values']), 5)
        self.assertTrue(all(isinstance(x, float) for x in candidate['x/y']))
        json.dumps(result, allow_nan=False)
        self.assertEqual(normalize(copy.deepcopy(result)), result)

    def test_nonfinite_score_is_an_implementation_error(self):
        with self.assertRaises(ValueError):
            normalize({'valid': True, 'passed': True, 'score': float('inf')})


class PublicPromptTests(unittest.TestCase):
    def test_column_resolutions_and_tolerances_agree_with_public_help(self):
        from phybench.tasks.column_chromatography_prep.model import ColumnChromatographyModel
        from phybench.tasks.column_chromatography_prep.evaluator import TOLERANCES
        public = ColumnChromatographyModel(seed=0).public
        self.assertEqual(TOLERANCES['fraction_a_mg'], .5*public['fraction_detector_resolution_mg'])
        self.assertEqual(TOLERANCES['fraction_b_mg'], .5*public['fraction_detector_resolution_mg'])
        self.assertEqual(TOLERANCES['detector_a_fraction'], .5*public['product_detector_resolution_fraction'])
        self.assertEqual(TOLERANCES['detector_b_fraction'], .5*public['product_detector_resolution_fraction'])

    def test_contract_constants_are_present_once_and_english_for_all_tasks(self):
        from phybench.studio.catalog import TASKS
        for task, studio in TASKS.items():
            with self.subTest(task=task):
                self.assertFalse(any('\u4e00' <= c <= '\u9fff' for c in json.dumps(
                    [studio.task_prompt, studio.tools], ensure_ascii=False)))
                try:
                    contract = importlib.import_module(f'phybench.tasks.{task}.contract')
                except ModuleNotFoundError as exc:
                    if exc.name == f'phybench.tasks.{task}.contract':
                        continue
                    raise
                for name in ('PUBLIC', 'PROMPT', 'READING_CONTRACT', 'EVIDENCE_PROMPT'):
                    if getattr(contract,'SCIENTIFIC_PROMPT_ONLY',False) and name!='PROMPT':
                        continue
                    value = getattr(contract, name, None)
                    if isinstance(value, dict) and value:
                        value = json.dumps(value, ensure_ascii=True, sort_keys=True)
                    if isinstance(value, str) and value.strip():
                        self.assertEqual(studio.task_prompt.count(value.strip()), 1, (task, name))

    def test_overlapping_contracts_keep_each_clause_without_repeating(self):
        from phybench.studio.catalog import _task_contract_prompt
        module = SimpleNamespace(PUBLIC='First clause.', PROMPT='First clause.\n\nSecond clause.',
                                 EVIDENCE_PROMPT='Second clause.')
        with patch('phybench.studio.catalog.importlib.import_module', return_value=module):
            self.assertEqual(_task_contract_prompt('example', 'Task.\n\nFirst clause.'), 'Second clause.')


class EvidenceChainTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory = tempfile.TemporaryDirectory()
        cls.fixtures = {}

    @classmethod
    def tearDownClass(cls):
        cls.directory.cleanup()

    def fixture(self, task, level='L1'):
        key = (task, level)
        if key not in self.fixtures:
            plugin = get_robot_free_plugin(task)
            lab = plugin.create_lab(seed=0, difficulty=level,
                                    output_dir=Path(self.directory.name)/task/level)
            plugin.reference_solve(lab)
            answer = copy.deepcopy(lab.submitted_answer)
            baseline = plugin.evaluate_episode(lab, answer)
            self.assertTrue(baseline['passed'], (task, level, baseline.get('failed_gates')))
            self.fixtures[key] = plugin, lab, answer, baseline
        return self.fixtures[key]

    def grade(self, fixture, rows):
        plugin, lab, original, _ = fixture
        answer = copy.deepcopy(original)
        answer['measurements'] = rows
        # Independent candidate-answer probes use the same acquired apparatus
        # history. Reopen only the test submission boundary, never evidence state.
        lab._submitted_answer = None
        params = inspect.signature(lab.submit).parameters
        response = lab.submit(**{k: v for k, v in answer.items() if k in params})
        self.assertTrue(response['success'], response)
        return plugin.evaluate_episode(lab, lab.submitted_answer)

    def test_cantilever_each_retained_trial_requires_length_load_and_heldout_zero(self):
        for level in ('L1', 'L2', 'L3'):
            fixture = self.fixture('cantilever_elasticity_identification', level)
            _, lab, answer, _ = fixture
            heldout = next(r for r in lab._displayed if r['instrument'] == 'deflection_mm'
                           and r['length_mm'] == lab.prediction_length)
            for key in ('length_id', 'load_id', 'zero_id'):
                with self.subTest(level=level, missing=key):
                    rows = [r for r in answer['measurements'] if r['reading_id'] != heldout[key]]
                    result = self.grade(fixture, rows)
                    self.assertFalse(result['passed'])
                    self.assertTrue(any(g['kind'] == 'reading' and not g['passed'] for g in result['hard_gates']))

    def test_cantilever_unused_complete_trial_can_be_omitted(self):
        fixture = self.fixture('cantilever_elasticity_identification')
        _, lab, answer, _ = fixture
        trial = next(r for r in lab._displayed if r['instrument'] == 'deflection_mm')
        omitted = {trial['reading_id'], trial['load_id'], trial['zero_id']}
        rows = [r for r in answer['measurements'] if r['reading_id'] not in omitted]
        self.assertTrue(self.grade(fixture, rows)['passed'])

    def test_column_every_advance_transfer_mix_and_product_channel_required(self):
        for level in ('L1', 'L2', 'L3'):
            fixture = self.fixture('column_chromatography_prep', level)
            _, lab, answer, _ = fixture
            cases = {
                'advance': next(r['reading_id'] for r in lab._displayed if r['instrument'] == 'column_volume_ml'),
                'transfer': next(r['reading_id'] for r in lab._displayed if r.get('operation') == 'transfer'),
                'mix': next(r['reading_id'] for r in lab._displayed if r.get('operation') == 'mixed_product'),
                'second_B': [r['reading_id'] for r in lab._displayed if r['instrument'] == 'detector_b_fraction'][-1],
            }
            for name, rid in cases.items():
                with self.subTest(level=level, missing=name):
                    result = self.grade(fixture, [r for r in answer['measurements'] if r['reading_id'] != rid])
                    self.assertFalse(result['passed'])
                    self.assertFalse(result['outcome']['evidence_sufficient'])

    def test_column_unused_fraction_assay_can_be_omitted(self):
        fixture = self.fixture('column_chromatography_prep')
        _, lab, answer, _ = fixture
        transferred = {r['fraction_id'] for r in lab._displayed if r.get('operation') == 'transfer'}
        fraction = next(f for f in lab.fractions if f['id'] not in transferred and f['assays'])
        rows = [r for r in answer['measurements'] if r['reading_id'] not in fraction['assays']]
        self.assertTrue(self.grade(fixture, rows)['passed'])

    def test_column_later_fraction_assay_does_not_invalidate_prior_characterization(self):
        plugin, original, answer, _ = self.fixture('column_chromatography_prep')
        lab = copy.deepcopy(original)
        lab._submitted_answer = None
        fraction_id = next(r['fraction_id'] for r in lab._displayed if r.get('operation') == 'transfer')
        self.assertTrue(lab.assay_fraction(fraction_id)['success'])
        # The extra later assay is unused; the complete prior pair still supports transfer.
        self.assertTrue(plugin.evaluate_episode(lab, copy.deepcopy(answer))['passed'])

    def test_column_repeated_assay_is_not_an_independent_product_sample(self):
        plugin, original, answer, _ = self.fixture('column_chromatography_prep')
        lab = copy.deepcopy(original)
        lab._submitted_answer = None
        first = next(r for r in lab._displayed if r['instrument'] == 'detector_a_fraction')
        response = lab.assay_product(first['sample_id'])
        self.assertTrue(response['success'])
        changed = copy.deepcopy(answer)
        changed['measurements'].extend(response['observation']['readings'])
        self.assertTrue(plugin.evaluate_episode(lab, changed)['passed'])
        retained = {r['reading_id'] for r in lab._displayed
                    if r['instrument'] in ('detector_a_fraction', 'detector_b_fraction')
                    and r['sample_id'] != first['sample_id']}
        changed['measurements'] = [r for r in changed['measurements'] if r['reading_id'] not in retained]
        self.assertFalse(plugin.evaluate_episode(lab, changed)['passed'])

    def test_column_previous_revision_assays_do_not_verify_a_changed_batch(self):
        plugin = get_robot_free_plugin('column_chromatography_prep')
        lab = plugin.create_lab(seed=0, difficulty='L1', output_dir=Path(self.directory.name)/'late-transfer')
        reserved = []
        class ReserveMaterial:
            def __getattr__(self, name):
                return getattr(lab, name)
            def transfer_fraction(self, fraction_id, mass_mg):
                if not reserved and mass_mg >= .3:
                    reserved.append(fraction_id)
                    mass_mg -= .2
                return lab.transfer_fraction(fraction_id, mass_mg)
        # Keep real material for a later transfer instead of changing inventory
        # privately. The public reference still prepares a valid original batch.
        plugin.reference_solve(ReserveMaterial())
        answer = copy.deepcopy(lab.submitted_answer)
        self.assertTrue(plugin.evaluate_episode(lab, answer)['passed'])
        self.assertTrue(reserved)
        lab._submitted_answer = None
        transfer = lab.transfer_fraction(reserved[0], .1)
        self.assertTrue(transfer['success'])
        mixed = lab.mix_product()
        self.assertTrue(mixed['success'])
        changed = copy.deepcopy(answer)
        changed['measurements'].extend(transfer['observation']['readings']+mixed['observation']['readings'])
        result = plugin.evaluate_episode(lab, changed)
        self.assertFalse(result['passed'])
        self.assertFalse(result['details']['coverage_checks']['independent_product_pairs'])

    def test_fruit_used_root_mass_fraction_volume_and_addition_required(self):
        for level in ('L1', 'L2', 'L3'):
            fixture = self.fixture('fruit_amino_acid_diagnosis', level)
            _, lab, answer, _ = fixture
            selected = lab.samples[answer['final_sample_id']]
            required = {
                'mass': lab.samples[selected['root']]['mass_id'],
                'flow_volume': next(r['reading_id'] for r in lab._displayed
                                    if r.get('sample_id') == selected['id'] and r.get('fraction') == 'flowthrough'),
                'addition': next(r['reading_id'] for r in lab._displayed
                                 if r.get('sample_id') == selected['id'] and r.get('operation') == 'standard_addition'),
                'eluate_volume': next(r['reading_id'] for r in lab._displayed if r.get('fraction') == 'eluate'),
            }
            for name, rid in required.items():
                with self.subTest(level=level, missing=name):
                    result = self.grade(fixture, [r for r in answer['measurements'] if r['reading_id'] != rid])
                    self.assertFalse(result['passed'])
                    self.assertTrue(any(g['kind'] == 'reading' and not g['passed'] for g in result['hard_gates']))

    def test_fruit_unused_preparation_can_be_omitted(self):
        plugin = get_robot_free_plugin('fruit_amino_acid_diagnosis')
        lab = plugin.create_lab(seed=0, difficulty='L1', output_dir=Path(self.directory.name)/'unused-fruit')
        lab.state_hypothesis('Loss may occur in extraction or retention.', 'Stage measurements will distinguish these causes.')
        unused = lab.take_sample('fruit')['observation']['sample_id']
        plugin.reference_solve(lab)
        self.assertNotIn(lab.samples[unused]['mass_id'], {r['reading_id'] for r in lab.submitted_answer['measurements']})
        self.assertTrue(plugin.evaluate_episode(lab, lab.submitted_answer)['passed'])

    def test_collision_wrong_impulse_is_accepted_by_submit_but_fails_all_levels(self):
        for level in ('L1', 'L2', 'L3'):
            fixture = self.fixture('collision_1d', level)
            plugin, lab, answer, _ = fixture
            changed = copy.deepcopy(answer)
            changed['external_impulse_n_s'] = 1.
            lab._submitted_answer = None
            response = lab.submit(**changed)
            self.assertTrue(response['success'], response)
            result = plugin.evaluate_episode(lab, lab.submitted_answer)
            self.assertFalse(result['passed'])

    def test_public_failure_results_persist_as_strict_json_for_five_tasks(self):
        cases = {'cantilever_elasticity_identification': None,
                 'coupled_mode_identification': 'k23_n_m',
                 'electrochemical_impedance_identification': 'tau',
                 'hysteresis_memory_identification': 'tau_s',
                 'viscoelastic_recovery_identification': 'fluidity_per_mpa_s'}
        for task, key in cases.items():
            for level in ('L1', 'L2', 'L3'):
                with self.subTest(task=task, level=level):
                    plugin, lab, answer, _ = self.fixture(task, level)
                    changed = copy.deepcopy(answer)
                    if key:
                        changed[key] = 1000.
                    else:
                        changed['measurements'] = []
                    lab._submitted_answer = None
                    params = inspect.signature(lab.submit).parameters
                    response = lab.submit(**{k: v for k, v in changed.items() if k in params})
                    if task=='viscoelastic_recovery_identification':
                        self.assertFalse(response['success'], response)
                        result=plugin.evaluate_episode(lab,changed)
                        self.assertEqual(result['status'],'invalid')
                    else:
                        self.assertTrue(response['success'], response)
                        result = plugin.evaluate_episode(lab, lab.submitted_answer)
                        self.assertEqual(result['status'], 'failed')
                    self.assertFalse(result['passed'])
                    target = Path(self.directory.name)/'json'/task/(level+'.json')
                    atomic_json(target, result)
                    self.assertEqual(json.loads(target.read_text(encoding='utf-8'))['status'], result['status'])

    def test_initial_rc_parameters_cannot_be_compensated_by_classification(self):
        assert_outcome_case(self,'rc_circuit_fault','wrong_result')

    def test_spectral_stock_analysis_is_optional(self):
        assert_outcome_case(self,'spectral_mixture_prep','optional_analysis')


if __name__ == '__main__':
    unittest.main()
