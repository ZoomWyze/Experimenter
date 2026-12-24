"""Current beam response and fixed display events; no retired evidence gates."""
import copy
import tempfile
import unittest
import numpy as np
from phybench.tasks.cantilever_elasticity_identification import robot_free as api
from phybench.tasks.cantilever_elasticity_identification.model import deflection_mm

class CantileverContracts(unittest.TestCase):
    def test_reference_twenty_seeds_four_levels_two_tracks_and_independent_seed(self):
        with tempfile.TemporaryDirectory() as folder:
            for seed in list(range(20))+[298]:
                for level in ('L1','L2','L3','L4'):
                    for visual in (False,True):
                        lab=(api.create_visual_lab if visual else api.create_lab)(seed=seed,difficulty=level,output_dir=folder)
                        answer=api.reference_solve(lab);result=api.evaluate_episode(lab,answer)
                        self.assertTrue(result['passed'],(seed,level,visual,result['failed_gates']))
                        self.assertLessEqual(result['diagnostics']['tool_requests'],200)
                        self.assertIsNone(result['outcome']['evidence_sufficient'])

    def test_shared_beam_parameter_refit_does_not_explain_support_response(self):
        lengths=np.array([100.,140.,180.,220.]);x=(lengths/1000)**3
        y=np.array([deflection_mm(1.,length,20,2,75,100) for length in lengths])
        a=float(x@y/(x@x));self.assertGreater(float(np.max(abs(a*x-y))),.01)
        for length in lengths:self.assertAlmostEqual(deflection_mm(1.5,length,20,2,75,100),1.5*deflection_mm(1,length,20,2,75,100))

    def test_pairing_keeps_physical_scene_separate_from_fixed_display_fault(self):
        with tempfile.TemporaryDirectory() as folder:
            for ideal,real in (('L1','L2'),('L3','L4')):
                a=api.create_lab(seed=7,difficulty=ideal,output_dir=folder);b=api.create_lab(seed=7,difficulty=real,output_dir=folder)
                self.assertEqual(a._model.modulus_gpa,b._model.modulus_gpa)
                self.assertEqual(a._model.clamp_nm_per_rad,b._model.clamp_nm_per_rad)
                for lab in (a,b):lab.measure_geometry();lab.set_length(180);lab.unload();lab.set_load(1);lab.acquire_deflection()
                self.assertEqual(a.scene_state()['physical_tip_deflection_mm'],b.scene_state()['physical_tip_deflection_mm'])
                from phybench.core.sparse_observation import sparse_fault
                fault_idx=next(i for i in range(3) if sparse_fault(7,'cantilever_elasticity_identification',i))
                value=b._model.display(1,180,fault_idx);self.assertEqual(value,b._model.display(1,180,fault_idx))
                self.assertGreater(value-a._model.display(1,180,fault_idx),.04)
                old=copy.deepcopy(b._displayed);b.scene_state();b.read_instruments();self.assertEqual(old,b._displayed)

    def test_optional_tables_do_not_gate_success_and_wrong_review_does(self):
        with tempfile.TemporaryDirectory() as folder:
            lab=api.create_lab(seed=7,difficulty='L4',output_dir=folder);api.reference_solve(lab)
            answer=copy.deepcopy(lab.submitted_answer);answer['measurements']={'foreign':'wrong'}
            self.assertTrue(api.evaluate_episode(lab,answer)['passed'])
            answer['measurement_assessment']={'anomaly_detected':False,'affected_readings':[]}
            self.assertFalse(api.evaluate_episode(lab,answer)['passed'])

    def test_controls_under_load_reject_without_mutation(self):
        with tempfile.TemporaryDirectory() as folder:
            lab=api.create_lab(seed=4,output_dir=folder);lab.set_length(100);lab.unload();lab.set_load(1)
            state=(lab.length_mm,lab.load_n,lab.zero_id)
            self.assertFalse(lab.set_length(140)['success']);self.assertFalse(lab.set_load(.5)['success'])
            self.assertEqual(state,(lab.length_mm,lab.load_n,lab.zero_id))

    def test_over_budget_preserves_science_but_blocks_success(self):
        with tempfile.TemporaryDirectory() as folder:
            lab=api.create_lab(seed=7,difficulty='L1',output_dir=folder);api.reference_solve(lab)
            lab._transcript.extend(dict(type='tool_call',name='help') for _ in range(201))
            result=api.evaluate_episode(lab,lab.submitted_answer)
            self.assertTrue(result['outcome']['scientific_result_correct']);self.assertFalse(result['passed'])

if __name__=='__main__':unittest.main()
