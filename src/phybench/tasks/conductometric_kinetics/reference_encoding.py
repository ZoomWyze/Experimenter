"""Task-owned developer reference expression encoding."""
import math
import numpy as np

def encode_original(m):
    tid = 'conductometric_kinetics'
    c = {}
    s = []
    o = {}

    def step(name, text):
        s.append(dict(name=name, expression=text))
    t = m.hidden
    if getattr(m, 'difficulty', 'L1') in ('L3', 'L4') or t.get('slow_rate_ratio', 1.0) != 1.0:
        c = dict(
            f=t['fast_ester_fraction'],
            rho=t['slow_rate_ratio'],
            k=t['k_ref'],
            Ea=t['activation_energy_kj_mol'],
            Ea2=t['slow_activation_energy_kj_mol'],
            offset=t['conductivity_offset'],
        )
        step('a0', '.05*ester_ml/(ester_ml+base_ml)')
        step('b0', '.05*base_ml/(ester_ml+base_ml)')
        step('k1', 'k*exp(Ea*1000/8.314*(1/298.15-1/(temperature_c+273.15)))')
        step('k2', 'rho*k*exp(Ea2*1000/8.314*(1/298.15-1/(temperature_c+273.15)))')
        step('state', 'integrate(lambda t,y: [-k1*y[0]*y[2], -k2*y[1]*y[2], -(k1*y[0]+k2*y[1])*y[2]], [f*a0, (1-f)*a0, b0], time_s, 120)')
        step('extent', 'b0-state[2]')
        o = {'conductivity_ms_cm': '(248.6*b0-157.6*extent)*(1+.02*(temperature_c-25))+offset'}
    else:
        c = dict(f=t['effective_ester_fraction'], k=t['k_ref'], Ea=t['activation_energy_kj_mol'], offset=t['conductivity_offset'])
        step('a', '.05*ester_ml/(ester_ml+base_ml)*f')
        step('b', '.05*base_ml/(ester_ml+base_ml)')
        step('rate', 'k*exp(Ea*1000/8.314*(1/298.15-1/(temperature_c+273.15)))')
        step('d', 'b-a')
        step('rem', 'a/(1+b*(rate*time_s if abs(d)<1e-12 else expm1(d*rate*time_s)/d))')
        o = {'conductivity_ms_cm': '(248.6*b-157.6*(a-rem))*(1+.02*(temperature_c-25))+offset'}
    c = {k: v.tolist() if isinstance(v, np.ndarray) else v for (k, v) in c.items()}
    return dict(constants=c, steps=s, outputs=o)

def encode(m):
    return encode_original(m)
