"""Paired science, received record identity and recoverable prospective targets."""
import copy,json,tempfile,unittest
from pathlib import Path
from phybench.tasks.michelson_refractivity_identification.robot_free import create_lab,create_visual_lab,reference_solve
from phybench.tasks.michelson_refractivity_identification.evaluator import evaluate_episode
from phybench.robot_free.evidence_receipts import received

class MichelsonAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory();cls.fixtures={}
        for level in ('L1','L2','L3'):
            lab=create_lab(seed=7,difficulty=level,output_dir=cls.tmp.name);reference_solve(lab);cls.fixtures[level]=lab
    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()
    def fixture(self,level='L1'):
        lab=copy.deepcopy(self.fixtures[level]);return lab,lab.submitted_answer
    def test_independent_scientific_and_evidence_booleans(self):
        lab,a=self.fixture();a['measurements']=[];r=evaluate_episode(lab,a)
        self.assertTrue(r['outcome']['scientific_result_correct']);self.assertFalse(r['outcome']['evidence_sufficient'])
        lab,a=self.fixture();a['coefficient']=lab.truth()['coefficient']*1.050001;r=evaluate_episode(lab,a)
        self.assertFalse(r['outcome']['scientific_result_correct']);self.assertTrue(r['outcome']['evidence_sufficient'])
    def test_paired_scientific_parameters_and_normal_noise(self):
        for seed in range(20):
            labs=[create_lab(seed=seed,difficulty=d,output_dir=self.tmp.name) for d in ('L1','L2')]
            self.assertEqual(labs[0].truth()['coefficient'],labs[1].truth()['coefficient']);self.assertEqual(labs[0].public_setup(),labs[1].public_setup())
            for i in range(6):
                values=[l.wait(2)['observation'] for l in labs]
                if i not in (1,2):self.assertEqual({k:v for k,v in values[0].items() if k!='reading_id'},{k:v for k,v in values[1].items() if k!='reading_id'})
    def test_no_hypothesis_or_weighted_score(self):
        lab,a=self.fixture('L3');self.assertFalse(lab._hypotheses);r=evaluate_episode(lab,a)
        self.assertTrue(r['passed']);self.assertEqual(r['score_weights'],{});self.assertEqual(r['score_components'],{})
    def test_cross_episode_duplicate_and_forged(self):
        lab,a=self.fixture();other=create_lab(seed=7,difficulty='L1',output_dir=self.tmp.name);reference_solve(other)
        self.assertFalse(evaluate_episode(other,a)['passed'])
        for mode in ('duplicates','forged'):
            b=copy.deepcopy(a)
            if mode=='duplicates':b['measurements']=b['measurements'][:1]*40
            else:
                for r in b['measurements']:r['reading_id']='forged'
            self.assertFalse(evaluate_episode(lab,b)['outcome']['evidence_sufficient'])
    def test_valid_report_scientific_boundaries(self):
        for level in ('L1','L3'):
            lab,a=self.fixture(level)
            for sign in (-1,1):
                b=copy.deepcopy(a);b['coefficient']=lab.truth()['coefficient']*(1+sign*.05);self.assertTrue(evaluate_episode(lab,b)['passed'])
                if level=='L3':
                    b=copy.deepcopy(a);b['window_term']=lab.truth()['window_term']+sign*.35;self.assertTrue(evaluate_episode(lab,b)['passed'])
    def test_scientific_types_record_types_and_units(self):
        for v in (True,'0.0003',None,float('nan'),float('inf')):
            lab,a=self.fixture();a['coefficient']=v;r=evaluate_episode(lab,a);self.assertFalse(r['valid']);json.dumps(r,allow_nan=False)
        lab,a=self.fixture();a['measurements'][0]['instrument']='pressure_gauge';self.assertFalse(evaluate_episode(lab,a)['valid'])
        lab,a=self.fixture();a['measurements'][0]['reading_id']=0;self.assertFalse(evaluate_episode(lab,a)['valid'])
    def test_unsupported_claim_does_not_access_truth(self):
        from phybench.tasks.michelson_refractivity_identification.evidence import assess
        lab,a=self.fixture();a['coefficient']*=1.5;lab.truth=lambda:(_ for _ in ()).throw(AssertionError('hidden truth'))
        checks,_=assess(lab,a);self.assertFalse(next(c['passed'] for c in checks if c['id']=='shared_model_supported'))
    def test_anomaly_requires_two_later_controls_and_original_retention(self):
        lab,a=self.fixture('L2');bad=next(r for r in lab._displayed if r['anomaly']);controls=[r for r in lab._displayed if r['sequence']>bad['sequence'] and r['pressure_kpa']==bad['pressure_kpa'] and r['direction']==bad['direction']]
        remove={r['reading_id'] for r in controls[1:]};b=copy.deepcopy(a);b['measurements']=[r for r in b['measurements'] if r['reading_id'] not in remove]
        self.assertIn('local_display_rechecked',evaluate_episode(lab,b)['failed_gates'])
        a['measurements']=[r for r in a['measurements'] if r['reading_id']!=bad['reading_id']]
        self.assertIn('observed_conflicts_retained',evaluate_episode(lab,a)['failed_gates'])
    def test_later_images_cannot_fill_frozen_basis(self):
        lab,a=self.fixture();lab.predictions[0]['obtained_ids']=[]
        self.assertIn('pressure_sweep_and_prediction',evaluate_episode(lab,a)['failed_gates'])
    def test_fringe_only_selected_delivered_and_delayed_binding(self):
        lab=create_visual_lab(seed=7,output_dir=self.tmp.name);lab.wait(2);first=lab._displayed[0]['reading_id'];frame=dict(view='fringe_screen',image_path=str(Path(self.tmp.name)/'first.png'))
        lab.on_capture_prepared('wait',{},frame);lab.wait(2);lab.on_model_images_selected('wait',{},[frame]);self.assertFalse(lab._evidence_receipts);lab.on_model_inputs_delivered()
        self.assertEqual(lab._evidence_receipts,{first});self.assertFalse(received(lab,lab._displayed[-1]['reading_id']))
        for view,selected in [('overview',True),('pressure_gauge',True),('temperature_meter',True),('fringe_screen',False)]:
            lab=create_visual_lab(seed=7,output_dir=self.tmp.name);lab.wait(2);frame=dict(view=view,image_path=str(Path(self.tmp.name)/'pic.png'));lab.on_capture_prepared('wait',{},frame);lab.on_model_images_selected('wait',{},[frame] if selected else []);lab.on_model_inputs_delivered();self.assertFalse(lab._evidence_receipts)
    def test_visual_numeric_bypass_is_blocked_and_oracle_explicit(self):
        lab=create_visual_lab(seed=7,output_dir=self.tmp.name);lab.wait(2);self.assertFalse(lab.read_fringe_readings()['success']);self.assertFalse(lab._evidence_receipts)
        lab.privileged_reference_reading();self.assertTrue(lab._display_oracle);self.assertEqual(len(lab._evidence_receipts),1)
    def test_budget_and_submission_freeze(self):
        lab,a=self.fixture();lab._transcript.extend(dict(type='tool_call',name='help',sequence=1000+i,arguments={}) for i in range(201));r=evaluate_episode(lab,a)
        self.assertTrue(r['outcome']['scientific_result_correct']);self.assertTrue(r['outcome']['evidence_sufficient']);self.assertFalse(r['passed'])
        with self.assertRaises(ValueError):lab.wait(2)
        lab=create_lab(seed=7,output_dir=self.tmp.name)
        for _ in range(100):lab.help()
        self.assertFalse(lab.wait(2)['success']);self.assertEqual(lab._displayed,[])
    def test_invalid_wait_and_bad_pressure_atomic(self):
        lab=create_lab(seed=7,output_dir=self.tmp.name);before=lab.scene_state()
        for v in (True,'x',float('nan'),float('inf'),-1):self.assertFalse(lab.wait(v)['success'])
        self.assertEqual(lab.scene_state(),before)
    def test_failed_attempt_can_recover_and_keep_failed_validation(self):
        lab=create_lab(seed=7,difficulty='L1',output_dir=self.tmp.name);commit=lab.commit_prediction;submit=lab.submit;set_pressure=lab.set_pressure
        def wrong(**kw):
            kw['targets']=copy.deepcopy(kw['targets'])
            for target in kw['targets']:target['pressure_kpa']=round(target['pressure_kpa']+6,1)
            return commit(**kw)
        lab.commit_prediction=wrong
        lab.set_pressure=lambda kpa:set_pressure(round(kpa+6,1) if len(lab.predictions)==1 and kpa<95 else kpa)
        def recover(**a):
            import math
            temperature=a['measurements'][0]['temperature_c'];gas=.04*a['coefficient']/632.8e-9*293.15/(273.15+temperature);b=a['window_term'];targets=[dict(pressure_kpa=round(200*n/(gas+math.sqrt(gas*gas+4*b*n)),1),temperature_c=temperature,fringe_count=n) for n in (8.,12.)]
            claim={k:a[k] for k in ('coefficient','classification','model_class','window_term')};result=commit(**claim,targets=targets);self.assertTrue(result['success'])
            for t in targets:set_pressure(t['pressure_kpa']);a['measurements'].append(lab.wait(2)['observation'])
            return submit(**a)
        lab.submit=recover;reference_solve(lab);a=lab.submitted_answer;r=evaluate_episode(lab,a)
        self.assertTrue(r['passed'],r['reason']);self.assertEqual([p['passed'] for p in r['diagnostics']['prediction_attempts']],[False,True])
        bad=lab._displayed[lab.predictions[0]['after_reading']]['reading_id'];a['measurements']=[r for r in a['measurements'] if r['reading_id']!=bad]
        self.assertIn('validation_records_retained',evaluate_episode(lab,a)['failed_gates'])

if __name__=='__main__':unittest.main()
