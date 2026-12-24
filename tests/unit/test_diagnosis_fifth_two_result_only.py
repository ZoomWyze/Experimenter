"""Final scientific results, two-axis pairing and acquisition boundaries."""
from tests.unit.current_contract_fixtures import evaluate_fixture
import copy,importlib,json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np
from phybench.tasks import get_task
from phybench.robot_free.isolation import public_tools
from phybench.studio.catalog import get_task_config,system_instructions_for
TASKS=('coupled_assay_diagnosis','reactor_mixing_diagnosis')
def answer_for(lab):
    t=lab.truth()
    keys=('reporter_state','activation','vmax','activation_s','reporter_rate_coefficients') if lab.task_id==TASKS[0] else ('fault','reaction_rate','mixing_l_min','pocket_resistance_coefficients')
    answer={k:t[k] for k in keys}
    if lab.task_id == TASKS[0]:
        from phybench.core.measurement_diagnosis import targets
        affected=targets(lab)
        answer['measurement_assessment']={
            'anomaly_detected': bool(affected),
            'affected_readings': affected,
        }
    return answer
def restore(lab):
    if lab.task_id==TASKS[0]:
        if lab.truth()['reporter_state']!='healthy':lab.replace_reporter()
    else:
        fault=lab.truth()['fault']
        if fault!='none':lab.maintain('circulation' if fault.startswith('concentration') else fault)
def vector(lab):return 'reporter_rate_coefficients' if lab.task_id==TASKS[0] else 'pocket_resistance_coefficients'
def scalar(lab):return 'vmax' if lab.task_id==TASKS[0] else 'reaction_rate'

class DiagnosisFifthResultTests(unittest.TestCase):
    def make(self,task,level='L1',seed=3,visual=False):
        d=tempfile.TemporaryDirectory();self.addCleanup(d.cleanup)
        api=importlib.import_module('phybench.tasks.'+task+'.robot_free')
        return (api.create_visual_lab if visual else api.create_lab)(seed=seed,difficulty=level,output_dir=Path(d.name))
    def evaluate(self,lab,a):return evaluate_fixture(lab,a)
    def acquire(self,lab):
        if lab.task_id==TASKS[0]:
            lab.prepare_sample('reaction',.6);lab.start_assay(1);return lab.acquire(20)
        return lab.acquire(0)
    def test_zero_acquisition_correct_answers_and_bad_optional_notes_pass(self):
        for task in TASKS:
            for level in get_task(task).metadata['difficulties']:
                for visual in (False,True):
                    lab=self.make(task,level,visual=visual);a=answer_for(lab);restore(lab)
                    self.assertEqual(lab._displayed,[])
                    self.assertTrue(lab.submit(**a,measurements={'foreign':'bad'},reasoning=False)['success'])
                    r=self.evaluate(lab,lab.submitted_answer);self.assertTrue(r['passed'],r['reason'])
                    self.assertIsNone(r['outcome']['evidence_sufficient']);self.assertEqual(r['outcome']['evidence_status'],'not_assessed')
                    self.assertEqual(r['hard_gates'],[]);self.assertEqual(r['score_weights'],{});self.assertEqual(r['score'],1.)
                    self.assertEqual(r['passed'],r['outcome']['success']);self.assertEqual(r['passed'],r['outcome']['complete_task_success'])
    def test_wrong_original_labels_parameters_and_relations_fail(self):
        for task in TASKS:
            for level in get_task(task).metadata['difficulties']:
                lab=self.make(task,level);a=answer_for(lab);restore(lab)
                bad=copy.deepcopy(a);bad[scalar(lab)]*=1.2;self.assertFalse(self.evaluate(lab,bad)['passed'])
                bad=copy.deepcopy(a);bad[vector(lab)]=[v*2 for v in bad[vector(lab)]];self.assertFalse(self.evaluate(lab,bad)['passed'])
                bad=copy.deepcopy(a);k='reporter_state' if task==TASKS[0] else 'fault'
                options=('healthy','reduced_capacity') if task==TASKS[0] else ('none','reagent')
                bad[k]=next(x for x in options if x!=a[k]);self.assertFalse(self.evaluate(lab,bad)['passed'])
                if task==TASKS[0]:
                    bad=copy.deepcopy(a);bad['activation']='slow' if a['activation']=='rapid' else 'rapid';self.assertFalse(self.evaluate(lab,bad)['passed'])
    def test_actual_unrepaired_states_and_false_final_claims_fail(self):
        for task in TASKS:
            lab=self.make(task,'L4');a=answer_for(lab);self.assertFalse(self.evaluate(lab,a)['outcome']['scientific_result_correct'])
            restore(lab);self.assertTrue(self.evaluate(lab,a)['passed'])
            original=lab._model.current.copy()
            invalid=[(2,.005),(3,10),(0,original[0]*1.1)] if task==TASKS[0] else [(0,.25),(1,.05),(2,.02),(3,3.)]
            for i,v in invalid:
                lab._model.current[i]=v;self.assertFalse(self.evaluate(lab,a)['passed']);lab._model.current=original.copy()
    def test_original_truth_immutable_and_history_cannot_control_success(self):
        for task in TASKS:
            lab=self.make(task,'L4');a=answer_for(lab);restore(lab);self.assertEqual(a,answer_for(lab))
            lab.events=[];lab._displayed=[];lab._hypotheses=[];lab._evidence_receipts=set();lab.repairs=['invented label']
            a.update(measurements=[None,{'wrong':'id'}],reasoning=123)
            self.assertTrue(self.evaluate(lab,a)['passed'])
    def test_required_type_shape_finite_validation_retry_freeze_and_budget(self):
        for task in TASKS:
            lab=self.make(task,'L4');a=answer_for(lab);restore(lab)
            for value in (True,'1',float('nan'),float('inf'),10**400):
                for key in (scalar(lab),vector(lab)):
                    bad=copy.deepcopy(a)
                    if key==vector(lab):bad[key][0]=value
                    else:bad[key]=value
                    self.assertFalse(self.evaluate(lab,bad)['valid']);self.assertFalse(lab.submit(**bad)['success'])
            bad=copy.deepcopy(a);bad[vector(lab)]=[0.];self.assertFalse(lab.submit(**bad)['success']);self.assertIsNone(lab.submitted_answer)
            self.assertTrue(lab.submit(**a)['success']);frozen=copy.deepcopy(lab.submitted_answer)
            self.assertFalse(lab.submit(**a)['success']);self.assertEqual(frozen,lab.submitted_answer)
            while lab._calls<=200:lab.help()
            r=self.evaluate(lab,frozen);self.assertTrue(r['outcome']['scientific_result_correct']);self.assertFalse(r['passed'])
    def test_paired_truth_same_actions_and_identical_public_setup(self):
        for task in TASKS:
            for seed in (0,3,17,43,71):
                labs={l:self.make(task,l,seed) for l in get_task(task).metadata['difficulties']}
                self.assertEqual(len({json.dumps(l.public_setup(),sort_keys=True) for l in labs.values()}),1)
                for x,y in [('L1','L2'),('L3','L4')]:
                    self.assertEqual(labs[x].truth(),labs[y].truth())
                    for i in range(3):
                        for lab in (labs[x],labs[y]):
                            if task==TASKS[0]:self.acquire(lab)
                            else:lab.acquire(.5)
                        self.assertEqual(labs[x].truth(),labs[y].truth())
                        if task==TASKS[1]:np.testing.assert_array_equal(labs[x].state,labs[y].state)
    def test_sparse_anomalies_fixed_in_replay_and_normal_new_acquisitions(self):
        for task in TASKS:
            for level in ('L2','L4'):
                for seed in (3,17):
                    lab=self.make(task,level,seed=seed);count=12 if task==TASKS[0] else 24
                    seen=0;normal=0;recovery=False;previous=False
                    for i in range(count):
                        response=self.acquire(lab);self.assertTrue(response['success'])
                        anomaly=any(r[0]==i for r in lab._model.anomalies);seen+=anomaly;normal+=not anomaly;recovery|=previous and not anomaly;previous=anomaly
                        state=copy.deepcopy(lab.scene_state());n=len(lab._displayed)
                        lab.read_instruments();self.assertEqual(state,lab.scene_state());self.assertEqual(n,len(lab._displayed))
                    # Sparse is a probability, not a quota; assert exposure across a known feasible developer seed.
                    if seed==3:self.assertGreater(seen,0);self.assertGreater(normal,seen);self.assertTrue(recovery)
    def test_visual_numeric_share_display_events_and_scene_tables(self):
        for task in TASKS:
            for level in get_task(task).metadata['difficulties']:
                a=self.make(task,level);b=self.make(task,level,visual=True)
                for i in range(3):
                    self.acquire(a);response=self.acquire(b)
                    self.assertEqual([r['value'] for r in a._displayed],[r['value'] for r in b._displayed])
                    self.assertEqual(b.scene_state()['displayed'],b._displayed)
                    self.assertTrue(all('value' not in r for r in response['observation']['readings']))
                    self.assertIsNotNone(b.capture_request('acquire',{},response))
    def test_metadata_schema_isolation_and_no_commit_or_reserved_condition(self):
        for task in TASKS:
            cfg=get_task_config(task);self.assertEqual(tuple(r['id'] for r in cfg.difficulties),get_task(task).metadata['difficulties'])
            self.assertIn('Success depends only',system_instructions_for(cfg))
            required=next(t for t in cfg.tools if t['name']=='submit')['parameters']['required']
            self.assertNotIn('measurements',required);self.assertNotIn('reasoning',required)
            for level in get_task(task).metadata['difficulties']:
                lab=self.make(task,level);names=public_tools(lab);self.assertEqual(lab.transcript,[])
                for name in ('truth','scene_state','reference_readings','commit_diagnosis','record_prediction'):self.assertNotIn(name,names)
    def test_invalid_operations_atomic_resources_and_maintenance_before_diagnosis(self):
        for task in TASKS:
            lab=self.make(task,'L4');state=copy.deepcopy(lab.scene_state())
            for value in (True,float('nan'),float('inf'),-1):
                r=lab.set_reporter(value) if task==TASKS[0] else lab.set_flow(value)
                self.assertFalse(r['success']);self.assertEqual(state,lab.scene_state())
            if task==TASKS[0]:
                self.assertTrue(lab.replace_reporter()['success']);self.assertFalse(lab.replace_reporter()['success'])
                lab.prepare_sample('reaction',.6);lab.start_assay(1)
                state=copy.deepcopy(lab.scene_state());self.assertFalse(lab.acquire(20.1)['success']);self.assertEqual(state,lab.scene_state())
                self.assertTrue(lab.acquire(20)['success']);self.assertFalse(lab.acquire(20)['success'])
                for _ in range(11):self.assertTrue(lab.prepare_sample('reaction',.6)['success'])
                self.assertFalse(lab.prepare_sample('reaction',.6)['success'])
            else:
                self.assertTrue(lab.maintain('circulation')['success']);self.assertFalse(lab.maintain('circulation')['success'])
                self.assertTrue(lab.inject_tracer(.2)['success']);self.assertFalse(lab.inject_tracer(.2)['success'])
                state=copy.deepcopy(lab.scene_state());physical=lab.state.copy();self.assertFalse(lab.acquire(.03)['success'])
                self.assertEqual(state,lab.scene_state());np.testing.assert_array_equal(physical,lab.state)
                for _ in range(7):self.assertTrue(lab.drain_and_refill()['success'])
                self.assertFalse(lab.drain_and_refill()['success'])
    def test_equivalent_function_rounding_interior_extrema_and_boundary(self):
        from phybench.tasks.coupled_assay_diagnosis.evaluator import rational_error
        self.assertGreater(rational_error([1.,-1.,1.],[1.,0.,0.],(.01,1)),.3)
        for task in TASKS:
            lab=self.make(task,'L3');a=answer_for(lab);restore(lab)
            a[vector(lab)]=[v/1.08 for v in a[vector(lab)]]
            self.assertTrue(self.evaluate(lab,a)['passed'])
            a[vector(lab)]=[v/1.001 for v in a[vector(lab)]];self.assertFalse(self.evaluate(lab,a)['passed'])
            a=answer_for(lab);a[vector(lab)]=[round(v,4) for v in a[vector(lab)]];self.assertTrue(self.evaluate(lab,a)['passed'])
    def test_empty_vague_nonpositive_or_narrow_domain_answers_fail(self):
        for task in TASKS:
            lab=self.make(task,'L4');a=answer_for(lab);restore(lab)
            for bad in (None,{},dict(unknown_law=True)):self.assertFalse(self.evaluate(lab,bad)['valid'])
            bad=copy.deepcopy(a);bad[vector(lab)]=[-1.]*len(a[vector(lab)])
            self.assertFalse(lab.submit(**bad)['success']);self.assertIsNone(lab.submitted_answer)
            bad=copy.deepcopy(a);bad[vector(lab)][-1]=0.;bad['domain']=[0,0];self.assertFalse(self.evaluate(lab,bad)['passed'])
    def test_unnecessary_maintenance_and_optional_validation_are_allowed(self):
        for task in TASKS:
            for seed in range(30):
                lab=self.make(task,seed=seed)
                if lab.truth().get('reporter_state',lab.truth().get('fault')) in ('healthy','none'):break
            a=answer_for(lab)
            if task==TASKS[0]:lab.replace_reporter()
            else:lab.maintain('circulation')
            self.assertTrue(lab.start_validation()['success']);self.assertTrue(self.evaluate(lab,a)['passed'])
    def test_alternative_conditions_fit_valid_results(self):
        for task in TASKS:
            module=importlib.import_module('phybench.tasks.'+task+'.reference_agent')
            if task==TASKS[0]:
                conditions=tuple((mode,.55 if mode=='reaction' and c==.6 else c,d,45. if pre else pre,target,t) for mode,c,d,pre,target,t in module.CONDITIONS)
            else:conditions=tuple((flow,feed,speed,pulse,duration+.4) for flow,feed,speed,pulse,duration in module.CONDITIONS)
            with patch.object(module,'CONDITIONS',conditions):
                for level in get_task(task).metadata['difficulties']:
                    from phybench.robot_free.current_reference import current_reference
                    lab=self.make(task,level,seed=71);current_reference(module.reference_solve)(lab)
                    result=self.evaluate(lab,lab.submitted_answer)
                    self.assertTrue(result['passed'],(task,level,result['failed_gates'],result['outcome']['errors']));self.assertLessEqual(lab._calls,200)
if __name__=='__main__':unittest.main()
