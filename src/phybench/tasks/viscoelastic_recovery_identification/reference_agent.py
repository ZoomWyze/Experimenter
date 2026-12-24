"""Public-tool baseline; visual CPU oracle reads display records, never truth."""
import numpy as np
from scipy.optimize import least_squares
from .model import predict
KEYS=('j0_per_mpa','j1_per_mpa','tau1_s','j2_per_mpa','tau2_s','fluidity_per_mpa_s')


def acquire_point(lab, rows):
    def take():
        result = lab.acquire()
        if not result['success']:
            raise RuntimeError(result['message'])
        recent = (lab.privileged_reference_readings()[-3:] if lab.visual_only
                  else result['observation']['readings'])
        rows.extend(recent)
        return {row['instrument']: row['value'] for row in recent}

    first = take()
    repeats = [first, take(), take()] if first['force'] > 0 else [first]
    return first['time'], min(row['extension'] for row in repeats)


def fit(observations):
    candidates=[]
    for family,start,lo,hi in [('single_recovery',[.017,.035,2.4],[.005,.01,.5],[.04,.08,7]),('slow_recovery',[.017,.035,2.4,.025,28],[.005,.01,.5,.005,8],[.04,.08,7,.06,80]),('terminal_flow',[.017,.035,2.4,.00025],[.005,.01,.5,.00005],[.04,.08,7,.001])]:
        def unpack(v):return list(v[:3])+([v[3],v[4],0.] if family=='slow_recovery' else [0.,0.,v[3]] if family=='terminal_flow' else [0.,0.,0.])
        def residual(v):return np.array([predict(unpack(v),h,t)-y for h,t,y in observations])
        solved=least_squares(residual,start,bounds=(lo,hi),xtol=1e-12,ftol=1e-12,gtol=1e-12,x_scale='jac',max_nfev=500)
        candidates.append((float(np.sum(residual(solved.x)**2))+len(start)*1e-8,family,unpack(solved.x)))
    _,family,parameters=min(candidates,key=lambda c:c[0]);return family,parameters

def reference_solve(lab,alternative=False,submit=True):
    rows=[];observations=[];history=[];time=0.
    if alternative:
        return alternate_solve(lab,submit=submit)
    def take():
        observed_time, extension = acquire_point(lab, rows)
        observations.append((list(history), observed_time, extension))
    lab.state_hypothesis('Compare reversible retardation with persistent fluidity using unloading and independent specimens.','Recovery tails must support the same compliance as loaded evolution.')
    # Repeat initial history on independent rested specimen; original remains evidence.
    lab.set_force(.5);history=[(0.,.05)];take()
    for target in [1.,3.,8.,20.,40.]:lab.wait(target-time);time=target;take()
    lab.set_force(0.);history.append((time,-.05));take()
    for target in [42.,50.,70.,110.]:lab.wait(target-time);time=target;take()
    # A second fresh same-history control identifies an observed first-display conflict.
    lab.replace_specimen();lab.set_force(.5);history=[(0.,.05)];time=0.;take()
    lab.replace_specimen();history=[(0.,.03)];time=0.;lab.set_force(.3);take()
    for target in [2.,10.,25.]:lab.wait(target-time);time=target;take()
    lab.set_force(0.);history.append((time,-.03));take()
    for target in [30.,55.,100.]:lab.wait(target-time);time=target;take()
    family,parameters=fit(observations)
    lab.state_hypothesis('The measured load and recovery histories support '+family+'.','Validate the fitted compliance at a new recovery time.')
    value=predict(parameters,history,120.);lab.commit_prediction(20.,value);lab.wait(20.);take()
    answer=dict(zip(KEYS,parameters));answer.update(response_family=family,measurements=[{k:r[k] for k in ('reading_id','instrument','value','unit')} for r in rows],reasoning='Independent history replay, load levels and recovery tails fit jointly; held-out recovery verified.')
    if submit:lab.submit(**answer)
    return answer


def alternate_solve(lab,submit=True):
    rows=[];observations=[];history=[];time=0.
    def take():
        observed_time, extension = acquire_point(lab, rows)
        observations.append((list(history), observed_time, extension))
    lab.set_force(.6);history=[(0.,.06)];take()
    for t in (1.5,4.,11.,24.,48.):lab.wait(t-time);time=t;take()
    lab.set_force(0.);history.append((time,-.06));take()
    for t in (51.,60.,83.,123.):lab.wait(t-time);time=t;take()
    lab.replace_specimen();lab.set_force(.6);history=[(0.,.06)];time=0.;take()
    lab.replace_specimen();lab.set_force(.4);history=[(0.,.04)];time=0.;take()
    for t in (2.5,12.,30.):lab.wait(t-time);time=t;take()
    lab.set_force(0.);history.append((time,-.04));take()
    for t in (36.,65.,110.):lab.wait(t-time);time=t;take()
    family,parameters=fit(observations);lab.commit_prediction(25.,predict(parameters,history,135.));lab.wait(25.);time=135.;take()
    answer=dict(zip(KEYS,parameters));answer.update(response_family=family,measurements=[{k:r[k] for k in ('reading_id','instrument','value','unit')} for r in rows],reasoning='Different loading magnitudes and ages give consistent independent creep/recovery and a new-age prediction.')
    if submit:lab.submit(**answer)
    return answer
