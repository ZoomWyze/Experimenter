import os
from phybench.tasks import get_task
from tests.unit.diagnosis_fourth_cases import calorimeter_case
"""Deterministic design requirements, honest estimates and level-neutral contracts."""
import copy
import importlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


class ChemistryDesignFairnessTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name)

    def lab(self, task='calorimeter_fault_diagnosis', level='L1', visual=False, seed=0):
        module = importlib.import_module('phybench.tasks.' + task + '.robot_free')
        return module, (module.create_visual_lab if visual else module.create_lab)(
            seed=seed, difficulty=level, output_dir=self.directory)

    def reference(self, task='calorimeter_fault_diagnosis', level='L1'):
        module, lab = self.lab(task, level)
        if task == 'conductometric_kinetics':
            module.reference_solve(lab)
            return module, lab, copy.deepcopy(lab.submitted_answer)
        # Keep the bench open to acquire a genuine extra exploration step.
        with patch.object(lab, '_accept', return_value={'success': True}) as accept:
            module.reference_solve(lab)
        return module, lab, copy.deepcopy(accept.call_args.args[1])

    def answer_with_readings(self, lab, answer):
        answer['measurements'] = [{k:r[k] for k in ('reading_id','instrument','value','unit')}
                                  for r in lab.reference_readings()]
        return answer

    def test_calorimeter_exploration_history_does_not_gate_result(self):
        calorimeter_case(self,'history')

    def test_calorimeter_result_has_no_bath_count_gate(self):
        calorimeter_case(self,'history')

    def test_calorimeter_result_has_no_validation_time_gate(self):
        calorimeter_case(self,'history')

    def test_calorimeter_wrong_cup_or_actual_state_still_fails(self):
        calorimeter_case(self,'wrong')

    def test_l2_kinetic_parameter_errors_are_not_excused_by_good_design(self):
        module, lab, answer = self.reference('conductometric_kinetics','L2')
        self.assertTrue(module.evaluate_episode(lab, answer)['passed'])
        answer['k_ref'] = lab.truth()['k_ref'] * 1.09
        answer['effective_ester_fraction'] = .95
        result = module.evaluate_episode(lab, answer)
        self.assertFalse(result['passed'])
        self.assertFalse(result['outcome']['scientific_result_correct'])
        self.assertEqual(result['failed_gates'], ['k_ref_correct','effective_ester_fraction_correct'])

    def test_physical_pairing_and_public_models_do_not_reveal_level(self):
        for task in ('conductometric_kinetics','calorimeter_fault_diagnosis'):
            selected=[t for t in os.environ.get('PHYBENCH_CONFORMANCE_TASKS','').split(',') if t]
            if selected and task not in selected:continue
            setups = []
            for visual in (False,True):
                labs = [self.lab(task, level, visual)[1] for level in get_task(task).metadata['difficulties']]
                self.assertEqual(labs[0].truth(),labs[1].truth())
                setups.extend(lab.public_setup() for lab in labs)
                for lab in labs:
                    help_result = lab.help()['observation']
                    if task=='calorimeter_fault_diagnosis':
                        self.assertNotIn('evidence_requirements',help_result)
                    else:self.assertEqual(help_result['quantitative_model'], lab.public_setup()['quantitative_model'])
            self.assertTrue(all(setup==setups[0] for setup in setups))
        calorimeter_case(self,'public')
