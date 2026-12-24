"""Current identification acceptance; no model API, GPU or image renderer."""
import copy
import importlib
import inspect
import json
import tempfile
import unittest

from tools.evaluation.audit_identification_result_only import tasks as migrated_tasks, truth_answer, evaluate
from phybench.tasks import BUILTIN_TASKS
from phybench.core.sparse_observation import sparse_fault
from phybench.studio.catalog import get_task_config
from phybench.robot_free.isolation import dispatch, public_tools


def scientific_truth(value):
    ignored = {'difficulty', 'law_axis', 'observation_axis', 'scenario_id', 'anomaly', 'anomaly_id', 'anomaly_event',
               'anomaly_event_id', 'contains_single_outlier', 'generation_attempt', 'count_offset'}
    return {k: v for k, v in value.items() if k not in ignored}


class IdentificationResultOnlyTests(unittest.TestCase):
    def test_registered_scope_and_pairing(self):
        tasks = tuple(t for t in BUILTIN_TASKS.values()
                      if t.metadata.get('task_type') == 'identification')
        # Registration grows; check every registered identification task below.
        self.assertTrue(tasks)
        for task in tasks:
            module = importlib.import_module(f'phybench.tasks.{task.id}.robot_free')
            self.assertEqual(tuple(task.metadata['difficulties']), ('L1','L2','L3','L4'))
            self.assertEqual(task.metadata['evaluation_protocol'], 'scientific-result-only-v1')
            for seed in (7,23,61):
                with self.subTest(task=task.id,seed=seed), tempfile.TemporaryDirectory() as tmp:
                    labs = [module.create_lab(seed=seed,difficulty=d,output_dir=tmp) for d in task.metadata['difficulties']]
                    self.assertEqual(scientific_truth(labs[0].truth()),scientific_truth(labs[1].truth()))
                    self.assertEqual(scientific_truth(labs[2].truth()),scientific_truth(labs[3].truth()))
                    public = [json.dumps(lab.public_setup(),sort_keys=True) for lab in labs]
                    self.assertEqual(len(set(public)),1)

    def test_sparse_selection_is_seeded_and_not_fixed(self):
        for task in migrated_tasks():
            self.assertEqual({i for s in range(30) for i in range(3) if sparse_fault(s, task.id, i)}, {0,1,2})
            self.assertTrue(any(sparse_fault(s, task.id, i) for s in range(5) for i in range(8, 16)))


def case_for(task):
    def check(self):
        module=importlib.import_module(f'phybench.tasks.{task.id}.robot_free')
        schema=next(t['parameters'] for t in get_task_config(task.id).tools if t['name']=='submit')
        diagnostics={'measurements':{'bad':'untyped optional diagnostic'}, 'reasoning':None,
                     'anomaly_event_ids':42, 'visual_frame_submission':42,
                     'isolated_anomaly_detected':{}, 'display_defect_detected':[],
                     'static_trials':42,'dynamic_trials':{},'angle_readings':None}
        for level in task.metadata['difficulties']:
            for factory in (module.create_lab,module.create_visual_lab):
                with self.subTest(level=level,track=factory.__name__),tempfile.TemporaryDirectory() as tmp:
                    lab=factory(seed=23,difficulty=level,output_dir=tmp)
                    answer=truth_answer(lab)
                    result=evaluate(lab,answer)
                    self.assertTrue(result['passed'],result['reason'])
                    self.assertIsNone(result['outcome']['evidence_sufficient'])
                    self.assertEqual(result['score'],1)
                    # Every necessary result is independently required. Conditional
                    # nullable branches are tested when applicable to this specimen.
                    for key in schema['required']:
                        if key not in answer or answer[key] is None:continue
                        bad=copy.deepcopy(answer);bad.pop(key)
                        try:r=evaluate(lab,bad)
                        except Exception as exc:self.fail(f'missing {key} raised {exc!r}')
                        self.assertFalse(r['passed'],f'missing {key} accepted')
                    for key,value in answer.items():
                        if type(value) not in (int,float):continue
                        # Inactive nullable fields remain optional; a supplied number
                        # still cannot be NaN or a string when scientifically used.
                        for invalid in (True,'1',float('nan'),float('inf')):
                            bad=copy.deepcopy(answer);bad[key]=invalid
                            try:r=evaluate(lab,bad)
                            except Exception as exc:self.fail(f'invalid {key} raised {exc!r}')
                            self.assertFalse(r['passed'],f'{key}={invalid!r} accepted')
                    # Exercise actual submission, with diagnostics of arbitrary types.
                    parameters=inspect.signature(lab.submit).parameters
                    from tools.evaluation.audit_identification_result_only import public_truth_answer
                    kwargs=public_truth_answer(lab,answer)
                    kwargs.update({k:v for k,v in diagnostics.items() if k in schema['properties']})
                    response=dispatch(public_tools(lab), {
                        'name': 'submit', 'args': [], 'kwargs': kwargs,
                    })
                    self.assertTrue(response['success'],response)
                    frozen=lab.submitted_answer
                    if callable(frozen):frozen=frozen()
                    self.assertTrue(evaluate(lab,frozen)['passed'])
                    try:
                        second=dispatch(public_tools(lab), {
                            'name': 'submit', 'args': [], 'kwargs': copy.deepcopy(answer),
                        })
                    except ValueError:second={'success':False}
                    self.assertFalse(second.get('success',False),'second submission was accepted')
                    # Budget is execution policy and must not erase the scientific bool.
                    while len([r for r in lab._transcript if r.get('type')=='tool_call'])<=200:
                        lab._transcript.append({'type':'tool_call','name':'help','arguments':{}})
                    over=evaluate(lab,answer)
                    self.assertTrue(over['outcome']['scientific_result_correct'])
                    self.assertFalse(over['passed'])
                    self.assertFalse(over['outcome']['budget_compliant'])
    return check


for _task in migrated_tasks():
    setattr(IdentificationResultOnlyTests,'test_acceptance_'+_task.id,case_for(_task))
