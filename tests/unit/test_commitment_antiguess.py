from tests.unit.diagnosis_result_cases import assert_diagnosis_case
"""Blind controls distinguish correct guesses from wrong outcomes.

The fixed textbook report is obtained once at a different seed and replayed without
reading the tested lab. These are blind replay tests, not adaptive model trials.
"""
import copy
import importlib
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np


class CommitmentAntiGuessTests(unittest.TestCase):
    def test_all_robot_free_tasks_reject_empty_evidence(self):
        """Every registered task must reject a submission missing its required outcome fields."""
        root = Path(__file__).resolve().parents[2] / 'src' / 'phybench' / 'tasks'
        task_ids = sorted(path.parent.name for path in root.glob('*/robot_free.py'))
        self.assertGreaterEqual(len(task_ids), 40)
        for task_id in task_ids:
            with self.subTest(task=task_id), tempfile.TemporaryDirectory() as folder:
                module = importlib.import_module(f'phybench.tasks.{task_id}.robot_free')
                if not all(hasattr(module, name) for name in ('create_lab', 'evaluate_episode')):
                    self.skipTest(f'{task_id} has no robot-free evaluator API')
                lab = module.create_lab(seed=0, difficulty='L1', output_dir=folder)
                result = module.evaluate_episode(lab, {'measurements': []})
                self.assertFalse(result.get('passed', False), result)

    def test_blind_diagnosis_correct_result_needs_no_evidence(self):
        assert_diagnosis_case(self,'rc_circuit_fault','history')

    def test_fabricated_stock_reports_cannot_create_a_physical_product(self):
        module=importlib.import_module('phybench.tasks.spectral_mixture_prep.robot_free')
        with tempfile.TemporaryDirectory() as folder:
            for level in ('L1','L2','L3'):
                lab=module.create_lab(seed=0,difficulty=level,output_dir=folder)
                answer=dict(batch_revision=lab.revision,product_a_mm=lab.target[0] if hasattr(lab,'target') else 1.,
                            product_b_mm=1.,measurements=[])
                result=module.evaluate_episode(lab,answer)
                self.assertFalse(result['passed'])
                self.assertIn('homogeneous_batch',result['failed_gates'])
