"""Arithmetic interface regression: real scalar arguments and guarded branches."""
import tempfile
import unittest

import numpy as np

from phybench.core.response_expression import Program, ModelError
from phybench.core.public_precision import require_private_precision
from phybench.robot_free.isolation import dispatch, public_tools
from phybench.robot_free.plugins import get_robot_free_plugin
from phybench.studio.catalog import get_task_config


class ExpressionInterfaceTests(unittest.TestCase):
    def value(self, expression, **variables):
        return Program({'outputs': {'y': expression}}, tuple(variables)).run(variables)['y']

    def test_scalar_min_max_accept_two_and_more_arguments(self):
        self.assertEqual(self.value('min(a,b)', a=.025, b=.0125), .0125)
        self.assertEqual(self.value('max(a,b,0.03)', a=.025, b=.0125), .03)
        self.assertEqual(self.value('min(3,2,1)'), 1)

    def test_single_array_reduces_and_multiple_arrays_broadcast(self):
        self.assertEqual(self.value('min([3,1,2])'), 1)
        self.assertEqual(self.value('max([3,1,2])'), 3)
        np.testing.assert_equal(self.value('min(a,b)', a=[1,4], b=2), [1,2])
        np.testing.assert_equal(self.value('max(a,b)', a=[[1],[4]], b=[2,3]), [[2,3],[4,4]])

    def test_extrema_keep_allocation_and_numeric_guards(self):
        with self.assertRaises(ModelError):
            self.value('min(a,b)', a=np.ones((16384,1)), b=np.ones((1,2)))
        for expression in ('min()', 'max()', 'min(1,1/0)'):
            with self.subTest(expression=expression), self.assertRaises((ModelError,ZeroDivisionError)):
                self.value(expression)

    def test_boolean_short_circuit_returns_operands(self):
        self.assertEqual(self.value('0 and 1/0'), 0)
        self.assertEqual(self.value('2 or 1/0'), 2)
        self.assertEqual(self.value('1 and 7'), 7)
        self.assertEqual(self.value('0 or 9'), 9)
        self.assertEqual(self.value('a>0 and a or b', a=3,b=4), 3)
        self.assertIs(self.value('not 1'), False)

    def test_conditional_guards_division_with_equal_inputs(self):
        expression='a/(1+a*t) if a==b else a*b*(1-exp(-(a-b)*t))/(a-b*exp(-(a-b)*t))'
        self.assertAlmostEqual(self.value(expression,a=.025,b=.025,t=120), .00625)
        self.assertEqual(self.value('1 if True else 1/0'), 1)

    def test_steps_still_execute_in_order_and_reject_nonfinite(self):
        program=Program({'steps':[{'name':'unsafe','expression':'1/0'}], 'outputs':{'y':'0 if x==0 else unsafe'}}, ('x',))
        with self.assertRaises(ZeroDivisionError):program.run({'x':0})

    def test_conductometric_four_levels_both_tracks_use_same_public_language(self):
        helps=[]
        with tempfile.TemporaryDirectory() as directory:
            plugin=get_robot_free_plugin('conductometric_kinetics')
            for level in ('L1','L2','L3','L4'):
                for visual in (False,True):
                    with self.subTest(level=level,visual=visual):
                        lab=(plugin.create_visual_lab if visual else plugin.create_lab)(seed=7,difficulty=level,output_dir=directory)
                        tools=public_tools(lab)
                        help_result=dispatch(tools,dict(name='help',args=[],kwargs={}))
                        helps.append(help_result['observation'])
                        require_private_precision([help_result,get_task_config(lab.task_id).tools])
                        self.assertIn('Steps execute in listed order',helps[-1]['model_language'])
                        self.assertIn('short-circuit',helps[-1]['model_language'])
                        bad=dispatch(tools,dict(name='submit',args=[],kwargs={'response_model':{'outputs':{'conductivity_ms_cm':'1'}}}))
                        self.assertFalse(bad['success']);self.assertIsNone(lab.submitted_answer)
                        model={'steps':[{'name':'B','expression':'0.05*base_ml/(base_ml+ester_ml)'},
                                        {'name':'E','expression':'0.05*ester_ml/(base_ml+ester_ml)'},
                                        {'name':'x','expression':'min(B,E)'}],
                               'outputs':{'conductivity_ms_cm':'x'}}
                        accepted=dispatch(tools,dict(name='submit',args=[],kwargs={'response_model':model,'observation_review':{'status':'consistent','readings':[]}}))
                        self.assertTrue(accepted['success'],accepted)
            for help_result in helps:
                for key in ('goal','instruments','measurement_units','model_inputs','model_outputs','model_language','submission'):
                    self.assertEqual(help_result[key],helps[0][key])


if __name__=='__main__':unittest.main()
