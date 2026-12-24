"""CPU design, observable exclusion and new-condition checks for restriction maps.

Uses an explicit display oracle on the visual track; no renderer or model API.
The pure-parent certificate reads only quantized ladder/parent/daughter values.
Developer truth chooses an informative condition in exclusion_trials, but does
not supply values to its certificate. Held-out predictions use the fitted map
and fitted ladder from reference_solve, with no hidden calibration or map.
"""
import argparse
import copy
import hashlib
import json
import math
import sys
import tempfile
import traceback
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT)]
from phybench.tasks.restriction_map_identification import robot_free as api
from phybench.tasks.restriction_map_identification.baseline import LADDER_BP, pure_parent_certificate
from phybench.tasks.restriction_map_identification.model import (
    Fragment, RestrictionModel, circular_digest, partial_redigest, redigest,
    resolved_groups, resolved_spectrum,
)
from tools.evaluation.audit_identification_result_only import truth_answer


def call(lab, name, **kwargs):
    result = getattr(lab, name)(**kwargs)
    if not result['success']:
        raise AssertionError((name, result))
    return result['observation']


def image(lab, lane):
    result = call(lab, 'image_lane', lane=lane)
    ids = {r['reading_id'] for r in result['readings']}
    rows = lab.privileged_reference_readings() if lab.visual_only else result['readings']
    return [r['value'] for r in rows if r['reading_id'] in ids]


def load(lab, tube):
    lane = call(lab, 'load_lane', tube=tube)['lane']
    call(lab, 'run_gel', lane=lane)
    return lane


def prepare(lab, enzyme):
    tube = call(lab, 'take_aliquot')['tube']
    for item in enzyme:
        call(lab, 'add_enzyme', tube=tube, enzyme=item)
    call(lab, 'incubate', tube=tube)
    return load(lab, tube)


def design_row(seed):
    models = {d: RestrictionModel(seed, d) for d in ('L1', 'L2', 'L3', 'L4')}
    assert models['L1'].truth() == models['L2'].truth()
    assert models['L3'].truth() == models['L4'].truth()
    assert models['L1'].generation_attempt == models['L2'].generation_attempt
    assert models['L3'].generation_attempt == models['L4'].generation_attempt
    baseline = max(c['certificate']['exclusion_margin']
                   for c in models['L1'].baseline_certificates())
    unknown = max(models['L3'].baseline_certificates(),
                  key=lambda c: c['certificate']['exclusion_margin'])
    assert baseline <= 1e-10
    assert unknown['certificate']['admission_satisfied']
    return dict(seed=seed, scientific_pairing=True, baseline_margin=baseline,
                unknown_certificate=unknown,
                attempts={d: m.generation_attempt for d, m in models.items()}, passed=True)


def exclusion_trials(seed, level, visual):
    with tempfile.TemporaryDirectory() as tmp:
        lab = (api.create_visual_lab if visual else api.create_lab)(seed=seed, difficulty=level, output_dir=tmp)
        ladder = image(lab, load(lab, 'ladder'))[::2]
        best = max(lab._model.baseline_certificates(), key=lambda c: c['certificate']['exclusion_margin'])
        trials = []
        for repeat in range(2):
            lane = prepare(lab, best['enzyme'])
            samples = [image(lab, lane) for _ in range(3)]
            before = copy.deepcopy(lab.scene_state())
            call(lab, 'read_instruments') if not visual else call(lab, 'observe', view='band_table')
            assert before == lab.scene_state(), 'reopening changed the acquired event'
            fourth = image(lab, lane)
            median = np.median(samples, axis=0).tolist()
            assert median == fourth, 'fresh fourth image did not recover normal readout'
            parent_index = min(range(len(median) // 2),
                               key=lambda j: abs(median[2*j] - best['parent_distance_mm']))
            parent_distance = median[2*parent_index]
            call(lab, 'select_band', lane=lane, distance_mm=parent_distance)
            tube = call(lab, 'recover_band')['tube']
            call(lab, 'add_enzyme', tube=tube, enzyme=best['other'])
            call(lab, 'incubate', tube=tube)
            child_lane = load(lab, tube)
            daughter = image(lab, child_lane)[::2]
            certificate = pure_parent_certificate(ladder, parent_distance, daughter)
            assert certificate['admission_satisfied'], certificate
            trials.append(dict(parent_lane=lane, daughter_lane=child_lane,
                               parent_distance_mm=parent_distance,
                               daughter_distances_mm=daughter, certificate=certificate))
        assert trials[0]['parent_lane'] != trials[1]['parent_lane']
        anomaly_events = [e['event_id'] for e in lab.events if e['anomaly']]
        assert len(anomaly_events) == int(level == 'L4')
        return dict(trials=trials, anomaly_events=len(anomaly_events),
                    requests=lab._calls, replay_fixed=True, fresh_image_recovers=True, passed=True)


def heldout_prediction(lab, answer):
    """Partial redigest of an unused parent band on a fresh independent lane."""
    L = answer['total_length_bp']
    a, b = answer['sites_a_bp'], answer['sites_b_bp']
    ladder_event = next(e for e in lab.events if e['source'] == 'ladder')
    lookup = {r['reading_id']: r for r in lab._displayed}
    distances = [lookup[i]['value'] for i in ladder_event['reading_ids'][::2]]
    slope, intercept = np.polyfit(np.log10(np.array(LADDER_BP) / 100), distances, 1)
    distance = lambda size: float(intercept + slope * math.log10(size / 100))
    used = [(lab.lanes[str(r['arguments']['lane'])]['recipe']['enzymes'],
             r['arguments']['distance_mm']) for r in lab.transcript
            if r.get('type') == 'tool_call' and r.get('name') == 'select_band']
    choices = []
    for enzyme, other in (('A', 'B'), ('B', 'A')):
        fs = circular_digest(L, a, b, enzyme)
        for group in resolved_groups(fs, distance):
            center = sum(distance(g)*m for g, m in group) / sum(m for g, m in group)
            if any(e == enzyme and abs(d - center) < .25 for e, d in used):
                continue
            lengths = {g for g, m in group}
            parents = [Fragment(f.length, f.sites_a, f.sites_b, .8*f.mass_ng)
                       for f in fs if round(f.length, 8) in lengths]
            children = partial_redigest(parents, other)
            # Prefer a genuinely informative unused condition with several peaks.
            predicted = [(distance(g), m) for g, m in resolved_spectrum(children, distance)]
            choices.append((len(predicted), enzyme, other, center, predicted))
    assert choices, 'no unused parent condition'
    _, enzyme, other, center, predicted = max(choices)
    lane = prepare(lab, enzyme)
    image(lab, lane)
    call(lab, 'select_band', lane=lane, distance_mm=center)
    tube = call(lab, 'recover_band')['tube']
    call(lab, 'add_enzyme', tube=tube, enzyme=other)
    call(lab, 'partial_digest', tube=tube)
    observed = image(lab, load(lab, tube))
    actual = list(zip(observed[::2], observed[1::2]))
    assert len(actual) == len(predicted), (actual, predicted)
    errors = [(abs(x-u), abs(y-v)) for (x, y), (u, v) in zip(actual, predicted)]
    # Calibration LS from six 0.1-mm ladder points plus integer-unit length
    # reconstruction and one new 0.1-mm observation. This developer envelope
    # is separate from final map accuracy and is identical for L3 and L4.
    assert all(d <= .15 and m <= .1 for d, m in errors), errors
    return dict(enzyme=enzyme, other=other, parent_distance_mm=center,
                kind='partial-redigest-unused-parent-fresh-aliquot',
                predicted=predicted, observed=actual, errors=errors,
                distance_envelope_mm=.15, mass_envelope_ng=.1,
                maximum_distance_error_mm=max(d for d, m in errors),
                maximum_mass_error_ng=max(m for d, m in errors), passed=True)


def reference_trial(seed, level, visual, alternative):
    with tempfile.TemporaryDirectory() as tmp:
        lab = (api.create_visual_lab if visual else api.create_lab)(seed=seed, difficulty=level, output_dir=tmp)
        answer = api.reference_solve(lab, alternative=alternative, submit=False)
        assert not lab.predictions, 'reference unexpectedly required a prediction'
        heldout = heldout_prediction(lab, answer)
        call(lab, 'submit', **answer)
        result = api.evaluate_episode(lab, answer)
        assert result['passed'], result['reason']
        return dict(heldout=heldout, scientific_result_correct=True, complete_task_success=True,
                    requests=lab._calls, no_prediction=True,
                    anomaly_count=sum(e['anomaly'] for e in lab.events), passed=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--design-seeds', type=int, default=1000)
    p.add_argument('--seeds', type=int, nargs='+', default=[0, 1, 2, 3, 7, 11, 16, 23, 61])
    p.add_argument('--alternative', action='store_true')
    args = p.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    manifest = {path.relative_to(ROOT).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
                for path in (ROOT/'src/phybench/tasks/restriction_map_identification').rglob('*.py')}
    (args.output/'command.json').write_text(json.dumps(dict(argv=sys.argv, cwd=str(Path.cwd()),
        interpreter=sys.executable, source_manifest=manifest), indent=2)+'\n', encoding='utf8')
    design, rows = [], []
    for seed in range(args.design_seeds):
        try:
            row = design_row(seed)
        except Exception:
            row = dict(seed=seed, passed=False, traceback=traceback.format_exc())
        design.append(row)
        if seed % 50 == 0:
            (args.output/'design.json').write_text(json.dumps(design, indent=2)+'\n', encoding='utf8')
            print('design', seed, row['passed'], flush=True)
    (args.output/'design.json').write_text(json.dumps(design, indent=2)+'\n', encoding='utf8')
    for seed in args.seeds:
        for level in ('L1', 'L2', 'L3', 'L4'):
            for visual in (False, True):
                for mode in (('reference', 'exclusion') if level in ('L3', 'L4') else ('reference',)):
                    row = dict(seed=seed, difficulty=level, track='visual-display-oracle' if visual else 'numeric', mode=mode)
                    try:
                        row.update(reference_trial(seed, level, visual, args.alternative) if mode == 'reference'
                                   else exclusion_trials(seed, level, visual))
                    except Exception:
                        row.update(passed=False, traceback=traceback.format_exc())
                    rows.append(row)
                    (args.output/'matrix.json').write_text(json.dumps(rows, indent=2)+'\n', encoding='utf8')
                    print(seed, level, row['track'], mode, row['passed'], flush=True)
    failed = sum(not r['passed'] for r in design + rows)
    (args.output/'exit.json').write_text(json.dumps(dict(exit_code=int(bool(failed)),
        design_rows=len(design), matrix_rows=len(rows), failed=failed))+'\n', encoding='utf8')
    return int(bool(failed))


if __name__ == '__main__':
    raise SystemExit(main())
