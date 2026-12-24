"""Fixed-SOC module diagnosis with nonlinear charge transfer and slow relaxation.

Large-signal kinetics and stretched relaxation are mechanistic surrogates, not
an identified electrochemical cell or a unique microscopic aging diagnosis.
"""
import numpy as np

TIMES=np.array([0.,.03,.1,.3,1.,3.,10.,30.,60.])
class BatteryModel:
    def __init__(self,seed,difficulty='L1'):
        self.difficulty=difficulty
        r=np.random.default_rng(np.random.SeedSequence([seed,719]))
        self.fault=('connector','cell')[int(r.integers(2))]
        self.ocv=float(r.uniform(3.65,3.95))
        self.cell_bulk=float(r.uniform(.015,.070))
        self.healthy_connector=float(r.uniform(.015,.030))
        self.connector=float(r.uniform(.04,.10)) if self.fault=='connector' else self.healthy_connector
        self.replacement_bulk=float(r.uniform(.015,.030))
        self.healthy_rs=self.cell_bulk+self.healthy_connector
        self.healthy_rp=float(r.uniform(.08,.12))
        self.rs=self.cell_bulk+self.connector
        self.rp=float(r.uniform(.24,.34)) if self.fault=='cell' else self.healthy_rp
        self.tau=float(r.uniform(.18,.55))
        self.rq=float(r.uniform(.025,.050)) if difficulty in ('L3','L4') else 0.
        self.tau_slow=float(r.uniform(7,16))
        # The available pulse range reaches the large-signal charge-transfer
        # regime, rather than only the indistinguishable linearized limit.
        self.current_scale=float(r.uniform(.18,.35)) if difficulty in ('L3','L4') else None
        self.relaxation_power=float(r.uniform(.55,.80)) if difficulty in ('L3','L4') else 1.
        self.replacement=None
    def voltage(self,current_a,time_s,*,conditioning_a=0.,conditioning_s=0.,rest_s=0.,original=False):
        rs=self.rs;rp=self.rp;rq=self.rq
        if not original:
            if self.replacement=='connector':rs=self.healthy_rs
            if self.replacement=='cell':rs=self.connector+self.replacement_bulk;rp=self.healthy_rp;rq=0.
        current=np.asarray(current_a);time=np.asarray(time_s)
        prior=np.asarray(conditioning_a);duration=np.asarray(conditioning_s);rest=np.asarray(rest_s)
        if self.current_scale is None:drive=current;speed=1.;prior_drive=prior;prior_speed=1.
        else:
            drive=self.current_scale*np.arcsinh(current/self.current_scale)
            speed=np.sqrt(1+(current/self.current_scale)**2)
            prior_drive=self.current_scale*np.arcsinh(prior/self.current_scale)
            prior_speed=np.sqrt(1+(prior/self.current_scale)**2)
        initial=rp*prior_drive*(-np.expm1(-duration*prior_speed/self.tau))*np.exp(-rest/self.tau)
        fast=rp*drive*(-np.expm1(-time*speed/self.tau))+initial*np.exp(-time*speed/self.tau)
        # Causal superposition of on/off current steps for a distributed RC
        # kernel. The same constant load history is independent of segmentation.
        def kernel(t):return -np.expm1(-(t/self.tau_slow)**self.relaxation_power)
        slow=rq*(current*kernel(time)+prior*(kernel(time+rest+duration)-kernel(time+rest)))
        return self.ocv-current*rs-fast-slow
    def truth(self):
        return dict(fault=self.fault,ocv_v=self.ocv,rs_ohm=self.rs,rp_ohm=self.rp,tau_s=self.tau,
                    rq_ohm=self.rq,tau_slow_s=self.tau_slow,current_scale_a=self.current_scale,
                    relaxation_power=self.relaxation_power,cell_bulk_ohm=self.cell_bulk,connector_ohm=self.connector,replacement=self.replacement)
