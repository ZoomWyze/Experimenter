"""Received cluster identity, quantized inference and recoverable prediction."""
import copy,json,tempfile,unittest
from pathlib import Path
import numpy as np
from phybench.tasks.isotope_flux_identification.robot_free import create_lab,create_visual_lab,reference_solve,evaluate_episode
from phybench.tasks.isotope_flux_identification.model import predict
from phybench.tasks.isotope_flux_identification.inference import KEYS,LIMITS
from phybench.robot_free.evidence_receipts import received

class IsotopeAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory();cls.fixtures={}
        for level in ('L1','L2','L3'):
            lab=create_lab(seed=7,difficulty=level,output_dir=cls.tmp.name);reference_solve(lab);cls.fixtures[level]=lab
    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()
    def fixture(self,level='L1'):
        lab=copy.deepcopy(self.fixtures[level]);return lab,lab.submitted_answer
    def test_scientific_correct_without_evidence(self):
        lab,a=self.fixture();a['measurements']=[];r=evaluate_episode(lab,a)
        self.assertTrue(r['outcome']['scientific_result_correct']);self.assertFalse(r['outcome']['evidence_sufficient'])
    def test_evidence_sufficient_can_be_scientifically_wrong(self):
        lab,a=self.fixture();key='reverse_flux';a[key]=lab.truth()[key]+.060001
        r=evaluate_episode(lab,a);self.assertFalse(r['outcome']['scientific_result_correct']);self.assertTrue(r['outcome']['evidence_sufficient'])
    def test_no_hypothesis_order_and_no_weights(self):
        lab,a=self.fixture('L3');self.assertFalse(lab._hypotheses);r=evaluate_episode(lab,a)
        self.assertTrue(r['passed']);self.assertEqual(r['score_components'],{});self.assertEqual(r['score_weights'],{})
    def test_cross_episode_duplicate_forged_and_partial(self):
        lab,a=self.fixture();other=create_lab(seed=7,difficulty='L1',output_dir=self.tmp.name);reference_solve(other)
        self.assertFalse(evaluate_episode(other,a)['passed'])
        for mode in ('duplicate','forged','partial'):
            b=copy.deepcopy(a)
            if mode=='duplicate':b['measurements']=b['measurements'][:1]*40
            elif mode=='forged':
                for row in b['measurements']:row['reading_id']='made-up'
            else:b['measurements'].pop(0)
            self.assertFalse(evaluate_episode(lab,b)['outcome']['evidence_sufficient'])
    def test_numbers_units_and_missing_fields(self):
        for value in (True,'0.1',None,float('inf'),float('nan')):
            lab,a=self.fixture();a['ox_flux']=value;r=evaluate_episode(lab,a)
            self.assertFalse(r['valid']);json.dumps(r,allow_nan=False)
        lab,a=self.fixture();a['measurements'][0]['unit']='probability';self.assertFalse(evaluate_episode(lab,a)['valid'])
        a.pop('reverse_flux');self.assertFalse(evaluate_episode(lab,a)['valid'])
    def test_scientific_report_tolerance_boundary(self):
        for level in ('L1','L3'):
            lab,a=self.fixture(level)
            for key,tol in zip(KEYS,LIMITS):
                for sign in (-1,1):
                    b=copy.deepcopy(a);b[key]=lab.truth()[key]+sign*float(tol)
                    self.assertTrue(evaluate_episode(lab,b)['passed'],(level,key,sign))
    def test_unsupported_claim_rejected_without_hidden_truth(self):
        from phybench.tasks.isotope_flux_identification.evidence import assess
        lab,a=self.fixture();a['feed_dilution']+=.1;lab.truth=lambda:(_ for _ in ()).throw(AssertionError('truth access'))
        checks,_=assess(lab,a);self.assertFalse(next(c['passed'] for c in checks if c['id']=='shared_flux_supported'))
    def test_one_normal_repeat_is_insufficient_for_conflict(self):
        lab,a=self.fixture('L2');missing=set(lab.events[3]['reading_ids']);a['measurements']=[r for r in a['measurements'] if r['reading_id'] not in missing]
        self.assertIn('repeat_anomaly',evaluate_episode(lab,a)['failed_gates'])
    def test_original_and_all_received_conflicts_retained(self):
        lab,a=self.fixture('L2');missing=set(lab.events[1]['reading_ids']);a['measurements']=[r for r in a['measurements'] if r['reading_id'] not in missing]
        self.assertIn('observed_conflicts_retained',evaluate_episode(lab,a)['failed_gates'])
    def test_later_delivery_cannot_fill_prediction_basis(self):
        lab,a=self.fixture();lab.predictions[0]['obtained_ids']=[]
        self.assertIn('new_condition_prediction',evaluate_episode(lab,a)['failed_gates'])
    def test_calibration_missing_or_mismatched(self):
        for mode in ('missing','wrong'):
            lab,a=self.fixture()
            if mode=='missing':a['measurements'].pop(0)
            else:a['measurements'][0]['value']+=100
            self.assertIn('new_condition_prediction',evaluate_episode(lab,a)['failed_gates'])
    def test_visual_prepare_select_delivery_and_delayed_binding(self):
        lab=create_visual_lab(seed=7,difficulty='L1',output_dir=self.tmp.name);lab.prepare_sample('110000');lab.inject(0)
        capture=dict(camera='fragment_spectrum',image_path=str(Path(self.tmp.name)/'first.png'));ids=set(lab.events[0]['reading_ids'])
        lab.on_capture_prepared('inject',{'sample_id':0},capture);self.assertFalse(lab._evidence_receipts);lab.inject(0)
        lab.on_model_images_selected('inject',{'sample_id':0},[capture]);self.assertFalse(lab._evidence_receipts)
        lab.on_model_inputs_delivered();self.assertEqual(lab._evidence_receipts,ids)
        self.assertFalse(any(received(lab,i) for i in lab.events[1]['reading_ids']))
    def test_plot_overview_unselected_wrong_call_are_not_receipts(self):
        for view,selected,call in [('isotope_cluster',True,'inject'),('overview',True,'inject'),('fragment_spectrum',False,'inject'),('fragment_spectrum',True,'observe')]:
            lab=create_visual_lab(seed=7,difficulty='L1',output_dir=self.tmp.name);lab.prepare_sample('110000');lab.inject(0)
            capture=dict(camera=view,image_path=str(Path(self.tmp.name)/'pic.png'));lab.on_capture_prepared('inject',{},capture)
            lab.on_model_images_selected(call,{},[capture] if selected else []);lab.on_model_inputs_delivered();self.assertFalse(lab._evidence_receipts)
    def test_visual_oracle_explicit_and_receipts_required(self):
        lab,a=self.fixture('L3');lab.visual_only=True;lab._evidence_receipts=set()
        self.assertFalse(evaluate_episode(lab,a)['outcome']['evidence_sufficient']);lab.reference_readings()
        self.assertTrue(lab._display_oracle);self.assertTrue(evaluate_episode(lab,a)['passed'])
    def test_failed_prediction_recovery_retains_every_validation(self):
        lab=create_lab(seed=7,difficulty='L3',output_dir=self.tmp.name);commit=lab.commit_prediction
        def wrong(**kw):kw['areas']=[v+100 for v in kw['areas']];return commit(**kw)
        lab.commit_prediction=wrong;a=reference_solve(lab,submit=False);lab.commit_prediction=commit
        sid=lab.prepare_sample('000111')['observation']['sample_id'];lab.select_channel('F6P_full')
        areas=10000*predict('000111','F6P_full',*[a[k] for k in KEYS]);commit(sample_id=sid,areas=areas.tolist())
        rows=lab.inject(sid)['observation']['readings'];a['measurements'].extend({k:r[k] for k in ('reading_id','instrument','value','unit')} for r in rows)
        lab.submit(**a);r=evaluate_episode(lab,a);self.assertTrue(r['passed'],r['reason'])
        self.assertEqual([p['passed'] for p in r['diagnostics']['prediction_attempts']],[False,True])
        missing=set(lab.events[lab.predictions[0]['after_event']]['reading_ids']);a['measurements']=[r for r in a['measurements'] if r['reading_id'] not in missing]
        self.assertIn('validation_records_retained',evaluate_episode(lab,a)['failed_gates'])
    def test_wrong_next_acquisition_and_replay_rejected(self):
        lab,a=self.fixture();lab.predictions[0]['after_event']-=1
        self.assertIn('new_condition_prediction',evaluate_episode(lab,a)['failed_gates'])
        lab=create_lab(seed=7,difficulty='L1',output_dir=self.tmp.name);lab.prepare_sample('110000');lab.inject(0)
        self.assertFalse(lab.commit_prediction(0,[2500]*4)['success'])
    def test_invalid_sample_and_prediction_types(self):
        lab=create_lab(seed=7,difficulty='L1',output_dir=self.tmp.name);lab.prepare_sample('110000')
        for value in (True,'0',0.0,-1,12):self.assertFalse(lab.inject(value)['success'])
        for value in (True,'2',float('nan')):self.assertFalse(lab.commit_prediction(0,[value]*4)['success'])
    def test_budget_and_submission_freeze(self):
        lab,a=self.fixture();lab._transcript.extend(dict(type='tool_call',name='help',sequence=1000+i,arguments={}) for i in range(201));r=evaluate_episode(lab,a)
        self.assertTrue(r['outcome']['scientific_result_correct']);self.assertTrue(r['outcome']['evidence_sufficient']);self.assertFalse(r['passed'])
        with self.assertRaises(ValueError):lab.inject(0)
    def test_l1_l2_paired_science_and_fixed_local_anomaly(self):
        for seed in range(20):
            a=create_lab(seed=seed,difficulty='L1',output_dir=self.tmp.name);b=create_lab(seed=seed,difficulty='L2',output_dir=self.tmp.name)
            self.assertEqual(a.truth(),b.truth());self.assertEqual(a.public_setup(),b.public_setup())
            for lab in (a,b):lab.prepare_sample('110000');lab.inject(0)
            original=b.reference_readings();b.read_instruments();self.assertEqual(original,b.reference_readings());b.inject(0)
            self.assertEqual([r['value'] for r in a.reference_readings()],[r['value'] for r in b.reference_readings()[4:]])
    def test_persistent_regime_requires_two_distinct_tracers(self):
        from phybench.tasks.isotope_flux_identification.evidence import support
        lab,a=self.fixture('L3');events=[e for e in lab.events if e['pattern']=='010000'];values={r['reading_id']:r['value'] for r in lab._displayed}
        result=support(events,values,a,[]);self.assertFalse(result['persistent']);self.assertLessEqual(len(result['rejecting_tracers']),1)

if __name__=='__main__':unittest.main()
