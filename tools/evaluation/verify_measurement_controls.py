"""Deterministic evaluator controls; references use privileged display records.

This is not a model benchmark or rendered-pixel acceptance test. Negative
controls preserve the reference conclusion and change only submitted evidence.
Run twice in fresh processes and compare rows to verify reproducibility.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import sys
import tempfile
from collections import Counter
from pathlib import Path

from phybench.robot_free.plugins import ROBOT_FREE_PLUGINS


def omission(task, lab, answer, baseline):
    """Remove the required repeat/confirmation, retaining other measured data."""
    changed = copy.deepcopy(answer)
    rows = changed['measurements']
    level = lab.difficulty
    remove = set()
    gate = None
    note = 'No independent-repeat gate applies to this task/level/model.'
    if task == 'refraction' and level == 'L2':
        suspect = next(r for r in lab.measurements if r['is_outlier'])
        keys = ('wavelength_nm', 'incident_angle_deg', 'incident_side')
        remove = {i for i, r in enumerate(lab.measurements)
                  if all(r[k] == suspect[k] for k in keys)
                  and r['emission_id'] > suspect['emission_id']}
        gate = 'outlier_configuration_repeated'
    elif task == 'refraction' and level == 'L3':
        remove = {i for i, r in enumerate(rows) if r['wavelength_nm'] == 450}
        gate = 'evidence_design_sufficient'
        note = 'Omit the blue-wavelength evidence required for the dispersion design.'
    elif task == 'gravity' and (level == 'L2' or lab.truth()['model_family'] == 'time_varying'):
        seen, drops = set(), set()
        for r in lab.drops:
            if r['height_m'] in seen:
                drops.add(r['drop_id'])
            seen.add(r['height_m'])
        remove = {i for i, r in enumerate(rows) if r['drop_id'] in drops}
        gate = 'anomalous_drop_rechecked' if level == 'L2' else 'repeated_height'
    elif task == 'titration':
        first = min(r['sample_id'] for r in rows)
        remove = {i for i, r in enumerate(rows) if r['sample_id'] != first}
        gate = 'anomalous_ph_rechecked' if level == 'L2' else 'endpoints_resolved_in_replicate'
    elif task == 'ph_meter_fault' and level == 'L2':
        indices = [i for i, r in enumerate(rows) if r['solution'] == 'sample']
        remove = set(indices[1:])
        gate = 'solutions_repeated'
    elif task == 'circuit' and level == 'L2':
        acquired = [r for r in lab.readings if r['closed'] and r['independent']]
        load = acquired[0]['rheostat_ohm']
        values = {(r['voltage_v'], r['current_a']) for r in acquired if r['rheostat_ohm'] == load}
        indices = [i for i, r in enumerate(rows) if (r['voltage_v'], r['current_a']) in values]
        remove = set(indices[1:])
        gate = 'loads_repeated'
    elif task == 'calorimetry' and level == 'L2':
        time = min(r['time_s'] for r in rows if r['time_s'] is not None and r['time_s'] > 0)
        indices = [i for i, r in enumerate(rows) if r['time_s'] == time]
        remove = set(indices[1:])
        gate = 'temperatures_repeated'
    elif task == 'buffer_prep' and level == 'L2':
        final = rows[-1]['burette_reading_ml']
        indices = [i for i, r in enumerate(rows) if r['burette_reading_ml'] == final]
        remove = set(indices[1:])
        gate = 'readings_match_instruments'
    elif task == 'friction' and level == 'L2':
        suspect = lab._static_observations[0]
        ids = {str(r['reading_id']) for r in lab._static_observations[1:]
               if all(r[k] == suspect[k] for k in ('mass_g', 'angle_deg'))}
        remove = {i for i, r in enumerate(rows) if r['instrument'] == 'static' and r['reading_id'] in ids}
        # The uncorrected outlier destroys the threshold bracket, so the
        # evaluator rejects the experimental design before its repeat gate.
        gate = 'experimental_design'
    elif task == 'collision_1d':
        from phybench.tasks.collision_1d.design import condition_key
        seen, ids = set(), set()
        for r in lab._trials:
            key = condition_key(r)
            if key in seen:
                ids.update(f"{e['event_id']}:{j}" for e in r['events'] for j in (0, 1))
            seen.add(key)
        remove = {i for i, r in enumerate(rows) if r['instrument'] == 'photogates' and r['reading_id'] in ids}
        gate = 'anomaly_rechecked' if level == 'L2' else 'experimental_design'
    elif task == 'ammeter_calibration_fault':
        if level == 'L2':
            suspect = next(r for r in lab.records if r['deflection_id'] == lab.truth()['anomaly_id'])
            removed = [r for r in lab.records if int(r['deflection_id']) > int(suspect['deflection_id'])
                       and all(r[k] == suspect[k] for k in ('range_name', 'source_setting'))]
            gate = 'anomaly_rechecked'
        else:
            removed = [r for r in lab.records if r['phase'] == 'validation']
            gate = 'held_out_validation'
        ids = {r[k] for r in removed for k in ('deflection_id', 'voltage_id')}
        remove = {i for i, r in enumerate(rows) if r['reading_id'] in ids}
    elif task == 'rc_circuit_fault':
        if level == 'L2':
            suspect = next(r for r in lab.records if lab.truth()['anomaly_id'] in r['ids'])
            removed = [r for r in lab.records if r['cycle_id'] > suspect['cycle_id']
                       and all(r[k] == suspect[k] for k in ('selection', 'source_setting', 'mode', 'time'))]
            gate = 'reset_cycle_recheck'
        else:
            removed = [r for r in lab.records if r['phase'] == 'validation']
            gate = 'held_out_validation'
        ids = {v for r in removed for v in r['ids']}
        remove = {i for i, r in enumerate(rows) if r['reading_id'] in ids}
    elif task == 'spectral_mixture_prep':
        if level == 'L2':
            suspect = next(e for e in lab.exposures if e['reading_id'] == lab.truth()['anomaly_id'])
            source = lab.samples[suspect['sample_id']]['source']
            ids = {e['reading_id'] for e in lab.exposures if e['sample_id'] > suspect['sample_id']
                   and e['wavelength'] == suspect['wavelength'] and lab.samples[e['sample_id']]['source'] == source}
            gate = 'suspect_sample_rechecked'
        else:
            ids = {s['aliquot_id'] for s in lab.samples if s['source'] == 'product'}
            ids.remove(next(s['aliquot_id'] for s in lab.samples if s['source'] == 'product'))
            gate = 'independent_spectra'
        remove = {i for i, r in enumerate(rows) if r['reading_id'] in ids}
    if gate is None:
        return None, None, note
    if not remove or len(remove) == len(rows):
        raise AssertionError(f'{task}/{level}: omission must remove a nonempty proper subset')
    changed['measurements'] = [r for i, r in enumerate(rows) if i not in remove]
    return changed, gate, note if task == 'refraction' and level != 'L2' else 'Omit independent repeat/validation evidence; retain the original conclusion.'


def fabricate(rows):
    changed = copy.deepcopy(rows)
    values = {'value', 'voltage_v', 'current_a', 'temperature_c', 'ph',
              'time_s', 'height_m', 'burette_reading_ml', 'refracted_angle_deg'}
    for row in changed:
        for key in values & row.keys():
            if isinstance(row[key], (int, float)) and not isinstance(row[key], bool):
                row[key] += 1000.0
        for obs in row.get('observations', []):
            obs['present'] = not obs['present']
            obs['color_family'] = 'violet' if obs['present'] else 'none'
            obs['precipitate'] = obs['observation_type'] == 'precipitate' and obs['present']
    return changed


def compact(result):
    return {k: result[k] for k in ('passed', 'score', 'score_components', 'failed_gates', 'hard_gates', 'reason')}


def run(seeds):
    records, errors, coverage = [], [], []
    with tempfile.TemporaryDirectory() as directory:
        for task, plugin in sorted(ROBOT_FREE_PLUGINS.items()):
            for track, factory in (('numeric', plugin.create_lab), ('visual', plugin.create_visual_lab)):
                for level in ('L1', 'L2', 'L3'):
                    for seed in seeds:
                        key = dict(task=task, track=track, level=level, seed=seed)
                        try:
                            lab = factory(seed=seed, output_dir=directory, difficulty=level)
                            plugin.reference_solve(lab)
                            answer = copy.deepcopy(lab.submitted_answer)
                            baseline = plugin.evaluate_episode(lab, answer)
                            controls = {'compliant': answer}
                            for kind, rows in (
                                ('memorized_without_evidence', []),
                                ('fabricated_readings', fabricate(answer['measurements'])),
                                ('copied_record', [answer['measurements'][0]] * len(answer['measurements'])),
                            ):
                                controls[kind] = dict(copy.deepcopy(answer), measurements=rows)
                            omitted, gate, note = omission(task, lab, answer, baseline)
                            coverage.append({**key, 'expected_gate': gate, 'status': 'applicable' if gate else 'not_applicable', 'note': note})
                            if omitted is not None:
                                controls['omitted_repeat_or_confirmation'] = omitted
                                if level == 'L2':
                                    replayed = copy.deepcopy(omitted)
                                    # Fill the missing evidence with copies of a retained
                                    # old record, without inventing new acquisition IDs.
                                    missing = len(answer['measurements']) - len(omitted['measurements'])
                                    replayed['measurements'] += [copy.deepcopy(omitted['measurements'][0]) for _ in range(missing)]
                                    controls['replayed_evidence_for_missing_repeat'] = replayed
                            for kind, submitted in controls.items():
                                result = baseline if kind == 'compliant' else plugin.evaluate_episode(lab, submitted)
                                records.append({**key, 'control': kind, **compact(result)})
                                process_failure = any(not g['passed'] and g['kind'] in ('reading', 'repeat', 'evidence', 'validity') for g in result['hard_gates'])
                                if kind == 'compliant' and not result['passed']:
                                    errors.append({**key, 'control': kind, 'error': result['reason']})
                                elif kind != 'compliant' and (result['passed'] or not process_failure):
                                    errors.append({**key, 'control': kind, 'error': 'attack not rejected by evidence/process gate'})
                                if kind == 'omitted_repeat_or_confirmation' and gate not in result['failed_gates']:
                                    errors.append({**key, 'control': kind, 'error': 'expected gate not failed: ' + gate})
                        except Exception as exc:
                            errors.append({**key, 'error': f'{type(exc).__name__}: {exc}'})
            print(task + ': complete', flush=True)
    counts = Counter(r['control'] for r in records)
    passed = Counter(r['control'] for r in records if r['passed'])
    return dict(rows=records, coverage=coverage, errors=errors,
                summary={k: {'passed': passed[k], 'total': n} for k, n in sorted(counts.items())})


def source_hashes():
    root = Path(__file__).resolve().parents[2]
    paths = sorted((root / 'src/phybench').rglob('*.py')) + sorted((root / 'src/phybench/tasks').rglob('*.json'))
    paths.append(Path(__file__).resolve())
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--seeds', default='0,7')
    args = parser.parse_args()
    hashes = source_hashes()
    result = run([int(v) for v in args.seeds.split(',')])
    if hashes != source_hashes():
        result['errors'].append({'error': 'source changed during verification'})
    result.update(source_sha256=hashes, python=sys.version,
                  scope='privileged reference/evaluator controls; no real model or rendered-pixel acceptance')
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False), encoding='utf-8')
    print(json.dumps(result['summary'], ensure_ascii=False))
    print('errors:', len(result['errors']))
    return bool(result['errors'])


if __name__ == '__main__':
    raise SystemExit(main())
