"""Property-based invariants for shared result and isolation contracts."""
from __future__ import annotations

import copy
import math
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from hypothesis import given, settings, strategies as st

from phybench.core import observation_review, outcomes, result_only
from phybench.core.response_expression import ModelError, Program
from phybench.robot_free.user_arithmetic import UserArithmetic
from phybench.robot_free.isolation import dispatch

pytestmark = pytest.mark.property


class CorePropertyTests(unittest.TestCase):
    @settings(max_examples=40, deadline=None)
    @given(st.text(max_size=80), st.lists(st.text(min_size=1, max_size=20), max_size=8))
    def test_optional_explanation_and_unrelated_fields_do_not_change_science(self, note, labels):
        task = SimpleNamespace(metadata={
            'evaluation_protocol': result_only.PROTOCOL,
            'condition_protocol': result_only.CONDITION_PROTOCOL,
            'version': 'property-fixture',
        })
        lab = SimpleNamespace(task_id='gravity', difficulty='L1', transcript=[], truth=lambda: {})
        answer = {'measurement_assessment': {'anomaly_detected': False, 'affected_readings': []}}
        enriched = copy.deepcopy(answer)
        enriched['reasoning'] = note
        enriched['measurements'] = labels
        with patch('phybench.tasks.get_task', return_value=task), \
                patch('phybench.core.observation_review.private_submission_problem', return_value=None), \
                patch('phybench.core.measurement_diagnosis.correct', return_value=True), \
                patch.object(result_only, 'request_count', return_value=0), \
                patch.object(result_only.scoring, '_attach_evaluator', side_effect=lambda payload, _: payload):
            baseline = result_only.result(lab, answer, checks=[outcomes.check('scientific_result', True)])
            changed = result_only.result(lab, enriched, checks=[outcomes.check('scientific_result', True)])
        self.assertEqual(baseline['passed'], changed['passed'])
        self.assertEqual([r['passed'] for r in baseline['outcome']['checks']],
                         [r['passed'] for r in changed['outcome']['checks']])

    @settings(max_examples=50, deadline=None)
    @given(st.lists(st.fixed_dictionaries({
        'observation': st.fixed_dictionaries({'reading_id': st.text(min_size=1, max_size=20)}),
        'quantity': st.text(min_size=1, max_size=20).filter(lambda value: bool(value.strip())),
    }), min_size=1, max_size=12).filter(lambda rows: len({
        (row['observation']['reading_id'], row['quantity']) for row in rows
    }) == len(rows)))
    def test_review_structure_is_invariant_to_unordered_reading_order(self, readings):
        report = {'status': 'questioned', 'readings': readings}
        self.assertIsNone(observation_review.submission_problem('gravity', report))
        reversed_report = {'status': 'questioned', 'readings': list(reversed(readings))}
        self.assertEqual(observation_review.submission_problem('gravity', report),
                         observation_review.submission_problem('gravity', reversed_report))

    @settings(max_examples=80, deadline=None)
    @given(st.one_of(st.booleans(), st.text(max_size=30), st.floats(allow_nan=True, allow_infinity=True),
                     st.none(), st.lists(st.integers(), max_size=4)))
    def test_required_scientific_number_rejects_bool_strings_and_nonfinite_values(self, value):
        report = outcomes.require_numbers({'answer': value}, ['answer'])
        valid = type(value) in (int, float) and math.isfinite(value)
        self.assertEqual(report is None, valid)

    @settings(max_examples=60, deadline=None)
    @given(st.floats(min_value=-1e6, max_value=1e6, allow_nan=False, allow_infinity=False))
    def test_response_expression_is_deterministic_and_rejects_nonfinite_inputs(self, value):
        program = Program({'outputs': {'answer': '2*x+1'}}, {'x'})
        first = program.run({'x': value})['answer']
        second = program.run({'x': value})['answer']
        self.assertEqual(first, second)
        self.assertAlmostEqual(first, 2 * value + 1)
        for invalid in (float('nan'), float('inf'), float('-inf')):
            with self.assertRaises(ModelError):
                program.run({'x': invalid})

    @settings(max_examples=40, deadline=None)
    @given(st.lists(st.floats(min_value=-1e4, max_value=1e4, allow_nan=False, allow_infinity=False),
                    min_size=1, max_size=32))
    def test_user_arithmetic_only_computes_from_the_explicit_program(self, values):
        class Calculator(UserArithmetic):
            def _operation(self, name, arguments, action):
                self.operation = name
                self.arguments = arguments
                return action()

        calculator = Calculator()
        result = calculator.calculate({'constants': {'samples': values}, 'outputs': {'total': 'sum(samples)'}})
        self.assertEqual(calculator.operation, 'calculate')
        self.assertEqual(calculator.arguments['program']['constants']['samples'], values)
        self.assertAlmostEqual(result['outputs']['total'], sum(values), places=7)

    @settings(max_examples=60, deadline=None)
    @given(st.recursive(st.none() | st.booleans() | st.integers(-1000, 1000) |
                        st.text(max_size=30), lambda children: st.lists(children, max_size=4) |
                        st.dictionaries(st.text(max_size=10), children, max_size=4), max_leaves=12))
    def test_first_submission_is_idempotently_frozen_at_public_dispatch(self, later_answer):
        class Owner:
            def __init__(self):
                self._submitted_answer = {'original': [1, 2, 3]}
                self.calls = 0

            def submit(self, **kwargs):
                self.calls += 1
                self._submitted_answer = copy.deepcopy(kwargs)
                return {'success': True}

        owner = Owner()
        original = copy.deepcopy(owner._submitted_answer)
        for _ in range(2):
            reply = dispatch({'submit': owner.submit}, {
                'name': 'submit', 'args': [], 'kwargs': {'answer': later_answer},
            })
            self.assertFalse(reply['success'])
            self.assertEqual(owner._submitted_answer, original)
        self.assertEqual(owner.calls, 0)


if __name__ == '__main__':
    unittest.main()
