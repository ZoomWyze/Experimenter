"""Behavioral replacements for retired evidence-gate assertions.

These cases mutate reports independently of scientific answers. The original
physics, asset, receipt and inverse-model tests remain in their task modules.
"""
import copy
import importlib
import tempfile

from tools.evaluation.audit_identification_result_only import truth_answer, evaluate, submit_native_answer


def contract_case(case, task, scenario):
    api = importlib.import_module(f'phybench.tasks.{task}.robot_free')
    for level in ('L1', 'L2', 'L3', 'L4'):
        for visual in (False, True):
            with case.subTest(level=level, visual=visual, scenario=scenario), tempfile.TemporaryDirectory() as tmp:
                lab = (api.create_visual_lab if visual else api.create_lab)(
                    seed=23, difficulty=level, output_dir=tmp)
                answer = truth_answer(lab)
                good = evaluate(lab, answer)
                case.assertTrue(good['passed'], good['reason'])
                if scenario == 'report':
                    variants = [None, [], {'invented': True},
                                [{'reading_id': 'foreign:0', 'unit': 'wrong', 'value': False}] * 2]
                    for report in variants:
                        result = evaluate(lab, dict(answer, measurements=report, reasoning=False,
                                                   static_trials=None, dynamic_trials='bad', angle_readings=42))
                        case.assertTrue(result['passed'], result['reason'])
                        case.assertIsNone(result['outcome']['evidence_sufficient'])
                elif scenario == 'prediction':
                    for name in ('predictions', '_predictions', '_hypotheses'):
                        if hasattr(lab, name):
                            setattr(lab, name, [{'value': 'wrong', 'evidence_ids': ['foreign']}])
                    # Scientific parameters are carried in the answer, never inferred
                    # from a prior commitment or its recorded validation history.
                    result = evaluate(lab, answer)
                    case.assertTrue(result['passed'], result['reason'])
                    case.assertEqual(result['failed_gates'], [])
                elif scenario == 'receipt':
                    for name in ('_evidence_receipts', '_received_meters'):
                        if hasattr(lab, name):
                            setattr(lab, name, set() if name.endswith('receipts') else {})
                    case.assertTrue(evaluate(lab, answer)['passed'])
                elif scenario == 'review':
                    missing = copy.deepcopy(answer)
                    missing.pop('measurement_assessment', None)
                    case.assertFalse(evaluate(lab, missing)['valid'])
                    malformed = dict(answer, measurement_assessment={
                        'anomaly_detected': 'false', 'affected_readings': []})
                    case.assertFalse(evaluate(lab, malformed)['valid'])
                    # No reading was acquired, so this is a well-formed but
                    # scientifically incorrect reliability judgment.
                    wrong = dict(answer, measurement_assessment={
                        'anomaly_detected': True,
                        'affected_readings': [{'observation': {'reading_id': 'unseen'},
                                               'quantity': 'unseen'}]})
                    result = evaluate(lab, wrong)
                    case.assertTrue(result['valid'])
                    case.assertIn('measurement_diagnosis', result['failed_gates'])
                    case.assertFalse(result['outcome']['scientific_result_correct'])
                elif scenario == 'science':
                    # Perturb each numeric scientific leaf far beyond instrument
                    # error. Inactive zero branches may be ignored; active results
                    # must have at least one rejected quantitative counterexample.
                    rejected = 0
                    for key, value in answer.items():
                        if type(value) not in (int, float):
                            continue
                        bad = copy.deepcopy(answer)
                        bad[key] = value + max(100., abs(value) * 10)
                        result = evaluate(lab, bad)
                        if not result['passed']:
                            rejected += 1
                            case.assertFalse(result['outcome']['scientific_result_correct'])
                            case.assertIsNone(result['outcome']['evidence_sufficient'])
                    if task not in ('membrane_transport_identification', 'competitive_adsorption_identification',
                                    'nmr_mixture_identification'):
                        case.assertGreater(rejected, 0)
                    else:
                        bad = copy.deepcopy(answer)
                        if 'parameters' in bad:
                            bad['parameters'][0] *= 10
                        else:
                            bad['components'][0]['fraction'] += .2
                        case.assertFalse(evaluate(lab, bad)['passed'])
                elif scenario == 'validity':
                    for key, value in answer.items():
                        if type(value) not in (int, float):
                            continue
                        for invalid in (True, '1', float('nan'), float('inf')):
                            case.assertFalse(evaluate(lab, dict(answer, **{key: invalid}))['valid'])
                    case.assertTrue(submit_native_answer(lab,answer)['success'])
                    case.assertTrue(evaluate(lab, lab.submitted_answer() if callable(lab.submitted_answer)
                                             else lab.submitted_answer)['passed'])
                    try:
                        response = submit_native_answer(lab,answer)
                    except ValueError:
                        response = {'success': False}
                    case.assertFalse(response['success'])
                    lab._transcript.extend({'type': 'tool_call', 'name': 'help'} for _ in range(201))
                    result = evaluate(lab, answer)
                    case.assertFalse(result['passed'])
                    case.assertTrue(result['outcome']['scientific_result_correct'])
                    case.assertFalse(result['outcome']['budget_compliant'])
                else:
                    raise ValueError(scenario)
