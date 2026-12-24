"""Finite conservative cells with optionally concentration-dependent circulation."""
from phybench.core.sparse_observation import sparse_fault
import json
from pathlib import Path
import numpy as np
from scipy.integrate import solve_ivp
VOLUMES=np.array([.4,.4,.2]);NOMINAL=np.array([1.,.5,.2,0.]);MODULES=('reagent','mixer','circulation')
FAULTS=('none','reagent','mixer','circulation','concentration_dependent_circulation')
LEVELS=('L1','L2','L3','L4')
def advance(parameters,state,*,flow=.4,feed=.6,speed=1.,duration=4.,sample_times=None):
    k,exchange,pocket=parameters[:3];alpha=parameters[3] if len(parameters)>3 else 0.
    times=np.array([0.,duration/2,duration]) if sample_times is None else np.asarray(sample_times,dtype=float)
    if not duration:
        states=np.repeat(np.asarray(state)[None,:,:],len(times),axis=0)
        return times,states,(states[:,0,:]+states[:,1,:])/2
    def rhs(t,y):
        c=y.reshape(3,4);dc=np.zeros((3,4))
        dc[0]+=flow/2*(np.array([2*feed,0,0,0])-c[0]);dc[1]+=flow/2*(np.array([0,2*feed,0,0])-c[1])
        flux=exchange*speed*(c[1]-c[0]);dc[0]+=flux;dc[1]-=flux
        total=max(0,float(c[1].sum()+c[2].sum()));effective=pocket/(1+alpha*total)
        flux=effective*(c[2]-c[1]);dc[1]+=flux;dc[2]-=flux
        reaction=k*np.maximum(c[:,0],0)*np.maximum(c[:,1],0)*VOLUMES
        dc[:,0]-=reaction;dc[:,1]-=reaction;dc[:,2]+=reaction
        return (dc/VOLUMES[:,None]).ravel()
    sol=solve_ivp(rhs,(0,duration),np.asarray(state).ravel(),t_eval=times,rtol=2e-8,atol=1e-10,method='LSODA')
    if not sol.success:raise ValueError('reactor integration failed')
    states=sol.y.T.reshape(len(times),3,4)
    return sol.t,states,(states[:,0,:]+states[:,1,:])/2
class Model:
    def __init__(self,seed,difficulty='L1'):
        self.seed=int(seed);self.difficulty=difficulty
        if difficulty not in LEVELS:raise ValueError('unsupported experiment configuration')
        self.config=json.loads((Path(__file__).parent/'configs/result_only_v3.json').read_text())
        cfg=self.config['sampling'];r=np.random.default_rng([self.seed,110231])
        self.initial=np.array([r.uniform(.8,1.2),r.uniform(.4,.6),r.uniform(.16,.24),0.])
        self.fault=str(r.choice(FAULTS[:4]))
        if self.fault!='none':self.initial[MODULES.index(self.fault)]*=cfg['fault_multipliers'][MODULES.index(self.fault)]
        if difficulty in ('L3','L4'):
            self.fault='concentration_dependent_circulation'
            self.initial=np.array([r.uniform(.8,1.2),r.uniform(.4,.6),r.uniform(.16,.24),r.uniform(*cfg['alpha_l_mol'])])
        self.current=self.initial.copy();self.anomalies=[]
    def display(self,value,index,point,channel):
        r=np.random.default_rng([self.seed,index,5110231]);selected=int(r.integers(1,3));instrument=int(r.integers(0,2))
        if self.difficulty in ('L2','L4') and sparse_fault(self.seed, 'reactor_mixing_diagnosis', index) and point==selected and channel==instrument:
            value+=float(r.choice([-1,1])*r.uniform(*self.config['observation']['offset_mol_l']));self.anomalies.append([index,point,channel])
        return round(float(value),4)
    def truth(self):
        k,m,h,alpha=self.initial
        return dict(fault=self.fault,reaction_rate=float(k),mixing_l_min=float(m),pocket_resistance_coefficients=[float(1/h),float(alpha/h)],initial_parameters=self.initial.tolist(),final_parameters=self.current.tolist())
