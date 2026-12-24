"""Numerical strategy changes must not alter experiment difficulty or acceptance."""
import os
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from phybench.core.public_precision import require_private_precision
from phybench.robot_free.plugins import get_robot_free_plugin
from tools.evaluation.run_numerical_model import (
    NUMERICAL_ANALYSIS_POLICIES, NumericalAgent, numeric_task, numerical_analysis_policy,
)


class NumericalAnalysisPolicyTests(unittest.TestCase):
    def agent(self, task, level):
        folder=tempfile.TemporaryDirectory();self.addCleanup(folder.cleanup)
        lab=get_robot_free_plugin(task).create_lab(seed=271,difficulty=level,output_dir=folder.name)
        agent=NumericalAgent.__new__(NumericalAgent)
        agent.task=numeric_task(task,lab)
        return agent,lab

    def test_baseline_instructions_remain_unchanged(self):
        from phybench.studio.catalog import system_instructions_for
        with patch.dict(os.environ,{'PHYBENCH_NUMERICAL_ANALYSIS_POLICY':'baseline'}):
            agent,_=self.agent('coupled_mode_identification','L3')
            expected=system_instructions_for(agent.task)+'\nThis track supplies public numerical observations; no images or shell are available.\n'+agent.task.task_prompt
            self.assertEqual(agent._instructions(),expected)

    def test_strategy_is_identical_at_every_level_and_not_a_procedure_gate(self):
        from phybench.core.observation_review import PUBLIC_CONTRACT
        for task in ('coupled_mode_identification','damped_oscillator_identification','hall_transport_identification'):
            instructions={policy:[] for policy in NUMERICAL_ANALYSIS_POLICIES};schemas=[];truth=[]
            for level in ('L1','L2','L3','L4'):
                agent,lab=self.agent(task,level)
                for policy in instructions:
                    with patch.dict(os.environ,{'PHYBENCH_NUMERICAL_ANALYSIS_POLICY':policy}):
                        instructions[policy].append(agent._instructions())
                schemas.append(agent.task.tools)
                truth.append(lab.truth())
                self.assertIn(PUBLIC_CONTRACT,agent.task.task_prompt)
            for rows in instructions.values():
                self.assertEqual(len(set(rows)),1)
                require_private_precision(rows)
            self.assertTrue(all(x==schemas[0] for x in schemas))
            for text in NUMERICAL_ANALYSIS_POLICIES.values():
                for label in ('L1','L2','L3','L4','12091','modal_f_hz','feedthrough'):
                    self.assertNotIn(label,text)

    def test_public_tools_and_scientific_state_do_not_change_with_strategy(self):
        from phybench.robot_free.isolation import public_tools,dispatch
        from tests.unit.test_identification_result_only import scientific_truth
        for task in ('coupled_mode_identification','damped_oscillator_identification','hall_transport_identification'):
            states={}
            for policy in NUMERICAL_ANALYSIS_POLICIES:
                for level in ('L1','L2','L3','L4'):
                    with patch.dict(os.environ,{'PHYBENCH_NUMERICAL_ANALYSIS_POLICY':policy}):
                        agent,lab=self.agent(task,level)
                        reply=dispatch(public_tools(lab),{'name':'help','args':[],'kwargs':{}})
                        states[policy,level]=(scientific_truth(lab.truth()),agent.task.tools,reply)
            for level in ('L1','L2','L3','L4'):
                for policy in NUMERICAL_ANALYSIS_POLICIES:
                    self.assertEqual(states['baseline',level],states[policy,level])
            self.assertEqual(states['baseline','L3'][0],states['baseline','L4'][0])

    def test_unknown_policy_is_rejected(self):
        with patch.dict(os.environ,{'PHYBENCH_NUMERICAL_ANALYSIS_POLICY':'unknown'}):
            with self.assertRaises(ValueError):numerical_analysis_policy()

    def test_published_fit_syntax_uses_only_the_supplied_data(self):
        from phybench.core.array_program import ArrayProgram
        program={'constants':{'x':[0,1,2,3],'y':[3,5,7,9]},
                 'outputs':{'fit':'least_squares(lambda p: p[0]*x+p[1]-y,[1,0],[[-100,100],[-100,100]],128)'}}
        result=ArrayProgram(program,()).run({})['fit']
        self.assertAlmostEqual(float(result[0]),2,places=6)
        self.assertAlmostEqual(float(result[1]),3,places=6)

    def test_refraction_optical_controls_preserve_science_and_fault_pairing(self):
        from phybench.robot_free.isolation import dispatch,public_tools
        from phybench.core.measurement_diagnosis import targets
        for seed in (271,347,613):
            values={};faults={}
            for level in ('L1','L2','L3','L4'):
                folder=tempfile.TemporaryDirectory();self.addCleanup(folder.cleanup)
                lab=get_robot_free_plugin('refraction').create_lab(seed=seed,difficulty=level,output_dir=folder.name)
                tools=public_tools(lab);rows=[];schedule=[]
                for wavelength in (450,532,650):
                    for angle in (30,35,40):
                        for name,args in [('set_incident_side',{'side':'medium_to_air'}),
                                          ('set_wavelength',{'wavelength_nm':wavelength}),
                                          ('set_incident_angle',{'angle_deg':angle}),('emit_laser',{}),('read_ray_points',{})]:
                            reply=dispatch(tools,dict(name=name,args=[],kwargs=args))
                            self.assertTrue(reply['success'],reply)
                        rows.append(reply['observation']['total_internal_reflection'])
                        schedule.append(len(targets(lab)))
                values[level]=rows;faults[level]=schedule
            self.assertEqual(values['L1'],values['L2'])
            self.assertEqual(values['L3'],values['L4'])
            self.assertEqual(faults['L2'],faults['L4'])
            # An emission without a transmitted ray cannot carry an angular fault.
            from phybench.core.sparse_observation import sparse_fault
            for level in ('L2', 'L4'):
                eligible = count = 0
                for reflected, actual in zip(values[level], faults[level]):
                    if not reflected:
                        count += int(sparse_fault(seed, 'refraction', eligible))
                        eligible += 1
                    self.assertEqual(actual, count)
                self.assertGreater(count, 0)

    def test_new_identification_tasks_keep_anomaly_and_science_axes_separate(self):
        import numpy as np
        from phybench.core.measurement_diagnosis import targets
        from phybench.robot_free.isolation import dispatch,public_tools
        cases={
            'competitive_adsorption_identification':([('replace_cartridge',{}),('set_feed',{'feed_a':.6,'feed_b':.4})],('acquire',{'duration':1.})),
            'isotope_flux_identification':([('prepare_sample',{'pattern':'U13'})],('inject',{'sample_id':0})),
            'nmr_mixture_identification':([],('acquire',{})),
        }
        from phybench.tasks.isotope_flux_identification.model import TRACERS
        cases['isotope_flux_identification'][0][0][1]['pattern']=next(iter(TRACERS))
        for task,(setup,acquire) in cases.items():
            for seed in (7,271,347):
                samples={};positions={}
                for level in ('L1','L2','L3','L4'):
                    folder=tempfile.TemporaryDirectory();self.addCleanup(folder.cleanup)
                    lab=get_robot_free_plugin(task).create_lab(seed=seed,difficulty=level,output_dir=folder.name)
                    tools=public_tools(lab)
                    for name,args in setup:
                        self.assertTrue(dispatch(tools,dict(name=name,args=[],kwargs=args))['success'])
                    values=[];counts=[]
                    for _ in range(5):
                        reply=dispatch(tools,dict(name=acquire[0],args=[],kwargs=acquire[1]))
                        self.assertTrue(reply['success'],reply)
                        values.append([row['value'] for row in lab._displayed])
                        counts.append(len(targets(lab)))
                    before=len(lab.events)
                    dispatch(tools,dict(name='read_instruments',args=[],kwargs={}))
                    self.assertEqual(len(lab.events),before)
                    samples[level]=np.array(values[-1]);positions[level]=counts
                delta2=samples['L2']-samples['L1'];delta4=samples['L4']-samples['L3']
                np.testing.assert_allclose(delta2,delta4,rtol=0,atol=1e-9)
                self.assertEqual(np.count_nonzero(np.abs(delta2)>1e-9),1)
                self.assertEqual(positions['L2'],positions['L4'])
                self.assertEqual(positions['L2'][-1],1)

    def test_anomaly_schedule_and_size_match_between_real_levels(self):
        from phybench.robot_free.isolation import public_tools,dispatch
        cases={
            'coupled_mode_identification':('acquire','x2_in_phase'),
            'hall_transport_identification':('acquire','transverse_mv'),
            'damped_oscillator_identification':('drive_sample','response_amplitude_mm'),
        }
        for task,(operation,quantity) in cases.items():
            for seed in (7,23,61,271,347):
                histories={}
                for level in ('L1','L2','L3','L4'):
                    folder=tempfile.TemporaryDirectory();self.addCleanup(folder.cleanup)
                    lab=get_robot_free_plugin(task).create_lab(seed=seed,difficulty=level,output_dir=folder.name)
                    values=[]
                    for acquisition in range(5):
                        result=dispatch(public_tools(lab),{'name':operation,'args':[],'kwargs':{}})
                        self.assertTrue(result['success'])
                        values.append(next(r['value'] for r in result['observation']['readings'] if r['instrument']==quantity))
                    # Reopening a recorded instrument display never acquires again.
                    before=list(values);count=len(lab.events)
                    dispatch(public_tools(lab),{'name':'read_instruments','args':[],'kwargs':{}})
                    self.assertEqual(len(lab.events),count)
                    histories[level]=before
                deltas={}
                for ideal,real in [('L1','L2'),('L3','L4')]:
                    deltas[real]=[round(b-a,9) for a,b in zip(histories[ideal],histories[real])]
                    self.assertEqual(sum(x!=0 for x in deltas[real]),1)
                    self.assertEqual(deltas[real][-1],0)
                self.assertEqual(deltas['L2'],deltas['L4'])


if __name__=='__main__':unittest.main()
