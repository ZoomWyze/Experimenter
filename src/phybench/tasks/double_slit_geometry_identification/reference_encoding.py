"""Task-owned developer reference expression encoding."""
import math
import numpy as np

def encode_original(m):
    tid = 'double_slit_geometry_identification'
    c = {}
    s = []
    o = {}

    def step(name, text):
        s.append(dict(name=name, expression=text))
    c = dict(d=m.slit_separation_mm, a=m.slit_width_mm, p=m.phase_offset_rad)
    step('u', 'y_mm*.001/sqrt(distance_m**2+(y_mm*.001)**2)/(wavelength_nm*1e-9)')
    o = {'intensity': 'sinc(a*.001*u)**2*cos(pi*d*.001*u+p)**2'}
    c = {k: v.tolist() if isinstance(v, np.ndarray) else v for (k, v) in c.items()}
    return dict(constants=c, steps=s, outputs=o)

def encode(m):
    return encode_original(m)
