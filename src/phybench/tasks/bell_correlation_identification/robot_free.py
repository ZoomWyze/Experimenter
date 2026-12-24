"""Independent acquisitions, immutable instrument events and public analyzers."""
from phybench.core.response_expression import LANGUAGE_HELP
from phybench.robot_free.measured_lab import number
from phybench.robot_free.research_lab import ResearchLab,DisplayReference,checked
from .model import BellModel
from .evaluator import evaluate_episode,submission_problem

VISUAL_VIEWS=ResearchLab.views
class BellLab(ResearchLab):
    task_id='bell_correlation_identification'
    operations=('set_analyzers','set_phase_plate','set_compensator','acquire')
    measurement_units={key:'counts' for key in ('pp','pm','mp','mm')}
    measurement_views={key:'meter' for key in measurement_units}
    def __init__(self,**kwargs):
        super().__init__(**kwargs)
        self._model=BellModel(self.seed,self.difficulty)
        self.alpha=self.beta=0.
        self.phase=0.
        self.retardance=0.
    def public_setup(self):
        from .contract import PROMPT,INSTRUMENT_HELP
        return {'goal':PROMPT,'instructions':INSTRUMENT_HELP}
    def set_phase_plate(self,phase_deg):
        def action():
            self.phase=round(number(phase_deg,0,360,'phase_deg'),2)
            self._scene.update(phase_deg=self.phase)
            return dict(phase_deg=self.phase)
        return self._operation('set_phase_plate',dict(phase_deg=phase_deg),action)
    def set_compensator(self,retardance_deg):
        def action():
            self.retardance=round(number(retardance_deg,0,360,'retardance_deg'),2)
            self._scene.update(retardance_deg=self.retardance)
            return dict(retardance_deg=self.retardance)
        return self._operation('set_compensator',dict(retardance_deg=retardance_deg),action)
    def set_analyzers(self,alpha_deg,beta_deg):
        def action():
            a=round(number(alpha_deg,0,180,'alpha_deg'),2)
            b=round(number(beta_deg,0,180,'beta_deg'),2)
            self.alpha,self.beta=a,b
            self._scene.update(alpha_deg=a,beta_deg=b)
            return dict(alpha_deg=a,beta_deg=b)
        return self._operation('set_analyzers',dict(alpha_deg=alpha_deg,beta_deg=beta_deg),action)
    def acquire(self,exposure_s=10.):
        def action():
            exposure=number(exposure_s,1,30,'exposure_s')
            counts=self._model.counts(self.alpha,self.beta,exposure,self.phase,self.retardance)
            values=[(key,value,'counts',0) for key,value in zip(self.measurement_units,counts)]
            # A sparse counter-gain error scales with exposure and cannot
            # manufacture a negative event count at a short integration time.
            return self._acquire_values(values,conditions=dict(alpha_deg=self.alpha,beta_deg=self.beta,phase_deg=self.phase,retardance_deg=self.retardance,exposure_s=exposure),fault_channel='pp',fault_offset=.06*float(counts[0]))
        return self._operation('acquire',dict(exposure_s=exposure_s),action)
    def submit(self,response_model,chsh_max,measurements=None,reasoning='',measurement_assessment=None):
        return self._submit_answer(dict(response_model=response_model,chsh_max=chsh_max,measurements=measurements,
                    reasoning=reasoning,measurement_assessment=measurement_assessment),submission_problem)
    def truth(self):return self._model.truth()

class BellVisualLab(BellLab):visual_only=True
def create_lab(**kwargs):return BellLab(**kwargs)
def create_visual_lab(**kwargs):return BellVisualLab(**kwargs)

def reference_solve(lab):
    import numpy as np
    import math
    from scipy.optimize import least_squares
    ref=DisplayReference(lab)
    def correlation():
        r=ref.repeat('acquire',exposure_s=30)
        return (r['pp']+r['mm']-r['pm']-r['mp'])/sum(r.values())
    coeff=[]
    for a,b in ((0,0),(0,45)):
        checked(lab.set_analyzers(a,b))
        coeff.append(correlation())
    visibility=float(np.linalg.norm(coeff));rotation=math.atan2(coeff[1],coeff[0])*90/math.pi
    checked(lab.set_analyzers(45.,rotation+45.))
    phases=np.linspace(0,2*math.pi,9);data=[]
    for phase in np.linspace(0,360,9):
        checked(lab.set_phase_plate(float(phase)));data.append(correlation()/visibility)
    data=np.array(data)
    one=least_squares(lambda p:p[0]*np.cos(phases+p[1])-data,[.85,0],bounds=([.4,-1.],[1.,1.]),xtol=1e-12,gtol=1e-12,ftol=1e-12)
    candidates=[]
    for s1 in (.6,.78):
        for s2 in (1.3,1.6):
            fit=least_squares(lambda p:p[0]*(p[2]*np.cos(p[3]*phases+p[1])+(1-p[2])*np.cos(p[4]*phases+p[1]))-data,
                [.85,0,.5,s1,s2],bounds=([.4,-1.,.2,.45,1.1],[1.,1.,.8,.9,1.8]),xtol=1e-12,gtol=1e-12,ftol=1e-12)
            candidates.append(fit)
    two=min(candidates,key=lambda row:np.linalg.norm(row.fun))
    amplitude,offset=map(float,one.x);weight=.5;s1=s2=1.
    if np.linalg.norm(two.fun)<np.linalg.norm(one.fun):amplitude,offset,weight,s1,s2=map(float,two.x)
    # Independent compensator conditions confirm the inferred spectral response;
    # these use ordinary displays and do not impose a candidate procedure.
    checked(lab.set_phase_plate(67.))
    for command in (81.,219.):
        checked(lab.set_compensator(command));correlation()
    model={'constants':dict(v=visibility,r=rotation,amplitude=amplitude,offset=offset,w=weight,s1=s1,s2=s2),
           'steps':[{'name':'a','expression':'alpha_deg*pi/90'},{'name':'b','expression':'(beta_deg-r)*pi/90'},
                    {'name':'p','expression':'phase_deg*pi/180'},
                    {'name':'c','expression':'retardance_deg*pi/180'},
                    {'name':'f1','expression':'cos(a)*cos(b)*cos(s1*c)+amplitude*sin(a)*(cos(s1*p+offset)*sin(b)-sin(s1*p+offset)*sin(s1*c)*cos(b))'},
                    {'name':'f2','expression':'cos(a)*cos(b)*cos(s2*c)+amplitude*sin(a)*(cos(s2*p+offset)*sin(b)-sin(s2*p+offset)*sin(s2*c)*cos(b))'}],
           'outputs':{'correlation':'v*(w*f1+(1-w)*f2)'}}
    ref.submit(response_model=model,chsh_max=2*visibility*math.sqrt(1+(amplitude*math.cos(offset))**2))
    return lab.submitted_answer
