"""Fixed public-only analysis. No lab, seed, level, injected targets or simulator imports."""
from __future__ import annotations

import math
from collections import defaultdict
from statistics import median

CIRCUIT = "circuit"
BUFFER = "buffer_prep"
RC = "rc_circuit_fault"
HYST = "hysteresis_memory_identification"
AXES = {
    CIRCUIT: ([3., 8., 16.], [2., 6., 20.]),
    BUFFER: ([0., 4., 8., 12.], [16., 20.]),
    RC: ([0.5, 1.5, 3., 5.], [8., 10.]),
    HYST: ([0., .25, .5, .75, 1.], [1.25, 1.5, 1.75, 2.]),
}


def plan(task):
    train, hold = AXES[task]
    if task == HYST:
        # Repeat identical histories after negative saturation and a long dwell.
        return [["ramp_field", [1800, .2]], ["hold_field", [2.]],
                ["ramp_field", [-1800, .2]], ["hold_field", [20.]]] * 5
    actions = []
    for x in train + hold:
        if task == CIRCUIT:
            actions += [["set_rheostat", [x]]] + [["close_switch", []], ["open_switch", []]] * 5
        elif task == RC:
            actions += [["reset_capacitor", []], ["wait_and_measure", [x]]] * 5
        elif task == BUFFER:
            actions += [["prepare_beaker", []] if x == 0 else ["add_titrant", [4.]]]
            actions += [["settle", []]] * 4
    return actions


def observations(task, records):
    if [row["action"] for row in records] != plan(task):
        raise ValueError("Acquisition sequence differs from fixed protocol")
    groups = defaultdict(list)
    for idx, row in enumerate(records):
        name, args = row["action"]
        p = row["result"]
        if task == HYST:
            for x in p["series"]:
                groups[idx % 4, x["point"]].append((x["reading_id"], x["flux_density_t"]))
        elif name == "close_switch":
            groups[p["rheostat_ohm"]].append((p["reading_id"], p["voltage_v"]))
        elif name == "wait_and_measure":
            groups[args[0]].append((p["reading_id"], p["capacitor_v"]))
        elif task == BUFFER:
            groups[p["volume_ml"] - 50].append((p["reading_id"], p["ph"]))
    quantity = {HYST: "flux_density", RC: "capacitor_v", BUFFER: "ph", CIRCUIT: "voltage_v"}[task]
    cutoff = {HYST: .004, RC: .08, BUFFER: .08, CIRCUIT: .08}[task]
    identified, centers = [], {}
    for key, readings in groups.items():
        if len(readings) != 5:
            raise ValueError("Incomplete independent repeats")
        centers[key] = median(v for _, v in readings)
        identified.extend([key_id, quantity] for key_id, v in readings if abs(v-centers[key]) > cutoff)
    if task == HYST:
        centers = {i / 4: centers[1, i] for i in range(9)}
    train, hold = AXES[task]
    return sorted(identified), [centers[x] for x in train], [centers[x] for x in hold]


def ph(dose, fraction, pka1, pka2):
    """Fixed total acid, same starting volume and delivered base for both models."""
    lo, hi = 0., 14.
    for _ in range(48):
        mid = (lo + hi) / 2
        h = 10 ** -mid
        neg = .0025 * (fraction / (1+h*10**pka1) + (1-fraction) / (1+h*10**pka2))
        if neg + (.05 + .001*dose)*(1e-14/h-h) < .0001*dose:
            lo = mid
        else:
            hi = mid
    return (lo+hi) / 2


def predictor(task, extended):
    if task == CIRCUIT:
        def voltage(load, emf, resistance, k=0.):
            r = load + .1 + resistance
            return (load+.1) * 2*emf / (r+math.sqrt(r*r+4*k*emf))
        return voltage, ([1.5, 1.5, 5.], [0.1, 0., 0.], [3., 10., 20.]), 2
    if task == BUFFER:
        def buffer(v, pka, fraction=1., second=6.1):
            return ph(v, fraction, pka, second)
        return buffer, ([4.76, .5, 6.1], [3., 0., 5.2], [8., 1., 7.5]), 1
    if task == RC:
        # A single voltage trajectory identifies aggregate dynamics, not a unique R and C.
        def charge(t, drive, decay, quadratic=0.):
            rate = math.sqrt(decay**2 + 4*quadratic*drive)
            return 2*drive*(-math.expm1(-rate*t))/(decay+rate+(rate-decay)*math.exp(-rate*t))
        return charge, ([2.3, .5, .015], [.1, .01, 0.], [10., 4., .5]), 2
    def dwell(t, equilibrium, amplitude=0., tau=1.):
        return equilibrium + amplitude*math.exp(-t/tau)
    return dwell, ([.25, -.45, .7], [-2., -4., .01], [2., 4., 10.]), 1


def fit(task, train_y, extended):
    from scipy.optimize import least_squares
    model, (initial, low, high), n = predictor(task, extended)
    size = len(initial) if extended else n
    train_x, hold_x = AXES[task]
    def residual(params):
        return [model(x, *params) - observed for x, observed in zip(train_x, train_y)]
    result = least_squares(residual, initial[:size], bounds=(low[:size], high[:size]), x_scale="jac")
    if not result.success:
        raise ValueError("Fit did not converge")
    return {"params": result.x.tolist(), "prediction": [float(model(x, *result.x)) for x in hold_x]}


def analyze(task, records):
    flags, train, hold = observations(task, records)
    models = {name: fit(task, train, rich) for name, rich in (("base", False), ("extended", True))}
    for result in models.values():
        result["rms"] = math.sqrt(sum((v-w)**2 for v, w in zip(result["prediction"], hold))/len(hold))
    return {"flagged": flags, "train": train, "held_out": hold, "models": models}
