"""Task-owned discovery contract and private response verification."""
import copy
import math
import numpy as np

DISCOVERY_CONTRACT = ('Determine quantitative collected-water and permeate-conductivity relationships for the membrane under the available operating histories.', 'Area 0.010 m². Pressure 4..20 bar, crossflow 0.05..0.30 m/s, certified feed 0..50 mM. Each fresh 600 mL bottle replaces the remaining feed. A fresh coupon resets specimen history; pressure/feed changes do not. A timed collection lasts 0.1..2 min and advances the apparatus. Water density 1 g/mL; pressure division 0.01 bar, mass 0.001 g, conductivity 0.001 mS/cm, time 0.01 min. Conductivity of a prepared salt standard is 0.12 times its concentration in mM. At most14 coupons,24 bottles,24 collection windows. Model history rows are [pressure_bar,crossflow_m_s,feed_mM,duration_min] on one fresh coupon; use1..4 rows. Each row has an independent fresh feed bottle. Return mass and conductivity of the last timed collection, not a snapshot or sum of all collectors.', 'history', {'collection_mass_g': 'scalar g', 'permeate_conductivity_ms_cm': 'scalar mS/cm'})
PUBLIC_FIELDS = ()
response_limits = {'collection_mass_g': (0.01, 0.002), 'permeate_conductivity_ms_cm': (0.003, 0.002)}

def response_queries(seed, **options):
    r = np.random.default_rng(np.random.SeedSequence([int(seed), 3912241]))
    temperature_c = options.get('temperature_c')
    for pressure in (4.0, 8.0, 12.0, 20.0):
        for feed in (0.0, 25.0, 50.0):
            yield dict(history=[[pressure, 0.1, feed, 1.0]])
    for _ in range(24):
        history = []
        for j in range(int(r.integers(1, 5))):
            history.append([float(round(r.uniform(4, 20), 2)), float(round(r.uniform(0.05, 0.3), 3)), float(round(r.uniform(0, 50), 2)), float(round(r.uniform(0.1, 2), 2))])
        yield dict(history=history)

def response_truth(lab, q):
    m = lab._model
    from phybench.tasks.membrane_transport_identification.model import advance
    z = 0.0
    for (pressure, crossflow, feed, duration) in q['history']:
        (value, z) = advance(m.parameters, z, pressure=pressure, crossflow=crossflow, feed=feed, duration=duration)
    return dict(collection_mass_g=value[0], permeate_conductivity_ms_cm=value[1])

REFERENCE_ADDITIONAL = False
