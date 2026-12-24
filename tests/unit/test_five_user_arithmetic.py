import tempfile, unittest
from jsonschema import Draft202012Validator
from phybench.robot_free.plugins import get_robot_free_plugin
from phybench.robot_free.isolation import public_tools, dispatch
from phybench.studio.catalog import get_task_config
from tools.evaluation.run_numerical_model import numeric_task

TASKS=('competitive_adsorption_identification','coupled_mode_identification','isotope_flux_identification','nmr_mixture_identification','string_resonance_identification')
class UserArithmeticIntegration(unittest.TestCase):
 def test_public_entry_calculation_and_no_state_access(self):
  program={'steps':[{'name':'x','expression':'least_squares(lambda p: [p[0]-3,2*p[0]-6],[1],[[0,10]],50)'}], 'outputs':{'fit':'x'}}
  with tempfile.TemporaryDirectory() as d:
   for task in TASKS:
    for level in ('L1','L2','L3','L4'):
     for track in ('cli','visual'):
      with self.subTest(task=task,level=level,track=track):
       plugin=get_robot_free_plugin(task); lab=(plugin.create_lab if track=='cli' else plugin.create_visual_lab)(seed=7,difficulty=level,output_dir=d)
       tools=public_tools(lab); schemas=(numeric_task(task,lab).tools if track=='cli' else get_task_config(task).tools)
       schema=next(t['parameters'] for t in schemas if t['name']=='calculate')
       self.assertFalse(list(Draft202012Validator(schema).iter_errors({'program':program,'decision_summary':'Fit the supplied numbers.'})))
       def run(prog):return dispatch(tools,{'name':'calculate','args':[],'kwargs':{'program':prog}})
       before=len(lab._displayed); result=run(program)
       self.assertTrue(result['success'],result);self.assertAlmostEqual(result['observation']['outputs']['fit'][0],3,places=6)
       self.assertEqual(before,len(lab._displayed));self.assertEqual(lab._calls,1)
       self.assertFalse(run({'outputs':{'x':'truth()'}})['success'])
       self.assertFalse(run({'outputs':{'x':'__import__(1)'}})['success'])
       self.assertFalse(run({'outputs':{'x':'1/0'}})['success'])
       self.assertEqual(lab._calls,4);self.assertEqual(before,len(lab._displayed))
       help_data=dispatch(tools,{'name':'help','args':[],'kwargs':{}})['observation']
       self.assertIn('calculate',help_data['tools']);self.assertIn('calculation_help',help_data)
       lab._submitted_answer={'submitted': True}
       closed=run(program)
       self.assertFalse(closed['success']);self.assertEqual(lab._calls,5)
 def test_four_levels_and_tracks_share_calculation_schema(self):
  with tempfile.TemporaryDirectory() as d:
   for task in TASKS:
    baseline=None
    for level in ('L1','L2','L3','L4'):
     plugin=get_robot_free_plugin(task);lab=plugin.create_lab(seed=7,difficulty=level,output_dir=d)
     numeric=next(t for t in numeric_task(task,lab).tools if t['name']=='calculate')
     visual=next(t for t in get_task_config(task).tools if t['name']=='calculate')
     self.assertEqual(numeric,visual)
     if baseline is None:baseline=numeric
     self.assertEqual(numeric,baseline)
if __name__=='__main__':unittest.main()
