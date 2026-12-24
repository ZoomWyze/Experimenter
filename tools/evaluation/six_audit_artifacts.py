"""Retained development fixtures. These are CPU oracles, never RTX or agent runs."""
from __future__ import annotations

import hashlib
import importlib
import json
import platform
import sys
import traceback
from pathlib import Path

TASKS = ('buffer_prep', 'spectral_mixture_prep', 'gravity', 'refraction', 'ph_meter_fault', 'rc_circuit_fault')
LEVELS = ('L1', 'L2', 'L3')
TRACKS = ('numeric', 'privileged_visual')
ARTIFACTS = ('result.json', 'submission.json', 'transcript.json', 'events.json', 'displays.json',
             'receipts.json', 'predictions.json', 'truth.json')


def json_value(value):
    if isinstance(value, dict):
        return {str(k): json_value(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [json_value(v) for v in value]
    if isinstance(value, set):
        return sorted((json_value(v) for v in value), key=lambda v: json.dumps(v, sort_keys=True))
    if isinstance(value, Path):
        return str(value)
    if hasattr(value, 'tolist'):
        return json_value(value.tolist())
    return value


def write(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(json_value(data), ensure_ascii=False, sort_keys=True,
                               allow_nan=False, indent=2) + '\n', encoding='utf-8')


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def episode_path(task, level, track, seed):
    return Path(task) / level / track / str(seed)


def row_from_episode(root, task, level, track, seed):
    relative = episode_path(task, level, track, seed)
    folder = Path(root) / relative
    result = read(folder / 'result.json')
    outcome = result.get('outcome', {})
    truth = read(folder / 'truth.json')
    initial = truth['initial'] or {}
    return dict(task=task, level=level, track=track, seed=seed, episode=relative.as_posix(),
                version=result.get('version'), passed=result.get('passed', False),
                valid_submission=result.get('valid', False), infra_error=result.get('infra_error', False),
                requests=result.get('diagnostics', {}).get('tool_requests'),
                failed_gates=result.get('failed_gates', []), evaluator_sha256=result.get('evaluator_sha256'),
                scientific_result_correct=outcome.get('scientific_result_correct', False),
                evidence_sufficient=outcome.get('evidence_sufficient', False),
                evidence_checks=outcome.get('evidence_checks', []),
                true_fault=initial.get('fault_type', initial.get('fault')),
                submitted_fault=read(folder / 'submission.json').get('fault_type') if read(folder / 'submission.json') else None,
                artifacts={name: digest(folder / name) for name in ARTIFACTS})


def run_episode(root, task, level, track, seed, solver=None):
    folder = Path(root) / episode_path(task, level, track, seed)
    folder.mkdir(parents=True, exist_ok=False)
    api = importlib.import_module(f'phybench.tasks.{task}.robot_free')
    factory = api.create_lab if track == 'numeric' else api.create_visual_lab
    lab = None
    receipt_log = []
    initial = None
    result = None
    try:
        lab = factory(seed=seed, difficulty=level, output_dir=folder)
        initial = lab.truth()
        # CPU reference reads are not tool calls and must be retained explicitly.
        if track == 'privileged_visual' and hasattr(lab, 'reference_readings'):
            original = lab.reference_readings
            def reference_readings(*args, **kwargs):
                values = original(*args, **kwargs)
                receipt_log.append(dict(sequence=lab._sequence, source='privileged_cpu_display_oracle',
                                        actual_image_delivered=False, returned=json_value(values),
                                        receipt_ids=json_value(getattr(lab, '_evidence_receipts', set()))))
                return values
            lab.reference_readings = reference_readings
        (solver or api.reference_solve)(lab)
        result = api.evaluate_episode(lab, lab.submitted_answer)
        result['infra_error'] = bool(result.get('infra_error') or result.get('status') == 'infra_error')
    except Exception:
        result = dict(valid=False, passed=False, infra_error=True, error=traceback.format_exc())
    finally:
        write(folder / 'result.json', result)
        write(folder / 'submission.json', lab.submitted_answer if lab else None)
        write(folder / 'transcript.json', lab.transcript if lab else [])
        evidence_events = getattr(lab, 'evidence_events', None) if lab else None
        write(folder / 'events.json', evidence_events() if callable(evidence_events) else [])
        raw = {name: getattr(lab, name) for name in ('_displayed', 'displayed', 'measurements', 'records',
               '_drops', '_beakers', 'samples', 'exposures') if lab is not None and hasattr(lab, name)}
        write(folder / 'displays.json', raw)
        write(folder / 'predictions.json', getattr(lab, '_predictions', []))
        write(folder / 'receipts.json', dict(kind='numeric tool returns' if track == 'numeric' else 'privileged CPU oracle',
              actual_images_delivered=0, rtx=False, model_requests=0, oracle_reads=receipt_log,
              final_receipt_ids=json_value(getattr(lab, '_evidence_receipts', set()))))
        write(folder / 'truth.json', dict(initial=initial, final=lab.truth() if lab else None))
    return row_from_episode(root, task, level, track, seed)


def summary(rows):
    return dict(kind='Retained development CPU contract/oracle fixtures; no RTX or real agent',
                total=len(rows), passed=sum(r['passed'] for r in rows),
                invalid_submissions=sum(not r['valid_submission'] and not r['infra_error'] for r in rows),
                infra_errors=sum(r['infra_error'] for r in rows), rows=rows)


def environment():
    import numpy, scipy, PIL
    from pxr import Usd
    return dict(executable=sys.executable, python=sys.version, platform=platform.platform(),
                numpy=numpy.__version__, scipy=scipy.__version__, pillow=PIL.__version__, usd=Usd.GetVersion())
