"""Calibration identification and independent verification using acquired displays."""
import itertools
import numpy as np
from phybench.core.outcomes import check
from .model import STANDARDS
from phybench.robot_free.evidence_receipts import received


def verify(lab, answer):
    rows = [r for r in lab.measurements if received(lab, r['index'])]
    slope, offset = answer.get('slope'), answer.get('offset_ph')
    try:
        slope, offset = float(slope), float(offset)
    except (ValueError, TypeError):
        return [check('calibration_evidence', False)]
    standards = [r for r in rows if r['solution'] in STANDARDS]
    fit_slope, fit_offset = slope, offset
    span = max((STANDARDS[r['solution']] for r in standards), default=0.) - min(
        (STANDARDS[r['solution']] for r in standards), default=0.)
    if span >= 3:
        matrix = np.array([[STANDARDS[r['solution']]-7., 1.] for r in standards])
        fit_slope, fit_offset = np.linalg.lstsq(matrix, np.array([r['ph_display']-7. for r in standards]), rcond=None)[0]
    # Fit acquired displays before comparing a rounded parameter report. Parameter
    # reporting tolerances are not extra per-reading residual constraints.
    report_supported = (span >= 3 and fit_slope > 0
                        and abs(offset-fit_offset) <= .05 + .03
                        and abs(slope-fit_slope) <= .03 + .06/span)
    good = [r for r in standards if report_supported and abs(r['ph_display'] - (
        7 + fit_slope * (STANDARDS[r['solution']] - 7) + fit_offset)) <= .05]
    pairs = [(a, b) for a, b in itertools.combinations(good, 2)
             if abs(STANDARDS[a['solution']] - STANDARDS[b['solution']]) >= 3]
    independent = any(any(r['index'] not in (a['index'], b['index']) for r in good) for a, b in pairs)
    sample = [r for r in rows if r['solution'] == 'sample']
    predicted = 7 + fit_slope * (float(answer.get('corrected_sample_ph', 0)) - 7) + fit_offset
    agreeing = [r for r in sample if report_supported and abs(r['ph_display'] - predicted) <= .10 * abs(fit_slope) + .03]
    supported = any(abs(a['ph_display'] - b['ph_display']) <= .04
                    for a, b in itertools.combinations(agreeing, 2))
    from .robot_free import classify_fault
    label_supported = bool(pairs) and independent and answer.get('fault_type') == classify_fault(fit_offset, fit_slope)
    return [check('calibration_identified', bool(pairs), 'distinct certified pH values span at least 3 pH; residual ≤0.05'),
            check('independent_calibration_validation', independent, 'another fresh standard acquisition agrees with the calibration'),
            check('sample_correction_supported', supported, 'two independent concordant sample displays support the submitted correction'),
            check('fault_label_supported', label_supported, 'acquired fitted calibration classifies offset above 0.05 pH and gain deviation above 0.03')] + challenge_checks(lab)

from .prediction_contract import PREDICTION_GUIDE


from phybench.core.prospective import event, validate_fields, verify_prediction

def validate_prediction(p):
    validate_fields(p,'ph',('solution',))
    if p['conditions']['solution'] not in STANDARDS:
        raise ValueError('prospective calibration validation uses a certified buffer')

def events(lab):
    return [event(r['reading_id'],r['reading_id'],r['sequence'],'ph',dict(solution=r['solution']),r['ph_display'],.05)
            for r in lab.measurements if received(lab,r['index'])]

def challenge_checks(lab):
    checks=[verify_prediction(lab,events(lab),lambda basis,new,c:
        len({e['conditions']['solution'] for e in basis if e['conditions']['solution'] in STANDARDS})>=2
        and all(e['conditions']['solution'] not in {b['conditions']['solution'] for b in basis} for e in new))]
    rows=[r for r in lab.measurements if received(lab,r['index'])]
    sample=[r for r in rows if r['solution']=='sample']
    transient = lab._model._anomaly_solution == 'sample'
    normal=[r for r in sample if not (transient and r['repeat']==0)]
    checks.append(check('independent_sample_corroboration',any(abs(a['ph_display']-b['ph_display'])<=.04
                         for i,a in enumerate(normal) for b in normal[i+1:]),'two independent consistent sample readings'))
    if transient:
        checks.append(check('sample_transient_retained',any(r['repeat']==0 for r in sample)
            and any(abs(r['ph_display']-n['ph_display'])>.10 for r in sample if r['repeat']==0 for n in normal),
            'original sample transient and normal repetitions were acquired'))
    if lab._model.slope != 1.0:
        groups = {solution: [r['ph_display']-value for r in rows if r['solution']==solution]
                  for solution, value in STANDARDS.items()}
        stable = [s for s, g in groups.items() if len(g)>=2 and max(g)-min(g)<=.06]
        persistent = any(abs(STANDARDS[a]-STANDARDS[b])>=3
                         and abs(float(np.mean(groups[a]))-float(np.mean(groups[b])))>.20
                         for a, b in itertools.combinations(stable, 2))
        checks.append(check('persistent_gain_shift',persistent,
                            'two repeatable certified values spanning >=3 pH have mean offsets differing by >0.20 pH'))
    return checks
