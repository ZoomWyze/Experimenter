"""Migration regressions for the two four-level diagnosis tasks."""
from tests.unit.current_contract_fixtures import evaluate_fixture
import copy
import importlib
import inspect
import json
import tempfile
import unittest
from pathlib import Path
from phybench.tasks import get_task
from phybench.robot_free.isolation import public_tools
from phybench.studio.catalog import get_task_config, system_instructions_for

TASKS=('ammeter_calibration_fault',)

def answer_for(lab):
    truth=lab.truth()
    if lab.task_id==TASKS[0]:
        return {k:truth[k] for k in ('fault_type','zero_offset_div','low_shunt_ohm','high_shunt_ohm')} | {'response_coefficients':truth['original_response']}
    return {k:truth[k] for k in ('fault','input_resistance_ohm','input_capacitance_pf','admittance_real_us','admittance_imag_us')}

def restore(lab):
    if lab.task_id==TASKS[0]:
        from phybench.tasks.ammeter_calibration_fault.model import nominal_shunt
        fault=lab.truth()['fault_type']
        if fault=='zero_offset': lab.adjust_zero(-lab.truth()['zero_offset_div'])
        elif fault!='none':
            name=fault.removeprefix('nonlinear_') if fault.startswith('nonlinear_') else fault.split('_')[0]
            lab.replace_shunt(name,nominal_shunt(name))
    else:
        fault=lab.truth()['fault']
        if fault!='normal': lab.replace_module('input_resistor' if fault in ('low_resistance','frequency_leakage') else 'input_capacitor')

class DiagnosisResultOnlyTests(unittest.TestCase):
    def lab(self,task,level='L1',seed=3,visual=False):
        directory=tempfile.TemporaryDirectory();self.addCleanup(directory.cleanup)
        api=importlib.import_module('phybench.tasks.'+task+'.robot_free')
        return (api.create_visual_lab if visual else api.create_lab)(seed=seed,output_dir=Path(directory.name),difficulty=level)

    def evaluate(self,lab,answer):
        return evaluate_fixture(lab,answer)

    def test_correct_results_without_measurements_or_lock_and_wrong_optional_diagnostics(self):
        for task in TASKS:
            for level in get_task(task).metadata['difficulties']:
                for visual in (False,True):
                    with self.subTest(task=task,level=level,visual=visual):
                        lab=self.lab(task,level,visual=visual)
                        answer=answer_for(lab)
                        restore(lab)
                        # No acquired energized calibration and no diagnosis/prediction lock.
                        self.assertTrue(lab.submit(**answer,measurements={'foreign':'malformed'},reasoning=False)['success'])
                        result=self.evaluate(lab,lab.submitted_answer)
                        self.assertTrue(result['passed'],result['reason'])
                        self.assertTrue(result['outcome']['scientific_result_correct'])
                        self.assertIsNone(result['outcome']['evidence_sufficient'])
                        self.assertEqual(result['outcome']['evidence_status'],'not_assessed')
                        self.assertEqual(result['score'],1.)
                        self.assertEqual(result['hard_gates'],[])

    def test_wrong_relation_wrong_diagnosis_and_actual_unrepaired_system_fail(self):
        for task in TASKS:
            for level in get_task(task).metadata['difficulties']:
                lab=self.lab(task,level)
                answer=answer_for(lab)
                if lab.truth().get('fault_type',lab.truth().get('fault')) not in ('none','normal'):
                    self.assertFalse(self.evaluate(lab,answer)['outcome']['scientific_result_correct'])
                restore(lab)
                wrong=copy.deepcopy(answer)
                wrong['fault_type' if task==TASKS[0] else 'fault']='none' if task==TASKS[0] else 'normal'
                if wrong!=answer:self.assertFalse(self.evaluate(lab,wrong)['passed'])
                if task==TASKS[0]:wrong['response_coefficients']['low']=[0.,0.,0.,0.]
                else:wrong['admittance_real_us']=[0.,0.,0.,0.];wrong['admittance_imag_us']=[0.,0.,0.,0.]
                self.assertFalse(self.evaluate(lab,wrong)['passed'])

    def test_strict_numbers_invalid_then_valid_freeze_and_budget(self):
        for task in TASKS:
            lab=self.lab(task,'L4');answer=answer_for(lab);restore(lab)
            scalar='zero_offset_div' if task==TASKS[0] else 'input_resistance_ohm'
            vector='response_coefficients' if task==TASKS[0] else 'admittance_real_us'
            for value in (True,'0',float('nan'),float('inf')):
                wrong=copy.deepcopy(answer);wrong[scalar]=value
                self.assertFalse(lab.submit(**wrong)['success'])
                self.assertIsNone(lab.submitted_answer)
                wrong=copy.deepcopy(answer)
                (wrong[vector]['low'] if task==TASKS[0] else wrong[vector])[0]=value
                self.assertFalse(lab.submit(**wrong)['success'])
            self.assertTrue(lab.submit(**answer)['success'])
            frozen=copy.deepcopy(lab.submitted_answer)
            self.assertFalse(lab.submit(**answer)['success'])
            self.assertEqual(lab.submitted_answer,frozen)
            while lab._calls<=200:lab.help()
            result=self.evaluate(lab,frozen)
            self.assertTrue(result['outcome']['scientific_result_correct'])
            self.assertFalse(result['outcome']['budget_compliant'])
            self.assertFalse(result['passed'])

    def test_both_axis_science_pairs_and_common_public_contract(self):
        for task in TASKS:
            for seed in (0,3,17,43,71):
                labs={level:self.lab(task,level,seed) for level in get_task(task).metadata['difficulties']}
                self.assertEqual(len({json.dumps(l.public_setup(),sort_keys=True) for l in labs.values()}),1)
                for a,b in [('L1','L2'),('L3','L4')]:
                    self.assertEqual(labs[a].truth(),labs[b].truth())
                    for _ in range(3):
                        if task==TASKS[0]:
                            for lab in (labs[a],labs[b]):lab.set_source(.4);lab.disconnect_source()
                            self.assertEqual(labs[a]._model.circuit(.4,'low'),labs[b]._model.circuit(.4,'low'))
                        else:
                            for lab in (labs[a],labs[b]):lab.acquire()
                            self.assertEqual(labs[a]._model.response(100,1000),labs[b]._model.response(100,1000))
                    self.assertEqual(labs[a].truth(),labs[b].truth() | ({'anomaly_id':labs[a].truth()['anomaly_id']} if task==TASKS[0] else {}))

    def test_sparse_events_fixed_on_replay_and_new_acquisition_recovers(self):
        for task in TASKS:
            for level in ('L2','L4'):
                lab=self.lab(task,level,seed=0); normal=0;bad=0;recovered=False;previous=False
                for _ in range(24):
                    if task==TASKS[0]:lab.set_source(.4)
                    else:lab.acquire()
                    anomaly=bool(lab._model.anomalies and lab._model.anomalies[-1]==(len(lab._displayed)-2 if task==TASKS[0] else len(lab.acquisitions)-1))
                    bad+=anomaly;normal+=not anomaly;recovered|=previous and not anomaly;previous=anomaly
                    frozen=copy.deepcopy(lab.scene_state());count=len(lab._displayed)
                    lab.read_instruments();self.assertEqual(frozen,lab.scene_state());self.assertEqual(count,len(lab._displayed))
                    if task==TASKS[0]:lab.disconnect_source()
                self.assertGreater(bad,0);self.assertGreater(normal,bad);self.assertTrue(recovered)

    def test_registered_levels_broker_and_visual_boundary(self):
        for task in TASKS:
            config=get_task_config(task)
            self.assertEqual(tuple(r['id'] for r in config.difficulties),get_task(task).metadata['difficulties'])
            self.assertIn('Success depends only',system_instructions_for(config))
            submit=next(t for t in config.tools if t['name']=='submit')
            self.assertNotIn('measurements',submit['parameters']['required'])
            for level in get_task(task).metadata['difficulties']:
                numeric=self.lab(task,level);before=copy.deepcopy(numeric.transcript)
                tools=public_tools(numeric)
                self.assertEqual(before,numeric.transcript)
                self.assertNotIn('truth',tools);self.assertNotIn('scene_state',tools)
                self.assertIn('submit',tools)
                visual=self.lab(task,level,visual=True)
                response=visual.set_source(.4) if task==TASKS[0] else visual.acquire()
                self.assertTrue(all('value' not in r for r in response['observation']['readings']))
                self.assertIsNotNone(visual.capture_request('set_source' if task==TASKS[0] else 'acquire',{},response))

    def test_equivalent_scientific_curves_and_tolerance_boundaries(self):
        from phybench.tasks.ammeter_calibration_fault.evaluator import curve_error
        self.assertEqual(curve_error([.5,100,0,0],[0,100,0,0]),.5)
        self.assertGreater(curve_error([.500001,100,0,0],[0,100,0,0]),.5)
        for task in TASKS:
            lab=self.lab(task,'L3');answer=answer_for(lab);restore(lab)
            if task==TASKS[0]:
                answer['response_coefficients']['low'][0]+=.1
            else:
                answer['admittance_real_us'][1]+=.005
            self.assertTrue(self.evaluate(lab,answer)['passed'])

    def test_reference_reaches_all_registered_levels_and_independent_seeds(self):
        for task in TASKS:
            api=importlib.import_module('phybench.tasks.'+task+'.robot_free')
            for level in get_task(task).metadata['difficulties']:
                for seed in (71,137,503,917):
                    with self.subTest(task=task,level=level,seed=seed):
                        lab=self.lab(task,level,seed)
                        api.reference_solve(lab)
                        result=self.evaluate(lab,lab.submitted_answer)
                        self.assertTrue(result['passed'],result['outcome']['errors'])
                        self.assertLessEqual(lab._calls,200)

    def test_alternative_display_strategy(self):
        for task in TASKS:
            api=importlib.import_module('phybench.tasks.'+task+'.robot_free')
            source=inspect.getsource(api.reference_solve)
            source=source.replace('.82)', '.80)').replace('2.45)', '2.40)').replace('np.linspace(.08,maximum,7)','np.linspace(.10,maximum,7)')
            source=source.replace('5000.,15000.,30000.,40000.','4000.,13000.,28000.,41000.')
            namespace=dict(api.__dict__);exec(source,namespace)
            for level in get_task(task).metadata['difficulties']:
                lab=self.lab(task,level,seed=71);namespace['reference_solve'](lab)
                self.assertTrue(self.evaluate(lab,lab.submitted_answer)['passed'])

if __name__=='__main__':unittest.main()
