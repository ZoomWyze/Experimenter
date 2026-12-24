"""Adversarial acceptance regressions; no model service or renderer."""
import copy
import importlib
import json
import os
import tempfile
import unittest
from pathlib import Path

from tools.evaluation.audit_identification_result_only import truth_answer, evaluate, submit_native_answer

TASKS = ('calorimetry', 'damped_oscillator_identification', 'enzyme_inhibition_identification',
         'string_resonance_identification', 'titration',
         'viscoelastic_recovery_identification', 'collision_1d', 'refraction')


class IdentificationAcceptanceFixesTests(unittest.TestCase):
    coverage = []

    @classmethod
    def tearDownClass(cls):
        if path := os.environ.get('PHYBENCH_ACCEPTANCE_FIX_COVERAGE'):
            Path(path).write_text(json.dumps(cls.coverage, indent=2)+'\n', encoding='utf8')

    def lab(self, task, level='L1', visual=False, seed=23):
        folder = tempfile.TemporaryDirectory(); self.addCleanup(folder.cleanup)
        api = importlib.import_module(f'phybench.tasks.{task}.robot_free')
        return (api.create_visual_lab if visual else api.create_lab)(
            seed=seed, difficulty=level, output_dir=folder.name)

    def reject_and_record(self, lab, answer, case):
        result = evaluate(lab, answer)
        self.assertFalse(result['passed'], (case, result))
        self.assertFalse(result['valid'], (case, result))
        response = submit_native_answer(lab,answer)
        self.assertFalse(response['success'], (case, response))
        frozen = lab.submitted_answer
        self.assertIsNone(frozen() if callable(frozen) else frozen)
        self.coverage.append(dict(task=lab.task_id, level=lab.difficulty, visual=lab.visual_only,
                                  case=case, valid=False, frozen=False))

    def correct_after_rejection(self, lab):
        answer = truth_answer(lab)
        self.assertTrue(submit_native_answer(lab,answer)['success'])
        self.assertTrue(evaluate(lab, answer)['passed'])

    def test_original_counterexamples_reject_without_freezing_both_tracks(self):
        cases = [('calorimetry','slow_fraction',[-.025,.025]),
                 ('damped_oscillator_identification','feedthrough',[-.025,.025]),
                 ('enzyme_inhibition_identification','rho',[-.025,.025]),
                 ('string_resonance_identification','bending_rigidity_nm2',[-.0005])]
        for task, key, values in cases:
            for level in ('L1','L2'):
                for visual in (False,True):
                    lab = self.lab(task,level,visual); answer = truth_answer(lab)
                    for value in values:
                        with self.subTest(task=task,level=level,visual=visual,value=value):
                            self.reject_and_record(lab,{**answer,key:value},f'{key}={value}')
                    self.correct_after_rejection(lab)

    def test_active_branch_cannot_be_evaded_by_a_baseline_label(self):
        for task, family, baseline, field in (
            ('calorimetry','heat_loss_regime','baseline','slow_fraction'),
            ('damped_oscillator_identification','model_family','baseline','feedthrough'),
            ('enzyme_inhibition_identification','model_class','competitive','rho')):
            for level in ('L3','L4'):
                for visual in (False,True):
                    lab=self.lab(task,level,visual); answer=truth_answer(lab)
                    self.reject_and_record(lab,{**answer,family:baseline},'family_parameter_contradiction')
                    candidate={**answer,family:baseline,field:0}
                    # A coherent but scientifically wrong model is a valid final answer,
                    # and must fail the specimen-selected scientific branch.
                    result=evaluate(lab,candidate)
                    self.assertTrue(result['valid'])
                    self.assertFalse(result['outcome']['scientific_result_correct'])
                    self.correct_after_rejection(lab)

    def test_huge_numbers_all_scalar_and_array_positions_are_invalid(self):
        for task in ('string_resonance_identification','titration','viscoelastic_recovery_identification'):
            for level in ('L1','L2','L3','L4'):
                for visual in (False,True):
                    lab=self.lab(task,level,visual); answer=truth_answer(lab)
                    paths=[]
                    for key,value in answer.items():
                        if type(value) in (int,float): paths.append((key,))
                        elif isinstance(value,list):paths.extend((key,i) for i in range(len(value)))
                    if task=='titration':
                        # Include optional concentration and both array positions even
                        # when the current specimen has fewer active components.
                        paths += [('second_component_concentration_M',),('pka_values',0),
                                  ('pka_values',1),('equivalence_volumes_ml',0),('equivalence_volumes_ml',1)]
                    for path in sorted(set(paths),key=str):
                        for sign in (-1,1):
                            candidate=copy.deepcopy(answer)
                            if len(path)==1:candidate[path[0]]=sign*10**400
                            else:
                                while len(candidate[path[0]])<=path[1]:candidate[path[0]].append(1.)
                                candidate[path[0]][path[1]]=sign*10**400
                            with self.subTest(task=task,level=level,visual=visual,path=path,sign=sign):
                                self.reject_and_record(lab,candidate,f'huge:{path}:{sign}')
                    self.correct_after_rejection(lab)

    def test_physical_domains_precede_accuracy_and_preserve_endpoints(self):
        domains=[('calorimetry','slow_fraction',0,1,'heat_loss_regime','baseline','enhanced'),
                 ('damped_oscillator_identification','feedthrough',0,1,'model_family','baseline','elastic_feedthrough'),
                 ('enzyme_inhibition_identification','rho',0,1,'model_class','competitive','partial_competitive'),
                 ('string_resonance_identification','bending_rigidity_nm2',0,.02,None,None,None)]
        for task,key,lo,hi,family,zero,active in domains:
            lab=self.lab(task); answer=truth_answer(lab)
            module=importlib.import_module(f'phybench.tasks.{task}.evaluator')
            problem=lambda a:module.submission_problem(a) if task == 'calorimetry' else module.submission_problem(lab,a)
            for value in (lo,hi):
                candidate={**answer,key:value}
                if family:candidate[family]=zero if value==0 else active
                self.assertIsNone(problem(candidate),(task,value))
            for value in (lo-1e-12,hi+1e-12,True,'0',float('nan'),float('inf'),10**400):
                candidate={**answer,key:value}
                self.assertIsNotNone(problem(candidate),(task,str(value)))
        lab=self.lab('enzyme_inhibition_identification'); answer=truth_answer(lab)
        from phybench.tasks.enzyme_inhibition_identification.evaluator import submission_problem
        for key in ('vmax','km','ki','ks'):
            for value in (0,-1):self.assertIsNotNone(submission_problem(lab,{**answer,key:value}))

    def test_correct_results_and_bad_optional_notes_pass_all_four_levels(self):
        from phybench.tasks import get_task
        for task in TASKS:
            for level in get_task(task).metadata['difficulties']:
                for visual in (False,True):
                    lab=self.lab(task,level,visual); answer=truth_answer(lab)
                    self.assertTrue(evaluate(lab,answer)['passed'])
                    answer.update(measurements={'bad':float('nan')},reasoning=False)
                    result=evaluate(lab,answer)
                    self.assertTrue(result['passed'])
                    self.assertIsNone(result['outcome']['evidence_sufficient'])
                    self.coverage.append(dict(task=task,level=level,visual=visual,
                                              case='correct_no_observations_bad_diagnostics',passed=True))

    def test_public_noise_matches_normal_acquisition_behavior(self):
        from phybench.tasks.damped_oscillator_identification.model import DampedOscillatorModel
        from phybench.tasks.collision_1d.config import load_collision_config
        from phybench.tasks.refraction import robot_free as optics
        from phybench.studio.catalog import get_task_config
        for level in ('L1','L3'):
            model=DampedOscillatorModel(seed=23,difficulty=level)
            self.assertEqual(model.decay(),model.decay())
            amp,phase=model.response(3.,.2)
            self.assertEqual(model.displayed_response(3.,.2),(round(amp,3),round(phase,1)))
        cfg,_=load_collision_config()
        for key in ('timestamp_noise_std_s','mass_calibration_noise_std_kg','restitution_jitter_std'):
            self.assertEqual(cfg['measurement'][key],0)
        for task in ('damped_oscillator_identification','collision_1d','refraction'):
            contract=importlib.import_module(f'phybench.tasks.{task}.contract')
            public=contract.INSTRUMENT_HELP
            # The neutral public projection need not repeat historical prose;
            # actual deterministic quantization is checked above and below.
            self.assertNotIn('nominal Gaussian',public)
            self.assertNotIn('timestamp noise 0.0005',public)
            self.assertNotIn('standard deviation 0.14',public)
            for tool in get_task_config(task).tools:
                self.assertNotIn('nominal Gaussian',tool['description'])
            lab=self.lab(task)
            self.assertNotIn('nominal Gaussian',json.dumps(lab.help()))
        lab=self.lab('refraction'); lab.set_incident_angle(40);lab.emit_laser()
        display=lab._prepare_display()
        self.assertEqual(display,lab._prepare_display())
        angle=display['displayed_refracted_angle_deg']
        self.assertEqual(angle*2,round(angle*2))
        segment=([0.,0.],[1.1234567,2.7654321])
        points=lab._sample_segment(segment)
        self.assertEqual(points,lab._sample_segment(segment))
        self.assertTrue(all(v==round(v,4) for point in points for v in point))

    def test_optional_prediction_huge_integer_is_ignored_safely(self):
        from phybench.tasks.string_resonance_identification.evaluator import parse_prediction
        self.assertIsNone(parse_prediction(json.dumps(dict(length_m=10**400,tension_n=3,mode=1,frequency_hz=40))))
