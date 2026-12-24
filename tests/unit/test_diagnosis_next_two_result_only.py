"""Scientific and result-only regressions for gas and Venturi four-level tasks."""
from tests.unit.current_contract_fixtures import evaluate_fixture
import copy,importlib,inspect,json,tempfile,unittest
from pathlib import Path
from phybench.tasks import get_task
from phybench.robot_free.isolation import public_tools
from phybench.studio.catalog import get_task_config,system_instructions_for

TASKS=('gas_seal_diagnosis','venturi_meter_fault_diagnosis')

def answer_for(lab):
    truth=lab.truth()
    if lab.task_id==TASKS[0]:
        return {k:truth[k] for k in ('initial_gas_amount_mol','initial_seal_status','leak_conductance_coefficients')} | {'final_seal_status':'sealed'}
    return dict(fault=truth['fault'],a_pa_per_l_min=truth['a'],b_pa_per_l_min_squared=truth['b'],
                initial_tau_s=truth['initial_tau'],channel_coefficients=truth['channel_coefficients'])

def restore(lab,*,unnecessary=False):
    if lab.task_id==TASKS[0]:
        if lab._model.initial_k or unnecessary:
            lab.replace_seal();lab.set_seal_compression(round(lab._model.optimal_compression,2))
    else:
        if lab._model.fault=='zero_offset':lab.zero_meter(lab._model.initial_offset)
        elif lab._model.fault!='normal' or unnecessary:lab.replace_line()

class DiagnosisNextResultTests(unittest.TestCase):
    def make(self,task,level='L1',seed=3,visual=False):
        directory=tempfile.TemporaryDirectory();self.addCleanup(directory.cleanup)
        api=importlib.import_module('phybench.tasks.'+task+'.robot_free')
        return (api.create_visual_lab if visual else api.create_lab)(seed=seed,output_dir=Path(directory.name),difficulty=level)
    def evaluate(self,lab,answer):
        return evaluate_fixture(lab,answer)

    def test_result_without_evidence_or_commitment_and_bad_optional_notes(self):
        for task in TASKS:
            for level in get_task(task).metadata['difficulties']:
                for visual in (False,True):
                    with self.subTest(task=task,level=level,visual=visual):
                        lab=self.make(task,level,visual=visual);answer=answer_for(lab);restore(lab)
                        self.assertEqual(lab._displayed,[])
                        self.assertTrue(lab.submit(**answer,measurements={'fabricated':'bad'},reasoning=False)['success'])
                        result=self.evaluate(lab,lab.submitted_answer)
                        self.assertTrue(result['passed'],result['reason'])
                        self.assertIsNone(result['outcome']['evidence_sufficient'])
                        self.assertEqual(result['outcome']['evidence_status'],'not_assessed')
                        self.assertEqual(result['hard_gates'],[]);self.assertEqual(result['score_weights'],{})
                        self.assertEqual(result['score'],1.)

    def test_actual_unrepaired_state_and_wrong_scientific_answers_fail(self):
        for task in TASKS:
            for level in get_task(task).metadata['difficulties']:
                lab=self.make(task,level);answer=answer_for(lab)
                if lab._model.initial_k if task==TASKS[0] else lab._model.fault!='normal':
                    self.assertFalse(self.evaluate(lab,answer)['outcome']['scientific_result_correct'])
                restore(lab)
                wrong=copy.deepcopy(answer)
                if task==TASKS[0]:wrong['leak_conductance_coefficients']=[1e-8,0.]
                else:wrong['channel_coefficients']=[0.,0.,0.,0.]
                self.assertFalse(self.evaluate(lab,wrong)['passed'])
                wrong=copy.deepcopy(answer)
                if task==TASKS[0]:wrong['initial_gas_amount_mol']*=1.1
                else:wrong['initial_tau_s']*=2
                self.assertFalse(self.evaluate(lab,wrong)['passed'])

    def test_wrong_labels_and_false_final_claims_fail(self):
        for task in TASKS:
            lab=self.make(task,'L4');answer=answer_for(lab);restore(lab)
            if task==TASKS[0]:answer['initial_seal_status']='sealed'
            else:answer['fault']='normal'
            self.assertFalse(self.evaluate(lab,answer)['passed'])
            answer=answer_for(lab)
            if task==TASKS[0]:lab._model.k=lab._model.assembled_conductance(0.)
            else:lab._model.curvature=.1
            self.assertFalse(self.evaluate(lab,answer)['passed'])

    def test_safety_atomicity_and_no_diagnosis_prerequisite(self):
        for task in TASKS:
            lab=self.make(task,'L4');initial=copy.deepcopy(lab.scene_state())
            for value in (True,float('nan'),float('inf'),-1):
                response=lab.set_volume(value) if task==TASKS[0] else lab.set_flow(value)
                self.assertFalse(response['success']);self.assertEqual(lab.scene_state(),initial)
            if task==TASKS[0]:
                amount=lab._model.n
                self.assertTrue(lab.replace_seal()['success']);self.assertEqual(amount,lab._model.n)
                state=(lab.compression,lab._model.k)
                self.assertFalse(lab.set_seal_compression(.505)['success']);self.assertEqual(state,(lab.compression,lab._model.k))
            else:
                self.assertTrue(lab.replace_line()['success'])
                self.assertTrue(lab.zero_meter(0)['success'])
                self.assertFalse(lab.replace_line()['success'])

    def test_numbers_shapes_invalid_retry_submission_freeze_and_budget(self):
        for task in TASKS:
            lab=self.make(task,'L4');answer=answer_for(lab);restore(lab)
            scalar='initial_gas_amount_mol' if task==TASKS[0] else 'initial_tau_s'
            vector='leak_conductance_coefficients' if task==TASKS[0] else 'channel_coefficients'
            for value in (True,'1',float('nan'),float('inf')):
                bad=copy.deepcopy(answer);bad[scalar]=value
                self.assertFalse(lab.submit(**bad)['success']);self.assertIsNone(lab.submitted_answer)
                bad=copy.deepcopy(answer);bad[vector][0]=value
                self.assertFalse(lab.submit(**bad)['success'])
            bad=copy.deepcopy(answer);bad[vector]=[]
            self.assertFalse(lab.submit(**bad)['success'])
            self.assertTrue(lab.submit(**answer)['success'])
            frozen=copy.deepcopy(lab.submitted_answer)
            self.assertFalse(lab.submit(**answer)['success']);self.assertEqual(frozen,lab.submitted_answer)
            while lab._calls<=200:lab.help()
            result=self.evaluate(lab,frozen)
            self.assertTrue(result['outcome']['scientific_result_correct']);self.assertFalse(result['passed'])

    def test_paired_science_truth_and_public_contract(self):
        for task in TASKS:
            for seed in (0,3,17,43,71):
                labs={level:self.make(task,level,seed) for level in get_task(task).metadata['difficulties']}
                self.assertEqual(len({json.dumps(l.public_setup(),sort_keys=True) for l in labs.values()}),1)
                for a,b in [('L1','L2'),('L3','L4')]:
                    self.assertEqual(labs[a].truth(),labs[b].truth())
                    for _ in range(5):
                        for l in (labs[a],labs[b]):
                            if task==TASKS[0]:l.wait(5)
                            else:l.set_flow(1.);l.wait(1.);l.acquire()
                        self.assertEqual(labs[a].truth(),labs[b].truth())

    def test_sparse_event_errors_fixed_on_replay_and_new_sampling_recovers(self):
        for task in TASKS:
            for level in ('L2','L4'):
                lab=self.make(task,level,seed=3);seen=clean=0;recovered=False;previous=False
                for i in range(48):
                    response=lab.wait(0) if task==TASKS[0] else lab.acquire()
                    self.assertTrue(response['success'])
                    anomalous=i in lab._model.anomalies
                    seen+=anomalous;clean+=not anomalous;recovered|=previous and not anomalous;previous=anomalous
                    old=copy.deepcopy(lab.scene_state());count=len(lab._displayed)
                    lab.read_instruments();self.assertEqual(old,lab.scene_state());self.assertEqual(count,len(lab._displayed))
                self.assertGreater(seen,0);self.assertGreater(clean,seen);self.assertTrue(recovered)

    def test_registered_metadata_schema_isolation_and_visual_hiding(self):
        for task in TASKS:
            config=get_task_config(task)
            self.assertEqual(tuple(r['id'] for r in config.difficulties),get_task(task).metadata['difficulties'])
            self.assertIn('Success depends only',system_instructions_for(config))
            submit=next(t for t in config.tools if t['name']=='submit')
            self.assertNotIn('measurements',submit['parameters']['required'])
            for level in get_task(task).metadata['difficulties']:
                lab=self.make(task,level);before=copy.deepcopy(lab.transcript);tools=public_tools(lab)
                self.assertEqual(before,lab.transcript);self.assertNotIn('truth',tools);self.assertNotIn('scene_state',tools)
                lab=self.make(task,level,visual=True)
                name='wait' if task==TASKS[0] else 'acquire'
                response=lab.wait(0) if task==TASKS[0] else lab.acquire()
                self.assertTrue(all('value' not in r for r in response['observation']['readings']))
                self.assertIsNotNone(lab.capture_request(name,{},response))

    def test_alternative_valid_strategy_and_independent_seed_reference(self):
        for task in TASKS:
            api=importlib.import_module('phybench.tasks.'+task+'.robot_free')
            reference=importlib.import_module('phybench.tasks.'+task+'.reference_agent')
            source=inspect.getsource(reference.reference_solve)
            source=source.replace('(0.,.35,.65,1.,1.3,1.6,1.9)','(0.,.4,.7,1.05,1.4,1.65,1.95)')
            source=source.replace('(110,(0,3,5,7,10,15,20,25,30)),(150,(0,10,20,30))','(115,(0,4,6,8,11,16,21,26,31)),(155,(0,12,18,30))')
            namespace=dict(reference.__dict__);exec(source,namespace)
            for level in get_task(task).metadata['difficulties']:
                lab=self.make(task,level,seed=71);namespace['reference_solve'](lab)
                self.assertTrue(self.evaluate(lab,lab.submitted_answer)['passed'])
                for seed in (137,503,917):
                    lab=self.make(task,level,seed=seed);api.reference_solve(lab)
                    self.assertTrue(self.evaluate(lab,lab.submitted_answer)['passed'])
                    self.assertLessEqual(lab._calls,200)

    def test_tolerances_rounding_and_scientifically_equivalent_curves(self):
        from phybench.tasks.venturi_meter_fault_diagnosis.evaluator import curve_error
        self.assertEqual(curve_error([2.,3500,0,0],[0,3500,0,0]),2.)
        self.assertGreater(curve_error([2.00001,3500,0,0],[0,3500,0,0]),2.)
        for task in TASKS:
            lab=self.make(task,'L3');answer=answer_for(lab);restore(lab)
            if task==TASKS[0]:answer['leak_conductance_coefficients']=[round(x,12) for x in answer['leak_conductance_coefficients']]
            else:
                answer['a_pa_per_l_min']=round(answer['a_pa_per_l_min'],1);answer['b_pa_per_l_min_squared']=round(answer['b_pa_per_l_min_squared'],1)
                answer['channel_coefficients'][1]+=.5
            self.assertTrue(self.evaluate(lab,answer)['passed'])

    def test_unnecessary_intervention_is_allowed_if_final_state_is_healthy(self):
        for task in TASKS:
            lab=self.make(task,'L1',seed=0)
            answer=answer_for(lab);restore(lab,unnecessary=True)
            self.assertTrue(self.evaluate(lab,answer)['passed'])

if __name__=='__main__':unittest.main()
