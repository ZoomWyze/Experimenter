"""Conservative S -> I -> P assay with optionally inhibited reporter kinetics."""
import copy,json
from pathlib import Path
import numpy as np
from scipy.integrate import solve_ivp
from scipy.optimize import brentq
from phybench.core.sparse_observation import sparse_fault
NOMINAL_REPORTER=.05
LEVELS=('L1','L2','L3','L4')
REPORTER_STATES=('healthy','reduced_capacity','substrate_inhibition')
def progress(parameters,*,concentration=.6,reporter_dose=1.,preincubation=0.,target_dose=1.,mode='reaction',duration=120.,sample_times=None):
    vmax,tau,capacity=parameters[:3];inhibition=parameters[3] if len(parameters)>3 else 0.
    times=np.array([0.,.25,.5,1.])*duration if sample_times is None else np.asarray(sample_times,dtype=float)
    if len(times)<2 or times[0]!=0 or times[-1]!=duration or np.any(np.diff(times)<=0):
        raise ValueError('sample times must increase from zero to duration')
    active=1-.8*np.exp(-preincubation/tau)
    if mode=='challenge':
        def remaining(t):
            if not t:return concentration
            def elapsed(x):return (.05*np.log(concentration/x)+concentration-x+inhibition*(concentration**2-x*x)/2)/(capacity*reporter_dose)
            if elapsed(1e-14)<t:return 0.
            return brentq(lambda x:elapsed(x)-t,1e-14,concentration,xtol=1e-13)
        i=np.array([remaining(t) for t in times]);a=1-(1-active)*np.exp(-times/tau)
        return times,np.array([a,np.zeros(len(times)),i,concentration-i])
    def rhs(t,y):
        a,s,i,product=y;s=max(s,0);i=max(i,0)
        v=a*vmax*target_dose*s/(.2+s)
        w=capacity*reporter_dose*i/(.05+i+inhibition*i*i)
        return [(1-a)/tau,-v,v-w,w]
    result=solve_ivp(rhs,(0,duration),[active,concentration,0.,0.],t_eval=times,rtol=2e-8,atol=1e-10,method='LSODA')
    if not result.success:raise ValueError('reaction integration failed')
    return result.t,result.y
class Model:
    def __init__(self,seed,difficulty='L1'):
        self.seed=int(seed);self.difficulty=difficulty
        if difficulty not in LEVELS:raise ValueError('unsupported experiment configuration')
        self.config=json.loads((Path(__file__).parent/'configs/result_only_v3.json').read_text())
        c=self.config['sampling'];r=np.random.default_rng([self.seed,110131])
        self.reporter_state=str(r.choice(REPORTER_STATES[:2]));self.activation=str(r.choice(['rapid','slow']))
        vmax=r.uniform(*c['vmax']);tau=r.uniform(*(c['rapid_tau_s'] if self.activation=='rapid' else c['slow_tau_s']))
        capacity=r.uniform(*(c['healthy_capacity'] if self.reporter_state=='healthy' else c['reduced_capacity']));q=0.
        if difficulty in ('L3','L4'):
            self.reporter_state='substrate_inhibition';capacity=r.uniform(*c['healthy_capacity']);q=r.uniform(*c['inhibition_per_mm'])
        self.initial=np.array([vmax,tau,capacity,q],dtype=float);self.current=self.initial.copy();self.anomalies=[]
    def display(self,value,index,point,points=4):
        r=np.random.default_rng([self.seed,index,5110131]);selected=int(r.integers(1,points))
        # Guarantee one visible cursor fault in the first eligible trace while
        # preserving a deterministic interior point and a resolvable offset.
        if self.difficulty in ('L2','L4') and sparse_fault(self.seed,'coupled_assay_diagnosis',index) and point==selected:
            value+=float(r.choice([-1,1])*r.uniform(*self.config['observation']['offset_au']));self.anomalies.append([index,point])
        return round(float(value),4)
    def truth(self):
        v,t,c,q=self.initial
        return dict(vmax=float(v),activation_s=float(t),reporter_state=self.reporter_state,activation=self.activation,
                    reporter_rate_coefficients=[float(.05/c),float(1/c),float(q/c)],initial_parameters=self.initial.tolist(),final_parameters=self.current.tolist())
