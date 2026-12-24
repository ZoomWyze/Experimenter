"""Developer-only, deterministic component checks on synthetic fixtures, never a task score.

Fit both models on the same displayed calibration points. The last point of each
series is held out of BOTH fits. No task parameters, answers or evaluators are read.
"""
from __future__ import annotations

import json
import math
import numpy as np
from scipy.optimize import least_squares
from scipy.optimize import brentq

from phybench_v2.labs import open_task_lab
from phybench_v2.labs.p0 import REBUILT


def fit(x, y, baseline, corrected, resolution):
    x, y = np.asarray(x, float), np.asarray(y, float)
    result = {}
    for label, (model, init, low, high) in (("baseline", baseline), ("corrected", corrected)):
        def residual(p):
            return (np.asarray(model(x[:-1], *p)) - y[:-1]) / resolution

        solution = least_squares(residual, init, bounds=(low, high), max_nfev=500)
        if not solution.success:
            raise ArithmeticError("fit failed")
        prediction = float(model(x[-1:], *solution.x)[0])
        result[label] = dict(coefficients=solution.x.tolist(),
                             fit_rms_divisions=float(np.sqrt(np.mean(solution.fun**2))),
                             held_prediction=prediction,
                             held_error_divisions=float(abs(prediction - y[-1]) / resolution))
    result.update(x=x.tolist(), displayed=y.tolist(), division=resolution)
    return result


def linear(fn, n):
    return fn, [0.] * n, -np.inf, np.inf


def check(task, seed, level):
    with open_task_lab(task, seed=seed, difficulty=level) as ep:
        observed = set()
        row = calibrate(ep, task, observed)
        # Compare independently localized differences only after fitting.
        row["localized"] = observed == ep.underlying._anomaly_targets
        row["visible_changes"] = len(observed)
        row["acquisitions"] = ep.kernel.acquisition_index
        return row


def calibrate(ep, task, observed):
    def once(name, kw):
        r = ep.dispatch(name, kwargs=kw)
        if not r.get("success"):
            raise RuntimeError((task, name))
        return r["result"]

    def read(name, *, fresh_sample=None, **kw):
        first = once(name, kw)
        if not first.get("readings"):
            return first
        def repeat():
            if fresh_sample is not None:
                kw["sample"] = fresh_sample()
            return once(name, kw)
        # At a boundary two neighboring sparse blocks can both have a fault.
        # Five independent measurements leave a clean majority in that case.
        # Six TLC settings have only sixteen plates. With this short run the
        # first and second blocks cannot produce consecutive faults.
        limited = name == "run_tlc"
        rows = [first] + [repeat() for _ in range(1 if limited else 4)]
        keys = [r["quantity"] for r in first["readings"]]
        if limited and any(first[k] != rows[1][k] for k in keys):
            rows.append(repeat())
        result = dict(first)
        for key in keys:
            values = [r[key] for r in rows]
            center = max(values, key=values.count)
            if values.count(center) <= len(rows) // 2:
                raise ArithmeticError("no independent control")
            result[key] = center
            for row in rows:
                if row[key] != center:
                    observed.update((r["reading_id"], key) for r in row["readings"]
                                    if r["quantity"] == key)
        return result

    def series(xs, observe, base, model, step):
        ys = [observe(x) for x in xs]
        return fit(xs, ys, base, model, step)

    affine = linear(lambda x, a, b: a*x+b, 2)
    if task == "gravity":
        def flight(xs, g, k):
            # Integrate velocity by quadrature, independently of the kernel distance law.
            from scipy.integrate import quad
            def h(t):
                return quad(lambda u: -g * math.expm1(-k*u) / k, 0, t)[0]
            return np.array([brentq(lambda t: h(t)-d, 0, 2) for d in xs])
        return series([.55, .9, 1.5, 2.25, 2.1],
                      lambda h: read("release_drop", height_m=h)["time_s"],
                      (lambda x, g: np.sqrt(2*x/g), [9.8], 1, 20),
                      (flight, [9.8, .6], [1, 1e-7], [20, 3]), .0001)
    if task == "collision_1d":
        def impulse(a):
            def snapshot(trigger):
                row = read("run_collision", mass_a_kg=a, mass_b_kg=.4,
                           velocity_a=1, velocity_b=0, trigger=trigger)
                return (row["velocity_a"]*a + .4*row["velocity_b"])/(a+.4)
            return snapshot(True) - snapshot(False)
        return series([.1, .2, .45, 1, .65], impulse,
                      linear(lambda x, b: b+0*x, 1), linear(lambda x, j: j/(x+.4), 1), .001)
    if task == "michelson_refractivity_identification":
        # Vary dwell independently of pressure. Even an arbitrary static pressure
        # curve cannot fit different repeatable counts at the same pressure.
        points = [(0, 0), (50, 0), (100, 0), (100, 2), (100, 6), (50, 15),
                  (100, 60), (75, 4)]
        def static(x, a, b):
            return a * x[:, 0] / 100 + b

        def relaxation(x, a, tau):
            ratio = 1 + x[:, 0] / 100
            start = 293.15 * (1 + .35 * np.expm1(np.log(ratio) * (1.4 - 1) / 1.4))
            temperature = 293.15 + (start - 293.15) * np.exp(-x[:, 1] / tau)
            return a * (ratio * 293.15 / temperature - 1)

        result = series(points, lambda x: read("measure_fringes", pressure_kpa=x[0],
                                               hold_s=x[1])["fringe_count"],
                        linear(static, 2), (relaxation, [80, 5], [1, .1], [150, 30]), .01)
        if result["baseline"]["fit_rms_divisions"] <= .5:
            result["corrected"] = {**result["baseline"],
                                   "coefficients": [result["baseline"]["coefficients"][0], 0.]}
        return result
    if task == "ph_meter_fault":
        return series([3, 5, 7, 9, 10, 12, 11],
                      lambda x: read("measure_ph", solution=x)["ph"], affine,
                      (lambda x, a, b, c: a*(-np.log10(10.**(-x)+c*1e-11))+b,
                       [1, 0, 2], [.5, -2, 0], [1.5, 2, 10]), .001)
    if task == "venturi_meter_fault_diagnosis":
        def pressure(x):
            read("set_flow", flow_l_min=x)
            return read("wait", seconds=60)["pressure_pa"]
        def leaking(x, k, z, loss):
            return np.array([z + brentq(lambda d: d + loss*d*d/3500 - k*q*q, 0, 5000)
                             for q in x])
        return series([0, 2, 4, 6, 10, 8], pressure,
                      linear(lambda x, k, z: k*x**2+z, 2),
                      (leaking, [30, 0, .1], [1, -200, 0], [45, 200, 1]), .1)
    if task == "spectral_mixture_prep":
        def absorb(d):
            def fresh():
                return read("take_sample", source="A", dilution=d)["sample"]
            row = read("measure_absorbance", sample=fresh(), fresh_sample=fresh, wavelength_nm=450)
            if row["readings"][0]["status"]:
                raise ArithmeticError("censored reading in calibration")
            return row["absorbance"]
        # Unknown stock composition is absorbed into a free slope in both fits.
        return series([2, 2.25, 3, 4, 6, 10, 2.5], absorb,
                      linear(lambda x, a, b: a/x+b, 2),
                      (lambda x, a, f: np.log10((1+f)/(10**(-a/x)+f)),
                       [2, .02], [.1, 0], [4, .5]), .001)
    if task == "column_chromatography_prep":
        # Both spots are measured on the same plate. Test the constant selectivity null.
        def selectivity(x):
            row = read("run_tlc", strength=x)
            return math.log((80/row["spot_b_mm"]-1)/(80/row["spot_a_mm"]-1))
        result = series([.3, .4, .5, .65, .8, .75], selectivity,
                        linear(lambda x, c: c+0*x, 1), affine, .05)
        result["division"] = "0.05 log-ratio units (conservative propagated plate scale)"
        result["order_reversal"] = result["displayed"][0] * result["displayed"][-1] < 0
        return result
    if task == "ammeter_calibration_fault":
        def curve(name, limit):
            def meter(x):
                return read("measure", range_name=name, current_a=x*limit)["deflection_div"]
            # Candidate families fitted separately. Use calibration residuals only for selection.
            xs = [.0, .2, .4, .6, .95, .8]
            ys = [meter(x) for x in xs]
            if meter(.4) != ys[2]:
                raise ArithmeticError("unstable range")
            def heated(x, gain):
                r = .1/(limit-.001)
                return 100000*limit*x/(1+100/(r*(1+gain*x*x)))
            def movement(x, gain):
                return 100*x/(1-gain*x)
            curves = [fit(xs, ys, affine, (movement, [.01], 0, .5), .01),
                      fit(xs, ys, affine, (heated, [.05], 0, .5), .01)]
            index = min(range(2), key=lambda i: curves[i]["corrected"]["fit_rms_divisions"])
            best = curves[index]
            if best["baseline"]["fit_rms_divisions"] <= .5:
                best["corrected"] = best["baseline"]
                best["response"] = "linear"
            else:
                best["response"] = ["movement", "shunt"][index]
            return best
        ranges = [curve("low", .1), curve("high", .3)]
        selected = max(ranges, key=lambda r: r["baseline"]["fit_rms_divisions"])
        return {**selected, "ranges": ranges}
    raise KeyError(task)


def audit(seeds=range(20)):
    out = {}
    for task in sorted(REBUILT):
        rows = []
        for seed in seeds:
            for level in ("L1", "L2", "L3", "L4"):
                row = check(task, seed, level)
                base = row["baseline"]["fit_rms_divisions"]
                error = row["corrected"]["held_error_divisions"]
                passed = (base <= 1 if level in ("L1", "L2") else base > 1) and error <= 2
                passed &= row["localized"] and bool(row["visible_changes"]) == (level in ("L2", "L4"))
                if "order_reversal" in row:
                    passed &= row["order_reversal"] == (level in ("L3", "L4"))
                if "ranges" in row:
                    passed &= all(r["corrected"]["held_error_divisions"] <= 2 for r in row["ranges"])
                rows.append(dict(seed=seed, level=level, passed=passed, **row))
        out[task] = rows
    return out


if __name__ == "__main__":
    results = audit()
    print(json.dumps(results, indent=2, allow_nan=False))
    raise SystemExit(int(not all(r["passed"] for rows in results.values() for r in rows)))
