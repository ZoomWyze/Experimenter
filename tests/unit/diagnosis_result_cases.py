"""Reusable current-contract scenarios for migrated historical diagnosis tests."""
import copy,importlib,tempfile
from tests.unit.test_diagnosis_third_two_result_only import answer_for,restore

def assert_diagnosis_case(test,task,case):
    api=importlib.import_module('phybench.tasks.'+task+'.robot_free')
    with tempfile.TemporaryDirectory() as d:
        lab=api.create_lab(seed=3,difficulty='L4',output_dir=d);answer=answer_for(lab);restore(lab)
        # Restoration can acquire additional instrument events. The final
        # scientific review must describe the resulting event ledger.
        from phybench.core.measurement_diagnosis import targets
        affected = targets(lab)
        answer['measurement_assessment'] = {'anomaly_detected': bool(affected), 'affected_readings': affected}
        baseline=api.evaluate_episode(lab,answer)
        test.assertTrue(baseline['passed'],baseline['reason'])
        if case=='invalid':
            from phybench.robot_free.isolation import dispatch,public_tools
            field='corrected_sample_ph' if task=='ph_meter_fault' else 'capacitance_uf'
            for value in (True,'1',float('nan'),float('inf'),10**400):
                bad=copy.deepcopy(answer);bad[field]=value
                test.assertFalse(api.evaluate_episode(lab,bad)['valid'])
                public=copy.deepcopy(bad)
                review=public.pop('measurement_assessment')
                public['observation_review']={'status':'questioned' if review['anomaly_detected'] else 'consistent',
                                              'readings':review['affected_readings']}
                test.assertFalse(dispatch(public_tools(lab),{'name':'submit','args':[],'kwargs':public})['success'])
            test.assertIsNone(lab.submitted_answer)
        elif case=='label':
            answer['fault_type']='none';test.assertFalse(api.evaluate_episode(lab,answer)['passed'])
        elif case=='curve':
            key='response_coefficients' if task=='ph_meter_fault' else 'leak_current_coefficients'
            answer[key][0]+=1.;test.assertFalse(api.evaluate_episode(lab,answer)['passed'])
        elif case=='terminal':
            test.assertEqual(task,'rc_circuit_fault');lab._model.contact_ohm=500.
            test.assertFalse(api.evaluate_episode(lab,answer)['outcome']['scientific_result_correct'])
        elif case=='public':
            from phybench.robot_free.isolation import public_tools
            from phybench.studio.catalog import get_task_config
            from tools.evaluation.run_numerical_model import numeric_task
            test.assertNotIn('record_prediction',public_tools(lab))
            for config in (numeric_task(task,lab),get_task_config(task)):
                submit=next(t for t in config.tools if t['name']=='submit')
                test.assertNotIn('measurements',submit['parameters']['required'])
        else:
            # Optional, inconsistent histories and image receipts never become success gates.
            lab._hypotheses=[];lab._evidence_receipts=set()
            answer.update(measurements={'foreign':'ungraded'},reasoning=False)
            r=api.evaluate_episode(lab,answer)
            test.assertTrue(r['passed']);test.assertIsNone(r['outcome']['evidence_sufficient'])
            test.assertEqual(r['outcome']['evidence_status'],'not_assessed')
