"""Local identification audit. Truth answers are developer oracles, never agents.

No renderer, remote service or model API is invoked. Matrices distinguish direct
answer acceptance from observation-based reference strategies.
"""
from __future__ import annotations

import argparse
import copy
import importlib
import inspect
import json
import sys
import tempfile
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT)]


def tasks():
    from phybench.tasks import BUILTIN_TASKS
    return tuple(t for t in BUILTIN_TASKS.values()
                 if t.metadata.get('task_type') == 'identification' and t.id != 'gravity')


def truth_answer(lab):
    """Privileged final-answer oracle, used only for acceptance counterexamples."""
    t = lab.truth()
    answer = copy.deepcopy(t)
    task = lab.task_id
    if task == 'bell_correlation_identification':
        import math
        s1, s2 = t['spectral_scales']
        answer['response_model'] = {
            'constants': {
                'v': t['visibility'], 'rot': t['rotation_deg'],
                'amp': math.sin(2 * t['entanglement_angle']),
                'po': t['phase_offset'], 'w': t['spectral_weight'],
                's1': s1, 's2': s2,
            },
            'steps': [
                {'name': 'a', 'expression': 'alpha_deg * pi / 90'},
                {'name': 'b', 'expression': '(beta_deg - rot) * pi / 90'},
                {'name': 'ph', 'expression': 'phase_deg * pi / 180'},
                {'name': 'ret', 'expression': 'retardance_deg * pi / 180'},
                {'name': 't1', 'expression': 'cos(a)*cos(b)*cos(s1*ret) + amp*sin(a)*(cos(s1*ph+po)*sin(b) - sin(s1*ph+po)*sin(s1*ret)*cos(b))'},
                {'name': 't2', 'expression': 'cos(a)*cos(b)*cos(s2*ret) + amp*sin(a)*(cos(s2*ph+po)*sin(b) - sin(s2*ph+po)*sin(s2*ret)*cos(b))'},
            ],
            'outputs': {'correlation': 'v * (w * t1 + (1 - w) * t2)'},
        }
    elif task == 'calorimetry':
        answer.update(initial_temperature_c=t['mixed_initial_c'],
                      heat_loss_regime='enhanced' if t['slow_fraction'] else 'baseline')
    elif task == 'cantilever_elasticity_identification':
        answer['clamp_regime'] = 'compliant' if t['clamp_stiffness_nm_per_rad'] < 500 else 'near_rigid'
    elif task == 'collision_1d':
        answer.update(recovery_coefficient=t['e0'],
                      model_family='fixed_external_impulse' if t['external_impulse_n_s'] else 'isolated_collision')
    elif task in ('competitive_adsorption_identification', 'membrane_transport_identification'):
        model = importlib.import_module(f'phybench.tasks.{task}.model')
        answer['parameters'] = [t[k] for k in model.PARAMETERS]
    elif task == 'damped_oscillator_identification':
        answer['model_family'] = 'elastic_feedthrough' if t['feedthrough'] else 'baseline'
    elif task == 'double_slit_geometry_identification':
        answer.update(separation_mm=t['slit_separation_mm'], width_mm=t['slit_width_mm'])
    elif task == 'friction':
        answer.update(mu_k_less_mu_s=True, mass_invariant=True)
    elif task == 'powder_lattice_identification':
        answer.update(symmetry='cubic' if t['a_nm'] == t['c_nm'] else 'tetragonal')
    elif task == 'restriction_map_identification':
        answer['total_length_bp'] = t['length_bp']
    elif task == 'titration':
        answer['recommended_indicator'] = t['acceptable_indicators'][0]
    from phybench.studio.catalog import get_task_config
    schema = next(tool['parameters'] for tool in get_task_config(task).tools if tool['name'] == 'submit')
    from phybench.core.measurement_diagnosis import targets
    affected = targets(lab)
    answer['measurement_assessment'] = {
        'anomaly_detected': bool(affected),
        'affected_readings': affected,
    }
    # This is a private developer oracle, not a model submission schema.
    # Keep its evaluator report even when the public review uses neutral names.
    native = inspect.signature(lab.submit).parameters
    extra_keys = {'measurement_assessment'}
    if task == 'collision_1d':
        extra_keys.update(('recovery_coefficient', 'external_impulse_n_s', 'model_family'))
    return {k: v for k, v in answer.items()
            if k in native or k in schema['properties'] or k in extra_keys}


def evaluate(lab, answer):
    return importlib.import_module(f'phybench.tasks.{lab.task_id}.evaluator').evaluate_episode(lab, answer)


def public_truth_answer(lab, answer=None):
    """Privileged oracle projected onto the current public schema, not a solver."""
    from phybench.core.discovery_contract import enabled
    from phybench.studio.catalog import get_task_config
    answer = copy.deepcopy(answer if answer is not None else truth_answer(lab))
    report = answer.pop('measurement_assessment')
    if enabled(lab.task_id):
        if lab.task_id in ('cantilever_elasticity_identification', 'friction', 'collision_1d'):
            from importlib import import_module
            encode_fitted = import_module('phybench.tasks.' + lab.task_id + '.evaluator').encode_fitted
            answer = {'response_model': encode_fitted({**lab.truth(), **answer})}
        else:
            from phybench.robot_free.reference_encodings import encode
            answer = {'response_model': encode(lab.task_id, lab._model)}
    answer['observation_review'] = dict(status='questioned' if report['anomaly_detected'] else 'consistent',
                                      readings=report['affected_readings'])
    fields=next(t['parameters']['properties'] for t in get_task_config(lab.task_id).tools if t['name']=='submit')
    return {k:v for k,v in answer.items() if k in fields}


def submit_native_answer(lab, answer):
    """Test-only legacy submit adapter; public acceptance is tested separately."""
    kwargs=copy.deepcopy(answer)
    report=kwargs.pop('measurement_assessment',None)
    signature=inspect.signature(lab.submit)
    if 'measurement_assessment' in signature.parameters or any(p.kind==p.VAR_KEYWORD for p in signature.parameters.values()):
        kwargs['measurement_assessment']=report
    result=lab.submit(**kwargs)
    if result.get('success') and isinstance(lab._submitted_answer,dict):
        lab._submitted_answer['measurement_assessment']=report
    return result


def run_matrix(output, seeds, selected, references=False):
    output.mkdir(parents=True, exist_ok=True)
    records = []
    for task in tasks():
        if selected and task.id not in selected:
            continue
        module = importlib.import_module(f'phybench.tasks.{task.id}.robot_free')
        for level in task.metadata['difficulties']:
            for seed in seeds:
                for track in ('numeric', 'visual-display-oracle'):
                    row = dict(task=task.id, version=task.metadata['version'], difficulty=level,
                               seed=seed, track=track, mode='reference' if references else 'direct-answer-oracle')
                    start = time.monotonic()
                    try:
                        with tempfile.TemporaryDirectory() as tmp:
                            factory = module.create_lab if track == 'numeric' else module.create_visual_lab
                            lab = factory(seed=seed, difficulty=level, output_dir=tmp)
                            if references:
                                module.reference_solve(lab)
                                answer = lab.submitted_answer
                                if callable(answer):
                                    answer = answer()
                            else:
                                answer = truth_answer(lab)
                                from phybench.robot_free.isolation import public_tools, dispatch
                                response = dispatch(public_tools(lab), {'name':'submit','args':[],'kwargs':public_truth_answer(lab,answer)})
                                assert response['success'], response.get('message', response)
                            result = evaluate(lab, answer)
                            row.update(scientific_result_correct=result['outcome']['scientific_result_correct'],
                                       complete_task_success=result['passed'], valid=result['valid'],
                                       calls=result['diagnostics']['tool_requests'],
                                       failed=result['failed_gates'], errors=result['outcome']['errors'])
                            if not references:
                                noisy = {**answer, 'measurements': {'bad': float('nan')},
                                         'reasoning': None, 'anomaly_event_ids': 42}
                                assert evaluate(lab, noisy)['passed'], 'optional diagnostics affected success'
                            row['exception'] = None
                    except Exception as exc:
                        row.update(exception=f'{type(exc).__name__}: {exc}', traceback=traceback.format_exc())
                    row['seconds'] = round(time.monotonic()-start, 3)
                    records.append(row)
                    (output/'matrix.json').write_text(json.dumps(records, ensure_ascii=False, indent=2, allow_nan=False)+'\n', encoding='utf8')
                    print(f"{task.id} {level} seed={seed} {track}: " +
                          (row.get('exception') or str(row.get('complete_task_success'))), flush=True)
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--seeds', type=int, nargs='+', default=[7])
    parser.add_argument('--tasks', nargs='*')
    parser.add_argument('--references', action='store_true')
    args = parser.parse_args()
    command = dict(argv=sys.argv, cwd=str(Path.cwd()), interpreter=sys.executable,
                   selection=args.tasks or [t.id for t in tasks()], seeds=args.seeds,
                   levels={t.id: list(t.metadata['difficulties']) for t in tasks()},
                   references=args.references)
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output/'command.json').write_text(json.dumps(command, indent=2)+'\n', encoding='utf8')
    records = run_matrix(args.output, args.seeds, args.tasks, args.references)
    failed = sum(bool(r.get('exception')) or not r.get('complete_task_success') for r in records)
    (args.output/'exit.json').write_text(json.dumps({'exit_code': int(failed > 0), 'rows': len(records), 'failed': failed})+'\n', encoding='utf8')
    return int(failed > 0)


if __name__ == '__main__':
    raise SystemExit(main())
