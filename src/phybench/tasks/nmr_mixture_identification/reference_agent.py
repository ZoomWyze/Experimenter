"""Fit the NMR response from independently repeated instrument displays."""
import numpy as np

from .inference import fit_model, identify


def acquire_replicates(lab):
    """Recover the lower stable display when the integral channel jumps upward."""
    samples = []
    rows = []
    for _ in range(3):
        result = lab.acquire()
        if not result['success']:
            raise RuntimeError(result['message'])
        measured = (lab.privileged_reference_readings() if lab.visual_only
                    else result['observation']['readings'])
        rows.extend(measured)
        samples.append([row['value'] for row in measured])
    return np.min(samples, axis=0), rows


def reference_solve(lab, alternative=False, submit=True):
    observations = []
    readings = []

    def set_control(method, value):
        result = method(value)
        if not result['success']:
            raise RuntimeError(result['message'])

    def acquire(settings):
        values, rows = acquire_replicates(lab)
        readings.extend(rows)
        observations.append(dict(kind='sample', settings=settings, values=values))

    set_control(lab.set_recovery_delay, -1.)
    set_control(lab.set_anchor, -1)
    set_control(lab.set_mixing_time, .023)
    weights = (0., .7, 1.7) if alternative else (0., 1., 2.)
    for weight in weights:
        set_control(lab.set_diffusion_weight, weight)
        acquire((-1, .023, weight, -1.))
    set_control(lab.set_diffusion_weight, 0.)

    times = (.037, .083) if alternative else (.043, .079)
    for time in times:
        set_control(lab.set_mixing_time, time)
        for anchor in (reversed(range(6)) if alternative else range(6)):
            set_control(lab.set_anchor, anchor)
            acquire((anchor, time, 0., -1.))

    components = identify(observations)
    incidence = [[int(window in c['windows']) for c in components] for window in range(6)]
    unweighted, weighted = [np.linalg.lstsq(incidence, row['values'] / 1000, rcond=None)[0]
                            for row in observations[:2]]
    diffusion = -np.log(weighted / unweighted) / weights[1]
    for component, fraction, coefficient in zip(components, unweighted, diffusion):
        component.update(fraction=float(fraction), diffusion=float(coefficient))
    fit = fit_model(observations, components)
    if not fit['supported']:
        raise RuntimeError('independent NMR observations did not support the fitted response')
    components = fit['components']
    diffusion = [c['diffusion'] for c in components]
    answer = dict(
        components=components,
        diffusion_family='resolved' if max(diffusion) - min(diffusion) > .1 else 'near_degenerate',
        measurements=[{key: row[key] for key in ('reading_id', 'instrument', 'value', 'unit')}
                      for row in readings],
    )
    if submit:
        result = lab.submit(**answer)
        if not result['success']:
            raise RuntimeError(result['message'])
    return answer
