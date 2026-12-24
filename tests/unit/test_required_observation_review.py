"""Required scientific reliability review: public/evaluator/track alignment."""
import copy,json,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from phybench.robot_free.plugins import ROBOT_FREE_PLUGINS,get_robot_free_plugin
from phybench.robot_free.isolation import dispatch,public_tools
from phybench.core.observation_review import PUBLIC_CONTRACT,submission_problem
from phybench.studio.catalog import TASKS,system_instructions_for
from tools.evaluation.run_numerical_model import numeric_task

class RequiredObservationReviewTests(unittest.TestCase):
 def test_public_requirement_and_schema_match_all_registered_cells(self):
  coverage=[]
  with tempfile.TemporaryDirectory() as folder:
   for task,p in ROBOT_FREE_PLUGINS.items():
    receipts=[];schemas=[]
    for level in ('L1','L2','L3','L4'):
     for visual in (False,True):
      with self.subTest(task=task,level=level,visual=visual):
       lab=(p.create_visual_lab if visual else p.create_lab)(seed=7,difficulty=level,output_dir=folder)
       cfg=TASKS[task] if visual else numeric_task(task,lab)
       submit=next(t for t in cfg.tools if t['name']=='submit')
       self.assertIn('observation_review',submit['parameters']['required'])
       self.assertIn(PUBLIC_CONTRACT,cfg.task_prompt)
       self.assertIn('correctness is assessed',system_instructions_for(cfg))
       help_reply=dispatch(public_tools(lab),dict(name='help',args=[],kwargs={}))
       self.assertEqual(help_reply['observation']['observation_review_requirement'],PUBLIC_CONTRACT)
       text=json.dumps([cfg.task_prompt,submit,help_reply]).lower()
       for banned in ('optional observation review','optional review of acquired observations','all submission fields are optional','l2/l4','required only on'):
        self.assertNotIn(banned,text)
       receipts.append(help_reply['observation']);schemas.append(submit)
       coverage.append(dict(task=task,level=level,visual=visual))
    self.assertTrue(all(s==schemas[0] for s in schemas))
    for visual in (False,True):
     same=receipts[int(visual)::2];self.assertTrue(all(h==same[0] for h in same))
  self.assertEqual(len(coverage),len(ROBOT_FREE_PLUGINS)*4*2)
  import os
  if os.environ.get('PHYBENCH_REVIEW_COVERAGE'):Path(os.environ['PHYBENCH_REVIEW_COVERAGE']).write_text(json.dumps(coverage,indent=2),encoding='utf8')

 def test_missing_or_malformed_review_never_freezes_all_registered_cells(self):
  with tempfile.TemporaryDirectory() as folder:
   for task,p in ROBOT_FREE_PLUGINS.items():
    for level in ('L1','L2','L3','L4'):
     for visual in (False,True):
      with self.subTest(task=task,level=level,visual=visual):
       lab=(p.create_visual_lab if visual else p.create_lab)(seed=7,difficulty=level,output_dir=folder);tools=public_tools(lab)
       for kw in ({},{'observation_review':{}},{'observation_review':dict(status='questioned',readings=[])},{'observation_review':dict(status='consistent',readings=[]),'measurement_assessment':{}}):
        before=sum(r['type']=='tool_call' for r in lab.transcript)
        response=dispatch(tools,dict(name='submit',args=[],kwargs=kw))
        self.assertFalse(response['success']);self.assertIn('observation_review',response['message'])
        self.assertIsNone(lab.submitted_answer)
        self.assertEqual(sum(r['type']=='tool_call' for r in lab.transcript),before+1)
       self.assertTrue(dispatch(tools,dict(name='help',args=[],kwargs={}))['success'])

 def test_wrong_ideal_judgment_is_scientifically_rejected_on_both_tracks(self):
  with tempfile.TemporaryDirectory() as folder:
   for task in ('circuit','gravity'):
    p=get_robot_free_plugin(task)
    for level in ('L1','L3'):
     for visual in (False,True):
      with self.subTest(task=task,level=level,visual=visual):
       lab=(p.create_visual_lab if visual else p.create_lab)(seed=7,difficulty=level,output_dir=folder);p.reference_solve(lab);a=lab.submitted_answer
       self.assertTrue(p.evaluate_episode(lab,a)['passed'])
       missing=copy.deepcopy(a);missing.pop('measurement_assessment')
       self.assertFalse(p.evaluate_episode(lab,missing)['valid'])
       bad=copy.deepcopy(a)
       entry=(dict(observation={'drop_id':'foreign','frame_index':1},quantity='time_s') if task=='gravity' else dict(observation={'reading_id':'foreign'},quantity='voltage_v'))
       bad['measurement_assessment']=dict(anomaly_detected=True,affected_readings=[entry])
       result=p.evaluate_episode(lab,bad)
       self.assertTrue(result['valid']);self.assertFalse(result['passed']);self.assertIn('measurement_diagnosis',result['failed_gates'])

 def test_localization_is_complete_and_order_independent(self):
  p=get_robot_free_plugin('ammeter_calibration_fault')
  with tempfile.TemporaryDirectory() as folder:
   lab=p.create_lab(seed=7,difficulty='L2',output_dir=folder);p.reference_solve(lab);a=lab.submitted_answer
   self.assertGreater(len(a['measurement_assessment']['affected_readings']),1)
   reordered=copy.deepcopy(a);reordered['measurement_assessment']['affected_readings'].reverse();self.assertTrue(p.evaluate_episode(lab,reordered)['passed'])
   partial=copy.deepcopy(a);partial['measurement_assessment']['affected_readings'].pop();self.assertFalse(p.evaluate_episode(lab,partial)['passed'])
   extra=copy.deepcopy(a);extra['measurement_assessment']['affected_readings'].append(dict(observation={'reading_id':'foreign'},quantity='deflection_div'));self.assertFalse(p.evaluate_episode(lab,extra)['passed'])
   duplicate=copy.deepcopy(a);duplicate['measurement_assessment']['affected_readings'].append(copy.deepcopy(duplicate['measurement_assessment']['affected_readings'][0]));self.assertFalse(p.evaluate_episode(lab,duplicate)['passed'])

 def test_shared_checker_accepts_empty_review_without_process_minimum(self):
  from phybench.core.result_only import result
  from phybench.core.outcomes import check
  with tempfile.TemporaryDirectory() as folder:
   for task in ('circuit',):
    p=get_robot_free_plugin(task)
    for level in ('L1','L2','L3','L4'):
     lab=p.create_lab(seed=7,difficulty=level,output_dir=folder)
     r=result(lab,dict(measurement_assessment=dict(anomaly_detected=False,affected_readings=[])),checks=[check('other_scientific_result',True)])
     self.assertTrue(r['passed']);self.assertTrue(r['diagnostics']['measurement_diagnosis_assessed'])

 def test_visual_studio_uses_the_same_rejection_boundary(self):
  from phybench.studio.agent import StudioAgent
  # _invoke only needs the normal identity check and task/lab for this path.
  with tempfile.TemporaryDirectory() as folder:
   lab=get_robot_free_plugin('buffer_prep').create_visual_lab(seed=7,difficulty='L3',output_dir=folder)
   stub=SimpleNamespace(_check_benchmark_identity=lambda:None,task=TASKS[lab.task_id],lab=lab)
   reply=StudioAgent._invoke(stub,'submit',{})
   self.assertFalse(reply['success']);self.assertIsNone(lab.submitted_answer)

if __name__=='__main__':unittest.main()
