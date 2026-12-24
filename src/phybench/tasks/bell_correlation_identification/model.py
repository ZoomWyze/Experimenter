"""Born probabilities for phase-controlled, spectrally unresolved photon pairs.

Each spectral component is a valid partially entangled two-qubit state. The
detector averages probabilities, not amplitudes, across unresolved wavelengths.
"""
import math
import numpy as np

class BellModel:
    def __init__(self, seed, difficulty='L1'):
        self.difficulty=difficulty
        rng=np.random.default_rng(np.random.SeedSequence([seed,717]))
        self.visibility=float(rng.uniform(.82,.96))
        self.rotation_deg=float(rng.uniform(-18,18))
        self.rate=float(rng.uniform(900,1700))
        self.entanglement_angle=float(rng.uniform(.40,.70))
        self.phase_offset=float(rng.uniform(-.40,.40))
        self.weight=float(rng.uniform(.35,.65))
        self.spectral_scales=(float(rng.uniform(.55,.80)),float(rng.uniform(1.25,1.65))) if difficulty in ('L3','L4') else (1.,1.)
        self.coherence=math.sin(2*self.entanglement_angle)*math.cos(self.phase_offset)
    def phase_coherence(self,phase_deg):
        phase=np.asarray(phase_deg)*math.pi/180
        s1,s2=self.spectral_scales
        return math.sin(2*self.entanglement_angle)*(self.weight*np.cos(s1*phase+self.phase_offset)+(1-self.weight)*np.cos(s2*phase+self.phase_offset))
    def correlation(self,alpha_deg,beta_deg,phase_deg=0.,retardance_deg=0.):
        a=np.asarray(alpha_deg)*math.pi/90
        b=(np.asarray(beta_deg)-self.rotation_deg)*math.pi/90
        phase=np.asarray(phase_deg)*math.pi/180
        retardance=np.asarray(retardance_deg)*math.pi/180
        amplitude=math.sin(2*self.entanglement_angle)
        terms=[]
        for scale in self.spectral_scales:
            p=scale*phase+self.phase_offset;c=scale*retardance
            terms.append(np.cos(a)*np.cos(b)*np.cos(c)+amplitude*np.sin(a)*(np.cos(p)*np.sin(b)-np.sin(p)*np.sin(c)*np.cos(b)))
        return self.visibility*(self.weight*terms[0]+(1-self.weight)*terms[1])
    def probabilities(self,alpha,beta,phase_deg=0.,retardance_deg=0.):
        e=float(self.correlation(alpha,beta,phase_deg,retardance_deg))
        local=self.visibility*math.cos(2*self.entanglement_angle)
        a=local*math.cos(alpha*math.pi/90)
        angle=retardance_deg*math.pi/180
        spectral_z=self.weight*math.cos(self.spectral_scales[0]*angle)+(1-self.weight)*math.cos(self.spectral_scales[1]*angle)
        b=local*math.cos((beta-self.rotation_deg)*math.pi/90)*spectral_z
        return np.array([1+a+b+e,1+a-b-e,1-a+b-e,1-a-b+e])/4
    def counts(self,alpha,beta,exposure,phase_deg=0.,retardance_deg=0.):
        return np.rint(self.rate*exposure*self.probabilities(alpha,beta,phase_deg,retardance_deg)).astype(int)
    def truth(self):
        return dict(visibility=self.visibility,rotation_deg=self.rotation_deg,rate_per_s=self.rate,
                    coherence=self.coherence,entanglement_angle=self.entanglement_angle,
                    phase_offset=self.phase_offset,spectral_weight=self.weight,spectral_scales=self.spectral_scales,
                    chsh_max=2*self.visibility*math.sqrt(1+self.coherence**2))
