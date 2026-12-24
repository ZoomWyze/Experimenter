"""Source disclosure regressions and independent response acceptance for existing systems."""
import copy
import importlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from phybench.tasks import BUILTIN_TASKS
from phybench.core.discovery_contract import CONTRACTS as ALL_CONTRACTS
from phybench.core.discovery_result import queries, truth_response, validate
from phybench.core.public_precision import require_private_precision
from phybench.robot_free.isolation import dispatch, public_tools
from phybench.robot_free.plugins import get_robot_free_plugin
from phybench.studio.catalog import get_task_config

EXCLUDED={'battery_polarization_diagnosis','bell_correlation_identification','solid_state_spinel_preparation'}
SYSTEMS = ('cantilever_elasticity_identification', 'friction', 'collision_1d', 'reactor_mixing_diagnosis')
CONTRACTS = {task: ALL_CONTRACTS[task] for task in SYSTEMS}

def encode_fitted(task, answer):
    return importlib.import_module(f'phybench.tasks.{task}.evaluator').encode_fitted(answer)


def oracle(lab):
    t=lab.truth()
    if lab.task_id=='friction':
        return encode_fitted(lab.task_id,t)
    if lab.task_id=='collision_1d':
        return encode_fitted(lab.task_id,dict(recovery_coefficient=t['e0'],external_impulse_n_s=t['external_impulse_n_s']))
    return encode_fitted(lab.task_id,t)


class PublicDiscoverySystemTests(unittest.TestCase):
    def test_current_source_and_final_inputs_do_not_offer_hidden_directions(self):
        cues=('velocity_dependent','fixed_external_impulse','concentration_dependent_circulation',
              'pocket_resistance_coefficients','velocity_coefficient_s_per_m','total dissolved-solute concentration',
              'clamp_stiffness_nm_per_rad','clamp_regime')
        with tempfile.TemporaryDirectory() as folder:
            for task in CONTRACTS:
                native=importlib.import_module(f'phybench.tasks.{task}.studio').STUDIO
                contract=importlib.import_module(f'phybench.tasks.{task}.contract')
                source_constants={k:v for k,v in vars(contract).items() if k.isupper() and isinstance(v,(str,dict))}
                for level in ('L1','L2','L3','L4'):
                    for visual in (False,True):
                        p=get_robot_free_plugin(task)
                        lab=(p.create_visual_lab if visual else p.create_lab)(seed=7,difficulty=level,output_dir=folder)
                        public=[native.task_prompt,native.tools,get_task_config(task).tools,lab.help(),source_constants]
                        text=json.dumps(public).lower()
                        for cue in cues:self.assertNotIn(cue,text,(task,level,visual,cue))

    def test_legacy_precision_is_absent_from_source_owned_public_constants(self):
        with tempfile.TemporaryDirectory() as folder:
            for task in BUILTIN_TASKS.ids():
                if task in EXCLUDED:continue
                module=importlib.import_module(f'phybench.tasks.{task}.contract')
                native=importlib.import_module(f'phybench.tasks.{task}.studio').STUDIO
                constants={k:v for k,v in vars(module).items() if k.isupper() and isinstance(v,(str,dict))}
                require_private_precision([native.task_prompt,native.tools,constants])
                lab=get_robot_free_plugin(task).create_lab(seed=7,difficulty='L3',output_dir=folder)
                require_private_precision(lab.help())

    def test_real_leak_injection_fails_preflight_and_freeze_before_redaction(self):
        from tools.repository.check_capabilities import check
        from tools.evaluation.freeze_result_only_contracts import build_contract
        import phybench.tasks.gas_seal_diagnosis.robot_free as native
        with tempfile.TemporaryDirectory() as folder:
            for phrase in (' On the entire domain, |K_answer-K_initial|<=max(3e-12,0.05*K_initial).',
                           ' Boundaries are inclusive (floating-point slack 1e-12).'):
                with patch.object(native,'SUBMIT_CONTRACT',native.SUBMIT_CONTRACT+phrase):
                    with self.assertRaises(ValueError):check('gas_seal_diagnosis',Path(folder))
                    with self.assertRaises(ValueError):build_contract('gas_seal_diagnosis')

    def test_legitimate_physics_calibration_and_product_goals_survive(self):
        with tempfile.TemporaryDirectory() as folder:
            data={}
            for task in ('gas_seal_diagnosis','reactor_mixing_diagnosis','membrane_transport_identification',
                         'protein_working_solution_prep','batch_distillation_prep','spectral_mixture_prep'):
                lab=get_robot_free_plugin(task).create_lab(seed=7,difficulty='L3',output_dir=folder)
                data[task]=json.dumps(dispatch(public_tools(lab),dict(name='help',args=[],kwargs={})))
                require_private_precision(data[task])
            for task,term in (('gas_seal_diagnosis','PV=nRT'),('reactor_mixing_diagnosis','k*A*B'),
                              ('membrane_transport_identification','0.12 times'),
                              ('protein_working_solution_prep','8.5 mL'),
                              ('batch_distillation_prep','25%'),('spectral_mixture_prep','50..100 mL')):
                self.assertIn(term,data[task])

    def test_equivalent_response_representations_pass_and_wrong_results_fail(self):
        with tempfile.TemporaryDirectory() as folder:
            for task in CONTRACTS:
                plugin=get_robot_free_plugin(task)
                lab=plugin.create_lab(seed=7,difficulty='L3',output_dir=folder)
                if task=='reactor_mixing_diagnosis':lab.maintain('circulation')
                model=oracle(lab)
                review=dict(anomaly_detected=False,affected_readings=[])
                answer=dict(response_model=model,measurement_assessment=review)
                good=plugin.evaluate_episode(lab,answer)
                self.assertTrue(good['passed'],(task,good))
                altered=copy.deepcopy(answer)
                key=next(iter(model['outputs']))
                altered['response_model']['outputs'][key]='('+model['outputs'][key]+')+1'
                self.assertFalse(plugin.evaluate_episode(lab,altered)['passed'],task)
                equivalent=copy.deepcopy(answer)
                equivalent['response_model']['outputs'][key]='2*('+model['outputs'][key]+')/2'
                self.assertTrue(plugin.evaluate_episode(lab,equivalent)['passed'],task)

    def test_model_does_not_replace_actual_reactor_repair(self):
        with tempfile.TemporaryDirectory() as folder:
            plugin=get_robot_free_plugin('reactor_mixing_diagnosis')
            lab=plugin.create_lab(seed=7,difficulty='L3',output_dir=folder)
            answer=dict(response_model=oracle(lab),measurement_assessment=dict(anomaly_detected=False,affected_readings=[]))
            result=plugin.evaluate_episode(lab,answer)
            self.assertIn('actual_healthy_modules',result['failed_gates'])
            lab.maintain('circulation')
            self.assertTrue(plugin.evaluate_episode(lab,answer)['passed'])

    def test_bad_or_missing_review_does_not_freeze_but_first_valid_model_does(self):
        with tempfile.TemporaryDirectory() as folder:
            for task in CONTRACTS:
                lab=get_robot_free_plugin(task).create_lab(seed=7,difficulty='L1',output_dir=folder)
                tools=public_tools(lab);model=oracle(lab)
                for kwargs in (dict(response_model=model),dict(response_model=model,observation_review={}),
                               dict(response_model={'outputs':{}},observation_review={'status':'consistent','readings':[]})):
                    self.assertFalse(dispatch(tools,dict(name='submit',args=[],kwargs=kwargs))['success'])
                    self.assertIsNone(lab.submitted_answer)
                reply=dispatch(tools,dict(name='submit',args=[],kwargs=dict(response_model=model,observation_review={'status':'consistent','readings':[]})))
                self.assertTrue(reply['success'],(task,reply))
                self.assertFalse(dispatch(tools,dict(name='help',args=[],kwargs={}))['success'])

    def test_private_conditions_are_seeded_and_vary_all_public_controls(self):
        for task in CONTRACTS:
            a=list(queries(task,7));b=list(queries(task,31))
            self.assertNotEqual(a,b)
            for name in a[0]:self.assertGreater(len({row[name] for row in a}),1,(task,name))


if __name__=='__main__':unittest.main()
