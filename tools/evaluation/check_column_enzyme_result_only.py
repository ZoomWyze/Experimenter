"""CPU audit: actual products, public displayed data and held-condition fits.

Developer-only oracle; never candidate input or evidence of RTX/agent performance.
"""
from pathlib import Path
import argparse, importlib, json, sys, tempfile, time
import numpy as np
from scipy.optimize import least_squares, minimize

TASKS=('column_chromatography_prep','enzyme_fractionation_prep')
LEVELS=('L1','L2','L3','L4')

def api(task):return importlib.import_module('phybench.tasks.'+task+'.robot_free')
def call(lab,name,**kw):
    first=len(lab.reference_readings())
    r=getattr(lab,name)(**kw)
    if not r['success']:raise RuntimeError((name,r['message'],lab._calls))
    return r['observation'],lab.reference_readings()[first:]

def column_data(seed,level,tmp):
    lab=api(TASKS[0]).create_lab(seed=seed,difficulty=level,output_dir=tmp)
    data=[]
    for s in np.round(np.arange(.25,.801,.05),2):
        pairs=[]
        for _ in range(3):
            o,_=call(lab,'spot_sample');_,rows=call(lab,'develop_plate',spot_id=o['spot_id'],strength=float(s))
            pairs.append([r['value'] for r in rows if r['instrument']=='tlc_position_mm'])
        data.append([float(s),*np.median(pairs,axis=0).tolist()])
    return np.array(data),lab

def column_science(seed,level,tmp,cached=None):
    if cached is None:
        data,lab=column_data(seed,level,tmp)
        exposed=lab._model.tlc_anomaly_id is not None
    else:
        data=np.array(cached['data']);exposed=cached['disturbance_exposed']
    held_indices=[5]
    train=np.delete(data,held_indices,axis=0);hold=data[held_indices]
    x,y=train[:,0],train[:,1:]
    def baseline(p,xx):
        return 80/(1+np.exp(p[:2][None,:]-p[2:][None,:]*(xx[:,None]-.5)))
    fit=least_squares(lambda p:(baseline(p,x)-y).ravel(),[1,1,2,2],max_nfev=500)
    # Minimax refits both component parameters, with unbounded intercept/slopes;
    # acceptance uses the actual public +/-0.25 mm rounding envelope.
    def objective(p):return p[-1]
    z=np.r_[fit.x,np.max(abs(baseline(fit.x,x)-y))]
    opt=minimize(objective,z,method='SLSQP',bounds=[(-12,12)]*4+[(0,None)],
                 constraints=[{'type':'ineq','fun':lambda p:p[-1]-(baseline(p[:-1],x)-y).ravel()},
                              {'type':'ineq','fun':lambda p:p[-1]+(baseline(p[:-1],x)-y).ravel()}],
                 options={'maxiter':300,'ftol':1e-10})
    # Independent exact feasibility certificate: log((80/p)-1) must be affine
    # in strength. Interval intersections account for every rounded position.
    from scipy.optimize import linprog
    feasible=[]
    for col in (1,2):
        pos=train[:,col];lo=np.log(80/(pos+.25)-1);hi=np.log(80/(pos-.25)-1)
        design=np.c_[np.ones(len(x)),x-.5]
        res=linprog([0,0],A_ub=np.r_[design,-design],b_ub=np.r_[hi,-lo],bounds=[(None,None)]*2,method='highs')
        feasible.append(res.success)
    def corrected(p,xx):
        k=np.exp(p[0]-p[1]*(xx-.5));ratio=1.01+p[2]*np.exp(-((xx-p[4])/p[3])**2)
        return np.c_[80/(1+k),80/(1+k*ratio)]
    fits=[least_squares(lambda p:(corrected(p,x)-y).ravel(),[1.3,1.9,.4,.1,c],
            bounds=([-3,-5,.05,.05,.25],[4,8,1,.2,.8]),max_nfev=1200) for c in (.3,.45,.6,.75)]
    corr=min(fits,key=lambda f:np.sum(f.fun**2))
    held=float(np.max(abs(corrected(corr.x,hold[:,0])-hold[:,1:])))
    return dict(task=TASKS[0],seed=seed,level=level,baseline_best_max_mm=float(opt.x[-1]),
                baseline_feasible_at_half_division=all(feasible),baseline_envelope_mm=.25,
                corrected_held_max_mm=held,corrected_gate_mm=.5,
                passed=not all(feasible) and held<=.5,
                disturbance_exposed=exposed,
                data=data.tolist(),train_strengths=x.tolist(),held_strengths=hold[:,0].tolist(),
                corrected_parameters=corr.x.tolist(),minimax_optimizer_success=bool(opt.success))

def enzyme_data(seed,level,tmp):
    from phybench.tasks.enzyme_fractionation_prep.model import salt_mass
    rows=[];exposed=False
    # Separate finite episodes per temperature; each is within the same public
    # inventory and request budget. The aggregate is a developer model audit.
    grid_train=tuple(np.linspace(.25,.89,11))
    for t,grid in [(4.,grid_train),(8.,grid_train),(10.,grid_train),
                   (14.,grid_train),(16.,grid_train),(20.,grid_train),
                   (12.,(.30,.45,.60,.75,.85))]:
        lab=api(TASKS[1]).create_lab(seed=seed,difficulty=level,output_dir=tmp)
        def assay(b):
            values=[]
            for _ in range(2):
                o,_=call(lab,'take_sample',batch_id=b)
                _,r=call(lab,'assay',sample_id=o['sample_id'])
                values.append([r[0]['value'],r[2]['value']-r[1]['value']])
            if values[0]!=values[1]:
                o,_=call(lab,'take_sample',batch_id=b)
                _,r=call(lab,'assay',sample_id=o['sample_id'])
                values.append([r[0]['value'],r[2]['value']-r[1]['value']])
            return np.median(values,axis=0)
        initial=assay('feed')
        for s in grid:
            o,_=call(lab,'aliquot',batch_id='feed',volume_ml=.3);b=o['batch_id']
            call(lab,'set_temperature',batch_id=b,temperature=t)
            g=salt_mass(.3,0.,t,s);call(lab,'add_salt',batch_id=b,mass_g=g)
            obs=assay(b)
            rows.append(dict(t=t,s=s,dilution=.3/(.3+.54*g),protein=float(obs[0]),activity=float(obs[1]),
                             initial_protein=float(initial[0]),initial_activity=float(initial[1])))
        assert lab._calls<=200
        exposed|=lab.anomaly_used
    return rows,exposed

def enzyme_science(seed,level,tmp,cached=None):
    if cached is None:rows,exposed=enzyme_data(seed,level,tmp)
    else:rows,exposed=cached['data'],cached['disturbance_exposed']
    train=[r for r in rows if r['t']!=12];held=[r for r in rows if r['t']==12]
    observed=lambda rr:np.array([[r['protein'],r['activity']] for r in rr])
    # Fit initial concentrations as nuisance parameters, constrained by the
    # observed feed precision, rather than reading hidden protein arrays.
    ep=np.median([r['initial_activity']/.3 for r in rows]);hp=np.median([((r['initial_protein']-.01)/.1-ep)/2 for r in rows])
    def predict(p,rr,branch=None):
        e,h,theta,gl,gh=p[:5]
        result=[]
        for r in rr:
            gaps=np.array([gl,gh])
            if branch is not None:
                factor=(r['t']-4)/16 if branch else (20-r['t'])/16
                gaps=p[5]+(gaps-p[5])*factor
            thresholds=np.array([theta,theta-gaps[0],theta+gaps[1]])
            c=np.minimum(np.array([e,h,h])*r['dilution'],np.exp(18*(thresholds-r['s'])))
            result.append([.01+.1*sum(c),.3*c[0]])
        return np.array(result)
    low=[ep-.0002,hp-.0005,.25,.001,.001];high=[ep+.0002,hp+.0005,.8,.5,.5]
    base=least_squares(lambda p:(predict(p,train)-observed(train)).ravel(),[ep,hp,.54,.2,.2],bounds=(low,high),max_nfev=1000)
    # Invariant model output differs only through disclosed salt dilution. Fit
    # all legal thresholds, not just the sampled L1 .28..36 gap interval.
    bmax=float(np.max(abs(predict(base.x,train)-observed(train))))
    candidates=[]
    for branch in (0,1):
        fit=least_squares(lambda p:(predict(p,train,branch)-observed(train)).ravel(),
            [ep,hp,.54,.32,.32,.035],bounds=(low+[.001],high+[.1]),max_nfev=1500,ftol=1e-12,xtol=1e-12,gtol=1e-12)
        candidates.append((float(np.sum(fit.fun**2)),branch,fit))
    _,branch,fit=min(candidates,key=lambda c:c[0])
    # Readouts are rounded bins, not Gaussian noise. A minimax fit treats the
    # public half-division envelope uniformly across training conditions.
    anchor=fit.x.copy();scale=np.array([.001,.001,.01,.01,.01,.01])
    def scaled_residual(delta):return ((predict(anchor+scale*delta,train,branch)-observed(train))/.00005).ravel()
    z=np.r_[np.zeros(6),max(abs(scaled_residual(np.zeros(6))))]
    bounds=list(zip((np.array(low+[.001])-anchor)/scale,(np.array(high+[.1])-anchor)/scale))+[(0,None)]
    mm=minimize(lambda z:z[-1],z,method='SLSQP',bounds=bounds,
        constraints=[{'type':'ineq','fun':lambda z:z[-1]-scaled_residual(z[:-1])},
                     {'type':'ineq','fun':lambda z:z[-1]+scaled_residual(z[:-1])}],
        options={'maxiter':300,'ftol':1e-9})
    parameters=anchor+scale*mm.x[:-1] if mm.success else anchor
    error=float(np.max(abs(predict(parameters,held,branch)-observed(held))))
    # A robust invariant rejection certificate uses paired saturation and the
    # range of all model responses permitted by the tiny dilution difference:
    # |dA| <= .1*(E+2H)*|dilution difference| for temperature-independent theta.
    certificates=[]
    for a,b in zip(train[:11],train[-11:]):
        bound=.1*(ep+2*hp+.0005)*abs(a['dilution']-b['dilution'])+.0001
        certificates.append(abs(a['protein']-b['protein'])-bound)
    margin=max(certificates)
    return dict(task=TASKS[1],seed=seed,level=level,baseline_refit_max_au=bmax,
                invariant_rejection_margin_au=margin,baseline_envelope_au=.00005,
                corrected_held_max_au=error,corrected_gate_au=.0001,
                corrected_branch_good_temperature=20 if branch else 4,corrected_parameters=parameters.tolist(),
                corrected_fit_method='minimax rounded training displays',minimax_optimizer_success=bool(mm.success),
                passed=margin>0 and error<=.0001,disturbance_exposed=exposed,data=rows,
                collection='seven finite episodes, one per temperature; public median displays only',
                corrected_strict_gate_au=.0001,corrected_strict_passed=error<=.0001)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,required=True)
    p.add_argument('--seeds',type=int,default=100);p.add_argument('--science-only',action='store_true')
    p.add_argument('--reference-only',action='store_true')
    p.add_argument('--replay-data',type=Path,help='Refit saved public displays, no new physical collection')
    args=p.parse_args()
    args.out.mkdir(parents=True,exist_ok=True);start=time.monotonic()
    command=dict(argv=sys.orig_argv,cwd=str(Path.cwd()),python=sys.version,seed_range=[0,args.seeds-1],
                 mode='science-only' if args.science_only else 'reference-and-science',rtx='not_run',real_agent='not_run')
    cached={}
    if args.replay_data:
        import hashlib
        command['replayed_public_data']={'path':str(args.replay_data),'sha256':hashlib.sha256(args.replay_data.read_bytes()).hexdigest()}
        cached={(r['task'],r['level'],r['seed']):r for r in json.loads(args.replay_data.read_text(encoding='utf8'))}
    (args.out/'invocation.json').write_text(json.dumps(command,indent=2),encoding='utf8')
    matrix=[];science=[]
    with tempfile.TemporaryDirectory() as tmp:
        if not args.science_only:
            for task in TASKS:
                m=api(task)
                for level in LEVELS:
                    for visual in (False,True):
                        for seed in range(args.seeds):
                            lab=(m.create_visual_lab if visual else m.create_lab)(seed=seed,difficulty=level,output_dir=tmp)
                            try:
                                m.reference_solve(lab);r=m.evaluate_episode(lab,lab.submitted_answer)
                                row=dict(task=task,level=level,seed=seed,track='display-oracle' if visual else 'numeric',
                                         passed=r['passed'],scientific=r['outcome']['scientific_result_correct'],
                                         valid=r['valid'],budget_compliant=r['outcome']['budget_compliant'],
                                         calls=lab._calls,infra_error=None,failed=r['failed_gates'])
                            except Exception as e:row=dict(task=task,level=level,seed=seed,track='display-oracle' if visual else 'numeric',passed=False,calls=lab._calls,error=repr(e))
                            matrix.append(row)
                        print(task,level,visual,'pass',sum(r['passed'] for r in matrix[-args.seeds:]),'/',args.seeds,flush=True)
            (args.out/'reference-matrix.json').write_text(json.dumps(matrix,indent=2),encoding='utf8')
        for task,fn in ([] if args.reference_only else zip(TASKS,(column_science,enzyme_science))):
            for level in ('L3','L4'):
                for seed in range(args.seeds):
                    try:row=fn(seed,level,tmp,cached=cached.get((task,level,seed)))
                    except Exception as e:row=dict(task=task,seed=seed,level=level,passed=False,error=repr(e))
                    science.append(row)
                print(task,level,'science',sum(r['passed'] for r in science[-args.seeds:]),'/',args.seeds,flush=True)
    (args.out/'science.json').write_text(json.dumps(science,indent=2),encoding='utf8')
    result=dict(reference_total=len(matrix),reference_pass=sum(r['passed'] for r in matrix),science_total=len(science),science_pass=sum(r['passed'] for r in science),elapsed_seconds=time.monotonic()-start)
    result['exit_code']=int(result['reference_pass']!=len(matrix) or result['science_pass']!=len(science))
    (args.out/'summary.json').write_text(json.dumps(result,indent=2),encoding='utf8');print(json.dumps(result),flush=True)
    return result['exit_code']
if __name__=='__main__':raise SystemExit(main())
