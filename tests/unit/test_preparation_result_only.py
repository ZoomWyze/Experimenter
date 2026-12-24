"""Physical product acceptance and two-axis boundaries for the two review pilots."""
from tests.unit.current_contract_fixtures import evaluate_fixture,replay_call
import copy
import importlib
import tempfile
import unittest

import numpy as np

TASKS = ('protein_working_solution_prep', 'spectral_mixture_prep')


class PreparationResultOnlyTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)

    def lab(self, task, level='L1', seed=0, visual=False):
        api = importlib.import_module('phybench.tasks.' + task + '.robot_free')
        return (api.create_visual_lab if visual else api.create_lab)(
            seed=seed, difficulty=level, output_dir=self.directory.name)

    def prepare(self, lab, factor=1.):
        """Privileged acceptance oracle using real actions, without characterization."""
        if lab.task_id.startswith('protein'):
            volume = 10000 * lab.public_setup()['target_mg_ml'] / lab._model.stock * factor
            n = int(np.ceil(volume / 850))
            for _ in range(n):
                self.assertTrue(lab.dispense_stock((volume/n-lab._model.offset_ul)/lab._model.gain)['success'])
            self.assertTrue(lab.add_product_buffer(10-volume/1000)['success'])
            self.assertTrue(lab.mix_product()['success'])
            return {}
        doses = np.linalg.solve(lab._model.stocks, np.array(lab.truth()['target_mm'])*100)*factor
        for source, dose in zip(('stock_a', 'stock_b'), doses):
            self.assertTrue(lab.transfer_stock(source, float(dose)/lab._model.dispenser_gain)['success'])
        self.assertTrue(lab.fill_batch()['success'])
        self.assertTrue(lab.mix_batch()['success'])
        return {'batch_revision': lab.revision}

    def evaluate(self, lab, answer):
        evaluator = importlib.import_module('phybench.tasks.' + lab.task_id + '.evaluator')
        return evaluate_fixture(lab, answer)

    def test_correct_actual_product_without_measurement_notes_or_predictions_passes(self):
        for task in TASKS:
            for level in ('L1', 'L2', 'L3', 'L4'):
                for visual in (False, True):
                    with self.subTest(task=task, level=level, visual=visual):
                        lab = self.lab(task, level, visual=visual)
                        answer = self.prepare(lab)
                        self.assertTrue(lab.submit(**answer)['success'])
                        result = self.evaluate(lab, lab.submitted_answer)
                        self.assertTrue(result['passed'], result['reason'])
                        self.assertIsNone(result['outcome']['evidence_sufficient'])
                        self.assertEqual(result['outcome']['evidence_status'], 'not_assessed')
                        self.assertEqual(result['score'], 1.)
                        self.assertEqual(result['score_components'], {})
                        self.assertFalse(lab._hypotheses)

    def test_optional_diagnostics_never_invalidate_or_override_the_product(self):
        for task in TASKS:
            for notes in ({}, False, [None, {'value': 'wrong', 'unit': 'wrong'}]):
                lab = self.lab(task, 'L4')
                answer = self.prepare(lab)
                answer.update(measurements=notes, reasoning={'ungraded': True})
                if task.startswith('spectral'):
                    answer.update(product_a_mm='invalid diagnostic', stock_model=['unsupported'])
                self.assertTrue(lab.submit(**answer)['success'])
                self.assertTrue(self.evaluate(lab, lab.submitted_answer)['passed'])
                wrong = self.lab(task, 'L4')
                false_answer = self.prepare(wrong, .8)
                false_answer.update(answer)
                self.assertFalse(self.evaluate(wrong, false_answer)['passed'])

    def test_homogeneity_retained_volume_and_real_material_are_required(self):
        for task in TASKS:
            lab = self.lab(task)
            answer = self.prepare(lab)
            for change in ('unmixed', 'depleted', 'wrong_concentration'):
                altered = copy.deepcopy(lab)
                if task.startswith('protein'):
                    if change == 'unmixed': altered.mixed = False
                    if change == 'depleted': altered.volume = 8.49; altered.protein = .2*8.49
                    if change == 'wrong_concentration': altered.protein *= .8
                else:
                    if change == 'unmixed': altered.batch_mixed = False
                    if change == 'depleted': altered.batch_amount *= 49.99/altered.batch_volume; altered.batch_volume = 49.99
                    if change == 'wrong_concentration': altered.batch_amount[1] *= .8
                self.assertFalse(self.evaluate(altered, answer)['passed'], (task, change))
            self.assertFalse(self.evaluate(lab, None)['valid'])

    def test_result_boundaries_and_budget_keep_scientific_boolean(self):
        for task, tolerance in zip(TASKS, (.03, .04)):
            lab = self.lab(task)
            answer = self.prepare(lab)
            for sign in (-1, 1):
                for extra, passed in ((0., True), (1e-7, False)):
                    altered = copy.deepcopy(lab)
                    if task.startswith('protein'):
                        altered.protein = altered.volume*lab.public_setup()['target_mg_ml']*(1+sign*(tolerance+extra))
                    else:
                        altered.batch_amount = np.array(altered.truth()['target_mm'])*altered.batch_volume*(1+sign*(tolerance+extra))
                    self.assertEqual(self.evaluate(altered, answer)['passed'], passed)
            self.assertTrue(lab.submit(**answer)['success'])
            lab._transcript += [{'type': 'tool_call', 'name': 'help', 'arguments': {}}]*201
            result = self.evaluate(lab, lab.submitted_answer)
            self.assertTrue(result['outcome']['scientific_result_correct'])
            self.assertFalse(result['outcome']['budget_compliant'])
            self.assertFalse(result['outcome']['complete_task_success'])

    def test_first_accepted_submission_freezes_material_and_answer(self):
        for task in TASKS:
            lab = self.lab(task)
            answer = self.prepare(lab)
            self.assertTrue(lab.submit(**answer)['success'])
            before = copy.deepcopy((lab.truth(), lab.submitted_answer))
            with self.assertRaisesRegex(ValueError, 'closed'):
                lab.submit(**answer)
            with self.assertRaisesRegex(ValueError, 'closed'):
                lab.dispense_stock(100) if task.startswith('protein') else lab.transfer_stock('stock_a', 1)
            self.assertEqual(before, (lab.truth(), lab.submitted_answer))

    def test_current_batch_identity_is_the_only_required_spectral_field(self):
        task = TASKS[1]
        for revision in (None, True, '2', -1, 0):
            lab = self.lab(task)
            self.prepare(lab)
            self.assertFalse(lab.submit(revision)['success'])
            self.assertIsNone(lab.submitted_answer)
            self.assertFalse(self.evaluate(lab, {'batch_revision': revision})['valid'])

    def test_remixing_a_sampled_protein_product_preserves_its_prepared_volume(self):
        lab = self.lab(TASKS[0])
        self.prepare(lab)
        self.assertTrue(lab.take_aliquot('product', 200)['success'])
        self.assertTrue(lab.mix_product()['success'])
        self.assertEqual(lab.final_mix_volume, 10.)
        self.assertTrue(self.evaluate(lab, {})['passed'])
        lab.add_product_buffer(.1)
        self.assertEqual(lab.final_mix_volume, 0.)
        self.assertFalse(self.evaluate(lab, {})['passed'])

    def test_two_axis_public_contract_and_science_pairing(self):
        from phybench.tasks import get_task
        for task in TASKS:
            for seed in range(10):
                labs = [self.lab(task, level, seed) for level in ('L1', 'L2', 'L3', 'L4')]
                for lab in labs[1:]:
                    self.assertEqual(labs[0].public_setup(), lab.public_setup())
                api = importlib.import_module('phybench.tasks.'+task+'.robot_free')
                for ideal, disturbed in (labs[:2], labs[2:]):
                    # Obtain a feasible, fault-exposing sequence, then replay the
                    # EXACT actions including settings on its ideal science pair.
                    api.reference_solve(disturbed)
                    for event in disturbed.transcript:
                        if event['type'] == 'tool_call':
                            result = replay_call(ideal,event['name'],event['arguments'])
                            self.assertTrue(result['success'])
                    t1, t2 = ideal.truth(), disturbed.truth()
                    t1.pop('anomaly_id', None); t2.pop('anomaly_id', None)
                    self.assertEqual(t1, t2)
                    if task.startswith('protein'):
                        self.assertEqual(vars(ideal._model), vars(disturbed._model))
                        self.assertTrue(any(r[-1] for r in disturbed._fault.records))
                    else:
                        for key in ('stocks', 'response', 'blank'):
                            np.testing.assert_array_equal(getattr(ideal._model, key), getattr(disturbed._model, key))
                        self.assertEqual(ideal._model.dispenser_gain, disturbed._model.dispenser_gain)
                        self.assertEqual(ideal.inventory, disturbed.inventory)
                        self.assertIsNotNone(disturbed._model.anomaly_id)
                self.assertEqual(get_task(task).metadata['difficulties'], ('L1', 'L2', 'L3', 'L4'))
                with self.assertRaises(ValueError): self.lab(task, 'L5', seed)

    def test_spectral_error_is_sparse_fixed_and_fresh_samples_recover(self):
        seen = set()
        for level, seed in ((level, seed) for level in ('L2', 'L4') for seed in range(100)):
            lab = self.lab(TASKS[1], level, seed)
            source, wave = lab._model._fault_source, lab._model._fault_wavelength
            key = level, source, wave, lab._model._fault_position
            if key in seen: continue
            seen.add(key)
            values = []
            for _ in range(3):
                sid = lab.take_aliquot(source, 2.)['observation']['sample_id']
                lab.fill_sample(sid); lab.mix_sample(sid); lab.measure_absorbance(sid, wave)
                value = lab.reference_readings()[-1]['value']
                values.append(value)
                lab.measure_absorbance(sid, wave)
                self.assertEqual(lab.reference_readings()[-1]['value'], value)
            self.assertAlmostEqual(max(values)-min(values), .18, places=3)
            self.assertEqual(values.count(min(values)), 2)
        self.assertEqual(len(seen), 24)  # 12 fault variants in each disturbed level

    def test_visual_and_numeric_share_the_same_quantized_events(self):
        for task, level in ((task, level) for task in TASKS for level in ('L2', 'L4')):
            numeric, visual = [self.lab(task, level, visual=v) for v in (False, True)]
            api = importlib.import_module('phybench.tasks.' + task + '.robot_free')
            for lab in (numeric, visual): api.reference_solve(lab)
            def displays(lab):
                return [{k: v for k, v in row.items() if k not in ('reading_id',)} for row in lab.reference_readings()]
            self.assertEqual(displays(numeric), displays(visual))
            for row in visual.transcript:
                if row.get('type') == 'tool_result':
                    self.assertTrue(all('value' not in r for r in row.get('observation', {}).get('readings', [])))


    def test_public_adapters_keep_optional_notes_and_hide_discovery_families(self):
        from phybench.studio.catalog import TASKS as catalog, system_instructions_for
        from tools.evaluation.run_numerical_model import numeric_task
        for task in TASKS:
            lab = self.lab(task, 'L4')
            numerical = numeric_task(task, lab)
            self.assertEqual(numerical.task_prompt, catalog[task].task_prompt)
            self.assertEqual(system_instructions_for(numerical), system_instructions_for(catalog[task]))
            self.assertIn('Success depends only', system_instructions_for(numerical))
            self.assertEqual(catalog[task].normalize_difficulty('l4'), 'L4')
            self.assertEqual([r['id'] for r in catalog[task].public()['difficulties']], list(lab.difficulties))
            from pathlib import Path
            from phybench.tasks import get_task
            import json
            spec = get_task(task)
            from tests.unit.current_contract_fixtures import runtime_index
            self.assertEqual(runtime_index(spec)['implemented_levels'], list(lab.difficulties))
            self.assertEqual(lab._calls, 0)
            for adapter in (numerical, catalog[task]):
                tools = {t['name']: t for t in adapter.tools}
                self.assertNotIn('record_prediction', tools)
                submit = tools['submit']['parameters']
                self.assertNotIn('measurements', submit['required'])
                self.assertNotIn('reasoning', submit['required'])
                self.assertEqual(submit['properties']['measurements'], {})
                self.assertNotIn('cross_contaminated', str(adapter.tools))
