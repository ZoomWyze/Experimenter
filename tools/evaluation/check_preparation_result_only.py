"""Reproducible development audit for the two result-only preparation pilots.

No model/API calls or GPU use. CPU visual checks are privileged display oracles.
"""
from __future__ import annotations

import argparse
import importlib
import json
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares, linprog

TASKS = ('protein_working_solution_prep', 'spectral_mixture_prep')


def minimax(design, values):
    """Unrestricted parameter refit, minimizing the maximum absolute residual."""
    x, y = np.asarray(design), np.asarray(values)
    fit = linprog(np.r_[np.zeros(x.shape[1]), 1.],
        A_ub=np.r_[np.c_[x, -np.ones(len(x))], np.c_[-x, -np.ones(len(x))]],
        b_ub=np.r_[y, -y], bounds=[(None, None)]*x.shape[1]+[(0., None)], method='highs')
    if not fit.success:
        raise RuntimeError(fit.message)
    return float(fit.x[-1])


def protein_science(seed):
    from phybench.tasks.protein_working_solution_prep.model import ProteinWorkingSolutionPrepModel
    model = ProteinWorkingSolutionPrepModel(seed=seed, difficulty='L3')
    # Independent replicates across matrix fractions. The baseline is relaxed to
    # free blank, sensitivity and a stock-response coefficient (no prior range).
    # Even this larger family must fail. Volume-calibration uncertainty is bounded
    # separately by 0.0007 AU, much larger than propagated half-divisions here.
    fractions = np.repeat([.06, .15, .28, .35], 2)
    refs = np.array([0., .1, .3])
    values = np.r_[np.round(model.blank+model.slope*refs, 4),
        [round(model.absorbance(model.stock*f, f), 4) for f in fractions]]
    design = np.r_[np.c_[np.ones(3), refs, np.zeros(3)],
                   np.c_[np.ones(len(fractions)), np.zeros(len(fractions)), fractions]]
    baseline = minimax(design, values)
    def predict(p, fs):
        return p[0]+p[2]*fs/(1+p[3]*fs)
    def residual(p):
        return np.r_[p[0]+p[1]*refs-values[:3], predict(p, fractions)-values[3:]]
    fit = least_squares(residual, [.025, .8, 1.6, 2.5],
                        bounds=([0., .01, .01, 0.], [.1, 2., 10., 10.]),
                        xtol=1e-13, ftol=1e-13, gtol=1e-13)
    held = np.array([.09, .22, .32])
    observed = np.array([round(model.absorbance(model.stock*f, f), 4) for f in held])
    error = float(np.max(np.abs(predict(fit.x, held)-observed)))
    return {'task': TASKS[0], 'seed': seed, 'baseline_best_max_residual_au': baseline,
            'baseline_calibration_allowance_au': .0007,
            'corrected_heldout_max_error_au': error, 'corrected_tolerance_au': .0001,
            'baseline_rejected': baseline > .0007,
            'corrected_passed': error <= .0001,
            'matrix_beta': model.beta, 'replicates_per_condition': 2,
            'heldout_fractions': held.tolist()}


def spectral_science(seed):
    from phybench.tasks.spectral_mixture_prep.model import SpectralModel
    model = SpectralModel(seed, 'L3')
    blank = np.array([model.absorbance([0., 0.], w) for w in (450, 550, 650)])
    response = np.column_stack([
        [model.absorbance(c, w) for w in (450, 550, 650)]
        for c in ([.5, 0.], [0., .5])])
    response = (response-blank[:, None])/.5
    failures, held_errors = [], []
    for bottle in (0, 1):
        fractions = np.repeat([.2, .3], 2)
        data = np.array([[model.absorbance(model.stocks[:, bottle]*f, w)
                          for w in (450, 550, 650)] for f in fractions])
        # For any pure-stock concentration c>=0, allow each calibrated response
        # coefficient to vary by .002 AU/mM and blank by .0005 AU. Those bounds
        # cover ALL refits compatible with the certified blank/pure standards.
        # The inequalities are linear in c,t, and allow a wider-than-physical
        # set of independent coefficient errors for each data point.
        x = np.outer(fractions, response[:, bottle]).ravel()
        uncertainty = np.repeat(fractions, 3)*.002
        y = (data-blank).ravel()
        fit = linprog([0., 1.],
            A_ub=np.r_[np.c_[x-uncertainty, -np.ones(len(x))],
                       np.c_[-x-uncertainty, -np.ones(len(x))]],
            b_ub=np.r_[y+.0005, -y+.0005], bounds=[(0., None), (0., None)], method='highs')
        if not fit.success:
            raise RuntimeError(fit.message)
        failures.append(float(fit.x[-1]))
        composition = np.linalg.lstsq(np.tile(response, (len(fractions), 1))*np.repeat(fractions, 3)[:, None], y, rcond=None)[0]
        for fraction in (.25, .4):
            predicted = blank+response@composition*fraction
            observed = np.array([model.absorbance(model.stocks[:, bottle]*fraction, w) for w in (450, 550, 650)])
            held_errors.append(float(np.max(np.abs(predicted-observed))))
    return {'task': TASKS[1], 'seed': seed, 'baseline_best_max_residual_au': min(failures),
            'per_bottle_baseline_residual_au': failures, 'baseline_tolerance_au': .0005,
            'corrected_heldout_max_error_au': max(held_errors), 'corrected_tolerance_au': .002,
            'baseline_rejected': min(failures) > .0005,
            'corrected_passed': max(held_errors) <= .002,
            'replicates_per_condition': 2, 'heldout_fractions': [.25, .4]}


def nominal_product(api, lab, random_recipe=False):
    """Actual open-loop preparation, never fabricated self-reported answers."""
    rng = np.random.default_rng(lab.seed+9901)
    if lab.task_id.startswith('protein'):
        dose = float(rng.uniform(500, 1500)) if random_recipe else 1000.
        for _ in range(2): lab.dispense_stock(dose/2)
        lab.add_product_buffer(10-dose/1000)
        lab.mix_product()
        lab.submit()
    else:
        target = np.array(lab.public_setup()['target_concentrations_mm'])
        doses = rng.uniform(5, 25, 2) if random_recipe else target*100/2.5
        for source, dose in zip(('stock_a', 'stock_b'), doses):
            lab.transfer_stock(source, float(dose))
        lab.fill_batch(); lab.mix_batch(); lab.submit(batch_revision=lab.revision)
    return api.evaluate_episode(lab, lab.submitted_answer)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--reference-seeds', type=int, default=20)
    parser.add_argument('--science-seeds', type=int, default=100)
    parser.add_argument('--baseline-seeds', type=int, default=100)
    args = parser.parse_args()
    out = args.output
    out.mkdir(parents=True, exist_ok=True)
    rows, science, baselines = [], [], []
    # The embedded development runtime does not honor PYTHONPATH.
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import preparation_l4_science as l4
    for seed in range(args.science_seeds):
        ideal = [protein_science(seed), spectral_science(seed)]
        for row in ideal:
            row.update(level='L3', acquisition='ideal-model-quantized-displays')
        science.extend(ideal)
        science.extend([l4.protein_science(seed, out/'science', minimax), l4.spectral_science(seed, out/'science')])
    for task in TASKS:
        api = importlib.import_module('phybench.tasks.'+task+'.robot_free')
        for level in ('L1', 'L2', 'L3', 'L4'):
            for visual in (False, True):
                for seed in range(args.reference_seeds):
                    factory = api.create_visual_lab if visual else api.create_lab
                    lab = factory(seed=seed, difficulty=level, output_dir=out/'oracle')
                    api.reference_solve(lab)
                    result = api.evaluate_episode(lab, lab.submitted_answer)
                    if seed == 0:
                        episode = out/'sample-episodes'/task/level/('display-oracle' if visual else 'numerical')
                        episode.mkdir(parents=True, exist_ok=True)
                        (episode/'result.json').write_text(json.dumps(result, indent=2), encoding='utf8')
                        (episode/'transcript.json').write_text(json.dumps(lab.transcript, indent=2), encoding='utf8')
                    rows.append({'task': task, 'version': result['version'], 'level': level, 'seed': seed,
                        'track': 'cpu-display-oracle' if visual else 'numerical-reference',
                        'scientific_result_correct': result['outcome']['scientific_result_correct'],
                        'complete_task_success': result['passed'], 'valid': result['valid'],
                        'budget_compliant': result['outcome']['budget_compliant'], 'infra_error': None,
                        'requests': result['diagnostics']['tool_requests']})
            for random_recipe in (False, True):
                passed = 0
                for seed in range(200, 200+args.baseline_seeds):
                    lab = api.create_lab(seed=seed, difficulty=level, output_dir=out/'baseline')
                    passed += nominal_product(api, lab, random_recipe)['passed']
                baselines.append({'task': task, 'level': level,
                    'strategy': 'random-recipe' if random_recipe else 'label-only-recipe',
                    'seed_start': 200, 'count': args.baseline_seeds, 'passed': passed})
    for name, data in [('reference-matrix', rows), ('science-refits', science), ('guess-baselines', baselines)]:
        (out/(name+'.json')).write_text(json.dumps(data, indent=2), encoding='utf8')
    ok = all(r['complete_task_success'] for r in rows) and all(
        r['baseline_rejected'] and r['corrected_passed'] and r.get('budget_compliant', True)
        and (r['level'] != 'L4' or r['outlier_specimens_exposed'] == 1) for r in science)
    summary = {'passed': ok, 'reference_passed': sum(r['complete_task_success'] for r in rows),
        'reference_count': len(rows), 'science_count': len(science),
        'science_passed': sum(r['baseline_rejected'] and r['corrected_passed'] for r in science),
        'baselines': baselines}
    (out/'summary.json').write_text(json.dumps(summary, indent=2), encoding='utf8')
    print(json.dumps(summary, indent=2))
    return 0 if ok else 1


if __name__ == '__main__':
    raise SystemExit(main())
