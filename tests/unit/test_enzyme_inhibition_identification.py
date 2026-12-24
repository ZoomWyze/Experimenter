"""Outcome independence, raw progress evidence and held-out mixture regressions."""
import copy,random,tempfile,unittest
from pathlib import Path
import numpy as np
from phybench.tasks.enzyme_inhibition_identification.robot_free import create_lab,create_visual_lab,reference_solve,evaluate_episode
from phybench.tasks.enzyme_inhibition_identification.model import product
from phybench.tasks.enzyme_inhibition_identification.inverse import fit,response,jacobian,KEYS
from phybench.tasks.enzyme_inhibition_identification.evidence import design,resolve,data
from phybench.tasks.enzyme_inhibition_identification.evaluator import LIMITS

class EnzymeOutcomeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory();cls.addClassCleanup(cls.tmp.cleanup);cls.solved={}
        for level in ('L1','L2','L3'):
            lab=create_lab(seed=0,difficulty=level,output_dir=Path(cls.tmp.name));reference_solve(lab);cls.solved[level]=lab
    def lab(self,level='L1',visual=False,seed=7):return (create_visual_lab if visual else create_lab)(seed=seed,difficulty=level,output_dir=Path(self.tmp.name))
    def rejected(self,lab,answer,check=None):
        result=evaluate_episode(lab,answer);self.assertFalse(result['passed'])
        if check:self.assertFalse(next(c['passed'] for c in result['outcome']['evidence_checks'] if c['id']==check))
        return result
    def assay(self,lab,s=.08,i=0.,d=120.):
        for name,kw in [('load_cuvette',{}),('dispense',dict(reagent='substrate',volume_ul=s/.01)),('dispense',dict(reagent='inhibitor',volume_ul=i/.005)),('fill_buffer',{}),('add_enzyme',{}),('acquire',dict(duration_s=d))]:
            result=getattr(lab,name)(**kw);self.assertTrue(result['success'],result)
        return result
    def test_independent_booleans_and_no_hypothesis_weight(self):
        lab=self.solved['L1'];a=copy.deepcopy(lab.submitted_answer);a['measurements']=[]
        r=evaluate_episode(lab,a);self.assertTrue(r['outcome']['scientific_result_correct']);self.assertFalse(r['outcome']['evidence_sufficient'])
        a=copy.deepcopy(lab.submitted_answer);a['vmax']=lab.truth()['vmax']*1.0801
        r=evaluate_episode(lab,a);self.assertFalse(r['outcome']['scientific_result_correct']);self.assertTrue(r['outcome']['evidence_sufficient'])
        self.assertEqual(r['score_weights'],{});self.assertEqual(r['score_components'],{});self.assertEqual(r['hard_gates'],[])
        self.assertFalse(any(t.get('name')=='state_hypothesis' for t in lab.transcript))
    def test_scientific_boundary_rounding_not_tightened_by_fit(self):
        for lab in self.solved.values():
            for key,limit in LIMITS.items():
                for sign in (-1,1):
                    if key=='rho' and lab.truth()[key]==0 and sign<0:continue
                    a=copy.deepcopy(lab.submitted_answer);a[key]=lab.truth()[key]+sign*limit if key=='rho' else lab.truth()[key]*(1+sign*limit)
                    self.assertTrue(evaluate_episode(lab,a)['passed'],(lab.difficulty,key,sign))
    def test_invalid_missing_and_non_json_numbers(self):
        lab=self.solved['L1']
        for key in LIMITS:
            for bad in (True,'0.02',None,float('nan'),float('inf')):
                a=copy.deepcopy(lab.submitted_answer);a[key]=bad;self.assertFalse(self.rejected(lab,a)['valid'])
        for key in (*LIMITS,'measurements','reasoning','model_class'):
            a=copy.deepcopy(lab.submitted_answer);del a[key];self.assertFalse(self.rejected(lab,a)['valid'])
        self.assertFalse(self.rejected(lab,None)['valid'])
    def test_authentic_complete_rows_and_first_standard(self):
        lab=self.solved['L2']
        for mode in ('first_standard','row','duplicate','unit','instrument','value','identity'):
            a=copy.deepcopy(lab.submitted_answer)
            if mode=='first_standard':a['measurements'].pop(0)
            elif mode=='row':a['measurements'].pop()
            elif mode=='duplicate':a['measurements'].append(copy.deepcopy(a['measurements'][0]))
            elif mode=='value':a['measurements'][0]['value']+=.01
            elif mode=='identity':a['measurements'][0]['reading_id']='other-e000:a'
            elif mode=='unit':a['measurements'][0]['unit']='mM'
            else:a['measurements'][0]['instrument']='slope'
            self.rejected(lab,a)
    def test_unused_consistent_exploration_can_be_omitted(self):
        lab=self.solved['L1'];a=copy.deepcopy(lab.submitted_answer)
        duplicate=lab.events[3];a['measurements']=[r for r in a['measurements'] if r['reading_id'] not in duplicate['reading_ids']]
        self.assertTrue(evaluate_episode(lab,a)['passed'])
    def test_half_division_transcription(self):
        lab=self.solved['L1'];a=copy.deepcopy(lab.submitted_answer)
        for r in a['measurements']:r['value']+=.00005 if r['instrument']=='absorbance' else .05
        self.assertTrue(evaluate_episode(lab,a)['passed'])
        a['measurements'][0]['value']+=.000001;self.rejected(lab,a,'authentic_report')
    def test_paired_trajectory_and_immutable_anomaly(self):
        labs=[self.lab(level,seed=21) for level in ('L1','L2','L3')];a,b,c=labs
        self.assertEqual(a.truth(),b.truth());self.assertNotEqual(a.truth(),c.truth());self.assertEqual(a.public_setup(),c.public_setup())
        for lab in labs:self.assay(lab)
        aa,bb=a.reference_readings(),b.reference_readings()
        self.assertEqual([r['value'] for r in aa[:3]],[r['value'] for r in bb[:3]])
        self.assertAlmostEqual(abs(aa[3]['value']-bb[3]['value']),.018);self.assertEqual(aa[-1]['value'],bb[-1]['value'])
        old=b.scene_state();b.observe('kinetic_values');b.read_instruments();self.assertEqual(old,b.scene_state());self.assay(b)
        self.assertEqual([r['value'] for r in aa],[r['value'] for r in b.reference_readings()[-6:]])
    def test_conflict_needs_two_later_controls_and_original(self):
        lab=self.solved['L2'];rows={r['reading_id']:r for r in lab._displayed};group=lab.events[2:5]
        self.assertFalse(resolve(group[:2],rows)[1]);self.assertTrue(resolve(group,rows)[1])
        for omitted in (group[0],group[-1]):
            a=copy.deepcopy(lab.submitted_answer);a['measurements']=[r for r in a['measurements'] if r['reading_id'] not in omitted['reading_ids']]
            self.rejected(lab,a,'observed_conflicts_retained')
        changed=copy.deepcopy(rows);changed[group[-1]['reading_ids'][-1]]['value']+=.005
        self.assertFalse(resolve(group,changed)[1])
    def test_coverage_and_turnover_are_separate_physical_requirements(self):
        lab=self.solved['L1'];rows={r['reading_id']:r for r in lab._displayed}
        self.assertTrue(design(lab.events,rows)['passed'])
        no_high=[e for e in lab.events if e['kind']=='standard' or e['inhibitor']!=0 or e['substrate']<6]
        self.assertFalse(design(no_high,rows)['turnover'])
        one_i=[e for e in lab.events if e['kind']=='standard' or e['inhibitor']<1.]
        self.assertFalse(design(one_i,rows)['coverage'])
    def test_wrong_calibration_cannot_be_hidden_by_correct_parameters(self):
        lab=self.lab();held={}
        class Delay:
            def __getattr__(self,k):
                if k=='submit':return lambda **kw:held.update(answer=kw) or {'success':True}
                if k=='submitted_answer':return held.get('answer')
                return getattr(lab,k)
        a=reference_solve(Delay())
        for row in lab._displayed:
            if row['reading_id'] in lab.events[0]['reading_ids']:row['value']+=.2
        a['measurements']=[{k:r[k] for k in ('reading_id','instrument','value','unit')} for r in lab._displayed]
        self.rejected(lab,a,'joint_progress_fit')
    def test_persistent_family_support_and_wrong_parameter(self):
        lab=self.solved['L3'];a=copy.deepcopy(lab.submitted_answer);a['model_class']='competitive';a['rho']=0.
        self.rejected(lab,a,'reported_parameters_supported')
        a=copy.deepcopy(lab.submitted_answer);a['ki']*=2;self.rejected(lab,a,'reported_parameters_supported')
        f=evaluate_episode(lab,lab.submitted_answer)['diagnostics']['observational_fit']
        self.assertTrue(f['persistent']);self.assertGreaterEqual(sum(not x['fit']['feasible'] for x in f['subset_fits']),2)
    def test_visual_requires_delivered_values_not_plot_or_endpoint(self):
        lab=self.lab('L2',True);a=reference_solve(lab);lab._evidence_receipts.clear();self.rejected(lab,a,'authentic_report')
        lab.on_capture_succeeded('observe',{},dict(view='reaction_trace',image_path='plot.png'));self.assertFalse(lab._evidence_receipts)
        lab.on_capture_succeeded('observe',{},dict(view='kinetic_values'));self.assertFalse(lab._evidence_receipts)
        lab.on_capture_succeeded('observe',{},dict(view='spectrophotometer',image_path='endpoint.png'));self.assertEqual(lab._evidence_receipts,{lab.events[-1]['reading_ids'][-1]})
        lab.on_capture_succeeded('observe',{},dict(view='kinetic_values',image_path='table.png'));self.assertEqual(lab._evidence_receipts,set(lab.events[-1]['reading_ids']))
        self.rejected(lab,a,'authentic_report')
    def test_capture_frozen_before_later_standard_and_model_request(self):
        lab=self.lab(visual=True);self.assay(lab);ids=lab.events[-1]['reading_ids']
        lab.on_capture_prepared('observe',dict(view='kinetic_values'),dict(view='kinetic_values',image_path='first.png'))
        lab.measure_standard(.05);lab.on_model_images_selected('observe',dict(view='kinetic_values'),[dict(image_path='first.png')]);self.assertFalse(lab._evidence_receipts)
        lab.on_model_inputs_delivered();self.assertEqual(lab._evidence_receipts,set(ids))
        self.assertEqual(lab._visible_ids({'kinetic_values'}),ids);self.assertEqual(lab._visible_ids({'spectrophotometer'}),lab.events[-1]['reading_ids'])
    def test_failed_or_unselected_capture_mints_no_receipt(self):
        lab=self.lab(visual=True);self.assay(lab)
        lab.on_capture_prepared('acquire',{},dict(view='kinetic_values',image_path='real.png'));lab.on_model_images_selected('acquire',{},[dict(image_path='other.png')]);lab.on_model_inputs_delivered();self.assertFalse(lab._evidence_receipts)
        lab.on_capture_prepared('acquire',{},dict(view='kinetic_values',image_path='real.png'));lab.on_model_images_selected('observe',{},[dict(image_path='real.png')]);lab.on_model_inputs_delivered();self.assertFalse(lab._evidence_receipts)
    def test_visual_metadata_has_no_absorbance_values(self):
        lab=self.lab(visual=True);r=self.assay(lab);self.assertTrue(all('value' not in x for x in r['observation']['readings']))
        self.assertFalse(lab.read_instruments()['success']);self.assertNotIn('anomaly',str(r))
    def test_forecast_requires_frozen_basis_next_event_new_cuvette(self):
        lab=self.solved['L1'];old=copy.deepcopy(lab.predictions)
        try:
            for mode in ('none','basis','composition','window','stale','preparation','wrong_value'):
                lab.predictions=copy.deepcopy(old);pred=lab.predictions[0]
                if mode=='none':lab.predictions=[]
                elif mode=='basis':pred['obtained_ids']=lab.events[0]['reading_ids']
                elif mode=='composition':pred['substrate']=.08
                elif mode=='window':pred['duration']=30.
                elif mode=='stale':pred['after_event']-=1
                elif mode=='preparation':pred['lock_request']=100
                else:pred['absorbance']+=.1
                self.rejected(lab,lab.submitted_answer,'prospective_validation')
        finally:lab.predictions=old
    def test_pending_lock_freshness_and_strict_numeric_types(self):
        lab=self.lab();self.assay(lab)
        self.assertFalse(lab.commit_prediction(.08,0,120,.1)['success'])
        self.assertFalse(lab.commit_prediction('.3',.7,120,.1)['success'])
        self.assertFalse(lab.commit_prediction(.3,.7,120,True)['success'])
        self.assertTrue(lab.commit_prediction(.3,.7,120,.1)['success']);self.assertFalse(lab.commit_prediction(.4,.7,120,.1)['success'])
        self.assay(lab,.3,.7);self.assertTrue(lab.commit_prediction(.4,.7,120,.1)['success'])
    def test_failed_forecast_can_recover_with_new_mixture(self):
        lab=self.lab('L3');held={}
        class Delay:
            def __getattr__(self,k):
                if k=='submit':return lambda **kw:held.update(answer=kw) or {'success':True}
                if k=='submitted_answer':return held.get('answer')
                if k=='commit_prediction':return lambda **kw:lab.commit_prediction(**dict(kw,absorbance=kw['absorbance']+.05))
                return getattr(lab,k)
        a=reference_solve(Delay());self.rejected(lab,a,'prospective_validation')
        rows={r['reading_id']:r for r in lab._displayed};ex,_=resolve(lab.events,rows);f=fit(data(lab.events,rows,ex));pred=float(response([[1,.7,.8,120,0]],f['parameters'])[0])
        self.assertTrue(lab.commit_prediction(.7,.8,120,pred)['success']);self.assay(lab,.7,.8)
        a['measurements']=[{k:r[k] for k in ('reading_id','instrument','value','unit')} for r in lab._displayed]
        self.assertTrue(evaluate_episode(lab,a)['passed']);self.assertEqual(len(lab.predictions),2)
        a['measurements']=[r for r in a['measurements'] if r['reading_id'] not in lab.events[-2]['reading_ids']];self.rejected(lab,a,'validation_records_retained')
    def test_budget_freeze_and_invalid_submit_retry(self):
        lab=self.solved['L1'];old=lab._transcript
        try:
            lab._transcript=copy.deepcopy(old)+[dict(type='tool_call',name='help',arguments={})]*201
            r=evaluate_episode(lab,lab.submitted_answer);self.assertTrue(r['outcome']['scientific_result_correct']);self.assertTrue(r['outcome']['evidence_sufficient']);self.assertFalse(r['passed'])
        finally:lab._transcript=old
        with self.assertRaises(ValueError):lab.load_cuvette()
        lab=self.lab();a=copy.deepcopy(self.solved['L1'].submitted_answer);a['vmax']=True
        self.assertFalse(lab.submit(**a)['success']);self.assertIsNone(lab.submitted_answer);self.assertTrue(lab.load_cuvette()['success'])
    def test_cross_episode_forgery_300_per_level(self):
        for level in ('L1','L2','L3'):
            for seed in range(300):
                lab=self.lab(level,seed=seed);a=copy.deepcopy(self.solved[level].submitted_answer);self.assertFalse(evaluate_episode(lab,a)['passed'])
                rng=random.Random(seed)
                for row in a['measurements']:row['value']=rng.random()
                self.assertFalse(evaluate_episode(lab,a)['passed'])
    def test_public_wrapper_alternative_strategy(self):
        class Public:
            def __init__(self,lab):self._lab=lab
            def __getattr__(self,k):
                if k not in {'help','measure_standard','load_cuvette','dispense','fill_buffer','add_enzyme','acquire','commit_prediction','submit','submitted_answer','reference_readings'}:raise AssertionError(k)
                return getattr(self._lab,k)
        for level in ('L1','L2','L3'):
            for visual in (False,True):
                lab=self.lab(level,visual,seed=9);a=reference_solve(Public(lab),alternative=True);self.assertTrue(evaluate_episode(lab,a)['passed'])
    def test_physical_mass_conservation_time_and_inhibition(self):
        t=np.array([0,30,60,120]);p=product(.1,.5,t,.02,.5,.5,.3,1.5)
        self.assertTrue(np.all(p>=0));self.assertTrue(np.all(p<=.1));self.assertTrue(np.all(np.diff(p)>0));self.assertLess(p[0],1e-12)
        self.assertLess(float(product(.1,1.,120,.02,.5,.5,0.,1.5)),float(product(.1,0.,120,.02,.5,.5,0.,1.5)))
        lab=self.lab();self.assay(lab);self.assertFalse(lab.acquire(120)['success'])
        lab.load_cuvette();self.assertFalse(lab.dispense('substrate',True)['success']);self.assertFalse(lab.fill_buffer()['success'])
    def test_joint_jacobian_and_quantization_parameter_corners(self):
        points=[(0,0,0,0,0),(0,.05,0,0,0)]+[(1,s,i,t,0) for s,i in [(x,0) for x in (.08,.4,1.5,6.8)]+[(s,i) for i in (.3,1.3) for s in (.08,.4)] for t in (0,60,120)]
        for p in ([.012,.25,.75,.7,0.,.01,8.],[.028,.75,.25,3.,.2,.03,12.],[.012,.75,.75,3.,.5,.01,8.]):
            array=np.array(points,float);j=jacobian(array,p)
            for k in range(7):
                step=max(abs(p[k]),.01)*1e-5;delta=np.eye(7)[k]*step
                numerical=(response(array,np.array(p)+delta)-response(array,np.array(p)-delta))/(2*step)
                np.testing.assert_allclose(j[:,k],numerical,rtol=.0001,atol=1e-6)
            array[:,4]=np.round(response(array,p),4);f=fit(array)
            self.assertTrue(f['feasible']);self.assertEqual(f['family'],'partial_competitive' if p[4] else 'competitive')
            self.assertEqual(f['rank'],f['parameter_count'])
    def test_panel_rejects_incomplete_or_cross_event_rows(self):
        from phybench.tasks.enzyme_inhibition_identification.instrument_panel import event_records
        lab=self.solved['L1'];event=lab.events[2];rows={r['reading_id']:r for r in lab._displayed}
        self.assertEqual(len(event_records(event,rows)),6);bad=copy.deepcopy(rows);del bad[event['reading_ids'][0]];self.assertEqual(event_records(event,bad),[])
        bad=copy.deepcopy(rows);bad[event['reading_ids'][0]]['event_id']='other';self.assertEqual(event_records(event,bad),[])

if __name__=='__main__':unittest.main()
