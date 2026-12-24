from tests.unit.outcome_cases import assert_outcome_case
"""End-to-end L2 display anomalies, independent acquisitions and submitted evidence."""
import copy
import importlib
import tempfile
import unittest
import os
from pathlib import Path
from phybench.tasks import get_task


TASKS = (
    'string_resonance_identification', 'spectral_mixture_prep', 'rc_circuit_fault',
    'fruit_amino_acid_diagnosis', 'gas_seal_diagnosis', 'conductometric_kinetics',
    'calorimeter_fault_diagnosis', 'batch_distillation_prep',
)


class EightL2DisplayContractTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name)

    def lab(self, task, level='L2', visual=False, seed=0):
        module = importlib.import_module('phybench.tasks.' + task + '.robot_free')
        factory = module.create_visual_lab if visual else module.create_lab
        return module, factory(seed=seed, difficulty=level, output_dir=self.directory)

    def test_all_eight_real_anomalies_require_original_and_fresh_evidence(self):
        for task in TASKS:
            selected=os.environ.get('PHYBENCH_CONFORMANCE_TASKS','').split(',')
            if selected!=[''] and task not in selected:continue
            for visual in (False, True):
                with self.subTest(task=task, visual=visual):
                    module, lab = self.lab(task, visual=visual)
                    module.reference_solve(lab)
                    answer = copy.deepcopy(lab._submitted_answer)
                    result = module.evaluate_episode(lab, answer)
                    self.assertTrue(result['passed'], result['failed_gates'])
                    if get_task(task).metadata.get('evaluation_protocol')=='scientific-result-only-v1':
                        answer['measurements']={'foreign':'optional'}
                        self.assertTrue(module.evaluate_episode(lab,answer)['passed'])
                        self.assertIsNone(result['outcome']['evidence_sufficient'])
                        continue
                    if task in ('spectral_mixture_prep','rc_circuit_fault'):
                        assert_outcome_case(self,task,'no_report','L2')
                        assert_outcome_case(self,task,'corrupt_report','L2')
                        continue
                    anomaly_id = getattr(lab, 'anomaly_id', None) or lab._model.anomaly_id
                    self.assertIsNotNone(anomaly_id)
                    original = next(r for r in lab.reference_readings() if r['reading_id'] == anomaly_id)
                    self.assertIn(anomaly_id, {r['reading_id'] for r in answer['measurements']})
                    omitted = copy.deepcopy(answer)
                    omitted['measurements'] = [r for r in omitted['measurements'] if r['reading_id'] != anomaly_id]
                    rejected = module.evaluate_episode(lab, omitted)
                    self.assertFalse(rejected['passed'])
                    if task == 'conductometric_kinetics':
                        self.assertFalse(rejected['outcome']['evidence_sufficient'])
                    else:
                        self.assertTrue(any(g['kind']=='repeat' and not g['passed'] for g in rejected['hard_gates']))
                    # Reusing the suspect identity cannot replace later acquisitions.
                    reused = copy.deepcopy(answer)
                    reused['measurements'] = [r for r in reused['measurements']
                        if r['instrument'] != original['instrument'] or r['reading_id'] == anomaly_id]
                    reused['measurements'].extend([copy.deepcopy(original)] * 3)
                    rejected = module.evaluate_episode(lab, reused)
                    self.assertFalse(rejected['passed'])
                    if task == 'conductometric_kinetics':
                        self.assertFalse(rejected['outcome']['evidence_sufficient'])
                    else:
                        self.assertTrue(any(g['kind']=='repeat' and not g['passed'] for g in rejected['hard_gates']))

    def test_instrument_state_preserves_paired_physics_and_reopening(self):
        for task, instrument, offset in (
            ('conductometric_kinetics', 'conductivity', .25),
            ('calorimeter_fault_diagnosis', 'temperature', 1.2),
        ):
            if task=='calorimeter_fault_diagnosis':
                from tests.unit.diagnosis_fourth_cases import calorimeter_case
                calorimeter_case(self,'history');continue
            for level in ('L1', 'L2', 'L3'):
                for visual in (False, True):
                    with self.subTest(task=task, level=level, visual=visual):
                        _, lab = self.lab(task, level, visual)
                        before = lab.truth()
                        for acquisition in range(3):
                            if task == 'conductometric_kinetics':
                                lab.measure_standard(1.41)
                                physical = 1.41 + lab._model.hidden['conductivity_offset']
                                resolution = .01
                            else:
                                lab.reference_bath()
                                lab.wait(4)
                                physical = lab.probe
                                resolution = .02
                            expected = round(physical / resolution) * resolution
                            if level == 'L2' and acquisition == 0:
                                expected += offset
                            rows = lab.reference_readings()
                            row = next(r for r in reversed(rows) if r['instrument'] == instrument)
                            self.assertAlmostEqual(row['value'], expected)
                            snapshot = copy.deepcopy(rows)
                            lab.scene_state()
                            if not visual:
                                lab.read_instruments()
                            self.assertEqual(lab.reference_readings(), snapshot)
                            state = lab.scene_state()['instrument_records']
                            self.assertEqual(next(r['value'] for r in state if r['instrument']==instrument), row['value'])
                        self.assertEqual(before, lab.truth())
                        self.assertEqual(lab._model.anomaly_id is not None, level == 'L2')
            _, a = self.lab(task, 'L1')
            _, b = self.lab(task, 'L2')
            self.assertEqual(a.truth(), b.truth())
            self.assertEqual(a.public_setup(), b.public_setup())

    def test_calorimeter_final_result_has_no_bath_repeat_gate(self):
        from tests.unit.diagnosis_fourth_cases import calorimeter_case
        calorimeter_case(self,'history')

    def test_fruit_repeat_needs_aliquot_volume_evidence(self):
        module, lab = self.lab('fruit_amino_acid_diagnosis')
        module.reference_solve(lab)
        answer = copy.deepcopy(lab._submitted_answer)
        suspect = next(r for r in lab.reference_readings() if r['reading_id']==lab._model.anomaly_id)
        volume_id = lab.samples[suspect['sample_id']]['aliquot_id']
        answer['measurements'] = [r for r in answer['measurements'] if r['reading_id']!=volume_id]
        result = module.evaluate_episode(lab, answer)
        self.assertFalse(result['passed'])
        self.assertTrue(any(g['id']=='independent_repeat' and not g['passed'] for g in result['hard_gates']))

    def test_fruit_whole_fraction_anomaly_can_be_resolved_by_fresh_aliquot(self):
        module, lab = self.lab('fruit_amino_acid_diagnosis')
        lab.state_hypothesis('An isolated peak error can be checked independently.')
        raw = lab.take_sample(source='fruit')['observation']['sample_id']
        source = lab.extract_sample(sample_id=raw, method='shake')['observation']['extract_sample_id']
        lab.measure_peak(sample_id=source)
        child = lab.take_aliquot(sample_id=source, volume_ml=.5)['observation']['sample_id']
        lab.measure_peak(sample_id=child)
        answer = dict(recovered_umol=0., measurements=[
            {k:r[k] for k in ('reading_id','instrument','value','unit')} for r in lab.reference_readings()])
        result = module.evaluate_episode(lab, answer)
        self.assertTrue(next(g['passed'] for g in result['hard_gates'] if g['id']=='independent_repeat'))
        self.assertFalse(result['passed'])  # A repeat cannot replace the full scientific design.
