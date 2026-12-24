"""Scientific, audit, anti-guess and USD checks for the two new task plugins."""
from tests.unit.current_contract_fixtures import evaluate_fixture
import copy
import importlib
import math
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import numpy as np

TASKS=('ammeter_calibration_fault',)


def module(task):
    return importlib.import_module('phybench.tasks.'+task+'.robot_free')


class ContractTests(unittest.TestCase):

    def test_optional_measurements_and_hypotheses_do_not_control_success(self):
        for task in TASKS:
            with self.subTest(task=task), tempfile.TemporaryDirectory() as directory:
                m=module(task);lab=m.create_lab(seed=0,output_dir=directory)
                m.reference_solve(lab)
                answer=lab.submitted_answer
                duplicate=copy.deepcopy(answer)
                duplicate['measurements']=[{'value':'invalid optional diagnostic'}]*3
                self.assertTrue(evaluate_fixture(lab,duplicate)['passed'])
                lab._transcript=[r for r in lab._transcript if r.get('name')!='state_hypothesis']
                self.assertTrue(evaluate_fixture(lab,answer)['passed'])

    def test_relabeling_records_does_not_override_final_scientific_results(self):
        m=module(TASKS[0])
        with tempfile.TemporaryDirectory() as directory:
            lab=m.create_lab(seed=0,output_dir=directory,difficulty='L3');m.reference_solve(lab)
            calibration=[dict(r,phase='calibration') for r in lab.records
                         if r['phase']=='validation' and r['source_setting']>0]
            lab.records.extend(calibration)
            self.assertTrue(evaluate_fixture(lab,lab.submitted_answer)['passed'])

    def test_submission_freezes_and_discovery_does_not_charge_budget(self):
        from phybench.robot_free.isolation import public_tools
        for task in TASKS:
            with self.subTest(task=task), tempfile.TemporaryDirectory() as directory:
                m=module(task); lab=m.create_lab(seed=0,output_dir=directory)
                public_tools(lab)
                self.assertEqual(lab._calls,0)
                m.reference_solve(lab)
                before=lab.truth()
                try:
                    reply=lab.state_hypothesis('change after submission')
                except ValueError as error:
                    self.assertIn('closed',str(error))
                else:
                    self.assertFalse(reply['success'])
                self.assertEqual(before,lab.truth())
                self.assertLessEqual(lab._calls,200)

    def test_visual_contract_and_capture_names(self):
        for task in TASKS:
            with tempfile.TemporaryDirectory() as directory:
                m=module(task); lab=m.create_visual_lab(seed=0,output_dir=directory)
                m.reference_solve(lab)
                for event in lab.transcript:
                    if event['type']!='tool_result':
                        continue
                    self.assertTrue(all('value' not in row for row in event.get('observation',{}).get('readings',[])))
                for view in lab.views:
                    capture=lab.capture_request('observe',{'view':view},{'success':True})
                    self.assertTrue(set(capture.get('views',[view]))<=set(lab.views))


    def test_ammeter_repair_and_validation_records_are_optional_diagnostics(self):
        m=module(TASKS[0])
        with tempfile.TemporaryDirectory() as directory:
            lab=m.create_lab(seed=0,output_dir=directory,difficulty='L3');m.reference_solve(lab)
            answer=lab.submitted_answer
            self.assertTrue(evaluate_fixture(lab,answer)['passed'])
            repairs=lab.repairs;lab.repairs=[]
            self.assertTrue(evaluate_fixture(lab,answer)['passed'])
            lab.repairs=repairs
            lab.records=[r for r in lab.records if r['phase']!='validation']
            self.assertTrue(evaluate_fixture(lab,answer)['passed'])




class DiagnosticIndependenceTests(unittest.TestCase):
    def test_wrong_optional_measurements_cannot_change_correct_or_bad_results(self):
        """Reports cannot rescue a bad product or invalidate a correct answer.

        This is an evaluator control, not an autonomous guessing policy. The
        former evidence-gate anti-guess assertions contradicted result-only.
        """
        from phybench.tasks import get_task
        with tempfile.TemporaryDirectory() as directory:
            for task in TASKS:
                m=module(task)
                for level in get_task(task).metadata['difficulties']:
                    for seed in (0,3,71,137):
                        lab=m.create_lab(seed=seed,output_dir=directory,difficulty=level)
                        m.reference_solve(lab)
                        answer=copy.deepcopy(lab.submitted_answer)
                        for optional in (None,False,[{'value':-999.,'unit':'wrong'}]):
                            answer['measurements']=optional
                            self.assertTrue(evaluate_fixture(lab,answer)['passed'],(task,level,seed))
                        answer['zero_offset_div']+=10.
                        self.assertFalse(evaluate_fixture(lab,answer)['passed'],(task,level,seed))



if __name__=='__main__': unittest.main()
