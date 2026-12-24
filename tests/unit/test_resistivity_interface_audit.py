import copy,json,tempfile,unittest
from pathlib import Path
from phybench.tasks.resistivity_interface_identification.robot_free import create_lab,create_visual_lab,reference_solve,evaluate_episode
from phybench.tasks.resistivity_interface_identification.inference import resolve,mirror_witness,offset_interval
from phybench.tasks.resistivity_interface_identification.evidence import assess,data
from phybench.robot_free.evidence_receipts import mark

class ResistivityAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory();cls.fixtures={}
        for level in ('L1','L2','L3'):
            lab=create_lab(seed=7,difficulty=level,output_dir=Path(cls.tmp.name)/level)
            answer=reference_solve(lab,submit=False);cls.fixtures[level]=(lab,answer)
    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()
    def fixture(self,level='L3'):return copy.deepcopy(self.fixtures[level])
    def test_reference_independent_booleans_no_hypothesis(self):
        for level in self.fixtures:
            lab,answer=self.fixture(level);r=evaluate_episode(lab,answer)
            self.assertTrue(r['passed'],r['reason']);self.assertEqual(r['score_components'],{});self.assertEqual(lab._hypotheses,[])
            empty=create_lab(seed=7,difficulty=level,output_dir=self.tmp.name);r=evaluate_episode(empty,answer)
            self.assertTrue(r['outcome']['scientific_result_correct']);self.assertFalse(r['outcome']['evidence_sufficient'])
    def test_science_boundary_uses_common_witness(self):
        lab,answer=self.fixture('L1')
        # Offset can be coarsely reported within science tolerance without
        # becoming the precise per-reading prediction or baseline calibration.
        for shift in (-.0149,.0149):
            r=evaluate_episode(lab,{**answer,'offset_mv':lab.truth()['offset_mv']+shift})
            self.assertTrue(r['outcome']['scientific_result_correct']);self.assertTrue(r['outcome']['evidence_sufficient'],r['reason'])
        r=evaluate_episode(lab,{**answer,'offset_mv':lab.truth()['offset_mv']+.0151})
        self.assertFalse(r['outcome']['scientific_result_correct']);self.assertTrue(r['outcome']['evidence_sufficient'])
    def test_visual_receipts_binding_selection_delivery_and_oracle_isolation(self):
        lab=create_visual_lab(seed=7,difficulty='L1',output_dir=self.tmp.name);lab.acquire();ids=list(lab.events[0]['reading_ids'])
        args=dict(view='instruments');obs=dict(view='instruments',image_path=str(Path(self.tmp.name)/'meter.png'))
        lab.on_capture_succeeded('observe',args,obs);self.assertEqual(lab._evidence_receipts,set())
        lab.on_capture_prepared('observe',args,obs);lab.on_model_images_selected('observe',args,[]);lab.on_model_inputs_delivered();self.assertEqual(lab._evidence_receipts,set())
        lab.on_capture_prepared('observe',args,obs);lab.acquire();lab.on_model_images_selected('observe',args,[obs]);self.assertEqual(lab._evidence_receipts,set());lab.on_model_inputs_delivered();self.assertEqual(lab._evidence_receipts,set(ids))
        for view in ('overview','sounding_plot','electrode_layout'):
            args=dict(view=view);obs=dict(view=view,image_path=str(Path(self.tmp.name)/(view+'.png')));lab.on_capture_prepared('observe',args,obs);lab.on_model_images_selected('observe',args,[obs]);lab.on_model_inputs_delivered();self.assertEqual(lab._evidence_receipts,set(ids))
        with self.assertRaises(ValueError):lab.reference_readings()
        self.assertFalse(lab.read_instruments()['success'])
    def test_cross_episode_duplicate_partial_and_missing_original_reports(self):
        lab,answer=self.fixture();other,foreign=self.fixture();other._episode='different'
        for row in other._displayed:row['reading_id']='foreign:'+row['reading_id']
        self.assertFalse(evaluate_episode(other,answer)['outcome']['evidence_sufficient'])
        for rows in (answer['measurements'][:4]*20,answer['measurements'][4:],answer['measurements'][:-1]):
            self.assertFalse(evaluate_episode(lab,{**answer,'measurements':rows})['outcome']['evidence_sufficient'])
    def test_anomaly_two_later_controls_and_no_hidden_metadata(self):
        lab,answer=self.fixture('L2');events=data(lab,{r['reading_id'] for r in lab._displayed})
        normal,conflicts,excluded,ok=resolve(events);self.assertTrue(ok);self.assertEqual(len(excluded),1)
        self.assertFalse(resolve(events[:2])[3])
        for e in lab.events:e.pop('anomaly',None)
        lab._model=None
        checks,_=assess(lab,answer);self.assertTrue(all(c['passed'] for c in checks))
    def test_wrong_model_and_parameters_not_supported(self):
        lab,answer=self.fixture()
        for bad in ({**answer,'rho_upper':answer['rho_upper']*1.5},{**answer,'model_class':'horizontal','dip_deg':0.},{**answer,'dip_deg':-answer['dip_deg']}):
            r=evaluate_episode(lab,bad);self.assertFalse(r['passed']);self.assertFalse(r['outcome']['evidence_sufficient'])
    def test_two_distinct_mirror_spacings_supply_structure_certificate(self):
        lab,answer=self.fixture();events=data(lab,{r['reading_id'] for r in lab._displayed});w=mirror_witness(events,answer['dip_deg'])
        self.assertGreaterEqual(len({e['spacing'] for e in w}),2)
        self.assertEqual(mirror_witness([e for e in events if e['spacing']==4],answer['dip_deg']),[])
        self.assertEqual(mirror_witness(events,-answer['dip_deg']),[])
    def test_late_prior_support_cannot_backfill_lock(self):
        lab,answer=self.fixture();p=lab.predictions[0];ids=set(e for event in lab.events[:p['after_event']] if event['center']<0 for e in event['reading_ids'])
        answer['measurements']=[r for r in answer['measurements'] if r['reading_id'] not in ids]
        # Omitting a historical prior geometry cannot be repaired by later images.
        checks,_=assess(lab,answer);self.assertFalse(next(c for c in checks if c['id']=='prior_model_support')['passed'])
    def test_failed_prediction_recovers_at_new_geometry_old_validation_kept(self):
        lab,answer=self.fixture('L1');lab.predictions[0]['voltage_mv']+=1
        self.assertFalse(evaluate_episode(lab,answer)['outcome']['evidence_sufficient'])
        c,a=2,4;params={k:answer[k] for k in ('rho_upper','rho_lower','depth_m','dip_deg')}
        response=lab.calculate_response(**params,arrays=[dict(center_m=c,spacing_m=a)])
        v=-response['observation']['synthetic_responses'][0]['transfer_ohm']+answer['offset_mv']
        self.assertTrue(lab.commit_prediction(c,a,-1,v)['success']);lab.select_array(c,a);rows=lab.acquire()['observation']['readings']
        answer['measurements'].extend({k:r[k] for k in ('reading_id','instrument','value','unit')} for r in rows)
        self.assertTrue(evaluate_episode(lab,answer)['passed'])
        old=lab.events[lab.predictions[0]['after_event']]['reading_ids'];bad={**answer,'measurements':[r for r in answer['measurements'] if r['reading_id'] not in old]}
        self.assertFalse(evaluate_episode(lab,bad)['outcome']['evidence_sufficient'])
    def test_invalid_submission_budget_and_frozen_experiment(self):
        lab,answer=self.fixture('L1')
        for value in (True,'100',float('nan'),float('inf')):
            self.assertFalse(lab.submit(**{**answer,'rho_upper':value})['success'])
        self.assertTrue(lab.submit(**answer)['success'])
        with self.assertRaises(ValueError):lab.acquire()
        # Evaluator budget is independent of two decidable booleans.
        while lab._calls<=200:lab._transcript.append(dict(type='tool_call',name='help',arguments={}))
        result=evaluate_episode(lab,answer);self.assertFalse(result['passed']);self.assertTrue(result['outcome']['scientific_result_correct']);self.assertTrue(result['outcome']['evidence_sufficient'])

if __name__=='__main__':unittest.main()
