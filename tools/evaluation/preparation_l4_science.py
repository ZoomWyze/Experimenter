"""L4 design checks acquired through real tools, with no hidden values in fits.

These are developer experiments, not candidate acquisition requirements. Raw
quantized displays, including the outlier, are retained for review. The separate
reference matrix checks actual product preparation within the same 200-call cap.
"""
from pathlib import Path
import numpy as np
from scipy.optimize import least_squares, linprog


class Acquisition:
    def __init__(self, task, seed, output_dir):
        from importlib import import_module
        self.api = import_module('phybench.tasks.'+task+'.robot_free')
        self.lab = self.api.create_lab(seed=seed, difficulty='L4', output_dir=Path(output_dir))
        self.groups = []

    def call(self, name, **args):
        result = getattr(self.lab, name)(**args)
        if not result['success']:
            raise RuntimeError((name, result))
        return result['observation']

    def repeat(self, label, measure, tolerance):
        rows = [measure(), measure()]
        if np.max(np.abs(np.asarray(rows[0])-rows[1])) > tolerance:
            rows.append(measure())
        self.groups.append({'condition': label, 'independent_displays': np.asarray(rows).tolist()})
        return np.median(rows, axis=0)


def protein_science(seed, output_dir, minimax):
    acq = Acquisition('protein_working_solution_prep', seed, output_dir)
    masses = []
    for setting in (100., 500.):
        def water():
            rows = acq.call('dispense_water_check', volume_ul=setting)['readings']
            return rows[-1]['value']
        masses.append(acq.repeat({'water_setting_ul': setting}, water, .11))
    gain = (masses[1]-masses[0])/400
    offset = masses[0]-100*gain
    delivered = lambda v: gain*v+offset if v else 0.

    def assay(source, setting):
        tid = acq.call('take_aliquot', source=source, volume_ul=float(setting))['tube_id']
        acq.call('add_buffer', tube_id=tid, volume_ul=float(1000-delivered(setting)))
        acq.call('add_dye', tube_id=tid)
        acq.call('incubate', tube_id=tid, minutes=10.)
        return acq.call('measure_absorbance', tube_id=tid)['readings'][-1]['value']

    refs = np.array([0., delivered(100)/1000, delivered(300)/1000])
    standards = [assay('reference', 0)]
    for setting in (100., 300.):
        standards.append(acq.repeat({'reference_setting_ul': setting}, lambda: assay('reference', setting), .00011))
    fractions = np.array([.06, .15, .28, .35])
    values = []
    for f in fractions:
        setting = float((1000*f-offset)/gain)
        values.append(acq.repeat({'stock_fraction': float(f)}, lambda: assay('stock', setting), .00011))
    # The raw repeats above establish reproducibility despite a sparse outlier.
    # Fit only robust, display-derived estimates, never the model's parameters.
    design = np.r_[np.c_[np.ones(3), refs, np.zeros(3)],
                   np.c_[np.ones(4), np.zeros(4), fractions]]
    baseline = minimax(design, np.r_[standards, values])
    def predict(p, fs):
        return p[0]+p[2]*fs/(1+p[3]*fs)
    def residual(p):
        return np.r_[p[0]+p[1]*refs-standards, predict(p, fractions)-values]
    fit = least_squares(residual, [.025, .8, 1.6, 2.5],
                        bounds=([0., .01, .01, 0.], [.1, 2., 10., 10.]),
                        xtol=1e-13, ftol=1e-13, gtol=1e-13)
    held = np.array([.09, .22, .32])
    observed = np.array([assay('stock', float((1000*f-offset)/gain)) for f in held])
    predicted = predict(fit.x, held)
    error = float(np.max(np.abs(predicted-observed)))
    # Keep the conservative baseline-exclusion envelope separate from the
    # corrected-law check. L3/L4 predictions use the same .0001 AU criterion;
    # the earlier .0007 corrected gate was unused slack, not a necessity.
    baseline_tolerance = .0007
    corrected_tolerance = .0001
    bad = {(r[1], r[2]) for r in acq.lab._fault.records if r[-1]}
    return {'task': acq.lab.task_id, 'level': 'L4', 'seed': seed,
        'acquisition': 'actual-public-tools-quantized-disturbed-displays',
        'baseline_best_max_residual_au': baseline, 'baseline_tolerance_au': baseline_tolerance,
        'corrected_heldout_max_error_au': error, 'corrected_tolerance_au': corrected_tolerance,
        'baseline_rejected': baseline > baseline_tolerance, 'corrected_passed': error <= corrected_tolerance,
        'fit_parameters': fit.x.tolist(), 'display_derived_gain_offset': [gain, offset],
        'groups': acq.groups, 'heldout_fractions': held.tolist(),
        'heldout_observed_au': observed.tolist(), 'heldout_predicted_au': predicted.tolist(),
        'outlier_specimens_exposed': len(bad), 'requests': acq.lab._calls,
        'budget_compliant': acq.lab._calls <= 200,
        'raw_readings': acq.lab.reference_readings()}


def spectral_science(seed, output_dir):
    acq = Acquisition('spectral_mixture_prep', seed, output_dir)
    waves = (450, 550, 650)

    def assay(source, requested=2., dilute=True):
        observation = acq.call('take_aliquot', source=source, volume_ml=requested)
        sid = observation['sample_id']
        aliquot = observation['readings'][-1]['value']
        if dilute:
            acq.call('fill_sample', sample_id=sid)
        volume = acq.call('mix_sample', sample_id=sid)['readings'][-1]['value']
        values = [acq.call('measure_absorbance', sample_id=sid, wavelength_nm=w)['readings'][-1]['value'] for w in waves]
        return np.r_[values, aliquot/volume]

    blank = assay('blank', dilute=False)[:3]
    response = np.column_stack([assay(source, dilute=False)[:3]-blank
                                for source in ('standard_a', 'standard_b')])/.5
    failures, held_errors, details = [], [], []
    for bottle, source in enumerate(('stock_a', 'stock_b')):
        data, fractions = [], []
        for volume in (2., 3.):
            row = acq.repeat({'source': source, 'requested_ml': volume},
                             lambda: assay(source, volume), .0011)
            data.append(row[:3]); fractions.append(row[3])
        data, fractions = np.array(data), np.array(fractions)
        # All pure-stock refits consistent with certified calibration are
        # covered, with independently relaxed response and blank intervals.
        x = np.outer(fractions, response[:, bottle]).ravel()
        uncertainty = np.repeat(fractions, 3)*.002
        y = (data-blank).ravel()
        fit = linprog([0., 1.], A_ub=np.r_[
            np.c_[x-uncertainty, -np.ones(len(x))],
            np.c_[-x-uncertainty, -np.ones(len(x))]],
            b_ub=np.r_[y+.0005, -y+.0005], bounds=[(0., None), (0., None)], method='highs')
        if not fit.success:
            raise RuntimeError(fit.message)
        failures.append(float(fit.x[-1]))
        composition = np.linalg.lstsq(np.tile(response, (len(fractions), 1))*np.repeat(fractions, 3)[:, None], y, rcond=None)[0]
        held_rows = []
        for requested in (2.5, 4.):
            held = assay(source, requested)
            predicted = blank+response@composition*held[3]
            held_errors.append(float(np.max(np.abs(predicted-held[:3]))))
            held_rows.append({'fraction': float(held[3]), 'observed_au': held[:3].tolist(), 'predicted_au': predicted.tolist()})
        details.append({'source': source, 'fitted_composition_mm': composition.tolist(), 'heldout': held_rows})
    return {'task': acq.lab.task_id, 'level': 'L4', 'seed': seed,
        'acquisition': 'actual-public-tools-quantized-disturbed-displays',
        'baseline_best_max_residual_au': min(failures), 'per_bottle_baseline_residual_au': failures,
        'baseline_tolerance_au': .0005, 'corrected_heldout_max_error_au': max(held_errors),
        'corrected_tolerance_au': .002, 'baseline_rejected': min(failures) > .0005,
        'corrected_passed': max(held_errors) <= .002,
        'groups': acq.groups, 'heldout': details,
        'outlier_specimens_exposed': sum(bad for _, bad in acq.lab._model._display_cache.values()),
        'requests': acq.lab._calls, 'samples_used': len(acq.lab.samples),
        'budget_compliant': acq.lab._calls <= 200,
        'raw_readings': acq.lab.reference_readings()}
