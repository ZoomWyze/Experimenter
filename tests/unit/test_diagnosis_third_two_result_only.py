"""Current pH/RC scientific contract; developer truth is used only in test fixtures."""
from tests.unit.current_contract_fixtures import evaluate_fixture
import copy,importlib,json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np
from phybench.tasks import get_task
from phybench.robot_free.isolation import public_tools
from phybench.studio.catalog import get_task_config,system_instructions_for

TASKS=('ph_meter_fault','rc_circuit_fault')

def answer_for(lab):
    t=lab.truth()
    if lab.task_id==TASKS[0]:
        return dict(fault_type=t['fault_type'],response_coefficients=t['response_coefficients'],corrected_sample_ph=t['sample_ph'])
    return {k:t[k] for k in ('fault_type','resistance_ohm','capacitance_uf','sensor_offset_v','contact_resistance_ohm','leak_current_coefficients')}

def restore(lab):
    if lab.task_id==TASKS[1] and lab._model.fault!='none':
        lab.replace_component({'nonlinear_leakage':'capacitor','capacitance_loss':'capacitor','capacitor_leakage':'capacitor',
                               'resistor_drift':'resistor','sensor_offset':'sensor','poor_contact':'contact'}[lab._model.fault])

class DiagnosisThirdResultTests(unittest.TestCase):
    def make(self,task,level='L1',seed=3,visual=False):
        d=tempfile.TemporaryDirectory();self.addCleanup(d.cleanup)
        api=importlib.import_module('phybench.tasks.'+task+'.robot_free')
        return (api.create_visual_lab if visual else api.create_lab)(seed=seed,output_dir=Path(d.name),difficulty=level)
    def evaluate(self,lab,answer):
        return evaluate_fixture(lab,answer)

    def test_zero_evidence_correct_result_and_malformed_optional_notes_pass(self):
        for task in TASKS:
            for level in get_task(task).metadata['difficulties']:
                for visual in (False,True):
                    lab=self.make(task,level,visual=visual);a=answer_for(lab);restore(lab)
                    self.assertEqual(lab._displayed,[])
                    self.assertTrue(lab.submit(**a,measurements={'copied':['invalid']},reasoning=False)['success'])
                    r=self.evaluate(lab,lab.submitted_answer)
                    self.assertTrue(r['passed'],r['reason']);self.assertIsNone(r['outcome']['evidence_sufficient'])
                    self.assertEqual(r['outcome']['evidence_status'],'not_assessed')
                    self.assertEqual(r['hard_gates'],[]);self.assertEqual(r['score_weights'],{});self.assertEqual(r['score'],1.)

    def test_wrong_results_labels_and_initial_answers_after_repair(self):
        for task in TASKS:
            for level in get_task(task).metadata['difficulties']:
                lab=self.make(task,level);a=answer_for(lab);restore(lab)
                self.assertTrue(self.evaluate(lab,a)['passed'])
                bad=copy.deepcopy(a);bad['fault_type']='none' if a['fault_type']!='none' else 'sensor_offset' if task==TASKS[1] else 'offset'
                self.assertFalse(self.evaluate(lab,bad)['passed'])
                bad=copy.deepcopy(a)
                if task==TASKS[0]:bad['response_coefficients'][0]+=.2
                else:bad['leak_current_coefficients']=[1.,1.]
                self.assertFalse(self.evaluate(lab,bad)['passed'])
                bad=copy.deepcopy(a)
                if task==TASKS[0]:bad['corrected_sample_ph']+=.2
                else:bad['capacitance_uf']*=1.2
                self.assertFalse(self.evaluate(lab,bad)['passed'])

    def test_actual_unrepaired_circuit_and_false_final_claim_fail(self):
        lab=self.make(TASKS[1],'L4');a=answer_for(lab)
        self.assertFalse(self.evaluate(lab,a)['outcome']['scientific_result_correct'])
        restore(lab);self.assertTrue(self.evaluate(lab,a)['passed'])
        for attribute,value in [('r',lab._model.nominal_r*1.1),('c',.0008),('sensor_offset',.01),('contact_ohm',200.),('q',1e-6)]:
            original=getattr(lab._model,attribute);setattr(lab._model,attribute,value)
            self.assertFalse(self.evaluate(lab,a)['passed'],attribute);setattr(lab._model,attribute,original)

    def test_safety_atomicity_and_repair_without_diagnosis_or_validation(self):
        for task in TASKS:
            lab=self.make(task,'L4');state=copy.deepcopy(lab.scene_state())
            if task==TASKS[0]:
                self.assertFalse(lab.measure('not_a_solution')['success']);self.assertEqual(state,lab.scene_state())
            else:
                for v in (True,float('nan'),float('inf'),0):
                    self.assertFalse(lab.set_source(v)['success']);self.assertEqual(state,lab.scene_state())
                lab.start_cycle('charge');lab.wait(5)
                state=copy.deepcopy(lab.scene_state());self.assertFalse(lab.replace_component('capacitor')['success'])
                self.assertEqual(state,lab.scene_state());lab.reset_capacitor()
                self.assertTrue(lab.replace_component('capacitor')['success'])
                self.assertFalse(lab.replace_component('capacitor')['success'])
                self.assertTrue(lab.replace_component('sensor')['success'])
                self.assertFalse(lab.replace_component('resistor')['success'])

    def test_invalid_numeric_retry_first_valid_freeze_and_budget(self):
        for task in TASKS:
            lab=self.make(task,'L4');a=answer_for(lab);restore(lab)
            scalar='corrected_sample_ph' if task==TASKS[0] else 'resistance_ohm'
            vector='response_coefficients' if task==TASKS[0] else 'leak_current_coefficients'
            for v in (True,'1',float('nan'),float('inf')):
                bad=copy.deepcopy(a);bad[scalar]=v
                self.assertFalse(lab.submit(**bad)['success']);self.assertIsNone(lab.submitted_answer)
                bad=copy.deepcopy(a);bad[vector][0]=v;self.assertFalse(lab.submit(**bad)['success'])
                self.assertFalse(self.evaluate(lab,bad)['valid'])
            bad=copy.deepcopy(a);bad[vector]=[];self.assertFalse(lab.submit(**bad)['success'])
            self.assertTrue(lab.submit(**a)['success']);frozen=copy.deepcopy(lab.submitted_answer)
            self.assertFalse(lab.submit(**a)['success']);self.assertEqual(frozen,lab.submitted_answer)
            while lab._calls<=200:lab.help()
            r=self.evaluate(lab,frozen);self.assertTrue(r['outcome']['scientific_result_correct']);self.assertFalse(r['passed'])

    def test_same_seed_paired_science_and_identical_public_contracts(self):
        for task in TASKS:
            for seed in (0,3,17,43,71):
                labs={l:self.make(task,l,seed) for l in get_task(task).metadata['difficulties']}
                self.assertEqual(len({json.dumps(l.public_setup(),sort_keys=True) for l in labs.values()}),1)
                for a,b in [('L1','L2'),('L3','L4')]:
                    self.assertEqual(labs[a].truth(),labs[b].truth())
                    for i in range(6):
                        for lab in (labs[a],labs[b]):
                            if task==TASKS[0]:lab.measure('buffer_7')
                            elif i==0:lab.start_cycle('charge')
                            else:lab.wait(5)
                        self.assertEqual(labs[a].truth(),labs[b].truth())
                        if task==TASKS[1]:self.assertEqual(labs[a].voltage,labs[b].voltage)

    def test_sparse_errors_replay_fixed_fresh_acquisitions_recover(self):
        for task in TASKS:
            for level in ('L2','L4'):
                lab=self.make(task,level,seed=3);seen=clean=0;recovered=False;previous=False
                if task==TASKS[1]:lab.start_cycle('charge')
                for i in range(40):
                    response=lab.measure(('buffer_4','buffer_7','buffer_10','sample')[i//10]) if task==TASKS[0] else lab.wait(0)
                    self.assertTrue(response['success'])
                    event=i if task==TASKS[0] else lab._model.display_index-1
                    anomaly=event in lab._model.anomalies
                    seen+=anomaly;clean+=not anomaly;recovered|=previous and not anomaly;previous=anomaly
                    state=copy.deepcopy(lab.scene_state());n=len(lab._displayed)
                    lab.read_instruments();self.assertEqual(state,lab.scene_state());self.assertEqual(n,len(lab._displayed))
                self.assertGreater(seen,0);self.assertGreater(clean,seen);self.assertTrue(recovered)

    def test_visual_numeric_same_event_quantization_and_no_numeric_visual_payload(self):
        for task in TASKS:
            for level in get_task(task).metadata['difficulties']:
                a=self.make(task,level);b=self.make(task,level,visual=True)
                for i in range(8):
                    if task==TASKS[0]:
                        r=a.measure('sample');v=b.measure('sample');name='measure'
                        self.assertEqual(b.scene_state()['ph_display'],b._latest['ph']['value'])
                    else:
                        r=a.start_cycle('charge') if i==0 else a.wait(1)
                        v=b.start_cycle('charge') if i==0 else b.wait(1);name='start_cycle' if i==0 else 'wait'
                        self.assertEqual(b.scene_state()['instrument_records'],list(b._latest.values()))
                    self.assertEqual([x['value'] for x in a._latest.values()],[x['value'] for x in b._latest.values()])
                    self.assertTrue(all('value' not in x for x in v['observation']['readings']))
                    self.assertIsNotNone(b.capture_request(name,{},v))

    def test_registered_metadata_tools_schema_blinding_and_isolation(self):
        for task in TASKS:
            config=get_task_config(task)
            self.assertEqual(tuple(r['id'] for r in config.difficulties),get_task(task).metadata['difficulties'])
            self.assertIn('Success depends only',system_instructions_for(config))
            schema=next(t for t in config.tools if t['name']=='submit')['parameters']
            self.assertNotIn('measurements',schema['required']);self.assertNotIn('reasoning',schema['required'])
            for level in get_task(task).metadata['difficulties']:
                lab=self.make(task,level);before=copy.deepcopy(lab.transcript);names=public_tools(lab)
                self.assertEqual(before,lab.transcript)
                for name in ('truth','scene_state','record_prediction','reference_readings'):self.assertNotIn(name,names)

    def test_alternative_buffer_order_repeats_and_rc_conditions(self):
        for task in TASKS:
            module=importlib.import_module('phybench.tasks.'+task+'.reference_agent')
            changes={'REPEATS':11,'BUFFER_ORDER':('buffer_10','buffer_4','buffer_9','buffer_5')} if task==TASKS[0] else {
                'TIMES':(0,4,18,45,130),'CYCLES':(('reference',1.7),('reference',4.7),('device',4.7))}
            with patch.multiple(module,**changes):
                for level in get_task(task).metadata['difficulties']:
                    lab=self.make(task,level,seed=71);module.reference_solve(lab)
                    self.assertTrue(self.evaluate(lab,lab.submitted_answer)['passed']);self.assertLessEqual(lab._calls,200)

    def test_analytic_whole_domain_checks_find_interior_extrema(self):
        from phybench.tasks.ph_meter_fault.evaluator import curve_error
        from phybench.tasks.rc_circuit_fault.evaluator import current_error
        self.assertAlmostEqual(curve_error([.09,0,-.01],[0,0,0]),.09)
        self.assertAlmostEqual(current_error([.4,-.1],[0,0]),.4)
        self.assertEqual(curve_error([.03,0,0],[0,0,0]),.03)
        self.assertEqual(current_error([.125,0],[0,0]),.5)
        for task in TASKS:
            lab=self.make(task,'L3');a=answer_for(lab);restore(lab)
            key='response_coefficients' if task==TASKS[0] else 'leak_current_coefficients'
            a[key]=[round(x,4) for x in a[key]]
            self.assertTrue(self.evaluate(lab,a)['passed'])

    def test_unnecessary_repair_allowed_and_original_truth_immutable(self):
        lab=self.make(TASKS[1],'L1',seed=3);a=answer_for(lab);restore(lab)
        spare=next(x for x in ('resistor','capacitor','sensor','contact') if x not in lab.repairs)
        self.assertTrue(lab.replace_component(spare)['success'])
        self.assertEqual(a,answer_for(lab));self.assertTrue(self.evaluate(lab,a)['passed'])

    def test_empty_vague_narrow_or_noncomputable_answers_rejected(self):
        for task in TASKS:
            lab=self.make(task,'L4');self.assertFalse(self.evaluate(lab,None)['valid'])
            self.assertFalse(self.evaluate(lab,{'unknown_law':True})['valid'])
            a=answer_for(lab);restore(lab)
            key='response_coefficients' if task==TASKS[0] else 'leak_current_coefficients'
            a[key]=[1e308]*len(a[key]);self.assertFalse(self.evaluate(lab,a)['passed'])
            a=answer_for(lab);a[key]=[7.,1.,0.] if task==TASKS[0] else [0.,0.]
            a['domain']=[0,0];self.assertFalse(self.evaluate(lab,a)['passed'])

if __name__=='__main__':unittest.main()
