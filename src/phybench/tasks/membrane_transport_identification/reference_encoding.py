"""Task-owned developer reference expression encoding."""
import math
import numpy as np

def encode_original(m):
    tid = 'membrane_transport_identification'
    c = {}
    s = []
    o = {}

    def step(name, text):
        s.append(dict(name=name, expression=text))
    (A, B, K, chi, tau) = m.parameters
    c = dict(A=A, B=B, K=K, chi=chi, tau=tau, grid=((np.arange(16) + 0.5) / 16).tolist())
    step('zafter', 'lambda z,row,t: chi*max([row[0]-8,0])-(chi*max([row[0]-8,0])-z)*exp(-t/tau) if tau>0 and chi*max([row[0]-8,0])>z else z')
    step('cp', 'lambda z,row,j: B*exp(-z/2)*row[2]*exp(j/(K*sqrt(row[1]/.1)))/(j+B*exp(-z/2)*exp(j/(K*sqrt(row[1]/.1))))')
    step('cm', 'lambda z,row,j: row[2]*exp(j/(K*sqrt(row[1]/.1)))*(j+B*exp(-z/2))/(j+B*exp(-z/2)*exp(j/(K*sqrt(row[1]/.1))))')
    step('bracket', 'lambda z,row: fold(lambda bounds,i: (lambda j: [bounds[0],j] if j-A*exp(-z)*(row[0]-.04956*(cm(z,row,j)-cp(z,row,j)))>0 else [j,bounds[1]])(sum(bounds)/2),[0,A*exp(-z)*row[0]],linspace(0,1,38))')
    step('flux', 'lambda z,row: A*exp(-z)*row[0] if row[2]==0 else sum(bracket(z,row))/2')
    step('count', 'lambda row: max([8,ceil(row[3]/.025)])')
    step('increment', 'lambda z,row,t: (lambda zz: (lambda j: [j*.01*1000*row[3]/60/count(row),j*.01*1000*row[3]/60/count(row)*cp(zz,row,j)])(flux(zz,row)))(zafter(z,row,t*row[3]))')
    step('collect', 'lambda z,row: fold(lambda total,t: total+increment(z,row,t),[0,0],linspace(.5/count(row),1-.5/count(row),count(row)))')
    step('advance', 'lambda state,row: concatenate([[zafter(state[0],row,row[3])],collect(state[0],row)])')
    step('state', 'fold(advance,[0,0,0],history)')
    o = dict(collection_mass_g='state[1]', permeate_conductivity_ms_cm='.12*state[2]/state[1]')
    c = {k: v.tolist() if isinstance(v, np.ndarray) else v for (k, v) in c.items()}
    return dict(constants=c, steps=s, outputs=o)

def encode(m):
    return encode_original(m)
