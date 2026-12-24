"""Public boundary and observable-domain regression tests; no model/RTX calls."""
import copy
import json
import os
from pathlib import Path
import tempfile
import unittest

import numpy as np

from phybench.core.discovery_contract import CONTRACTS, REMOVED_TOOLS
from phybench.core.discovery_result import queries, evaluate, validate
from phybench.core.response_expression import Program, ModelError
from phybench.robot_free.isolation import dispatch, public_tools
from phybench.robot_free.plugins import get_robot_free_plugin
from phybench.studio.catalog import TASKS
from tools.evaluation.run_numerical_model import numeric_task


class AutonomousDiscoveryTests(unittest.TestCase):
    def test_all_registered_prompts_and_scientific_schemas_match_tracks_and_levels(self):
        from phybench.tasks import BUILTIN_TASKS
        self.assertEqual(set(TASKS),set(BUILTIN_TASKS.ids()))
        visited=[]
        with tempfile.TemporaryDirectory() as directory:
            for task_id,studio in TASKS.items():
                plugin=get_robot_free_plugin(task_id)
                helps={False:[],True:[]}
                for level in ('L1','L2','L3','L4'):
                    for visual in (False,True):
                        with self.subTest(task=task_id,level=level,visual=visual):
                            lab=(plugin.create_visual_lab if visual else plugin.create_lab)(seed=7,difficulty=level,output_dir=directory)
                            receipt=dispatch(public_tools(lab),dict(name='help',args=[],kwargs={}))
                            self.assertTrue(receipt['success'],receipt)
                            helps[visual].append(receipt['observation'])
                            visited.append(dict(task=task_id,level=level,visual=visual,help=receipt['observation']))
                            if not visual:
                                numeric=numeric_task(task_id,lab)
                                self.assertEqual(numeric.task_prompt,studio.task_prompt)
                                a=next(t for t in numeric.tools if t['name']=='submit')
                                b=next(t for t in studio.tools if t['name']=='submit')
                                self.assertEqual(a,b)
                for visual,rows in helps.items():
                    self.assertTrue(all(r==rows[0] for r in rows),task_id)
                if task_id in CONTRACTS:
                    for key in ('goal','instruments','model_inputs','model_outputs','model_language','submission'):
                        self.assertEqual(helps[False][0][key],helps[True][0][key])
        if os.environ.get('PHYBENCH_DISCOVERY_COVERAGE'):
            Path(os.environ['PHYBENCH_DISCOVERY_COVERAGE']).write_text(json.dumps(visited,indent=2),encoding='utf8')

    def test_affected_public_inputs_have_no_candidate_kernels_or_latent_coordinates(self):
        forbidden=('feedthrough','third_carrier','density_middle','window_term','space_charge',
                   'phase_time_constants','extra_pole','tetragonal','two_electron','model_families',
                   'history_dependent','pressure_curvature','elastic_feedthrough')
        with tempfile.TemporaryDirectory() as directory:
            for task_id in CONTRACTS:
                lab=get_robot_free_plugin(task_id).create_lab(seed=0,difficulty='L3',output_dir=directory)
                tools=public_tools(lab)
                self.assertFalse(set(tools)&REMOVED_TOOLS,task_id)
                data=[TASKS[task_id].task_prompt,TASKS[task_id].tools,
                      dispatch(tools,dict(name='help',args=[],kwargs={}))]
                text=json.dumps(data).lower()
                for word in forbidden:self.assertNotIn(word,text,task_id)

    def test_submission_boundary_and_freeze(self):
        with tempfile.TemporaryDirectory() as directory:
            lab=get_robot_free_plugin('damped_oscillator_identification').create_lab(seed=0,difficulty='L3',output_dir=directory)
            tools=public_tools(lab)
            def call(name,**kwargs):return dispatch(tools,dict(name=name,args=[],kwargs=kwargs))
            self.assertFalse(call('submit',feedthrough=.2)['success'])
            self.assertFalse(call('submit',response_model={'outputs':{'amplitude_mm':'0'}})['success'])
            self.assertFalse(call('calculate_response')['success'])
            self.assertTrue(call('state_hypothesis',statement='A notebook entry')['success'])
            model={'outputs':dict(amplitude_mm='0',phase_deg='0',decay_mm='0')}
            self.assertTrue(call('submit',response_model=model,observation_review={'status':'consistent','readings':[]})['success'])
            self.assertFalse(call('help')['success'])
            self.assertFalse(call('submit',response_model=model,observation_review={'status':'consistent','readings':[]})['success'])
            result=evaluate(lab,lab.submitted_answer)
            self.assertFalse(result['passed'])
            self.assertEqual(result['passed'],result['outcome']['success'])

    def test_unsafe_nonfinite_and_oversized_expressions_are_rejected(self):
        for expression in ('__import__(1)','x.__class__','[i for i in x]',
                           '1/0','sqrt(-1)','1j','(10**64)**64**64'):
            with self.subTest(expression=expression):
                try:
                    p=Program({'outputs':{'y':expression}},('x',))
                    value=p.run({'x':1})['y']
                    self.assertFalse(np.isfinite(value) and np.isrealobj(value))
                except (ModelError,ValueError,TypeError,OverflowError,ZeroDivisionError):pass
        for expression in ('x @ transpose(x)','x + transpose(x)','where(x>0,x,transpose(x))'):
            p=Program({'outputs':{'y':expression}},('x',))
            with self.assertRaises(ModelError):p.run({'x':np.ones((16384,1))})

    def test_michelson_queries_only_at_displayed_temperature(self):
        q=list(queries('michelson_refractivity_identification',7,temperature_c=21.3))
        self.assertEqual({row['temperature_c'] for row in q},{21.3})
        self.assertTrue(all(80<=row['pressure_kpa']<=120 for row in q))

    def test_powder_queries_observable_at_some_available_wavelength(self):
        for a in (.38,.43):
            for c in (a,a*1.075):
                for q in queries('powder_lattice_identification',7):
                    g=(q['h']**2+q['k']**2)/a**2+q['l']**2/c**2
                    angles=[2*np.degrees(np.arcsin(w*np.sqrt(g)/2)) for w in (.13,.15406)]
                    self.assertTrue(any(18.12<x<99.88 for x in angles),(q,angles))

    def test_candidate_cannot_choose_a_narrower_validation_domain(self):
        with self.assertRaises(ModelError):
            validate('photoelectric_effect_identification',dict(domain={'intensity':[1,1]},outputs={'stopping_potential_v':'0'}))


if __name__=='__main__':unittest.main()
