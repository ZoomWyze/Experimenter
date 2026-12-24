"""Create developer-only SVF reports for three registered representative tasks."""
from __future__ import annotations

import argparse
import hashlib
import json
import tempfile
from pathlib import Path

import numpy as np
from scipy.optimize import brentq

from phybench.tasks import get_task
from tools.evaluation.formal_tasks import formal_task_ids
from tools.evaluation.scientific_validation.methods import (
    baseline_compare, finite_difference_jacobian, parameter_recovery,
    propagate_uncertainty,
)

ROOT = Path(__file__).resolve().parents[3]
PILOTS = ('cantilever_elasticity_identification', 'opamp_distortion_diagnosis', 'buffer_prep')
SEEDS = (17, 31)
LEVELS = ('L3', 'L4')


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _provenance(task_id):
    task_root = ROOT / 'src' / 'phybench' / 'tasks' / task_id
    selected = sorted(path for path in task_root.rglob('*')
                      if path.is_file() and path.suffix in {'.py', '.json'}
                      and '__pycache__' not in path.parts)
    selected.extend([
        Path(__file__),
        Path(__file__).with_name('methods.py'),
        ROOT / 'tools/evaluation/identification_science_audit.py',
        ROOT / 'tools/evaluation/diagnosis_fourth_two_science.py',
        ROOT / 'tools/evaluation/audit_preparation_fifth_pair.py',
    ])
    selected = sorted(set(selected))
    return {path.relative_to(ROOT).as_posix(): _digest(path) for path in selected}


def _cantilever(seed, level, work):
    from phybench.tasks.cantilever_elasticity_identification import robot_free as api
    from phybench.tasks.cantilever_elasticity_identification.model import (
        LOADS_N, LENGTHS_MM, WIDTH_MM, CantileverElasticityIdentificationModel, deflection_mm,
    )
    from tools.evaluation.identification_science_audit import linear_envelope

    model = CantileverElasticityIdentificationModel(seed=seed, difficulty=level)
    conditions = [(length, load) for length in LENGTHS_MM for load in LOADS_N]
    train = [(length, load) for length, load in conditions if load in (0.5, 1.5)]
    held = [(length, 1.0) for length in LENGTHS_MM]
    truth = np.array([deflection_mm(load, length, WIDTH_MM, model.thickness_mm,
                                    model.modulus_gpa, model.clamp_nm_per_rad)
                      for length, load in train])
    resolution = model.public['dial_resolution_mm']
    sigma = np.r_[np.full(len(train), resolution / np.sqrt(12)),
                  model.public['thickness_resolution_mm'] / np.sqrt(12)]

    def corrected(parameters, rows=train):
        modulus, thickness, clamp = parameters
        return np.array([deflection_mm(load, length, WIDTH_MM, thickness, modulus, clamp)
                         for length, load in rows])

    def with_caliper(parameters):
        return np.r_[corrected(parameters), parameters[1]]

    observed = np.r_[truth, model.thickness_mm]
    fit = parameter_recovery(with_caliper, observed, [75., 2.0, 100.],
                              ([60., 1.8, 70.], [90., 2.2, 130.]), sigma=sigma,
                              parameter_scales=[10., .1, 30.])
    recovered = np.asarray(fit['parameters'])
    held_observed = np.array([deflection_mm(load, length, WIDTH_MM, model.thickness_mm,
                                            model.modulus_gpa, model.clamp_nm_per_rad)
                              for length, load in held])
    held_prediction = corrected(recovered, held)
    x = np.array([load * (length / 1000.) ** 3 for length, load in conditions])
    full_observed = np.array([deflection_mm(load, length, WIDTH_MM, model.thickness_mm,
                                            model.modulus_gpa, model.clamp_nm_per_rad)
                              for length, load in conditions])
    baseline_error, baseline_parameters = linear_envelope(x[:, None], full_observed)
    baseline_train = baseline_parameters[0] * np.array([load * (length / 1000.) ** 3 for length, load in train])
    corrected_train = corrected(recovered)
    comparison = baseline_compare(truth, baseline_train, corrected_train,
                                 sigma=resolution / np.sqrt(12),
                                 corrected_held_out=held_prediction,
                                 observed_held_out=held_observed)
    held_jac = finite_difference_jacobian(lambda p: corrected(p, held), recovered,
                                          relative_step=1e-6)
    covariance = np.asarray(fit['linearized_parameter_covariance'])
    propagation = propagate_uncertainty(held_jac, covariance)

    lab = api.create_lab(seed=seed, difficulty=level, output_dir=work)
    api.reference_solve(lab)
    result = api.evaluate_episode(lab, lab.submitted_answer)
    return {
        'task_type': 'identification',
        'baseline_family': 'rigid-support Euler-Bernoulli compliance with one arbitrary shared coefficient',
        'baseline_minimax_error_mm': baseline_error,
        'baseline_best_shared_coefficient': baseline_parameters,
        'display_resolution_mm': resolution,
        'corrected_parameter_recovery': {
            'names': ['young_modulus_gpa', 'thickness_mm', 'clamp_stiffness_nm_per_rad'],
            'fit': fit,
            'truth': [model.modulus_gpa, model.thickness_mm, model.clamp_nm_per_rad],
            'absolute_error': np.abs(recovered - [model.modulus_gpa, model.thickness_mm,
                                                   model.clamp_nm_per_rad]).tolist(),
        },
        'identifiability': fit['identifiability'],
        'uncertainty_propagation': propagation,
        'counterfactual_new_condition': {
            'conditions': [{'length_mm': length, 'load_n': load} for length, load in held],
            'baseline_vs_corrected': comparison,
        },
        'reference_evaluator_passed': bool(result['passed']),
        'limitation': 'Synthetic task-owned physical states and a calibrated thickness observation; local identifiability does not establish global uniqueness.',
    }


def _opamp(seed, level, work):
    from phybench.tasks.opamp_distortion_diagnosis import robot_free as api
    from phybench.tasks.opamp_distortion_diagnosis.model import inverse_gain_coefficients
    from tools.evaluation.diagnosis_fourth_two_science import opamp as baseline_certificate

    lab = api.create_lab(seed=seed, difficulty=level, output_dir=work)
    api.reference_solve(lab)
    result = api.evaluate_episode(lab, lab.submitted_answer)
    certificate = baseline_certificate(lab)
    rows = [row for row in certificate['independent_probe_events'] if not row['anomaly']]
    x = np.array([(row['frequency_hz'] / 10000.) ** 2 for row in rows])
    vin = np.array([row['exact_input'] for row in rows])
    displayed = np.array([row['display'] for row in rows])
    target = (vin / displayed) ** 2
    output_half_width = certificate['normal_quantization_halfwidth']
    sigma = np.maximum(2 * vin**2 * output_half_width / displayed**3, 1e-12)
    baseline_fit = parameter_recovery(lambda p: p[0] + p[1] * x, target,
                                      [target.mean(), 0.0], ([-np.inf, -np.inf], [np.inf, np.inf]),
                                      sigma=sigma)
    corrected_fit = parameter_recovery(lambda p: p[0] + p[1] * x + p[2] * x**2,
                                       target, [target.mean(), 0.0, 0.0],
                                       ([-np.inf] * 3, [np.inf] * 3), sigma=sigma)
    baseline_prediction = baseline_fit['parameters'][0] + baseline_fit['parameters'][1] * x
    corrected_parameters = corrected_fit['parameters']
    corrected_prediction = corrected_parameters[0] + corrected_parameters[1] * x + corrected_parameters[2] * x**2
    coeff = inverse_gain_coefficients(lab._model.initial_parameters)
    held_frequency = np.geomspace(100., 45000., 101)
    held_x = (held_frequency / 10000.) ** 2
    held_target = coeff[0] + coeff[1] * held_x + coeff[2] * held_x**2
    held_prediction = corrected_parameters[0] + corrected_parameters[1] * held_x + corrected_parameters[2] * held_x**2
    held_jac = np.column_stack([np.ones_like(held_x), held_x, held_x**2])
    propagation = propagate_uncertainty(held_jac,
                                        np.asarray(corrected_fit['linearized_parameter_covariance']))
    return {
        'task_type': 'diagnosis',
        'baseline_family': certificate['baseline'],
        'baseline_minimax_error_v': certificate['baseline_minimax_error'],
        'baseline_display_half_width_v': certificate['normal_quantization_halfwidth'],
        'corrected_parameter_recovery': {
            'names': ['inverse_gain_squared_c0', 'inverse_gain_squared_c1', 'inverse_gain_squared_c2'],
            'fit': corrected_fit,
            'truth_from_task_physics': coeff,
            'absolute_error': np.abs(np.asarray(corrected_parameters) - coeff).tolist(),
        },
        'baseline_fit': baseline_fit,
        'identifiability': corrected_fit['identifiability'],
        'uncertainty_propagation': propagation,
        'counterfactual_new_condition': {
            'frequency_domain_hz': [float(held_frequency.min()), float(held_frequency.max())],
            'held_point_count': int(held_frequency.size),
            'baseline_to_corrected': baseline_compare(target, baseline_prediction, corrected_prediction,
                                                       sigma=sigma, corrected_held_out=held_prediction,
                                                       observed_held_out=held_target),
            'baseline_certificate': certificate,
        },
        'reference_evaluator_passed': bool(result['passed']),
        'actual_repair_check_ids': [row['id'] for row in result['outcome']['checks']
                                    if row['id'] == 'actual_healthy_amplifier'],
        'limitation': 'The baseline exclusion certificate is task-specific; the corrected transfer polynomial is checked on a dense in-domain counterfactual grid, not an extrapolation or proof for unbounded frequencies.',
    }


def _buffer(seed, level, work):
    from phybench.tasks.buffer_prep import robot_free as api
    from phybench.tasks.buffer_prep.model import acid_volume
    from tools.evaluation.audit_preparation_fifth_pair import buffer_science

    evidence = buffer_science(api, seed, level, work)
    train = evidence['train']
    held = evidence['held']
    ph = np.array([row['ph'] for row in train])
    volume = np.array([row['volume_ml'] for row in train])
    corrected_start = np.asarray(evidence['corrected_parameters'], dtype=float)
    derivative = (acid_volume(ph + .005, corrected_start[:2], corrected_start[2:]) -
                  acid_volume(ph - .005, corrected_start[:2], corrected_start[2:])) / .01
    sigma_volume = np.maximum(np.abs(derivative) * .01 / np.sqrt(12), .001)

    def corrected(parameters):
        return acid_volume(ph, parameters[:2], parameters[2:])

    corrected_fit = parameter_recovery(corrected, volume,
                                       [.00125, .00125, 4.5, 6.5],
                                       ([1e-6, 1e-6, 0., 0.], [.1, .1, 14., 14.]),
                                       sigma=sigma_volume, parameter_scales=[.001, .001, 1., 1.])
    baseline_fit = parameter_recovery(
        lambda p: acid_volume(ph, [p[0]], [p[1]]), volume,
        [.0025, 4.76], ([1e-7, 0.], [.1, 14.]), sigma=sigma_volume,
        parameter_scales=[.002, 1.])
    parameters = np.asarray(corrected_fit['parameters'])

    def predict_ph(row, fit_parameters):
        return brentq(lambda value: float(acid_volume(value, fit_parameters[:2], fit_parameters[2:]) - row['volume_ml']),
                      0., 13.)

    predicted_held = [predict_ph(row, parameters) for row in held]
    observed_held = [row['ph'] for row in held]
    held_jac = finite_difference_jacobian(
        lambda p: [predict_ph(row, p) for row in held], parameters, relative_step=1e-6)
    covariance = np.asarray(corrected_fit['linearized_parameter_covariance'])
    propagation = propagate_uncertainty(held_jac, covariance)
    baseline_held = [float(brentq(lambda value: float(acid_volume(value, [baseline_fit['parameters'][0]],
                                                                  [baseline_fit['parameters'][1]]) - row['volume_ml']),
                                  0., 13.)) for row in held]

    lab = api.create_lab(seed=seed, difficulty=level, output_dir=work)
    api.reference_solve(lab)
    result = api.evaluate_episode(lab, lab.submitted_answer)
    truth = lab.truth()
    true_components = sorted(zip(truth['acid_moles'], truth['pkas']), key=lambda row: row[1])
    fitted_components = sorted(zip(parameters[:2], parameters[2:]), key=lambda row: row[1])
    return {
        'task_type': 'preparation',
        'baseline_family': evidence['baseline']['scope'],
        'baseline_certificate': evidence['baseline'],
        'corrected_parameter_recovery': {
            'names': ['acid_moles_1', 'acid_moles_2', 'pka_1', 'pka_2'],
            'fit': corrected_fit,
            'true_species_sorted_by_pka': [list(row) for row in true_components],
            'recovered_species_sorted_by_pka': [list(row) for row in fitted_components],
        },
        'baseline_fit': baseline_fit,
        'identifiability': corrected_fit['identifiability'],
        'uncertainty_propagation': propagation,
        'counterfactual_new_condition': {
            'held_out_volumes_ml': [row['volume_ml'] for row in held],
            'baseline_max_abs_error_ph': max(abs(a - row['ph']) for a, row in zip(baseline_held, held)),
            'corrected_max_abs_error_ph': max(abs(a - b) for a, b in zip(predicted_held, observed_held)),
            'corrected_max_abs_error_previous_audit_ph': evidence['corrected_max_ph_error'],
            'held_out_count': len(held),
        },
        'reference_evaluator_passed': bool(result['passed']),
        'actual_product_check_ids': [row['id'] for row in result['outcome']['checks']],
        'limitation': 'The monoprotic-family exclusion uses the task-specific global interval certificate; two-component labels are permutation-equivalent. Product success is separately checked against actual material state.',
    }


ADAPTERS = {
    'cantilever_elasticity_identification': _cantilever,
    'opamp_distortion_diagnosis': _opamp,
    'buffer_prep': _buffer,
}


def run(output: Path, seeds=SEEDS):
    formal = set(formal_task_ids())
    if not set(PILOTS) <= formal:
        raise RuntimeError('Every SVF pilot must belong to the current formal task set')
    output.mkdir(parents=True, exist_ok=False)
    for task_id, adapter in ADAPTERS.items():
        task = get_task(task_id)
        records = []
        for seed in seeds:
            if not 0 <= seed < 1000:
                raise ValueError('SVF uses development seeds only')
            for level in LEVELS:
                with tempfile.TemporaryDirectory(prefix='phybench-svf-') as work:
                    details = adapter(seed, level, work)
                records.append({
                    'task': task_id, 'task_version': task.metadata['version'],
                    'difficulty': level, 'seed': seed, **details,
                })
        report = {
            'schema': 'phybench.scientific-validation.v1',
            'visibility': 'developer-only; contains private model parameters and evaluator precision',
            'task': task_id, 'task_version': task.metadata['version'],
            'formal_task_member': True,
            'source_sha256': _provenance(task_id),
            'methodology': {
                'baseline_compare': 'Best task-appropriate shared-parameter baseline refit, with instrument resolution represented explicitly.',
                'parameter_recovery': 'One shared parameter vector is fit jointly across conditions. Equivalent label permutations are canonicalized only for reporting.',
                'identifiability': 'Scaled local Jacobian/SVD diagnostics. Local rank is not a global uniqueness proof.',
                'uncertainty_propagation': 'First-order covariance propagation with J U J^T, reported as a local approximation.',
                'counterfactual_check': 'Independent in-domain controls or conditions are held out from fitting and compared after fitting.',
            },
            'replicates': records,
            'overall': {
                'reference_evaluators_passed': all(row['reference_evaluator_passed'] for row in records),
                'baseline_exclusion_checked': len(records),
                'corrected_counterfactuals_checked': len(records),
                'seeds': list(seeds), 'levels': list(LEVELS),
            },
        }
        path = output / task_id / 'report.json'
        path.parent.mkdir(parents=True, exist_ok=False)
        path.write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')
        print(path, report['overall'], flush=True)
    invocation = {
        'schema': 'phybench.scientific-validation-run.v1',
        'no_provider_calls': True, 'no_gpu': True,
        'seeds': list(seeds), 'formal_tasks': list(PILOTS),
    }
    (output / 'invocation.json').write_text(json.dumps(invocation, indent=2) + '\n', encoding='utf-8')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--seeds', type=int, nargs='+', default=list(SEEDS))
    args = parser.parse_args(argv)
    run(args.output, tuple(args.seeds))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
