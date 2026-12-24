"""Task-owned developer reference expression encoding."""
import math
import numpy as np

def encode_original(m):
    tid = 'resistivity_interface_identification'
    c = {}
    s = []
    o = {}

    def step(name, text):
        s.append(dict(name=name, expression=text))
    from phybench.tasks.resistivity_interface_identification.physics import resistance, ELECTRODES
    table = np.zeros((13, 6))
    for (i, center) in enumerate(range(-6, 7)):
        for (j, spacing) in enumerate((2, 4, 6, 8, 10, 12)):
            if all((x in ELECTRODES for x in (center - 1.5 * spacing, center - 0.5 * spacing, center + 0.5 * spacing, center + 1.5 * spacing))):
                table[i, j] = resistance(center, spacing, **m.parameters)
    c = dict(R=table.tolist(), offset=m.offset_mv)
    o = {'voltage_mv': 'current_ma*R[center_m+6,spacing_m//2-1]+offset'}
    c = {k: v.tolist() if isinstance(v, np.ndarray) else v for (k, v) in c.items()}
    return dict(constants=c, steps=s, outputs=o)

def encode(m):
    return encode_original(m)
