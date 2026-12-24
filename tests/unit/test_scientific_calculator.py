"""Explicit calculations are bounded, stateless, and never instrument evidence."""
import copy
import importlib
import json
import tempfile
import unittest

from phybench.robot_free.calculator import calculate, candidates_schema
from phybench.studio.catalog import TASKS
from tests.unit.test_six_task_lifecycle import scientific_state


CANDIDATES = {
    'hall_transport_identification': dict(density_fast=1.2, density_slow=1.3,
        mobility_fast=2., mobility_slow=.4, carrier_family='two_electron',
        contact_mix=.01, offset_mv=.2, conditions=[dict(field_t=.7,current_ma=.2)]),
    'resistivity_interface_identification': dict(rho_upper=120.,rho_lower=40.,
        depth_m=4.,dip_deg=0.,arrays=[dict(center_m=0.,spacing_m=4.)]),
    'competitive_adsorption_identification': dict(parameters=[.8,2.,6.,.8,0.,0.],
        history=[dict(feed_a=.6,feed_b=0.,flow=.04,duration=2.)]),
    'membrane_transport_identification': dict(parameters=[2.,.2,30.,0.,0.],
        history=[dict(pressure=8.,crossflow=.1,feed=20.,duration=.5)]),
}


class ScientificCalculatorTests(unittest.TestCase):
    def test_inventory_and_linear_algebra(self):
        r=calculate([
            dict(name='volume',expression='1.35'),
            dict(name='entrained',expression='min([0.1,0.02*volume])'),
            dict(name='remaining',expression='volume-entrained-0.05'),
            dict(name='fit',expression='lstsq([[1,0],[1,1],[1,2]],[2,5,8])'),
            dict(name='residual',expression='sum(([[1,0],[1,1],[1,2]]@fit-[2,5,8])**2)'),
        ])['results']
        self.assertAlmostEqual(r[1]['value'],.027)
        self.assertAlmostEqual(r[2]['value'],1.273)
        self.assertAlmostEqual(r[3]['value'][0],2.)
        self.assertAlmostEqual(r[3]['value'][1],3.)
        self.assertLess(r[4]['value'],1e-20)
        json.dumps(r,allow_nan=False)

    def test_no_execution_hidden_access_or_persistent_variables(self):
        for expression in ['__import__("os")', 'open("file")', 'pi.__class__',
                           '[x for x in [1,2]]', 'truth()', 'volume', '1/0',
                           'exp(10000)', 'solve([[0]],[1])',
                           'lstsq([[1,1],[2,2]],[1,2])', '[[[1]]]',
                           '['+','.join('1' for _ in range(129))+']', '[[1,2]][0:1:0]']:
            with self.subTest(expression=expression), self.assertRaises(ValueError):
                calculate([dict(name='value',expression=expression)])
        for steps in [[], [{}], [dict(name='pi',expression='1')],
                      [dict(name='x',expression='1')]*25]:
            with self.assertRaises(ValueError):calculate(steps)

    def test_public_tools_are_level_blind_and_no_state_or_readings(self):
        from phybench.robot_free.isolation import public_tools
        for task in (*CANDIDATES, 'enzyme_fractionation_prep'):
            api=importlib.import_module(f'phybench.tasks.{task}.robot_free')
            studio=importlib.import_module(f'phybench.tasks.{task}.studio').STUDIO
            schemas={t['name']:t for t in studio.tools}
            self.assertIn('calculate',schemas)
            self.assertNotIn('calculate_response', schemas)
            self.assertNotIn('calculate_candidates', schemas)
            for level in ('L1','L2','L3','L4'):
                for visual in (False,True):
                    with self.subTest(task=task,level=level,visual=visual), tempfile.TemporaryDirectory() as d:
                        lab=(api.create_visual_lab if visual else api.create_lab)(seed=91,difficulty=level,output_dir=d)
                        lab.state_hypothesis('Use independent evidence and explicit arithmetic.')
                        before=scientific_state(lab);calls=lab._calls
                        r=lab.calculate({'outputs': {'value': '2+3'}})
                        self.assertTrue(r['success'],r)
                        self.assertEqual(r['observation']['outputs']['value'],5.)
                        self.assertEqual(r['observation'].get('readings', []),[])
                        self.assertEqual(lab._calls,calls+1)
                        self.assertEqual(scientific_state(lab),before)
                        self.assertNotIn('calculate_response', public_tools(lab))
                        self.assertNotIn('calculate_candidates', public_tools(lab))

    def test_budget_and_closed_episode(self):
        from phybench.tasks.enzyme_fractionation_prep.robot_free import create_lab
        from phybench.robot_free.isolation import dispatch, public_tools
        with tempfile.TemporaryDirectory() as d:
            lab=create_lab(seed=91,difficulty='L1',output_dir=d)
            tools=public_tools(lab)
            args={'outputs': {'v': '1'}}
            for _ in range(100):self.assertTrue(lab.calculate(args)['success'])
            self.assertFalse(dispatch(tools, {'name': 'calculate', 'args': [],
                                                        'kwargs': {'program': args}})['success'])
        with tempfile.TemporaryDirectory() as d:
            lab=create_lab(seed=91,difficulty='L1',output_dir=d)
            tools=public_tools(lab)
            reply=dispatch(tools, {'name': 'submit', 'args': [], 'kwargs': {
                'observation_review': {'status': 'consistent', 'readings': []}}})
            self.assertTrue(reply['success'], reply)
            self.assertFalse(dispatch(tools, {'name': 'calculate', 'args': [],
                                                        'kwargs': {'program': args}})['success'])


if __name__=='__main__':unittest.main()
