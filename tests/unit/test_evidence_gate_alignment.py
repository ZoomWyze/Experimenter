from tests.unit.diagnosis_result_cases import assert_diagnosis_case
"""Scientific alternatives, uncertainty chains and strict acquisition controls."""
import copy
import importlib
import tempfile
import unittest
from pathlib import Path
import numpy as np

class EvidenceGateAlignment(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.fixtures={}
        for task,level in [('spectral_mixture_prep','L2'),('gravity','L2'),
                           ('ph_meter_fault','L3'),('rc_circuit_fault','L1'),('buffer_prep','L1')]:
            api=importlib.import_module(f'phybench.tasks.{task}.robot_free')
            lab=api.create_lab(seed=0,difficulty=level,output_dir=Path(cls.tmp.name)/task)
            api.reference_solve(lab)
            cls.fixtures[task]=(api,lab)
    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()
    def fixture(self,task):
        api,lab=self.fixtures[task]
        lab=copy.deepcopy(lab)
        return api,lab,lab.submitted_answer
    def test_spectral_acquisition_history_does_not_gate_product(self):
        api,lab,answer=self.fixture('spectral_mixture_prep')
        lab.exposures=[]
        for sample in lab.samples:sample['sequence']=-100
        self.assertTrue(api.evaluate_episode(lab,answer)['passed'])
        self.assertFalse(hasattr(lab,'record_prediction'))

    def test_spectral_actual_revision_stays_strict_without_wavelength_coverage(self):
        api,lab,answer=self.fixture('spectral_mixture_prep')
        lab.exposures=lab.exposures[:1]
        self.assertTrue(api.evaluate_episode(lab,answer)['passed'])
        lab.revision+=1
        self.assertFalse(api.evaluate_episode(lab,answer)['valid'])

    def test_gravity_comparison_reports_never_gate_final_results(self):
        api,lab,answer=self.fixture('gravity')
        for value in (None,[0,999],{'malformed':True}):
            answer['comparison_drop_ids']=value
            result=api.evaluate_episode(lab,answer)
            self.assertTrue(result['passed'])
            self.assertIsNone(result['outcome']['evidence_sufficient'])
    def test_ph_final_curve_without_validation_record(self):
        assert_diagnosis_case(self,'ph_meter_fault','history')
    def test_ph_whole_domain_curve_precision(self):
        assert_diagnosis_case(self,'ph_meter_fault','curve')
    def test_rc_correct_answer_does_not_need_fit_history(self):
        assert_diagnosis_case(self,'rc_circuit_fault','history')
    def test_rc_prediction_tool_retired(self):
        assert_diagnosis_case(self,'rc_circuit_fault','public')
    def test_rc_actual_terminal_state_remains_required(self):
        assert_diagnosis_case(self,'rc_circuit_fault','terminal')
    def test_buffer_display_allowance_does_not_relax_real_product(self):
        from phybench.tasks.buffer_prep.evidence import verify
        api,lab,answer=self.fixture('buffer_prep')
        b=lab._current()
        last=max(r['sequence'] for r in b['readings'] if r['requested_ml']>0)
        for row in b['readings']:
            if row['sequence']>=last:row['ph_display']=lab.target_ph+.07
        self.assertTrue(next(c for c in verify(lab,answer) if c['id']=='final_reading_corroborated')['passed'])
        b['delivered_ml']=lab._model.volume_for_ph(lab.target_ph+.06)
        self.assertFalse(api.evaluate_episode(lab,answer)['outcome']['scientific_result_correct'])
    def test_gravity_and_refraction_share_declared_display_grids(self):
        _,lab,_=self.fixture('gravity')
        for r in lab.displayed:self.assertAlmostEqual(r['height_m']/.005,round(r['height_m']/.005))
        from phybench.tasks.refraction.robot_free import create_lab
        lab=create_lab(seed=0,difficulty='L2',output_dir=Path(self.tmp.name)/'ray-grid')
        for angle in (0.,30.,55.):
            lab.set_incident_angle(angle);lab.emit_laser();lab.read_ray_points()
        for r in lab.measurements:
            a=r['displayed_refracted_angle_deg']
            if a is not None:self.assertAlmostEqual(a/.5,round(a/.5))
    def test_refraction_model_corrected_alternative_controls(self):
        from phybench.tasks.refraction.robot_free import create_lab
        from phybench.tasks.refraction.evidence import verify as challenge_checks
        lab=create_lab(seed=0,difficulty='L2',output_dir=Path(self.tmp.name)/'ray-controls')
        for angle in (30.,40.,55.):
            lab.set_incident_angle(angle);lab.emit_laser();lab.read_ray_points()
        answer={'cauchy_a':lab._model.cauchy_a,'cauchy_b_um2':0.}
        self.assertTrue(next(c for c in challenge_checks(lab,answer) if c['id']=='all_displayed_rays_resolved')['passed'])
        lab._measurements=lab._measurements[:2]
        self.assertFalse(next(c for c in challenge_checks(lab,answer) if c['id']=='all_displayed_rays_resolved')['passed'])

if __name__=='__main__':unittest.main()
