from tests.unit.diagnosis_result_cases import assert_diagnosis_case
"""Adversarial regressions for scientific success AND acquired evidence."""
import copy
import importlib
import tempfile
import unittest
from pathlib import Path

TASKS = ('buffer_prep', 'spectral_mixture_prep', 'refraction', 'ph_meter_fault', 'rc_circuit_fault')


class EvidenceProtocolTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.fixtures = {}
        for name in TASKS:
            api = importlib.import_module(f'phybench.tasks.{name}.robot_free')
            lab = api.create_lab(seed=0, difficulty='L3', output_dir=Path(cls.tmp.name)/name)
            api.reference_solve(lab)
            cls.fixtures[name] = (api, lab)

    @classmethod
    def tearDownClass(cls): cls.tmp.cleanup()

    def fixture(self, name):
        api, lab = self.fixtures[name]
        lab = copy.deepcopy(lab)
        return api, lab, lab.submitted_answer

    def test_correct_science_without_acquisitions_fails(self):
        for name in TASKS:
            with self.subTest(task=name):
                api, lab, answer = self.fixture(name)
                self.assertTrue(api.evaluate_episode(lab, answer)['passed'])
                if name == 'buffer_prep': lab._current()['readings'] = []
                elif name == 'spectral_mixture_prep': lab.exposures = []
                elif name in ('refraction', 'ph_meter_fault'): lab._measurements = []
                else: lab.records = []
                r = api.evaluate_episode(lab, answer)
                self.assertTrue(r['outcome']['scientific_result_correct'])
                if r['evaluation_protocol']=='scientific-result-only-v1':
                    self.assertIsNone(r['outcome']['evidence_sufficient'])
                    self.assertTrue(r['outcome']['complete_task_success'])
                else:
                    self.assertFalse(r['outcome']['evidence_sufficient'])
                    self.assertFalse(r['outcome']['complete_task_success'])
                self.assertEqual(r['score_components'], {})

    def test_buffer_needs_fresh_final_state(self):
        api, lab, answer = self.fixture('buffer_prep')
        b = lab._current()
        last = max(r['sequence'] for r in b['readings'] if r['requested_ml'] > 0)
        b['readings'] = [r for r in b['readings'] if r['sequence'] <= last]
        self.assertFalse(api.evaluate_episode(lab, answer)['outcome']['evidence_sufficient'])

    def test_actual_revision_required_but_assay_revision_and_calibration_rank_are_optional(self):
        api, lab, answer = self.fixture('spectral_mixture_prep')
        for sample in lab.samples:
            if sample['source'] == 'product': sample['revision'] -= 1
        lab.exposures = []
        self.assertTrue(api.evaluate_episode(lab, answer)['passed'])
        answer['batch_revision'] -= 1
        self.assertFalse(api.evaluate_episode(lab, answer)['valid'])

    def test_refraction_same_emission_cannot_validate(self):
        api, lab, answer = self.fixture('refraction')
        for row in lab._measurements: row['emission_id'] = row['wavelength_nm']
        self.assertFalse(api.evaluate_episode(lab, answer)['passed'])

    def test_ph_correct_result_without_independent_validation_passes(self):
        assert_diagnosis_case(self,'ph_meter_fault','history')

    def test_rc_correct_result_without_validation_history_passes(self):
        assert_diagnosis_case(self,'rc_circuit_fault','history')

    def test_public_prompt_is_neutral_and_contract_is_in_tools(self):
        from phybench.studio.catalog import TASKS as catalog
        for name in TASKS:
            task = catalog[name]
            for hidden in ('L1', 'L2', 'L3', 'SUBMISSION_CONTRACT', 'reading_id', 'beaker_id'):
                self.assertNotIn(hidden, task.task_prompt)
            submit = next(t for t in task.tools if t['name'] == 'submit')
            if name in ('spectral_mixture_prep','ph_meter_fault','rc_circuit_fault'):
                self.assertNotIn('measurements',submit['parameters']['required'])
            else:self.assertIn('Acquired evidence is required', submit['description'])

    def test_ph_sample_stays_in_certified_domain(self):
        from phybench.tasks.ph_meter_fault.model import PhMeterFaultModel
        for seed in range(200):
            self.assertGreaterEqual(PhMeterFaultModel(seed=seed).sample_ph, 4.)
            self.assertLessEqual(PhMeterFaultModel(seed=seed).sample_ph, 10.)

    def test_visual_acquisition_requires_successful_instrument_capture(self):
        from phybench.robot_free.evidence_receipts import received
        for name in ('buffer_prep', 'spectral_mixture_prep', 'ph_meter_fault', 'rc_circuit_fault'):
            with self.subTest(task=name):
                api = self.fixtures[name][0]
                lab = api.create_visual_lab(seed=0, difficulty='L3', output_dir=Path(self.tmp.name)/('visual-'+name))
                api.reference_solve(lab)
                self.assertTrue(api.evaluate_episode(lab, lab.submitted_answer)['passed'])
                lab._evidence_receipts = set()
                if name in ('ph_meter_fault','rc_circuit_fault'):
                    self.assertIsNone(api.evaluate_episode(lab,lab.submitted_answer)['outcome']['evidence_sufficient'])
                    self.assertTrue(api.evaluate_episode(lab,lab.submitted_answer)['passed']);continue
                self.assertFalse(api.evaluate_episode(lab, lab.submitted_answer)['outcome']['evidence_sufficient'])
                lab.on_capture_succeeded('observe', {'view': 'overview'}, {'camera':'overview','image_path':'fixture.png'})
                self.assertFalse(lab._evidence_receipts)
        api = self.fixtures['ph_meter_fault'][0]
        lab = api.create_visual_lab(seed=0, output_dir=Path(self.tmp.name)/'receipt-ph')
        lab.measure('buffer_4')
        self.assertFalse(received(lab, 0))
        lab.on_capture_succeeded('measure', {}, {})
        self.assertFalse(received(lab, 0))
        lab.on_capture_succeeded('measure', {}, {'camera':'ph_meter','image_path':'fixture.png'})
        self.assertTrue(received(lab, 0))


if __name__ == '__main__': unittest.main()
