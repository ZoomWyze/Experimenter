import copy,tempfile,unittest
from pathlib import Path
from phybench.tasks.resistivity_interface_identification.robot_free import create_lab,create_visual_lab,reference_solve,evaluate_episode

class ResistivityInterfaceTests(unittest.TestCase):
    def test_counterfactual_calculator_is_public_and_specimen_independent(self):
        with tempfile.TemporaryDirectory() as d:
            labs=[factory(seed=seed,difficulty=level,output_dir=Path(d)/str(index))
                  for index,(factory,seed,level) in enumerate(((create_lab,3,'L1'),(create_lab,4,'L3'),(create_visual_lab,5,'L2')))]
            args=dict(rho_upper=100.,rho_lower=30.,depth_m=4.,dip_deg=10.,arrays=[dict(center_m=0,spacing_m=4)])
            outputs=[]
            for lab in labs:
                lab.state_hypothesis('Compare candidate forward models before measuring.')
                before=copy.deepcopy(lab.scene_state());calls=lab._calls
                # A candidate computation must work even when specimen access is forbidden.
                class NoSpecimen:
                    def __getattr__(self,name):raise AssertionError('calculator accessed specimen')
                lab._model=NoSpecimen()
                result=lab.calculate_response(**args)
                self.assertTrue(result['success']);self.assertEqual(lab._calls,calls+1)
                self.assertEqual(lab.scene_state(),before);self.assertEqual(lab.events,[])
                self.assertEqual(result['observation']['readings'],[])
                outputs.append(result['observation']['synthetic_responses'])
                invalid=dict(args,arrays=args['arrays']+[dict(center_m=1,spacing_m=4)])
                self.assertFalse(lab.calculate_response(**invalid)['success'])
                self.assertEqual(lab.scene_state(),before)
            self.assertEqual(outputs[0],outputs[1]);self.assertEqual(outputs[0],outputs[2])
    def test_reference_and_evidence_counterexamples(self):
        with tempfile.TemporaryDirectory() as d:
            lab=create_lab(seed=7,difficulty='L3',output_dir=Path(d));answer=reference_solve(lab)
            self.assertTrue(evaluate_episode(lab,answer)['passed']);self.assertLessEqual(lab._calls,200)
            for key in ('rho_upper', 'rho_lower', 'depth_m', 'dip_deg'):
                bad=copy.deepcopy(answer);bad[key]=float(answer[key])*1.5+3
                self.assertFalse(evaluate_episode(lab,bad)['passed'],key)
            bad=copy.deepcopy(answer);bad['measurements']=[];self.assertFalse(evaluate_episode(lab,bad)['passed'])
            bad=copy.deepcopy(answer);bad['measurements']=answer['measurements'][:4]*30;self.assertFalse(evaluate_episode(lab,bad)['passed'])
            prediction=lab.predictions[0];saved=dict(prediction);prediction['voltage_mv']+=10
            self.assertIn('prospective_validation',[c['id'] for c in evaluate_episode(lab,answer)['outcome']['evidence_checks'] if not c['passed']]);prediction.update(saved)
            first_ids=set(lab.events[0]['reading_ids']);bad=copy.deepcopy(answer);bad['measurements']=[r for r in bad['measurements'] if r['reading_id'] not in first_ids]
            self.assertFalse(evaluate_episode(lab,bad)['passed'])
    def test_display_error_does_not_change_physics(self):
        with tempfile.TemporaryDirectory() as d:
            a=create_lab(seed=11,difficulty='L1',output_dir=Path(d)/'a');b=create_lab(seed=11,difficulty='L2',output_dir=Path(d)/'b')
            self.assertEqual(a.truth(),b.truth());self.assertEqual(a.public_setup(),b.public_setup())
            a.state_hypothesis('Measure repeatability');b.state_hypothesis('Measure repeatability');a.acquire();b.acquire()
            old=copy.deepcopy(b.privileged_reference_readings());b.read_instruments();self.assertEqual(old,b.privileged_reference_readings())
            b.acquire();self.assertEqual([r['value'] for r in a.privileged_reference_readings()],[r['value'] for r in b.privileged_reference_readings()[4:]])
    def test_visual_reply_cannot_leak_values(self):
        with tempfile.TemporaryDirectory() as d:
            lab=create_visual_lab(seed=4,difficulty='L1',output_dir=Path(d));lab.state_hypothesis('Measure polarity');result=lab.acquire()
            self.assertTrue(result['success']);self.assertTrue(all('value' not in r for r in result['observation']['readings']))
    def test_invalid_input_is_atomic(self):
        with tempfile.TemporaryDirectory() as d:
            lab=create_lab(seed=3,difficulty='L1',output_dir=Path(d));before=lab.scene_state();self.assertFalse(lab.set_current(float('nan'))['success']);self.assertEqual(before,lab.scene_state())
