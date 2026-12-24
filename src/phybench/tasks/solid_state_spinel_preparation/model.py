"""Mass-conserving oxide reaction with cumulative product-layer resistance.

Kinetics are a declared teaching surrogate, not a fit to a real MgAl2O4 batch.
No spurious volatility of MgO or invented stable intermediate phases is used.
"""
import math
import numpy as np
MGO,ALUMINA,SPINEL=40.304,101.961,142.265

class SolidModel:
    def __init__(self,seed,difficulty='L1'):
        self.difficulty=difficulty
        r=np.random.default_rng(np.random.SeedSequence([seed,718]))
        self.active={'mgo':float(r.uniform(.84,.98)),'alumina':float(r.uniform(.84,.98))}
        # Feasible-powder prior, not a fitted commercial-material distribution.
        # An anchor defines one attainable quality window, never a required path.
        anchor=float(r.uniform(1250,1375))
        duration=float(r.uniform(4,7))
        self.initial_surface_area=float(r.uniform(3,5))
        self.reaction_activation=float(r.uniform(220000,330000))
        self.growth_activation=float(r.uniform(370000,510000))
        self.barrier_activation=float(r.uniform(100000,180000))
        barrier=float(r.uniform(.25,.55))
        # Both law families share the entire physical powder prior. An attainable
        # isothermal window is constructed for the transport-limited material.
        anchor_barrier=barrier*math.exp(self.barrier_activation/8.314462618*(1/(anchor+273.15)-1/1573.15))
        self.scale=(4.+anchor_barrier*4.**2)/(duration*self.thermal_factor(anchor,self.reaction_activation))
        area_dose_limit=(self.initial_surface_area/2.)**2-1
        self.growth_scale=area_dose_limit*float(r.uniform(.55,.80))/(duration*self.thermal_factor(anchor,self.growth_activation))
        self.transport_resistance=barrier if difficulty in ('L3','L4') else 0.
    @staticmethod
    def thermal_factor(temperature_c,activation):
        return math.exp(-activation/8.314462618*(1/(temperature_c+273.15)-1/1673.15))
    def rate(self,temperature_c):
        return self.scale*self.thermal_factor(temperature_c,self.reaction_activation)
    def barrier(self,temperature_c):
        return self.transport_resistance*math.exp(self.barrier_activation/8.314462618*(1/(temperature_c+273.15)-1/1573.15))
    def surface_area(self,batch):
        return self.initial_surface_area/math.sqrt(1+batch['growth_dose'])
    def reaction_extent_clock(self,dose,temperature_c=1300.):
        # Stable also at b=0. For nonnegative b, h never exceeds dose.
        return 2*dose/(1+math.sqrt(1+4*self.barrier(temperature_c)*dose))
    def advance(self,batch,temperature_c,hours):
        old=batch.get('progress',0.)
        b=self.barrier(temperature_c)
        dose=old+b*old**2+self.rate(temperature_c)*hours
        new=2*dose/(1+math.sqrt(1+4*b*dose))
        conversion=-math.expm1(-(new-old))
        delta=min(batch['mgo']/MGO,batch['alumina']/ALUMINA)*conversion
        batch['mgo']-=delta*MGO
        batch['alumina']-=delta*ALUMINA
        batch['spinel']+=delta*SPINEL
        batch['volatiles']=0.
        batch['clock']+=self.rate(temperature_c)*hours
        batch['progress']=new
        # Primary-particle coarsening survives regrinding and cooling.
        batch['growth_dose']+=self.growth_scale*self.thermal_factor(temperature_c,self.growth_activation)*hours
    def manufacturing_response(self,temperature1_c,hours1,temperature2_c,hours2):
        # Fresh, volatile-free stoichiometric active oxides; normalized retained
        # phase fractions are independent of the chosen total powder mass.
        batch=dict(mgo=MGO,alumina=ALUMINA,spinel=0.,volatiles=0.,clock=0.,growth_dose=0.)
        self.advance(batch,temperature1_c,hours1)
        self.advance(batch,temperature2_c,hours2)
        return dict(spinel_fraction=batch['spinel']/SPINEL,surface_area_m2_g=self.surface_area(batch))
    def truth(self):return dict(active_oxide_fraction=self.active,rate_scale=self.scale,transport_resistance=self.transport_resistance,initial_surface_area_m2_g=self.initial_surface_area,growth_scale=self.growth_scale,reaction_activation_j_mol=self.reaction_activation,growth_activation_j_mol=self.growth_activation,barrier_activation_j_mol=self.barrier_activation)
