"""Four-level scientific and result-only regressions for calorimeter and amplifier."""
from tests.unit.current_contract_fixtures import evaluate_fixture
import copy,importlib,json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np
from phybench.tasks import get_task
from phybench.robot_free.isolation import public_tools
from phybench.studio.catalog import get_task_config,system_instructions_for
TASKS=('calorimeter_fault_diagnosis','opamp_distortion_diagnosis')

def answer_for(lab):
    t=lab.truth()
    if lab.task_id==TASKS[0]:
        return {k:t[k] for k in ('cup_heat_capacity_j_k','probe_time_constant_s','solid_specific_heat_j_kg_k','heat_loss_coefficients')}|{'diagnosis':t['fault']}
    return dict(fault=t['fault'],positive_rail_v=t['initial_parameters']['positive'],negative_rail_v=t['initial_parameters']['negative'],
                inverse_gain_squared_coefficients=t['inverse_gain_squared_coefficients'],phase_time_constants_s=t['phase_time_constants_s'],
                slew_rate_v_per_us=t['initial_parameters']['sr'],clipping_limits_v=[t['initial_parameters']['negative']+2,t['initial_parameters']['positive']-2])
def restore(lab):
    fault=lab.truth()['fault']
    if lab.task_id==TASKS[0]:
        if fault!='none':lab.replace_component('insulation' if fault=='nonlinear_insulation' else fault)
    elif fault!='normal':
        lab.power_off();lab.replace_module({'frequency_dependent_feedback':'feedback','slow_opamp':'opamp','feedback':'feedback','supply':'supply'}[fault]);lab.power_on()

class DiagnosisFourthResultTests(unittest.TestCase):
    def make(self,task,level='L1',seed=3,visual=False):
        d=tempfile.TemporaryDirectory();self.addCleanup(d.cleanup)
        api=importlib.import_module('phybench.tasks.'+task+'.robot_free')
        return (api.create_visual_lab if visual else api.create_lab)(seed=seed,difficulty=level,output_dir=Path(d.name))
    def evaluate(self,lab,a):return evaluate_fixture(lab,a)

    def test_correct_zero_acquisition_answer_and_bad_optional_notes(self):
        for task in TASKS:
            for level in get_task(task).metadata['difficulties']:
                for visual in (False,True):
                    lab=self.make(task,level,visual=visual);a=answer_for(lab);restore(lab)
                    self.assertEqual(lab._displayed,[])
                    self.assertTrue(lab.submit(**a,measurements={'foreign':'ungraded'},reasoning=False)['success'])
                    r=self.evaluate(lab,lab.submitted_answer);self.assertTrue(r['passed'],r['reason'])
                    self.assertIsNone(r['outcome']['evidence_sufficient']);self.assertEqual(r['outcome']['evidence_status'],'not_assessed')
                    self.assertEqual(r['hard_gates'],[]);self.assertEqual(r['score_weights'],{});self.assertEqual(r['score'],1.)
                    self.assertEqual(r['passed'],r['outcome']['success']);self.assertEqual(r['passed'],r['outcome']['complete_task_success'])

    def test_wrong_original_classification_relation_and_parameters_fail(self):
        for task in TASKS:
            for level in get_task(task).metadata['difficulties']:
                lab=self.make(task,level);a=answer_for(lab);restore(lab)
                key='diagnosis' if task==TASKS[0] else 'fault'
                bad=copy.deepcopy(a);bad[key]='none' if task==TASKS[0] else 'normal'
                if bad[key]==a[key]:bad[key]='probe' if task==TASKS[0] else 'supply'
                self.assertFalse(self.evaluate(lab,bad)['passed'])
                bad=copy.deepcopy(a)
                field='heat_loss_coefficients' if task==TASKS[0] else 'inverse_gain_squared_coefficients'
                bad[field][0]*=2;self.assertFalse(self.evaluate(lab,bad)['passed'])
                bad=copy.deepcopy(a);field='cup_heat_capacity_j_k' if task==TASKS[0] else 'positive_rail_v'
                bad[field]*=1.2;self.assertFalse(self.evaluate(lab,bad)['passed'])

    def test_actual_unrepaired_state_and_false_final_claims(self):
        for task in TASKS:
            lab=self.make(task,'L4');a=answer_for(lab)
            self.assertFalse(self.evaluate(lab,a)['outcome']['scientific_result_correct'])
            restore(lab);self.assertTrue(self.evaluate(lab,a)['passed'])
            if task==TASKS[0]:
                lab.loss=.5;self.assertFalse(self.evaluate(lab,a)['passed']);lab.loss=.08
                lab.quadratic=.02;self.assertFalse(self.evaluate(lab,a)['passed']);lab.quadratic=0
                lab.tau=20;self.assertFalse(self.evaluate(lab,a)['passed'])
            else:
                lab.power=False;self.assertFalse(self.evaluate(lab,a)['passed']);lab.power=True
                for key,value in [('gain',18),('ft',2e5),('sr',.1),('positive',6),('extra_pole_hz',8000)]:
                    old=lab._model.parameters[key];lab._model.parameters[key]=value
                    self.assertFalse(self.evaluate(lab,a)['passed'],key);lab._model.parameters[key]=old

    def test_initial_truth_remains_initial_after_service_and_history_ignored(self):
        for task in TASKS:
            lab=self.make(task,'L4');a=answer_for(lab);restore(lab)
            self.assertEqual(a,answer_for(lab));lab._displayed=[];lab._evidence_receipts=set();lab._hypotheses=[]
            if task==TASKS[0]:lab.records=[]
            else:lab.acquisitions=[]
            self.assertTrue(self.evaluate(lab,a)['passed'])

    def test_invalid_required_types_vectors_retry_freeze_and_budget(self):
        for task in TASKS:
            lab=self.make(task,'L4');a=answer_for(lab);restore(lab)
            scalar='cup_heat_capacity_j_k' if task==TASKS[0] else 'positive_rail_v'
            vector='heat_loss_coefficients' if task==TASKS[0] else 'inverse_gain_squared_coefficients'
            for value in (True,'1',float('nan'),float('inf'),10**400):
                bad=copy.deepcopy(a);bad[scalar]=value
                self.assertFalse(self.evaluate(lab,bad)['valid']);self.assertFalse(lab.submit(**bad)['success'])
                bad=copy.deepcopy(a);bad[vector][0]=value
                self.assertFalse(self.evaluate(lab,bad)['valid']);self.assertFalse(lab.submit(**bad)['success'])
            bad=copy.deepcopy(a);bad[vector]=[];self.assertFalse(lab.submit(**bad)['success'])
            self.assertIsNone(lab.submitted_answer);self.assertTrue(lab.submit(**a)['success'])
            frozen=copy.deepcopy(lab.submitted_answer);self.assertFalse(lab.submit(**a)['success']);self.assertEqual(frozen,lab.submitted_answer)
            while lab._calls<=200:lab.help()
            r=self.evaluate(lab,frozen);self.assertTrue(r['outcome']['scientific_result_correct']);self.assertFalse(r['passed'])

    def test_same_seed_science_pairs_and_identical_public_setup(self):
        for task in TASKS:
            for seed in (0,3,17,43,71):
                labs={l:self.make(task,l,seed) for l in get_task(task).metadata['difficulties']}
                self.assertEqual(len({json.dumps(l.public_setup(),sort_keys=True) for l in labs.values()}),1)
                for a,b in [('L1','L2'),('L3','L4')]:
                    self.assertEqual(labs[a].truth(),labs[b].truth())
                    for i in range(5):
                        for lab in (labs[a],labs[b]):
                            if task==TASKS[0]:
                                if i==0:lab.fill_water(50);lab.set_heater(15)
                                lab.wait(10)
                            else:lab.set_frequency(3000+i*5000);lab.acquire_scope()
                        self.assertEqual(labs[a].truth(),labs[b].truth())
                        if task==TASKS[0]:self.assertEqual((labs[a].temperature,labs[a].probe),(labs[b].temperature,labs[b].probe))

    def test_sparse_errors_replay_fixed_new_sample_can_recover(self):
        for task in TASKS:
            for level in ('L2','L4'):
                lab=self.make(task,level,seed=3);seen=clean=0;recovered=False;previous=False
                for i in range(40):
                    r=lab.wait(0) if task==TASKS[0] else lab.acquire_scope()
                    self.assertTrue(r['success']);anomaly=i in lab._model.anomalies
                    seen+=anomaly;clean+=not anomaly;recovered|=previous and not anomaly;previous=anomaly
                    old=copy.deepcopy(lab.scene_state());n=len(lab._displayed)
                    lab.read_instruments();self.assertEqual(old,lab.scene_state());self.assertEqual(n,len(lab._displayed))
                self.assertGreater(seen,0);self.assertGreater(clean,seen);self.assertTrue(recovered)

    def test_visual_numeric_share_quantized_events_and_visual_hides_numbers(self):
        for task in TASKS:
            for level in get_task(task).metadata['difficulties']:
                a=self.make(task,level);b=self.make(task,level,visual=True)
                for i in range(6):
                    r=a.wait(0) if task==TASKS[0] else a.acquire_scope()
                    v=b.wait(0) if task==TASKS[0] else b.acquire_scope()
                    self.assertEqual([x['value'] for x in a._latest.values()],[x['value'] for x in b._latest.values()])
                    self.assertEqual(b.scene_state()['instrument_records'],list(b._latest.values()))
                    self.assertTrue(all('value' not in x for x in v['observation']['readings']))
                    self.assertNotIn('waveform',v['observation'])
                    self.assertIsNotNone(b.capture_request('wait' if task==TASKS[0] else 'acquire_scope',{},v))

    def test_registered_schema_retired_tools_and_isolation(self):
        for task in TASKS:
            config=get_task_config(task)
            self.assertEqual(tuple(r['id'] for r in config.difficulties),get_task(task).metadata['difficulties'])
            self.assertIn('Success depends only',system_instructions_for(config))
            required=next(t for t in config.tools if t['name']=='submit')['parameters']['required']
            self.assertNotIn('measurements',required);self.assertNotIn('reasoning',required)
            for level in get_task(task).metadata['difficulties']:
                lab=self.make(task,level);names=public_tools(lab);self.assertEqual(lab.transcript,[])
                for name in ('truth','scene_state','record_prediction','commit_diagnosis','reference_readings'):self.assertNotIn(name,names)

    def test_safety_invalid_operations_are_atomic_and_no_diagnosis_prerequisite(self):
        for task in TASKS:
            lab=self.make(task,'L4');state=copy.deepcopy(lab.scene_state())
            for value in (True,float('nan'),float('inf'),-1):
                r=lab.wait(value) if task==TASKS[0] else lab.set_frequency(value)
                self.assertFalse(r['success']);self.assertEqual(state,lab.scene_state())
            if task==TASKS[0]:
                self.assertFalse(lab.wait(.5)['success']);self.assertEqual(state,lab.scene_state())
                self.assertTrue(lab.replace_component('insulation')['success'])
                self.assertFalse(lab.replace_component('probe')['success'])
                lab.fill_water(50);self.assertTrue(lab.add_solid(50,60)['success'])
                self.assertFalse(lab.add_solid(50,60)['success'])
            else:
                self.assertFalse(lab.replace_module('feedback')['success']);lab.power_off()
                self.assertTrue(lab.replace_module('feedback')['success']);self.assertFalse(lab.replace_module('supply')['success'])
                lab.power_on();lab.set_frequency(700);self.assertTrue(lab.acquire_scope()['success'])

    def test_alternative_valid_conditions(self):
        for task in TASKS:
            module=importlib.import_module('phybench.tasks.'+task+'.reference_agent')
            changes=dict(MASSES=(60.,110.),HEAT_TIMES=(35,100,200,320),COOL_TIMES=(25,85,170),SOLID_TIMES=(4,8,16,28)) if task==TASKS[0] else dict(FREQUENCIES=(400.,2500.,9000.,23000.,44000.),REPEATS=11,AMPLITUDE=.045)
            with patch.multiple(module,**changes):
                for level in get_task(task).metadata['difficulties']:
                    lab=self.make(task,level,seed=71);module.reference_solve(lab)
                    self.assertTrue(self.evaluate(lab,lab.submitted_answer)['passed']);self.assertLessEqual(lab._calls,200)

    def test_continuous_domain_extrema_boundaries_and_rounding(self):
        from phybench.tasks.calorimeter_fault_diagnosis.evaluator import loss_error
        from phybench.tasks.opamp_distortion_diagnosis.evaluator import curve_error
        self.assertAlmostEqual(loss_error([.04,-.002],[0,0]),.2)
        self.assertAlmostEqual(curve_error([1.,0.,0.],[1.0609,0,0]),.03)
        for task in TASKS:
            lab=self.make(task,'L3');a=answer_for(lab);restore(lab)
            if task==TASKS[0]:
                a['cup_heat_capacity_j_k']*=1.10;a['heat_loss_coefficients']=[round(v,5) for v in a['heat_loss_coefficients']]
            else:a['inverse_gain_squared_coefficients']=[v/1.03**2 for v in a['inverse_gain_squared_coefficients']]
            self.assertTrue(self.evaluate(lab,a)['passed'])
            if task==TASKS[0]:a['cup_heat_capacity_j_k']*=1.001
            else:a['inverse_gain_squared_coefficients']=[v/1.001**2 for v in a['inverse_gain_squared_coefficients']]
            self.assertFalse(self.evaluate(lab,a)['passed'])

    def test_empty_vague_noncomputable_and_self_selected_narrow_domain_fail(self):
        for task in TASKS:
            lab=self.make(task,'L4');a=answer_for(lab);restore(lab)
            for answer in (None,{},dict(unknown_law=True)):self.assertFalse(self.evaluate(lab,answer)['valid'])
            key='heat_loss_coefficients' if task==TASKS[0] else 'inverse_gain_squared_coefficients'
            bad=copy.deepcopy(a);bad[key]=[1e308]*len(bad[key]);self.assertFalse(self.evaluate(lab,bad)['passed'])
            bad=copy.deepcopy(a);bad[key][-1]=0.;bad['domain']=[0,0];self.assertFalse(self.evaluate(lab,bad)['passed'])
            if task==TASKS[1]:
                bad=copy.deepcopy(a);bad[key]=[-1,0,0];self.assertFalse(self.evaluate(lab,bad)['valid'])
                self.assertFalse(lab.submit(**bad)['success']);self.assertIsNone(lab.submitted_answer)
                self.assertTrue(lab.submit(**a)['success'])

    def test_unnecessary_intervention_allowed_when_actual_state_healthy(self):
        for task in TASKS:
            # Search developer seeds for the normal branch; do not change model distributions.
            for seed in range(30):
                lab=self.make(task,seed=seed)
                if lab.truth()['fault'] in ('none','normal'):break
            a=answer_for(lab)
            if task==TASKS[0]:lab.replace_component('insulation')
            else:lab.power_off();lab.replace_module('feedback');lab.power_on()
            self.assertTrue(self.evaluate(lab,a)['passed'])

if __name__=='__main__':unittest.main()
