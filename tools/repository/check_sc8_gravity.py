"""Private experimental-design check. Uses a grid of simulated parameters, no grading."""
from __future__ import annotations

import itertools
import json
import platform

import numpy as np
from scipy.optimize import brentq, least_squares


def times(heights, g, k):
    # Integrated speed from rest. The design grid excludes the zero-drag family.
    def drop(t):
        return g * (k*t + np.expm1(-k*t)) / k**2
    return np.array([brentq(lambda t: drop(t) - h, 0, 2) for h in heights])


def design(heights):
    quantum = .0001
    rows = []
    for g, k in itertools.product(np.linspace(9.72, 9.88, 9), np.linspace(.55, 1.1, 12)):
        t = times(heights, g, k)
        speed = -g * np.expm1(-k*t) / k
        # Implicit differentiation at fixed height. Include the timing unit explicitly.
        jac = np.column_stack((-heights / (g*speed), (2*heights/speed - t)/k))
        # One independent uniform quantization phase per distinct height.
        # Repeated identical digital readings do not reduce uncertainty.
        cov = np.linalg.inv(jac.T @ jac) * quantum**2 / 12
        sd = np.sqrt(np.diag(cov))
        observed = np.rint(t / quantum) * quantum
        estimate = least_squares(lambda p: (times(heights, *p) - observed) / quantum,
                                 [9.8, .8], bounds=([1, .01], [20, 3]))
        if not estimate.success or np.linalg.matrix_rank(jac) != 2:
            raise ArithmeticError("joint fit is singular or did not converge")
        rows.append(dict(g=g, k=k, sd_g=sd[0], sd_k=sd[1],
                         correlation=cov[0, 1] / (sd[0]*sd[1]),
                         abs_g=abs(estimate.x[0]-g), abs_k=abs(estimate.x[1]-k)))
    return dict(heights_m=heights.tolist(), cases=len(rows),
                maxima={key: max(abs(r[key]) for r in rows)
                        for key in ("sd_g", "sd_k", "correlation", "abs_g", "abs_k")},
                rows=rows)


if __name__ == "__main__":
    if "wsl2" not in platform.release().lower():
        raise SystemExit("WSL2 required")
    print(json.dumps({"narrow": design(np.array([1.5, 1.7, 1.9, 2.25])),
                      "expanded": design(np.array([.55, .9, 1.5, 2.25]))},
                     indent=2, allow_nan=False))
