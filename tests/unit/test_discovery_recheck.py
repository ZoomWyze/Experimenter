"""Adversarial public-contract and quantitative-domain regression tests."""
import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np
from phybench.core.discovery_result import queries
from phybench.core.response_expression import Program,ModelError
from phybench.robot_free.plugins import get_robot_free_plugin
from phybench.robot_free.isolation import dispatch,public_tools
from phybench.robot_free.runner import run_episode
from phybench.studio.catalog import TASKS

class DiscoveryRecheckTests(unittest.TestCase):
 def test_returned_native_answer_cannot_bypass_submission(self):
  def returned(lab,path):return dict(emf_v=lab._model.emf_v,internal_resistance_ohm=lab._model.internal_resistance_ohm,polarization_ohm_per_a=lab._model.polarization_ohm_per_a)
  with tempfile.TemporaryDirectory() as folder,patch('phybench.robot_free.runner.run_candidate',side_effect=returned),contextlib.redirect_stdout(io.StringIO()):
   r=run_episode(task_id='circuit',seed=7,difficulty='L1',output_dir=Path(folder),candidate_path='test-stub.py')
   self.assertFalse(r['valid']);self.assertFalse(r['passed'])
 def test_invalid_names_and_computations_do_not_close_the_experiment(self):
  with tempfile.TemporaryDirectory() as folder:
   lab=get_robot_free_plugin('photoelectric_effect_identification').create_lab(seed=7,difficulty='L3',output_dir=folder);tools=public_tools(lab)
   for expression in ('not_declared','1/0','1j','[0,0]'):
    r=dispatch(tools,dict(name='submit',args=[],kwargs=dict(response_model={'outputs':{'stopping_potential_v':expression}})))
    self.assertFalse(r['success'],expression);self.assertIsNone(lab.submitted_answer)
   self.assertTrue(dispatch(tools,dict(name='help',args=[],kwargs={}))['success'])
 def test_lexical_names_and_inputs_are_not_overwritten(self):
  for model in ({'constants':{'x':3},'outputs':{'y':'x'}},{'steps':[{'name':'a','expression':'b'},{'name':'b','expression':'1'}],'outputs':{'y':'a'}}):
   with self.assertRaises(ModelError):Program(model,('x',))
  p=Program({'steps':[{'name':'f','expression':'lambda y: x+y'}],'outputs':{'y':'f(3)'}},('x',));self.assertEqual(p.run({'x':2})['y'],5)
 def test_public_submit_lists_all_measurable_outputs(self):
  from phybench.core.discovery_contract import CONTRACTS
  for task in CONTRACTS:
   tool=next(t for t in TASKS[task].tools if t['name']=='submit')
   outputs=tool['parameters']['properties']['response_model']['properties']['outputs']
   self.assertEqual(set(outputs['required']),set(CONTRACTS[task][3]));self.assertFalse(outputs['additionalProperties'])
 def test_all_continuous_input_dimensions_are_varied(self):
  for task,key,old in [('hall_transport_identification','current_ma',{.2,.8}),('resistivity_interface_identification','current_ma',{.8}),('damped_oscillator_identification','drive_mm',{.1,.2,.3})]:
   values={round(abs(q[key]),6) for q in queries(task,7)}
   self.assertGreater(len(values-old),10,task)
  q=list(queries('membrane_transport_identification',7));self.assertGreater(len({r[0] for x in q for r in x['history']}),15)
  for task in ('hysteresis_memory_identification','membrane_transport_identification','viscoelastic_recovery_identification'):
   sizes={len(q['history']) for q in queries(task,7)};self.assertEqual(sizes,{1,2,3,4})
 def test_new_formula_families_are_absent_from_public_inputs(self):
  forbidden={'circuit':['polarization_ohm_per_a','I^2'], 'calorimetry':['slow_fraction','R(t,45)'],
   'coupled_mode_identification':['k23','coupled_attachment'],
   'electrochemical_impedance_identification':['finite_transmissive','tanh(sqrt'],
   'enzyme_inhibition_identification':['partial_competitive','rho','Km*(1+'],
   'string_resonance_identification':['bending_rigidity','MODES','flex_f1'],
   'refraction':['cauchy','lambda_um^2'], 'competitive_adsorption_identification':['Langmuir','dual_domain','q_slow'],
   'reactor_mixing_diagnosis':['its possible effect on circulation','can be investigated using','removes concentration dependence']}
  import json
  with tempfile.TemporaryDirectory() as folder:
   for task,words in forbidden.items():
    lab=get_robot_free_plugin(task).create_lab(seed=7,difficulty='L3',output_dir=folder)
    text=json.dumps([TASKS[task].task_prompt,TASKS[task].tools,dispatch(public_tools(lab),dict(name='help',args=[],kwargs={}))]).lower()
    for word in words:self.assertNotIn(word.lower(),text,task)

if __name__=='__main__':unittest.main()
