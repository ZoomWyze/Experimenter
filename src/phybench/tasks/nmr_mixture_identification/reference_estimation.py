"""Task-owned fitted-reference adapter."""
import types
import numpy as np
from scipy.optimize import least_squares
from phybench.robot_free.reference_encodings import encode

def estimate_original(task, a, lab):
    m = types.SimpleNamespace()
    from phybench.tasks.nmr_mixture_identification.inference import canonical, signal
    from phybench.tasks.nmr_mixture_identification.reference_agent import acquire_replicates
    cs = a['components']
    m.groups = []
    m.edges = []
    for c in cs:
        (g, e) = canonical(c)
        m.groups.append(g)
        m.edges.append(e)
    m.fractions = [c['fraction'] for c in cs]
    m.diffusion = [c['diffusion'] for c in cs]
    m.t1 = [np.ones(4) for c in cs]
    lab.set_diffusion_weight(0.0)
    lab.set_mixing_time(0.05)
    lab.set_recovery_delay(1.0)
    for anchor in range(6):
        lab.set_anchor(anchor)
        (y, _) = acquire_replicates(lab)
        ks = [k for (k, c) in enumerate(cs) if anchor in c['windows']]

        def prediction(x):
            return signal(cs, (anchor, 0.05, 0.0, 1.0), dict(zip(((k, anchor) for k in ks), x)))
        fit = least_squares(lambda x: prediction(x) - y, np.ones(len(ks)), bounds=(0.2, 3.0), xtol=1e-12, gtol=1e-10, ftol=1e-12)
        for (k, t) in zip(ks, fit.x):
            m.t1[k][m.groups[k].index(anchor)] = float(t)
    return encode(task, m)
