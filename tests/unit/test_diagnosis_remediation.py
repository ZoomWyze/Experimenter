"""Scientific counterexamples and instrument changes from the full diagnosis review."""
from tests.unit.current_contract_fixtures import evaluate_fixture
import copy
import importlib
import tempfile
import unittest
from pathlib import Path
import numpy as np
from phybench.tasks import get_task


class DiagnosisRemediationTests(unittest.TestCase):
    def lab(self,task,level='L4',seed=71,visual=False):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        api=importlib.import_module('phybench.tasks.'+task+'.robot_free')
        return (api.create_visual_lab if visual else api.create_lab)(seed=seed,difficulty=level,output_dir=tmp.name)

    def fixture(self,group,lab):
        module=importlib.import_module('tests.unit.test_diagnosis_'+group+'_two_result_only')
        answer=module.answer_for(lab);module.restore(lab)
        return answer

    def evaluate(self,lab,answer):
        return evaluate_fixture(lab,answer)

    def test_venturi_calibration_checks_curve_and_cannot_ignore_a(self):
        for level in get_task('venturi_meter_fault_diagnosis').metadata['difficulties']:
            lab=self.lab('venturi_meter_fault_diagnosis',level)
            answer=self.fixture('next',lab)
            wrong=copy.deepcopy(answer);wrong['a_pa_per_l_min']=100.
            self.assertFalse(self.evaluate(lab,wrong)['passed'])
            # Both scalar errors independently pass, but their combined curve fails.
            wrong=copy.deepcopy(answer);wrong['a_pa_per_l_min']+=1.9;wrong['b_pa_per_l_min_squared']+=.9
            result=self.evaluate(lab,wrong)
            checks={c['id']:c['passed'] for c in result['outcome']['checks']}
            self.assertTrue(checks['flow_pressure_calibration']);self.assertFalse(checks['flow_pressure_curve'])

    def test_assay_rapid_tau_requires_quantitative_answer(self):
        for seed in range(30):
            lab=self.lab('coupled_assay_diagnosis',seed=seed)
            if lab.truth()['activation']=='rapid' and abs(lab.truth()['activation_s']-3)>.4:break
        answer=self.fixture('fifth',lab);answer['activation_s']=3.
        self.assertFalse(self.evaluate(lab,answer)['passed'])

    def test_assay_early_times_are_atomic_public_and_displayed_identically(self):
        numeric=self.lab('coupled_assay_diagnosis');visual=self.lab('coupled_assay_diagnosis',visual=True)
        times=[0,.5,1,2,3,4,6,8,10,12,16,20]
        for lab in (numeric,visual):
            lab.prepare_sample('reaction',.6);lab.start_assay(1.)
            self.assertFalse(lab.acquire(20,[0,1,1,20])['success'])
            self.assertFalse(lab.sample['acquired'])
            self.assertTrue(lab.acquire(20,times)['success'])
            self.assertEqual(len(lab.events[-1]['ids']),24)
        self.assertEqual([{k:v for k,v in r.items() if k!='reading_id'} for r in numeric._displayed],
                         [{k:v for k,v in r.items() if k!='reading_id'} for r in visual._displayed])
        from phybench.tasks.coupled_assay_diagnosis.model import progress
        t,y=progress(numeric._model.initial,duration=20,sample_times=times)
        np.testing.assert_allclose(y[1]+y[2]+y[3],.6,atol=1e-8)
        self.assertEqual(list(t),times)

    def test_ph_independent_standards_reject_a_three_point_interpolant(self):
        lab=self.lab('ph_meter_fault');answer=self.fixture('third',lab)
        self.assertEqual(len(lab.public_setup()['solutions']),8)
        c=lab.truth()['response_coefficients']
        # x*(x^2-9) vanishes at original standards 4,7,10 but differs inside.
        wrong=copy.deepcopy(answer);wrong['response_coefficients']=[c[0],c[1]-.09,c[2],c[3]+.01]
        for x in (-3,0,3):
            self.assertAlmostEqual(np.polynomial.polynomial.polyval(x,c),np.polynomial.polynomial.polyval(x,wrong['response_coefficients']))
        self.assertFalse(self.evaluate(lab,wrong)['passed'])
        # Higher-degree, scientifically equivalent answers are accepted.
        answer['response_coefficients']+= [0.,0.,0.]
        self.assertTrue(self.evaluate(lab,answer)['passed'])

    def test_opamp_amplitude_correct_phase_or_slew_or_clip_wrong_fails(self):
        lab=self.lab('opamp_distortion_diagnosis');answer=self.fixture('fourth',lab)
        self.assertTrue(self.evaluate(lab,answer)['passed'])
        for field,value in [('phase_time_constants_s',[0.,0.]),('slew_rate_v_per_us',.1),('clipping_limits_v',[-8.,8.])]:
            wrong=copy.deepcopy(answer);wrong[field]=value
            self.assertFalse(self.evaluate(lab,wrong)['passed'],field)
        answer['phase_time_constants_s'].reverse()
        self.assertTrue(self.evaluate(lab,answer)['passed'])
        for name in ('phase_time_constants_s','slew_rate_v_per_us','clipping_limits_v'):
            wrong=copy.deepcopy(answer);del wrong[name]
            self.assertFalse(self.evaluate(lab,wrong)['valid'])

    def test_opamp_step_is_real_current_state_and_visual_has_no_numbers(self):
        a=self.lab('opamp_distortion_diagnosis');b=self.lab('opamp_distortion_diagnosis',visual=True)
        for lab in (a,b):self.assertTrue(lab.acquire_step()['success'])
        self.assertEqual([{k:v for k,v in r.items() if k!='reading_id'} for r in a._displayed],
                         [{k:v for k,v in r.items() if k!='reading_id'} for r in b._displayed])
        result=b.acquire_scope()
        self.assertTrue(all('value' not in r for r in result['observation']['readings']))
        self.assertIn('phase_deg',{r['instrument'] for r in b._displayed})

    def test_general_reciprocal_answer_cannot_hide_a_negative_interior(self):
        from phybench.core.finite_domain import reciprocal_relative_error
        self.assertEqual(reciprocal_relative_error([1,0,0,0],[1,0],(0,2)),0.)
        self.assertEqual(reciprocal_relative_error([.2,-1,1,0],[1,0],(0,1)),float('inf'))


    def test_precision_faces_fit_each_ink_box_and_full_trace(self):
        from PIL import Image,ImageDraw
        from phybench.labkit.diagnosis_display import fitted_text
        draw=ImageDraw.Draw(Image.new('RGB',(1024,512)))
        row=fitted_text(draw,'0.0001 mol/L / sample S9999',(28,112,996,208))
        x0,y0,x1,y1=row['ink_box'];a,b,c,d=row['box']
        self.assertTrue(a<=x0<x1<=c and b<=y0<y1<=d)


if __name__=='__main__':unittest.main()
