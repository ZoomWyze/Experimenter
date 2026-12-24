"""Independent adversarial and representation regressions for diagnosis functions."""
from tests.unit.current_contract_fixtures import evaluate_fixture
import copy
from contextlib import ExitStack
from fractions import Fraction as Q
import importlib
import random
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

from phybench.core import function_answers as fa
from phybench.tasks import BUILTIN_TASKS
from phybench.studio.catalog import get_task_config

GROUPS = {
    'ammeter_calibration_fault': 'first',
    'gas_seal_diagnosis': 'next', 'venturi_meter_fault_diagnosis': 'next',
    'ph_meter_fault': 'third', 'rc_circuit_fault': 'third',
    'calorimeter_fault_diagnosis': 'fourth', 'opamp_distortion_diagnosis': 'fourth',
    'coupled_assay_diagnosis': 'fifth', 'reactor_mixing_diagnosis': 'fifth',
}
FIELDS = {
    'ammeter_calibration_fault': [('response_coefficients', (0., .8))],
    'gas_seal_diagnosis': [('leak_conductance_coefficients', (.1, .65))],
    'venturi_meter_fault_diagnosis': [('channel_coefficients', (0., 2500/3500))],
    'ph_meter_fault': [('response_coefficients', (-3., 3.))],
    'rc_circuit_fault': [('leak_current_coefficients', (0., 4.))],
    'calorimeter_fault_diagnosis': [('heat_loss_coefficients', (0., 20.))],
    'opamp_distortion_diagnosis': [('inverse_gain_squared_coefficients', (.0001, 20.25))],
    'coupled_assay_diagnosis': [('reporter_rate_coefficients', (.01, 1.))],
    'reactor_mixing_diagnosis': [('pocket_resistance_coefficients', (0., 2.))],
    'fruit_amino_acid_diagnosis': [('matrix_response_coefficients', (0., .2))],
}
TASKS = [t for t in BUILTIN_TASKS.values() if t.id in FIELDS]


def equivalent(row, domain, kind):
    """Independent NumPy construction; production parser uses rational algebra."""
    row = list(np.trim_zeros(row, 'b')) or [0.]
    if kind == 'minimal':
        return row
    origin = (domain[0]+domain[1])/2; scale = (domain[1]-domain[0])/2
    p = np.polynomial.Polynomial(row)(np.polynomial.Polynomial([origin, scale]))
    output_scale = 1e-6
    if kind == 'chebyshev':
        coefficients = p.convert(kind=np.polynomial.Chebyshev).coef/output_scale
        return dict(numerator=coefficients.tolist(), denominator=[1.], basis='chebyshev',
                    origin=origin, scale=scale, output_scale=output_scale)
    coefficients = np.polynomial.polynomial.polymul(p.coef/output_scale, [1., 0., 1.])
    return dict(numerator=coefficients.tolist(), denominator=[1., 0., 1.],
                origin=origin, scale=scale, output_scale=output_scale)


def fixture(lab):
    if lab.task_id == 'fruit_amino_acid_diagnosis':
        api = importlib.import_module('tests.unit.test_diagnosis_last_result_only')
        return api.answer_for(lab, api.make_product(lab))
    api = importlib.import_module('tests.unit.test_diagnosis_'+GROUPS[lab.task_id]+'_two_result_only')
    answer = api.answer_for(lab); api.restore(lab)
    return answer


class ExactFunctionTests(unittest.TestCase):
    def test_repeated_root_and_odd_root_signs_include_closed_endpoints(self):
        cases = [([.25, -1., 1.], True), ([.25-2**-50, -1., 1.], False),
                 ([0., 1., -1.], True), ([0., -1., 1.], False),
                 ([1., -4., 4.], True), ([0., 0., 1.], True)]
        for coefficients, expected in cases:
            with self.subTest(coefficients=coefficients):
                self.assertEqual(fa.nonnegative(tuple(map(Q, coefficients)), (0, 1)), expected)

    def test_even_endpoint_and_narrow_interior_poles_are_invalid(self):
        for denominator in ([0, 1], [1, -2, 1], [.25, -1, 1], [.25-2**-50, -1, 1]):
            self.assertIsNotNone(fa.validate_function(dict(numerator=[1], denominator=denominator), (0, 1)))
        # A removable mathematical hole is still an undefined submitted expression.
        self.assertIsNotNone(fa.validate_function(dict(numerator=[-.5, 1], denominator=[-.5, 1]), (0, 1)))

    def test_near_pole_between_regular_query_points_does_not_pass(self):
        answer = dict(numerator=[1e-6], denominator=[.25+1e-12, -1, 1])
        self.assertIsNone(fa.validate_function(answer, (0, 1)))
        self.assertFalse(fa.absolute_within(answer, [0], (0, 1), .01))

    def test_large_cancellation_is_computed_as_a_function(self):
        answer = dict(numerator=[1e250, 1e250], denominator=[1e250, 1e250])
        self.assertTrue(fa.absolute_within(answer, [1], (0, 1), 1e-15))
        self.assertEqual(fa.function(answer).at(.3), 1.)

    def test_regular_grid_agreement_does_not_hide_between_point_error(self):
        roots = [0., .25, .5, .75, 1.]
        row = np.polynomial.polynomial.polyfromroots(roots)*1000
        self.assertLess(max(abs(np.polynomial.polynomial.polyval(roots, row))), 1e-8)
        self.assertFalse(fa.absolute_within(row.tolist(), [0], (0, 1), .01))

    def test_tiny_units_and_inclusive_error_bound(self):
        for tolerance in (3e-12, .03, 2.):
            self.assertTrue(fa.absolute_within([tolerance], [0], (0, 1), tolerance))
            self.assertFalse(fa.absolute_within([tolerance*(1+1e-8)], [0], (0, 1), tolerance))

    def test_positive_reciprocal_and_square_root_equivalence(self):
        answer = dict(numerator=[1, 1, 1, 1], denominator=[1, 1])
        self.assertTrue(fa.reciprocal_within(answer, [1, 0, 1], (0, 1), 1e-12))
        self.assertTrue(fa.sqrt_reciprocal_within(answer, [1, 0, 1], (0, 1), 1e-12))
        self.assertFalse(fa.sqrt_reciprocal_within([.25-2**-50, -1, 1], [1], (0, 1), .03))

    def test_tolerance_floor_and_relative_branches_are_a_union(self):
        pol = np.polynomial.polynomial
        f = tuple(map(Q, pol.polyfromroots([.2, .4])))
        g = tuple(map(Q, pol.polyfromroots([.3, .5])))
        disjoint = tuple(map(Q, pol.polyfromroots([.6, .8])))
        self.assertFalse(fa._disjunction(f, g, (0, 1)))
        self.assertTrue(fa._disjunction(f, disjoint, (0, 1)))
        self.assertTrue(fa.complex_within([1.049], [0, 40.], [1.], [0, 40.], (0, 1), .05, .002))
        self.assertFalse(fa.complex_within([1.051], [0, 40.], [1.], [0, 40.], (0, 1), .05, .002))

    def test_phase_cone_agrees_with_independent_dense_angle_check(self):
        rng = np.random.default_rng(813)
        for _ in range(30):
            truth = rng.uniform(0, .00005, 2); answer = truth*rng.uniform(.8, 1.2, 2)
            x = np.geomspace(.01, 4.5, 3001)
            error = max(abs(np.degrees(sum(np.arctan(2*np.pi*10000*x*t) for t in answer)
                                      -sum(np.arctan(2*np.pi*10000*x*t) for t in truth))))
            self.assertEqual(fa.phase_within(answer, truth), error <= .5)
        self.assertTrue(fa.phase_within([.00001, .00002], [.00002, .00001]))

    def test_bad_types_and_unknown_object_keys_cannot_be_coerced(self):
        for value in ([True], ['1'], [float('nan')], [float('inf')], [], [0]*18,
                      dict(numerator=[1], denominator=[1], scale=0),
                      dict(numerator=[1], denominator=[1], origin=True),
                      dict(numerator=[1], denominator=[1], domain=[0, .01]),
                      dict(numerator=[1], denominator=[1], basis='python')):
            self.assertIsNotNone(fa.validate_function(value, (0, 1)))

    def test_exact_sign_and_union_match_independently_known_factor_cells(self):
        rng=random.Random(291)
        for _ in range(120):
            factors=[];roots=[]
            for _ in range(rng.randint(1,5)):
                root=Q(rng.randint(-2,10),8);multiplicity=rng.choice((1,2,3))
                roots.append(root);factors += [(-root,Q(1))]*multiplicity
            sign=rng.choice((-1,1));polynomial=(Q(sign),)
            for factor in factors:polynomial=fa.mul(polynomial,factor)
            cuts=sorted({Q(0),Q(1),Q(1,4),Q(3,4),*(r for r in roots if 0<r<1)})
            points=cuts+[(a+b)/2 for a,b in zip(cuts,cuts[1:])]
            expected=all(sign*np.prod([(x-root)**sum(f==(-root,Q(1)) for f in factors)
                                      for root in set(roots)])>=0 for x in points)
            self.assertEqual(fa.nonnegative(polynomial,(0,1)),expected)
            other=(Q(3,16),Q(-1),Q(1))
            union=all(fa.val(polynomial,x)>=0 or fa.val(other,x)>=0 for x in points)
            self.assertEqual(fa._disjunction(polynomial,other,(0,1)),union)


class DiagnosisFunctionIntegrationTests(unittest.TestCase):
    def lab(self, task, level, visual=False):
        directory = tempfile.TemporaryDirectory(); self.addCleanup(directory.cleanup)
        api = importlib.import_module('phybench.tasks.'+task+'.robot_free')
        return (api.create_visual_lab if visual else api.create_lab)(seed=71, difficulty=level, output_dir=directory.name)

    def test_equivalent_power_chebyshev_rational_and_minimal_arrays_all_tasks_levels_tracks(self):
        for task in TASKS:
            evaluator = importlib.import_module('phybench.tasks.'+task.id+'.evaluator')
            for level in task.metadata['difficulties']:
                for visual in (False, True):
                    lab = self.lab(task.id, level, visual); answer = fixture(lab)
                    for kind in ('minimal', 'chebyshev', 'rational'):
                        with self.subTest(task=task.id, level=level, visual=visual, kind=kind):
                            candidate = copy.deepcopy(answer)
                            for field, domain in FIELDS[task.id]:
                                if task.id == 'ammeter_calibration_fault':
                                    candidate[field] = {key: equivalent(row, domain, kind) for key, row in answer[field].items()}
                                else:
                                    candidate[field] = equivalent(answer[field], domain, kind)
                            self.assertIsNone(evaluator.validate_answer(candidate))
                            self.assertTrue(evaluate_fixture(lab, candidate)['passed'])

    def test_schema_admits_same_function_language_as_evaluator_including_fruit(self):
        for task in TASKS:
            submit = next(t for t in get_task_config(task.id).tools if t['name'] == 'submit')
            properties = submit['parameters']['properties']
            from phybench.core.discovery_contract import enabled
            if enabled(task.id):
                self.assertIn('response_model',properties)
                self.assertNotIn('inverse_gain_squared_coefficients',properties)
                continue
            for field, _ in FIELDS[task.id]:
                schemas = [properties[field]]
                if task.id == 'ammeter_calibration_fault':
                    schemas = list(properties[field]['properties'].values())
                for schema in schemas:
                    self.assertEqual(schema, fa.FUNCTION_ANSWER_SCHEMA)
            contract = importlib.import_module('phybench.tasks.'+task.id+'.contract')
            self.assertIn(fa.FUNCTION_ANSWER_CONTRACT.strip(), contract.SUBMIT_CONTRACT)
            if hasattr(contract, 'PUBLIC'):
                self.assertEqual(contract.PUBLIC['submission'], contract.SUBMIT_CONTRACT)

    def test_unavailable_numerical_error_diagnostic_does_not_override_exact_acceptance(self):
        for task in TASKS:
            lab=self.lab(task.id, 'L4');answer=fixture(lab)
            evaluator=importlib.import_module('phybench.tasks.'+task.id+'.evaluator')
            # Root diagnostics may be ill-conditioned independently of the
            # represented function. Force that failure and check success still
            # comes from the exact closed-domain acceptance and actual state.
            with ExitStack() as stack:
                for name in ('curve_error','loss_error','current_error','rational_error',
                             'diagnostic_tolerance_units','phase_error'):
                    if hasattr(evaluator,name):
                        stack.enter_context(patch.object(evaluator,name,return_value=float('inf')))
                result=evaluate_fixture(lab,answer)
            self.assertTrue(result['passed'],task.id)
            self.assertTrue(any(v is None for v in result['outcome']['errors'].values()),task.id)

    def test_ph_inverse_projects_quantized_domain_endpoint_without_relaxing_tolerance(self):
        from tools.evaluation.diagnosis_deep_five import configure
        for level in ('L3', 'L4'):
            lab=self.lab('ph_meter_fault', level)
            configure(lab,dict(family='nonlinear_response',parameters=dict(
                slope=1.2,curvature=-.035,cubic=.008,offset=-.9,sample=4.)))
            api=importlib.import_module('phybench.tasks.ph_meter_fault.robot_free')
            api.reference_solve(lab)
            self.assertTrue(evaluate_fixture(lab,lab.submitted_answer)['passed'])
            self.assertLessEqual(abs(lab.submitted_answer['corrected_sample_ph']-4),.05)


    def test_reactor_seventh_condition_uses_available_resources(self):
        from phybench.tasks.reactor_mixing_diagnosis.reference_agent import CONDITIONS
        self.assertEqual(len(CONDITIONS),7)
        self.assertIn((.2,1.,2.,.3,4.),CONDITIONS)
        # Seven conditions cost 8 public operations each plus service/submit.
        self.assertLessEqual(8*len(CONDITIONS)+2,100)

    def test_new_function_forms_do_not_relax_original_fault_or_actual_product(self):
        for task in TASKS:
            lab = self.lab(task.id, 'L4'); answer = fixture(lab)
            evaluator = importlib.import_module('phybench.tasks.'+task.id+'.evaluator')
            field, domain = FIELDS[task.id][0]
            if task.id == 'ammeter_calibration_fault':
                answer[field] = {key: equivalent(row, domain, 'rational') for key, row in answer[field].items()}
            else:
                answer[field] = equivalent(answer[field], domain, 'rational')
            fault = next(key for key in ('fault_type', 'fault', 'diagnosis', 'reporter_state', 'initial_seal_status') if key in answer)
            answer[fault] = {'fault_type':'none','fault':'normal','diagnosis':'baseline','reporter_state':'healthy','initial_seal_status':'sealed'}[fault]
            self.assertFalse(evaluate_fixture(lab, answer)['passed'], task.id)


if __name__ == '__main__':
    unittest.main()
