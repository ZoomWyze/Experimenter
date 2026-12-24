"""Reusable scientific-outcome scenarios replacing retired process-gate assertions."""
import copy
import importlib
import tempfile
from pathlib import Path

_CACHE={}
def assert_outcome_case(test, task, case, level='L3'):
    api=importlib.import_module(f'phybench.tasks.{task}.robot_free')
    key=task,level
    if key not in _CACHE:
        folder=tempfile.TemporaryDirectory(); lab=api.create_lab(seed=0,difficulty=level,output_dir=Path(folder.name))
        api.reference_solve(lab); _CACHE[key]=(folder,lab)
    lab=copy.deepcopy(_CACHE[key][1]); answer=copy.deepcopy(lab.submitted_answer)
    baseline=api.evaluate_episode(lab,answer)
    test.assertTrue(baseline['passed'],baseline['reason'])
    if case=='wrong_result':
        if task=='buffer_prep':lab._current()['delivered_ml']=0.
        elif task=='spectral_mixture_prep':lab.batch_mixed=False
        elif task=='gravity':answer['gravity_constant']=not answer['gravity_constant']
        elif task=='refraction':answer['cauchy_a']+=1.
        elif task=='ph_meter_fault':answer['response_coefficients'][0]+=1.
        else:answer['resistance_ohm']*=2.
        result=api.evaluate_episode(lab,answer)
        test.assertFalse(result['passed']); test.assertTrue(result['failed_gates'])
        return
    if case=='no_report':answer.pop('measurements',None)
    elif case=='corrupt_report':
        def corrupt(value):
            if isinstance(value,dict):return {k:corrupt(v) for k,v in value.items()}
            if isinstance(value,list):return [corrupt(v) for v in value]
            if isinstance(value,(int,float)) and not isinstance(value,bool):return value+999.
            return value
        answer['measurements']=corrupt(answer.get('measurements',[]))
    elif case=='no_hypothesis':
        lab._hypotheses=[]
        lab._transcript=[r for r in lab._transcript if r.get('name') not in ('state_hypothesis','commit_prediction')]
    elif case=='optional_analysis':
        if task == 'gravity':
            answer.update(model_family='unused legacy field')
        else:
            answer.update(model_family='unsupported explanation',anomaly_detected=False,stock_model='pure_stocks',
                      estimated_pre_neutralized_fraction=None,g_estimate_m_s2=None,reasoning='')
    elif case!='contract':raise ValueError(case)
    result=api.evaluate_episode(lab,answer)
    if result.get('evaluation_protocol') == 'scientific-result-only-v1':
        test.assertTrue(result['passed'],result['reason'])
        test.assertIsNone(result['outcome']['evidence_sufficient'])
        return
    if case=='corrupt_report':
        test.assertTrue(result['outcome']['scientific_result_correct'])
        test.assertFalse(result['outcome']['evidence_sufficient'])
        test.assertFalse(result['passed'])
        test.assertIn('reported_evidence_integrity',result['failed_gates'])
        test.assertFalse(result['diagnostics']['evidence_integrity'])
        return
    test.assertTrue(result['passed'],result['reason'])
    test.assertEqual(result['outcome'],baseline['outcome'])
    test.assertEqual(result['hard_gates'],[]); test.assertEqual(result['score_components'],{})
    test.assertEqual(result['score'],1.)
    if case=='no_report':test.assertIsNone(result['diagnostics']['reading_accuracy'])
    if case=='corrupt_report':test.assertFalse(result['diagnostics']['evidence_integrity'])
