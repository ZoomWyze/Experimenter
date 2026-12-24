"""Task-owned developer reference expression encoding."""
import math
import numpy as np

def encode_original(m):
    tid = 'hysteresis_memory_identification'
    c = {}
    s = []
    o = {}

    def step(name, text):
        s.append(dict(name=name, expression=text))
    c = dict(up=m.up.tolist(), down=m.down.tolist(), w=m.weights.tolist(), tau=m.tau, ix=[0, 1, 2, 3])
    step('relax', 'lambda p,states,dt: sum(w*states)+(p-sum(w*states))*exp(-dt/tau) if tau>0 else sum(w*states)')
    step('event', 'lambda st,t,j,d: concatenate([[t,relax(st[1],st[2:],t-st[0]) if tau>0 else sum(w*where(ix==j,d,st[2:]))],where(ix==j,d,st[2:])])')
    step('finish', 'lambda st,row: concatenate([[row[0],relax(st[1],st[2:],row[1]-st[0])],st[2:]])')
    step('advance', 'lambda prev,row,times,d: finish(fold(lambda st,j: event(st,times[j],j,d) if times[j]<=row[1] else st,concatenate([[0,prev[1]],prev[2:]]),argsort(times)),row)')
    step('move', 'lambda prev,row,d,thresholds: advance(prev,row,where(prev[2:]!=d,where((thresholds-prev[0])*(row[0]-thresholds)>=0,row[1]*(thresholds-prev[0])/(row[0]-prev[0]),1e6),1e6) if row[0]!=prev[0] else [1e6,1e6,1e6,1e6],d)')
    step('state', 'fold(lambda prev,row: move(prev,row,1 if row[0]>prev[0] else -1,up if row[0]>prev[0] else down),[-1800,-sum(w),-1,-1,-1,-1],history)')
    o = {'flux_density_t': 'state[1]+4e-7*pi*state[0]'}
    c = {k: v.tolist() if isinstance(v, np.ndarray) else v for (k, v) in c.items()}
    return dict(constants=c, steps=s, outputs=o)

def encode(m):
    return encode_original(m)
