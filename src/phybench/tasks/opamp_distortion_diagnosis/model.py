"""Single-pole closed-loop dynamics with slew and asymmetric rail limits."""
from __future__ import annotations
import math
import numpy as np
import json
from pathlib import Path
FAULTS=('normal','slow_opamp','feedback','supply','frequency_dependent_feedback')
SCOPE_FIELDS=('input_peak_v','output_fundamental_v','output_max_v','output_min_v','slope_v_per_us','phase_deg')

def phase_constants(parameters):
    p=parameters
    return [p['gain']/(2*math.pi*p['ft']),1/(2*math.pi*p['extra_pole_hz']) if p.get('extra_pole_hz') else 0.]

def inverse_gain_coefficients(parameters):
    p=parameters;fc=p['ft']/p['gain'];a=(10000/fc)**2;b=(10000/p['extra_pole_hz'])**2 if p.get('extra_pole_hz') else 0.
    return [1/p['gain']**2,(a+b)/p['gain']**2,a*b/p['gain']**2]

class OpampDistortionDiagnosisModel:
    def __init__(self, *, seed, difficulty=None):
        self.seed,self.difficulty=int(seed),str(difficulty or 'L1').upper()
        if self.difficulty not in ('L1','L2','L3','L4'):raise ValueError('unsupported experiment configuration')
        self.config=json.loads((Path(__file__).parent/'configs/result_only_v3.json').read_text())
        cfg=self.config['sampling'];rng=np.random.default_rng([self.seed,120231])
        self.nominal=dict(gain=float(rng.uniform(*cfg['normal_gain'])),ft=float(rng.uniform(*cfg['normal_ft_hz'])),
                          sr=float(rng.uniform(*cfg['normal_slew_v_us'])),positive=12.,negative=-12.,extra_pole_hz=0.)
        self.parameters=dict(self.nominal);self.source_gain=float(rng.uniform(.98,1.02))
        self.fault=str(rng.choice(FAULTS[:4]))
        if self.fault=='slow_opamp':self.parameters.update(ft=float(rng.uniform(*cfg['slow_ft_hz'])),sr=float(rng.uniform(*cfg['slow_slew_v_us'])))
        elif self.fault=='feedback':self.parameters['gain']=float(rng.uniform(*cfg['fault_gain']))
        elif self.fault=='supply':self.parameters['positive']=float(rng.uniform(*cfg['fault_positive_v']))
        if self.difficulty in ('L3','L4'):
            self.fault='frequency_dependent_feedback';self.parameters=dict(self.nominal)
            self.parameters['extra_pole_hz']=float(rng.uniform(*cfg['extra_pole_hz']))
        self.initial_parameters=dict(self.parameters);self.anomalies=[];self.anomaly_id=None

    def trace(self, frequency, amplitude, *, parameters=None, steps_per_cycle=1024):
        p=self.parameters if parameters is None else parameters
        tau=p['gain']/(2*math.pi*p['ft'])
        pole=p.get('extra_pole_hz',0.);tau2=1/(2*math.pi*pole) if pole else 0.
        internal=amplitude*self.source_gain*p['gain']/math.sqrt(1+(2*math.pi*frequency*tau)**2)
        if internal<min(p['positive']-2,abs(p['negative']+2)) and 2*math.pi*frequency*internal<p['sr']*1e6:
            # Exact steady linear response when rail and slew constraints are inactive.
            transfer=p['gain']/(1+2j*math.pi*frequency*tau)/(1+2j*math.pi*frequency*tau2)
            times=np.linspace(0,1/frequency,257);inp=amplitude*self.source_gain*np.sin(2*np.pi*frequency*times)
            out=amplitude*self.source_gain*np.imag(transfer*np.exp(2j*np.pi*frequency*times));peak=amplitude*self.source_gain*abs(transfer)
            return dict(time_us=(times*1e6).tolist(),input_v=inp.tolist(),output_v=out.tolist(),
                input_peak_v=round(amplitude*self.source_gain,3),output_fundamental_v=round(peak,3),
                output_max_v=round(peak,3),output_min_v=round(-peak,3),slope_v_per_us=round(2*math.pi*frequency*peak/1e6,3),phase_deg=round(math.degrees(np.angle(transfer)),1))
        dt=min(1/(frequency*steps_per_cycle),tau/20)
        count=int(math.ceil(1/frequency/dt))
        dt=1/frequency/count
        settle=max(4*count,int(math.ceil(12*max(tau,tau2)/dt)))
        y=0.; z=0.; values=[]; times=[]
        limit=p['sr']*1e6*dt
        decay=-math.expm1(-dt/tau)
        for i in range(settle+count):
            t=i*dt
            vin=amplitude*self.source_gain*math.sin(2*math.pi*frequency*t)
            delta=max(-limit,min(limit,(p['gain']*vin-y)*decay))
            y=max(p['negative']+2,min(p['positive']-2,y+delta))
            z=z+(y-z)*(-math.expm1(-dt/tau2)) if tau2 else y
            if i>=settle:
                times.append(t-settle*dt); values.append(z)
        t,out=np.asarray(times),np.asarray(values)
        inp=amplitude*self.source_gain*np.sin(2*np.pi*frequency*(t+settle*dt))
        basis=np.column_stack((np.sin(2*np.pi*frequency*t),np.cos(2*np.pi*frequency*t),np.ones(len(t))))
        fit=np.linalg.lstsq(basis,out,rcond=None)[0]
        sample=np.linspace(0,count-1,257).astype(int)
        return {'time_us':(t[sample]*1e6).tolist(),'input_v':inp[sample].tolist(),'output_v':out[sample].tolist(),
                'input_peak_v':round(amplitude*self.source_gain,3),
                'output_fundamental_v':round(float(np.hypot(fit[0],fit[1])),3),
                'output_max_v':round(float(out.max()),3),'output_min_v':round(float(out.min()),3),
                'slope_v_per_us':round(float(np.max(np.abs(np.diff(out)))/dt/1e6),3),
                'phase_deg':round(float(np.degrees(np.arctan2(fit[1],fit[0]))),1)}

    def step_response(self):
        """Calibrated bipolar overdrive at the accessible pre-feedback test point.

        A +/-2 V internal service source drives g*2 beyond both clipping rails.
        The measured initial slope is bounded by slew; at these settings the
        unconstrained initial slope exceeds slew for every supported component.
        The 1 ms dwell exceeds 12 time constants and reaches each clipping rail.
        """
        p=self.parameters;tau=p['gain']/(2*math.pi*p['ft'])
        return dict(step_slew_v_per_us=round(min(p['sr'],2*p['gain']/tau/1e6),3),
                    positive_clip_v=round(min(2*p['gain'],p['positive']-2),3),
                    negative_clip_v=round(max(-2*p['gain'],p['negative']+2),3))

    def replace(self,module):
        for key in {'opamp':('ft','sr'),'feedback':('gain','extra_pole_hz'),'supply':('positive','negative')}[module]:
            self.parameters[key]=self.nominal[key]

    def truth(self):
        return {'fault':self.fault,'initial_parameters':dict(self.initial_parameters),
                'phase_time_constants_s':phase_constants(self.initial_parameters),
                'parameters':dict(self.parameters),'inverse_gain_squared_coefficients':inverse_gain_coefficients(self.initial_parameters)}
