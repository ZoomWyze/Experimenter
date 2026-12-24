"""Rested pulses, replaceable modules and original-assembly response contract."""
from phybench.core.response_expression import LANGUAGE_HELP
from phybench.robot_free.measured_lab import number
from phybench.robot_free.research_lab import ResearchLab,DisplayReference,checked
from .model import BatteryModel,TIMES
from .evaluator import evaluate_episode,submission_problem
VISUAL_VIEWS=ResearchLab.views

class BatteryLab(ResearchLab):
    task_id='battery_polarization_diagnosis'
    operations=('measure_ocv','pulse','replace_module')
    measurement_units={'ocv_v':'V',**{f'voltage_{i}':'V' for i in range(9)}}
    measurement_views={name:'meter' for name in measurement_units}
    def __init__(self,**kwargs):
        super().__init__(**kwargs)
        self._model=BatteryModel(self.seed,self.difficulty)
    def public_setup(self):
        from .contract import PROMPT,INSTRUMENT_HELP
        return dict(goal=PROMPT,instructions=INSTRUMENT_HELP,
            operating_domain={'current_a':[.2,1.5],'time_s':[0,60],'conditioning_a':[0,1.5],'conditioning_s':[0,60],'rest_s':[0,60]},replacement_modules=['connector','cell'])
    def measure_ocv(self):
        def action():
            return self._acquire_values([('ocv_v',self._model.ocv,'V',4)],conditions={'mode':'open_circuit'},fault_channel='ocv_v',fault_offset=.018)
        return self._operation('measure_ocv',{},action)
    def pulse(self,current_a,duration_s,conditioning_a=0.,conditioning_s=0.,rest_s=0.):
        def action():
            current=number(current_a,.2,1.5,'current_a')
            duration=number(duration_s,1,60,'duration_s')
            prior=number(conditioning_a,0,1.5,'conditioning_a')
            pretime=number(conditioning_s,0,60,'conditioning_s')
            rest=number(rest_s,0,60,'rest_s')
            times=TIMES*duration/60
            voltages=self._model.voltage(current,times,conditioning_a=prior,conditioning_s=pretime,rest_s=rest)
            self._scene.update(current_a=current,duration_s=duration,conditioning_a=prior,conditioning_s=pretime,rest_s=rest,replacement=self._model.replacement)
            return self._acquire_values([(f'voltage_{i}',v,'V',4) for i,v in enumerate(voltages)],
                conditions=dict(mode='pulse',current_a=current,duration_s=duration,conditioning_a=prior,conditioning_s=pretime,rest_s=rest,times_s=times.tolist()),fault_channel='voltage_4',fault_offset=.018)
        return self._operation('pulse',dict(current_a=current_a,duration_s=duration_s,conditioning_a=conditioning_a,conditioning_s=conditioning_s,rest_s=rest_s),action)
    def replace_module(self,module):
        def action():
            if module not in ('cell','connector'):raise ValueError('module must be cell or connector.')
            if self._model.replacement is not None:raise ValueError('The sole replacement has been consumed.')
            self._model.replacement=module
            self._scene.update(replacement=module)
            return {'replaced':module,'remaining_spares':0}
        return self._operation('replace_module',{'module':module},action)
    def submit(self,fault,response_model,measurements=None,reasoning='',measurement_assessment=None):
        return self._submit_answer(dict(fault=fault,response_model=response_model,measurements=measurements,
                    reasoning=reasoning,measurement_assessment=measurement_assessment),submission_problem)
    def truth(self):return self._model.truth()

class BatteryVisualLab(BatteryLab):visual_only=True
def create_lab(**kwargs):return BatteryLab(**kwargs)
def create_visual_lab(**kwargs):return BatteryVisualLab(**kwargs)

def reference_solve(lab):
    import numpy as np
    from scipy.optimize import least_squares
    ref=DisplayReference(lab)
    ocv=ref.repeat('measure_ocv')['ocv_v']
    currents=np.array([.2,.7,1.5]);drop=[]
    for current in currents:
        measured=ref.repeat('pulse',current_a=float(current),duration_s=60.)
        drop.append(ocv-np.array([measured[f'voltage_{i}'] for i in range(9)]))
    drop=np.array(drop);i=currents[:,None];t=TIMES[None,:]
    rs0=float(np.mean(drop[:,0]/currents))
    def linear(p):
        rs,rp,tau=p
        return (i*(rs+rp*(-np.expm1(-t/tau)))-drop).ravel()
    one=least_squares(linear,[rs0,.15,.3],bounds=([.005,.001,.04],[.4,.4,2]),xtol=1e-12,gtol=1e-12,ftol=1e-12)
    def nonlinear(p):
        rs,rp,tau,rq,slow,power,scale=p
        drive=scale*np.arcsinh(i/scale);speed=np.sqrt(1+(i/scale)**2)
        return (i*rs+rp*drive*(-np.expm1(-t*speed/tau))+i*rq*(-np.expm1(-(t/slow)**power))-drop).ravel()
    fits=[least_squares(nonlinear,[rs0,.15,tau,.04,slow,.65,scale],
            bounds=([.005,.001,.04,0,2,.4,.1],[.4,.4,2,.12,35,1.2,2]),xtol=1e-12,ftol=1e-12,gtol=1e-12,max_nfev=1200)
          for tau,slow,scale in ((.25,8.,.3),(.5,16.,.6),(.2,12.,1.))]
    fit=min(fits,key=lambda row:np.linalg.norm(row.fun))
    if np.linalg.norm(one.fun)<=np.linalg.norm(fit.fun):
        rs,rp,tau=map(float,one.x);rq=0.;slow=10.;power=1.;scale=1.
        drive='current_a';speed='1'
    else:
        rs,rp,tau,rq,slow,power,scale=map(float,fit.x)
        drive='scale*log(current_a/scale+sqrt(1+(current_a/scale)**2))';speed='sqrt(1+(current_a/scale)**2)'
    fault='cell' if rp>.18 else 'connector'
    response={'constants':dict(ocv=ocv,rs=rs,rp=rp,tau=tau,rq=rq,slow=slow,power=power,scale=scale),
              'steps':[{'name':'drive','expression':drive},{'name':'speed','expression':speed},
                       {'name':'prior_drive','expression':drive.replace('current_a','conditioning_a')},
                       {'name':'prior_speed','expression':speed.replace('current_a','conditioning_a')},
                       {'name':'initial','expression':'rp*prior_drive*(1-exp(-conditioning_s*prior_speed/tau))*exp(-rest_s/tau)'},
                       {'name':'slow_history','expression':'rq*conditioning_a*(exp(-((time_s+rest_s)/slow)**power)-exp(-((time_s+rest_s+conditioning_s)/slow)**power))'}],
              'outputs':{'voltage_v':'ocv-current_a*rs-rp*drive*(1-exp(-time_s*speed/tau))-initial*exp(-time_s*speed/tau)-current_a*rq*(1-exp(-(time_s/slow)**power))-slow_history'}}
    ref.repeat('pulse',current_a=.7,duration_s=12.,conditioning_a=1.2,conditioning_s=7.,rest_s=.2)
    checked(lab.replace_module(fault))
    ref.repeat('pulse',current_a=1.,duration_s=60.)
    ref.submit(fault=fault,response_model=response)
    return lab.submitted_answer
