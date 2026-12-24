# Historical gravity <=5.3 helpers; not part of the 6.0 runtime acceptance contract.
"""Evidence support from acquired displays, never hidden trajectory samples.

Separate releases are acquisition-independent, not proof of blind holdout or
of the agent's internal reasoning. No returned truth is used in these fits.
"""
import numpy as np
from phybench.core import outcomes
from phybench.core.prospective import event, validate_fields, verify_prediction

POSITION_RMS_M = .01
ANOMALY_RMS_M = .02
MIN_SPAN_S = .2


def _series(rows, release_height):
    points = {r['time_s']: r['height_m'] for r in rows
              if not r.get('landed') and r['time_s'] > 0}
    times = np.array(sorted(points))
    if len(times) < 3 or times[-1] - times[0] < MIN_SPAN_S - 1e-12:
        return None
    return times, np.array([release_height - points[t] for t in times])


def _resolve_id(lab, identifier):
    """Resolve legacy numeric aliases without weakening public episode IDs.

    Real releases require episode-scoped string IDs. Integer IDs are accepted
    only in synthetic in-process fixtures whose releases have no public IDs.
    """
    if isinstance(identifier, str) and identifier:
        return identifier
    if type(identifier) is int and 0 <= identifier < len(getattr(lab, '_drops', ())):
        row = lab._drops[identifier]
        return identifier if isinstance(row, dict) and 'drop_id' not in row else None
    return None


def _rms(errors):
    with np.errstate(over='ignore', invalid='ignore'):
        return float(np.sqrt(np.mean(errors**2)))


def _displacement(answer, times):
    if answer['gravity_constant']:
        return .5 * answer['g_estimate_m_s2'] * times**2
    with np.errstate(over='ignore', invalid='ignore'):
        return sum(a * times**(k+2) / ((k+1)*(k+2)) for k, a in enumerate(answer['fit_coefficients']))


def _supported(answer, trace):
    t, d = trace
    if not answer['gravity_constant']:
        low, high = answer['fit_time_range_s']
        use = (t >= low) & (t <= high)
        t, d = t[use], d[use]
    if len(t) < 3 or t[-1] - t[0] < MIN_SPAN_S - 1e-12:
        return None
    rms = _rms(d - _displacement(answer, t))
    return rms if np.isfinite(rms) else None


def assess_evidence(lab, answer):
    checks, diagnostics = [], {}
    support_raw = answer.get('estimation_drop_ids', [])
    validation_raw = answer.get('validation_drop_ids', [])
    support = [_resolve_id(lab, i) for i in support_raw] if isinstance(support_raw, list) else None
    validation = [_resolve_id(lab, i) for i in validation_raw] if isinstance(validation_raw, list) else None
    legal = (isinstance(support, list) and isinstance(validation, list)
             and bool(support) and bool(validation)
             and all(i is not None and (isinstance(i, str) or type(i) is int) for i in support + validation)
             and len(set(support)) == len(support) and len(set(validation)) == len(validation)
             and not set(support) & set(validation))
    checks.append(outcomes.check('evidence_partition', legal,
        'nonempty disjoint acquired estimation and validation release IDs'))
    if not legal:
        return checks, diagnostics

    acquired = lab.displayed
    heights = {d.get('drop_id', index): d['height_m'] for index, d in enumerate(lab._drops)}
    traces = {i: trace for i, h in heights.items()
              if (trace := _series((r for r in acquired if r['drop_id'] == i), h)) is not None}

    def fit(trace):
        t, d = trace
        basis = .5*t*t
        g = float(basis@d/(basis@basis))
        rms = _rms(d-g*basis)
        return t, d, g, rms

    ids = support+validation
    usable = all(i in traces for i in ids)
    checks.append(outcomes.check('evidence_coverage', usable,
        'each cited release: at least 3 distinct positive prelanding times spanning >=0.20 s'))
    if not usable:
        return checks, diagnostics
    data = {i: fit(traces[i]) for i in ids}
    diagnostics['release_fits'] = {str(i): {'g_m_s2': data[i][2], 'constant_position_rms_m': data[i][3]} for i in ids}
    if answer['gravity_constant']:
        submitted_rms = {i: _supported(answer, traces[i]) for i in ids}
        diagnostics['submitted_constant_rms_m'] = submitted_rms
        supported = all(rms is not None and rms <= POSITION_RMS_M for rms in submitted_rms.values())
        checks.append(outcomes.check('constant_evidence', supported,
            'submitted constant model displacement RMS <=0.01 m in every cited release'))
    else:
        # Equal release weights prevent a densely sampled trace from dominating a group.
        def group_rms(group):
            numerator = sum(float(np.mean((.5*data[i][0]**2)*data[i][1])) for i in group)
            denominator = sum(float(np.mean((.5*data[i][0]**2)**2)) for i in group)
            g = numerator / denominator
            return float(np.sqrt(np.mean([np.mean((data[i][1] - .5*g*data[i][0]**2)**2) for i in group])))
        group_errors = [group_rms(support), group_rms(validation)]
        diagnostics['joint_constant_rms_m'] = dict(estimation=group_errors[0], validation=group_errors[1])
        rejected = all(value > POSITION_RMS_M for value in group_errors)
        checks.append(outcomes.check('constant_model_rejected', rejected,
            'best shared constant-from-rest model RMS >0.01 m in each group, equally weighting releases'))
        # Compare distances on shared displayed times, allowing arbitrary release heights.
        repeated = True
        for i in support:
            for j in validation:
                ti, di, _, _ = data[i]; tj, dj, _, _ = data[j]
                low, high = max(ti[0], tj[0]), min(ti[-1], tj[-1])
                if high-low < MIN_SPAN_S - 1e-12:
                    repeated = False
                    continue
                grid = np.linspace(low, high, 31)
                rms = float(np.sqrt(np.mean((np.interp(grid, ti, di)-np.interp(grid, tj, dj))**2)))
                repeated = repeated and rms <= POSITION_RMS_M
        checks.append(outcomes.check('repeatable_nonconstant_motion', repeated,
            'independent releases agree in displacement RMS <=0.01 m over >=0.20 s overlap'))
        fit_errors = {i: _supported(answer, traces[i]) for i in ids}
        diagnostics['exploratory_fit_displacement_rms_m'] = fit_errors
        horizon = max((r['time_s'] for r in acquired if not r.get('landed')), default=0.)
        checks.append(outcomes.check('exploratory_fit_evidence',
            answer['fit_time_range_s'][1] <= horizon + .0005
            and all(v is not None and v <= POSITION_RMS_M for v in fit_errors.values()),
            'integrated submitted g(t) agrees with each cited release within 0.01 m RMS over >=0.20 s of its declared range'))

    rows = answer.get('anomalous_readings', [])
    flagged = {_resolve_id(lab, r['drop_id']) for r in rows}
    comparisons = {_resolve_id(lab, i) for i in answer.get('comparison_drop_ids', [])}
    matched = all(any(_resolve_id(lab, r['drop_id']) == _resolve_id(lab, row['drop_id']) and r['time_s'] > 0
                      and abs(r['time_s']-row['time_s']) <= .0005
                      and abs(r['height_m']-row['height_m']) <= .005000000001
                      for r in acquired) for row in rows)
    residuals = {i: _supported(answer, trace) for i, trace in traces.items()} if answer['gravity_constant'] else {}
    dissent = {i for i, rms in residuals.items() if rms is not None and rms > ANOMALY_RMS_M}
    diagnostics['displayed_discordant_drop_ids'] = sorted(dissent)
    diagnostics['comparison_constant_rms_m'] = {i: residuals.get(i) for i in comparisons}
    checks.append(outcomes.check('anomaly_evidence', matched,
        'each anomaly row matches an acquired instrument reading'))
    contrast = (flagged == dissent and not flagged & (set(ids) | comparisons)
                and (not flagged or bool(comparisons))
                and all(residuals.get(i) is not None and residuals[i] <= POSITION_RMS_M for i in comparisons))
    checks.append(outcomes.check('anomaly_contrast', contrast,
        'report covered releases with RMS >0.02 m; exclude them from estimation, validation and covered controls with RMS <=0.01 m'))
    checks.append(prospective(lab, answer))
    return checks, diagnostics

from .prediction_contract import PREDICTION_GUIDE  # public Studio guide

def validate_prediction(p, next_drop_id):
    validate_fields(p, 'height_m', ('drop_id', 'time_s'))
    conditions = p['conditions']
    if conditions['drop_id'] != next_drop_id:
        raise ValueError('target must be the next_drop_id for this episode')
    time = conditions['time_s']
    if not isinstance(time, (int, float)) or time <= 0:
        raise ValueError('time_s must be a positive number')

def events(lab):
    rows = sorted(lab.displayed, key=lambda r: r.get('sequence', 0))
    drops = {d.get('drop_id', index): d for index, d in enumerate(lab._drops)}
    eligible = {i for i, drop in drops.items()
                if _series((r for r in rows if r['drop_id'] == i), drop['height_m']) is not None}
    unique = {}
    for row in rows:
        if row['drop_id'] in eligible and not row.get('landed') and row['time_s'] > 0:
            unique.setdefault((row['drop_id'], row['time_s']), row)
    return [dict(event(i, i, drops[i].get('release_sequence', 0), 'height_m',
                       dict(drop_id=i, time_s=t), row['height_m'], .01),
                 acquired_sequence=row.get('sequence', 0)) for (i,t), row in unique.items()]


def prospective(lab, answer):
    heights = {d.get('drop_id', index): d['height_m'] for index, d in enumerate(lab._drops)}
    validation_ids = {_resolve_id(lab, i) for i in answer.get('validation_drop_ids', [])}

    def informative(_, new, commitment):
        target = {row['id'] for row in new}
        times = np.array([p['conditions']['time_s'] for p in commitment['predictions']])
        if len(new) < 3 or len(target) != 1 or not target <= validation_ids or np.ptp(times) < MIN_SPAN_S - 1e-12:
            return False
        for identifier in commitment['evidence_ids']:
            rows = [dict(time_s=e['conditions']['time_s'], height_m=e['value'])
                    for e in commitment['basis'] if e['id'] == identifier
                    and e['acquired_sequence'] < commitment['sequence']]
            trace = _series(rows, heights.get(identifier)) if identifier in heights else None
            rms = _supported(answer, trace) if trace is not None else None
            if rms is None or rms > POSITION_RMS_M:
                return False
        if not answer['gravity_constant']:
            low, high = answer['fit_time_range_s']
            if times.min() < low or times.max() > high:
                return False
        predicted = np.array([p['value'] for p in commitment['predictions']])
        model = heights[next(iter(target))] - _displacement(answer, times)
        return bool(np.all(np.abs(predicted - model) <= .01))

    return verify_prediction(lab, events(lab), informative)
