"""Independent classical channels summed in conductivity space."""
import numpy as np
E=1.602176634e-19
THICKNESS_M=.0005
LENGTH_WIDTH_RATIO=3.

FAMILIES=('two_electron','electron_hole','three_channel')

def resistivity(field_t,density_fast,density_slow,mobility_fast,mobility_slow,carrier_family,density_middle=0.,mobility_middle=0.):
    b=np.asarray(field_t,dtype=float);nf=density_fast*1e20;ns=density_slow*1e20;uf=mobility_fast;us=mobility_slow
    if carrier_family not in FAMILIES:raise ValueError('unknown carrier family')
    ss=1. if carrier_family in ('electron_hole','three_channel') else -1.
    xx=E*(nf*uf/(1+(uf*b)**2)+ns*us/(1+(us*b)**2))
    xy=E*b*(-nf*uf**2/(1+(uf*b)**2)+ss*ns*us**2/(1+(us*b)**2))
    if carrier_family=='three_channel':
        nm=density_middle*1e20;um=mobility_middle
        xx+=E*nm*um/(1+(um*b)**2)
        xy-=E*b*nm*um**2/(1+(um*b)**2)
    return xx/(xx*xx+xy*xy),xy/(xx*xx+xy*xy)

def voltage(field_t,current_ma,density_fast,density_slow,mobility_fast,mobility_slow,carrier_family,contact_mix=0.,offset_mv=0.,density_middle=0.,mobility_middle=0.):
    xx,xy=resistivity(field_t,density_fast,density_slow,mobility_fast,mobility_slow,carrier_family,density_middle,mobility_middle)
    vx=current_ma*xx*LENGTH_WIDTH_RATIO/THICKNESS_M
    return vx,current_ma*xy/THICKNESS_M+contact_mix*vx+offset_mv

class TransportModel:
    def __init__(self,seed,difficulty):
        r=np.random.default_rng(np.random.SeedSequence([seed,85101]))
        self.parameters=dict(density_fast=float(r.uniform(.7,1.5)),density_slow=float(r.uniform(.8,1.8)),mobility_fast=float(r.uniform(1.8,2.8)),mobility_slow=float(r.uniform(.35,.65)),contact_mix=float(r.uniform(.015,.06)),offset_mv=float(r.uniform(-.6,.6)),carrier_family='two_electron',density_middle=0.,mobility_middle=0.)
        self.anomaly_sign=float(r.choice([-1,1]))
        if difficulty in ('L3', 'L4'):
            extra=np.random.default_rng(np.random.SeedSequence([seed,85108]))
            self.parameters.update(density_fast=float(extra.uniform(.7,1.3)),density_slow=float(extra.uniform(.8,1.5)),mobility_fast=float(extra.uniform(2.7,3.5)),mobility_slow=float(extra.uniform(.25,.45)),density_middle=float(extra.uniform(.6,1.2)),mobility_middle=float(extra.uniform(.9,1.4)),carrier_family='three_channel')
    def response(self,field,current):return voltage(field,current,**self.parameters)
    def truth(self):return dict(self.parameters)
