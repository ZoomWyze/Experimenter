"""Physical cross-condition transfer, neutral prompts and old shortcut rejection."""
import copy
import importlib
import math
import tempfile
import unittest
import numpy as np
from phybench.tasks.bell_correlation_identification.model import BellModel
from phybench.tasks.battery_polarization_diagnosis.model import BatteryModel
from phybench.core.response_expression import Program
from phybench.studio.catalog import TASKS


class PilotTransferTests(unittest.TestCase):
    def test_two_retarders_preserve_born_probabilities(self):
        rng=np.random.default_rng(617)
        for seed in range(20):
            for level in ('L1','L3'):
                model=BellModel(seed,level)
                for a,b,p,c in rng.uniform(0,1,(60,4))*[180,180,360,360]:
                    values=model.probabilities(a,b,p,c)
                    self.assertGreaterEqual(min(values),-1e-14)
                    self.assertAlmostEqual(sum(values),1.)
                    self.assertAlmostEqual(values@[1,-1,-1,1],float(model.correlation(a,b,p,c)))

    def test_one_phase_slice_cannot_determine_compensator_response(self):
        for seed in range(20):
            model=BellModel(seed,'L3')
            differences=[abs(model.correlation(0.,0.,p,0)-model.correlation(0.,0.,p,c)) for p in (0,90,180) for c in (90,180,270)]
            self.assertGreater(max(differences),.1)

    def test_optical_counts_match_independent_jones_density_calculation(self):
        sx=np.array([[0,1],[1,0]],complex);sz=np.diag([1.,-1.]);identity=np.eye(2)
        rng=np.random.default_rng(818)
        for seed in range(5):
            m=BellModel(seed,'L3')
            for a,b,p,c in rng.uniform(0,1,(12,4))*[180,180,360,360]:
                ma=math.cos(a*math.pi/90)*sz+math.sin(a*math.pi/90)*sx
                mb=math.cos((b-m.rotation_deg)*math.pi/90)*sz+math.sin((b-m.rotation_deg)*math.pi/90)*sx
                expected=np.zeros(4)
                for weight,scale in zip((m.weight,1-m.weight),m.spectral_scales):
                    phi=scale*p*math.pi/180+m.phase_offset
                    state=np.array([math.cos(m.entanglement_angle),0,0,np.exp(1j*phi)*math.sin(m.entanglement_angle)])
                    u=math.cos(scale*c*math.pi/360)*identity+1j*math.sin(scale*c*math.pi/360)*sx
                    transformed=np.kron(identity,u)@state
                    rho=m.visibility*np.outer(transformed,transformed.conj())+(1-m.visibility)*np.eye(4)/4
                    for index,(left,right) in enumerate(((1,1),(1,-1),(-1,1),(-1,-1))):
                        projector=np.kron((identity+left*ma)/2,(identity+right*mb)/2)
                        expected[index]+=weight*float(np.trace(rho@projector).real)
                np.testing.assert_allclose(m.probabilities(a,b,p,c),expected,atol=1e-13)

    def test_conditioning_has_causal_effect_and_recovers_after_rest(self):
        for seed in range(20):
            for level in ('L1','L3'):
                m=BatteryModel(seed,level)
                plain=float(m.voltage(.2,0,original=True))
                loaded=float(m.voltage(.2,0,conditioning_a=1.5,conditioning_s=60,rest_s=0,original=True))
                rested=float(m.voltage(.2,0,conditioning_a=1.5,conditioning_s=60,rest_s=60,original=True))
                self.assertGreater(plain-loaded,.03)
                self.assertLess(abs(plain-rested),abs(plain-loaded))
                self.assertEqual(plain,float(m.voltage(.2,0,conditioning_a=1.5,conditioning_s=0,rest_s=0,original=True)))

    def test_contiguous_equal_current_is_one_continuous_load(self):
        for level in ('L1','L3'):
            m=BatteryModel(7,level)
            for current in (.2,.7,1.5):
                for initial,test in ((.1,.3),(3.,10.),(60.,60.)):
                    a=m.voltage(current,test,conditioning_a=current,conditioning_s=initial,rest_s=0,original=True)
                    b=m.voltage(current,test+initial,original=True)
                    self.assertAlmostEqual(float(a),float(b),places=12)

    def test_battery_history_science_pairs_and_replay_are_fixed(self):
        api=importlib.import_module('phybench.tasks.battery_polarization_diagnosis.robot_free')
        with tempfile.TemporaryDirectory() as tmp:
            for low,high in (('L1','L2'),('L3','L4')):
                labs=[api.create_lab(seed=4,difficulty=level,output_dir=tmp) for level in (low,high)]
                for lab in labs:
                    for _ in range(7):self.assertTrue(lab.pulse(.4,12,conditioning_a=1.2,conditioning_s=3,rest_s=.1)['success'])
                self.assertEqual(labs[0].truth(),labs[1].truth())
                before=copy.deepcopy(labs[1].scene_state());labs[1].read_instruments();labs[1].observe(view='meter')
                self.assertEqual(before,labs[1].scene_state())

    def test_thermal_response_requires_real_product_and_function(self):
        api=importlib.import_module('phybench.tasks.solid_state_spinel_preparation.robot_free')
        with tempfile.TemporaryDirectory() as tmp:
            lab=api.create_lab(seed=2,output_dir=tmp);api.reference_solve(lab)
            answer=copy.deepcopy(lab.submitted_answer)
            answer['response_model']={'constants':{},'steps':[],'outputs':{'spinel_fraction':'1'}}
            result=api.evaluate_episode(lab,answer)
            self.assertTrue(result['valid']);self.assertFalse(result['passed'])
            self.assertIn('manufacturing_phase_response',result['failed_gates'])
            lab._submitted_answer=None;answer.pop('response_model')
            from phybench.robot_free.isolation import dispatch,public_tools
            public={'batch_id':answer['batch_id'],'observation_review':{'status':'consistent','readings':[]}}
            self.assertFalse(dispatch(public_tools(lab),dict(name='submit',args=[],kwargs=public))['success'])
            self.assertIsNone(lab.submitted_answer)

    def test_public_contract_omits_solution_strategy_and_law_names(self):
        tasks=('bell_correlation_identification','battery_polarization_diagnosis','solid_state_spinel_preparation')
        with tempfile.TemporaryDirectory() as tmp:
            for task in tasks:
                api=importlib.import_module('phybench.tasks.'+task+'.robot_free')
                from phybench.robot_free.isolation import dispatch,public_tools
                import json
                lab=api.create_lab(seed=2,output_dir=tmp)
                public=json.dumps([TASKS[task].task_prompt,TASKS[task].tools,dispatch(public_tools(lab),dict(name='help',args=[],kwargs={}))]).lower()
                for hint in ('butler','volmer','stretched','kohlrausch','arrhenius','product-layer','decoherence','spectral_scales','instantaneous voltage drop alone','does not undo primary-particle','e=(pp','e(a,b)+'):
                    self.assertNotIn(hint,public,(task,hint))

    def test_new_inputs_are_public_and_shared_across_levels(self):
        for task,expected in [('bell_correlation_identification',('retardance_deg',)),('battery_polarization_diagnosis',('conditioning_a','conditioning_s','rest_s')),('solid_state_spinel_preparation',('temperature1_c','hours1','temperature2_c','hours2'))]:
            api=importlib.import_module('phybench.tasks.'+task+'.robot_free')
            with tempfile.TemporaryDirectory() as tmp:
                helps=[api.create_lab(seed=2,difficulty=l,output_dir=tmp).public_setup() for l in ('L1','L2','L3','L4')]
                self.assertTrue(all(h==helps[0] for h in helps))
                for name in expected:self.assertIn(name,str(helps[0]))
