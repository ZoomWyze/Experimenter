"""Task-owned developer reference expression encoding."""
import math
import numpy as np

def encode_original(m):
    tid = 'nmr_mixture_identification'
    c = {}
    s = []
    o = {}

    def step(name, text):
        s.append(dict(name=name, expression=text))
    from phybench.tasks.nmr_mixture_identification.model import OPS
    terms = []
    for (index, (group, edges)) in enumerate(zip(m.groups, m.edges)):
        H = np.zeros((16, 16), complex)
        for (i, j) in edges:
            (a, b) = (group[i], group[j])
            J = 5 + 0.71 * (a + b) + 0.37 * abs(a - b)
            for axis in OPS:
                H += 2 * np.pi * J * (axis[i] @ axis[j])
        (energy, V) = np.linalg.eigh(H)
        tensor = np.zeros((6, 6, 16, 16))
        for target in group:
            Zj = V.conj().T @ OPS[2][group.index(target)] @ V
            for anchor in group:
                Zi = V.conj().T @ OPS[2][group.index(anchor)] @ V
                tensor[target, anchor] = (Zj.T * Zi).real / 4
        c[f'C{index}'] = tensor.tolist()
        c[f'E{index}'] = (energy[:, None] - energy[None, :]).tolist()
        c[f'M{index}'] = [int(w in group) for w in range(6)]
        c[f'T{index}'] = [float(m.t1[index][group.index(w)]) if w in group else 1.0 for w in range(6)]
        c[f'F{index}'] = float(m.fractions[index])
        c[f'D{index}'] = m.diffusion[index]
        terms.append(f'1000*F{index}*exp(-b_value*D{index})*(M{index} if anchor==-1 else sum(sum(C{index}[:,anchor,:,:]*cos(E{index}*mixing_s),2),1)*(1 if recovery_s<0 else 1-2*exp(-recovery_s/T{index}[anchor])))')
    o = {'integrals': '+'.join(terms)}
    c = {k: v.tolist() if isinstance(v, np.ndarray) else v for (k, v) in c.items()}
    return dict(constants=c, steps=s, outputs=o)

def encode(m):
    return encode_original(m)
