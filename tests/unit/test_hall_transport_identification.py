import copy,tempfile,unittest
from pathlib import Path
from phybench.tasks.hall_transport_identification.robot_free import create_lab,create_visual_lab,reference_solve,evaluate_episode

class HallTransportTests(unittest.TestCase):
    def test_absent_channel_wrong_submission_is_serializable_failure(self):
        import json
        with tempfile.TemporaryDirectory() as d:
            lab=create_lab(seed=7,difficulty='L2',output_dir=d)
            answer=reference_solve(lab)
            answer.update(carrier_family='three_channel',density_middle=1.,mobility_middle=1.)
            result=evaluate_episode(lab,answer)
            self.assertFalse(result['passed'])
            self.assertIn('accuracy_density_middle',result['failed_gates'])
            self.assertIn('accuracy_mobility_middle',result['failed_gates'])
            json.dumps(result,allow_nan=False)
    def test_counterfactual_calculator_has_no_specimen_or_evidence_access(self):
        with tempfile.TemporaryDirectory() as d:
            outputs=[]
            for index,(factory,level) in enumerate(((create_lab,'L1'),(create_visual_lab,'L3'))):
                lab=factory(seed=index,difficulty=level,output_dir=Path(d)/str(index))
                lab.state_hypothesis('Compare candidate tensors.')
                class NoSpecimen:
                    def __getattr__(self,name):raise AssertionError('specimen access')
                lab._model=NoSpecimen();before=copy.deepcopy(lab.scene_state());calls=lab._calls
                args=dict(density_fast=1.,density_slow=1.3,mobility_fast=2.2,mobility_slow=.5,
                          carrier_family='two_electron',contact_mix=.03,offset_mv=.1,
                          conditions=[dict(field_t=-1.,current_ma=.2),dict(field_t=1.,current_ma=-.2)])
                result=lab.calculate_response(**args)
                self.assertTrue(result['success']);self.assertEqual(lab._calls,calls+1)
                self.assertEqual(lab.scene_state(),before);self.assertEqual(lab.reference_readings(),[])
                self.assertEqual(result['observation']['readings'],[])
                outputs.append(result['observation']['synthetic_responses'])
                self.assertFalse(lab.calculate_response(**dict(args,conditions=args['conditions']+[dict(field_t=3.,current_ma=.2)]))['success'])
                self.assertEqual(lab.scene_state(),before)
            self.assertEqual(*outputs)

    def test_reference_and_evidence_counterexamples(self):
        with tempfile.TemporaryDirectory() as d:
            lab=create_lab(seed=7,difficulty='L3',output_dir=Path(d));answer=reference_solve(lab)
            self.assertTrue(evaluate_episode(lab,answer)['passed']);self.assertLessEqual(lab._calls,200)
            for key in ('density_fast', 'density_slow', 'mobility_fast', 'mobility_slow','density_middle','mobility_middle'):
                bad=copy.deepcopy(answer);bad[key]=float(answer[key])*1.5+3
                self.assertFalse(evaluate_episode(lab,bad)['passed'],key)
            bad=copy.deepcopy(answer);bad['measurements']=[];self.assertFalse(evaluate_episode(lab,bad)['passed'])
            bad=copy.deepcopy(answer);bad['measurements']=answer['measurements'][:4]*30;self.assertFalse(evaluate_episode(lab,bad)['passed'])
            prediction=lab.predictions[0];saved=dict(prediction);prediction['transverse_mv']+=10
            self.assertIn('prospective_validation',evaluate_episode(lab,answer)['failed_gates']);prediction.update(saved)
            first_ids=set(lab.events[0]['reading_ids']);bad=copy.deepcopy(answer);bad['measurements']=[r for r in bad['measurements'] if r['reading_id'] not in first_ids]
            self.assertFalse(evaluate_episode(lab,bad)['passed'])
    def test_display_error_does_not_change_physics(self):
        with tempfile.TemporaryDirectory() as d:
            a=create_lab(seed=11,difficulty='L1',output_dir=Path(d)/'a');b=create_lab(seed=11,difficulty='L2',output_dir=Path(d)/'b')
            self.assertEqual(a.truth(),b.truth());self.assertEqual(a.public_setup(),b.public_setup())
            a.state_hypothesis('Measure repeatability');b.state_hypothesis('Measure repeatability');a.acquire();b.acquire()
            old=copy.deepcopy(b.reference_readings());b.read_instruments();self.assertEqual(old,b.reference_readings())
            b.acquire();self.assertEqual([r['value'] for r in a.reference_readings()],[r['value'] for r in b.reference_readings()[4:]])
    def test_visual_reply_cannot_leak_values(self):
        with tempfile.TemporaryDirectory() as d:
            lab=create_visual_lab(seed=4,difficulty='L1',output_dir=Path(d));lab.state_hypothesis('Measure polarity');result=lab.acquire()
            self.assertTrue(result['success']);self.assertTrue(all('value' not in r for r in result['observation']['readings']))
    def test_invalid_input_is_atomic(self):
        with tempfile.TemporaryDirectory() as d:
            lab=create_lab(seed=3,difficulty='L1',output_dir=Path(d));before=lab.scene_state();self.assertFalse(lab.set_current(float('nan'))['success']);self.assertEqual(before,lab.scene_state())

    def test_third_channel_tensor_and_zero_density_limit(self):
        import numpy as np
        from phybench.tasks.hall_transport_identification.physics import E,resistivity
        b=np.array([-.8,0.,1.7]);n=[.9,1.1,.7];u=[3.1,.35,1.2];sign=[-1,1,-1]
        sx=sum(E*ni*1e20*ui/(1+(ui*b)**2) for ni,ui in zip(n,u))
        sy=sum(E*ni*1e20*si*ui**2*b/(1+(ui*b)**2) for ni,ui,si in zip(n,u,sign))
        rx,ry=resistivity(b,n[0],n[1],u[0],u[1],'three_channel',n[2],u[2])
        np.testing.assert_allclose(rx,sx/(sx*sx+sy*sy),rtol=1e-13)
        np.testing.assert_allclose(ry,sy/(sx*sx+sy*sy),rtol=1e-13)
        a=resistivity(b,.9,1.1,3.1,.35,'electron_hole')
        c=resistivity(b,.9,1.1,3.1,.35,'three_channel',0,1.2)
        np.testing.assert_allclose(a,c,rtol=1e-13)

    def test_invalid_middle_channel_is_atomic(self):
        with tempfile.TemporaryDirectory() as d:
            lab=create_lab(seed=3,difficulty='L3',output_dir=Path(d));lab.state_hypothesis('Compare candidate models')
            before=lab.scene_state()
            args=dict(density_fast=1.,density_slow=1.,mobility_fast=2.2,mobility_slow=.5,carrier_family='three_channel',contact_mix=.03,offset_mv=0,conditions=[dict(field_t=1.,current_ma=1.)],density_middle=1.,mobility_middle=.4)
            self.assertFalse(lab.calculate_response(**args)['success']);self.assertEqual(lab.scene_state(),before)
            self.assertTrue(lab.calculate_response(**dict(args,mobility_middle=1.2))['success']);self.assertEqual(lab.scene_state(),before)
            self.assertFalse(lab.calculate_response(**dict(args,carrier_family='two_electron',mobility_middle=1.2))['success'])
