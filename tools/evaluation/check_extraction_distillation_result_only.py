"""Four-level preparation audit, real disturbed acquisition, refits and baselines.

No provider/GPU calls. Visual references are privileged CPU display oracles.
"""
from __future__ import annotations
import argparse
import importlib
import json
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares, minimize, linprog

TASKS = ('acid_base_liquid_liquid_extraction', 'batch_distillation_prep')


def call(lab, name, **args):
    result = getattr(lab, name)(**args)
    if not result['success']:
        raise RuntimeError((name, result))
    return result['observation']


def extraction_science(seed, level, output):
    """Refit arbitrary shared K,pKa to cross-pH repeat distributions, not labels."""
    api = importlib.import_module('phybench.tasks.'+TASKS[0]+'.robot_free')
    lab = api.create_lab(seed=seed, difficulty=level, output_dir=output)
    train, heldout, raw = [], [], []
    for ph in (4.5,5.,5.6,6.1,4.8,5.3):
        call(lab,'set_ph',ph=ph);call(lab,'add_solvent',volume_ml=1.)
        call(lab,'equilibrate',seconds=10)
        masses = []
        for phase in ('organic','aqueous'):
            values = []
            for _ in range(3):
                row = call(lab,'assay_phase',phase=phase)
                raw.append(row)
                values.append([row['a_mg'],row['b_mg']])
            masses.append(np.median(values,axis=0))
        # Interval propagation of the actual 0.001 mg instrument divisions.
        organic, aqueous = masses
        a, b = float(organic[0]), float(aqueous[0])
        inverse_d = b/(20*a)
        lower = max(0.,b-.0005)/(20*(a+.0005))
        upper = (b+.0005)/(20*(a-.0005))
        row = {'ph':ph,'organic_a_mg':a,'aqueous_a_mg':b,'inverse_d':inverse_d,
               'inverse_d_lower':lower,'inverse_d_upper':upper}
        (train if len(train)<4 else heldout).append(row)
        call(lab,'separate',destination='product')
    t = 10.**(5-np.array([r['ph'] for r in train]))
    y = np.array([r['inverse_d'] for r in train])
    half = np.array([max(r['inverse_d']-r['inverse_d_lower'],r['inverse_d_upper']-r['inverse_d']) for r in train])
    # Unrestricted affine coefficients include every legal monoprotic model,
    # even negative/unphysical ones; residual is in instrument-error units.
    design = np.column_stack((np.ones(len(t)),t))
    fit = linprog([0.,0.,1.],A_ub=np.r_[np.c_[design,-half],np.c_[-design,-half]],
                  b_ub=np.r_[y,-y],bounds=[(None,None),(None,None),(0,None)],method='highs')
    if not fit.success: raise RuntimeError(fit.message)
    corrected = np.linalg.lstsq(np.column_stack((design,t*t)),y,rcond=None)[0]
    errors, covered = [], []
    quadratic = np.column_stack((design,t*t))
    train_lo = np.array([r['inverse_d_lower'] for r in train])
    train_hi = np.array([r['inverse_d_upper'] for r in train])
    for row in heldout:
        tt = 10.**(5-row['ph'])
        inverse = float(corrected@[1.,tt,tt*tt])
        total = row['organic_a_mg']+row['aqueous_a_mg']
        predicted = total/(1+20*inverse)
        row['predicted_organic_a_mg'] = predicted
        row['prediction_error_mg'] = abs(predicted-row['organic_a_mg'])
        # Propagate the actual displayed half-divisions through every shared
        # coefficient consistent with TRAINING data. Do not pick a tolerance
        # from seed performance or fit to held-out values.
        vector = np.array([1.,tt,tt*tt])
        constraints = dict(A_ub=np.r_[quadratic,-quadratic], b_ub=np.r_[train_hi,-train_lo],
                           bounds=[(0,None)]*3, method='highs')
        low = linprog(vector,**constraints)
        high = linprog(-vector,**constraints)
        if not low.success or not high.success:raise RuntimeError('inconsistent calibrated response intervals')
        interval = [(total-.001)/(1+20*(-high.fun)), (total+.001)/(1+20*low.fun)]
        row['predicted_organic_interval_mg'] = interval
        row['display_interval_covered'] = bool(interval[0] <= row['organic_a_mg']+.0005
                                                and interval[1] >= row['organic_a_mg']-.0005)
        covered.append(row['display_interval_covered'])
        errors.append(row['prediction_error_mg'])
    all_rows = train+heldout
    all_t = 10.**(5-np.array([r['ph'] for r in all_rows]))
    all_design = np.column_stack((np.ones(len(all_t)),all_t,all_t*all_t))
    joint = linprog(np.zeros(3),A_ub=np.r_[all_design,-all_design],
                    b_ub=np.r_[[r['inverse_d_upper'] for r in all_rows],
                               [-r['inverse_d_lower'] for r in all_rows]],
                    bounds=[(0,None)]*3,method='highs')
    return {'task':TASKS[0],'version':'3.0','level':level,'seed':seed,
            'acquisition':'actual-public-tools-quantized-displays',
            'baseline_best_max_half_divisions':float(fit.x[-1]),
            'baseline_rejected':bool(fit.x[-1]>1.),
            'corrected_parameters_inverse_d':corrected.tolist(),
            'corrected_heldout_max_error_mg':max(errors),
            'corrected_acceptance':'training-derived calibrated interval covers heldout display; one shared quadratic fits all intervals',
            'corrected_joint_interval_feasible':joint.success,
            'corrected_passed':bool(all(covered) and joint.success),
            'training':train,'heldout':heldout,'raw_readings':raw,
            'outlier_events_exposed':sum(r['anomaly'] for r in lab._displayed),
            'requests':len([e for e in lab.transcript if e['type']=='tool_call'])}


def distillation_science(seed, level, output):
    """Best free constant relative volatility versus a composition-dependent law.

    Fit cut AND retained-still compositions; new shorter cuts are held out.
    Calibration is display-derived. Fits see no hidden episode parameters.
    """
    api = importlib.import_module('phybench.tasks.'+TASKS[1]+'.robot_free')
    from phybench.tasks.batch_distillation_prep.model import advance_still, ALPHA
    lab = api.create_lab(seed=seed,difficulty=level,output_dir=output)
    raw = []
    def assay(source,fid=None):
        sid = call(lab,'take_sample',source=source,fraction_id=fid)['sample_id']
        call(lab,'measure_refractive_index',sample_id=sid)
        value = lab.reference_readings()[-1]['value']
        raw.append({'source':source,'fraction_id':fid,'sample_id':sid,'value':value})
        return value
    standards = [assay(s) for s in ('standard_000','standard_050','standard_100')]
    offset, slope = standards[0], standards[2]-standards[0]
    x0 = (assay('still')-offset)/slope
    call(lab,'set_cooling',enabled=True);call(lab,'set_power',power_w=250.)
    call(lab,'wait',seconds=60.);call(lab,'set_power',power_w=80.)
    observations = []
    for fid,duration in enumerate((100.,100.,100.,100.,65.,80.)):
        call(lab,'set_receiver',receiver_id=fid)
        call(lab,'wait',seconds=duration)
        ri = [assay('fraction',fid) for _ in range(3)]
        still = assay('still')
        observations.append({'duration_s':duration,'distilled_moles':duration*80*.6/40000,
            'cut_x':(float(np.median(ri))-offset)/slope,'still_x':(still-offset)/slope})
    call(lab,'set_power',power_w=0.)
    def predict(p, corrected):
        n,a = .998,.998*p[0]  # one physical 0.2 mL feed aliquot
        values = []
        alpha, interaction = (ALPHA,p[1]) if corrected else (np.exp(p[1]),0.)
        for row in observations:
            amount = row['distilled_moles']
            # A coarser, independently chosen RK4 step is well below display
            # error; physical runtime uses max_step=.0005.
            n,a,da = advance_still(n,a,amount,interaction,alpha=alpha,max_step=.002)
            values.append((da/amount,a/n))
            # One retained-still aliquot after each cut; fraction sampling
            # affects the receiver only and does not return to the still.
            x = a/n; n-=.002; a-=x*.002
        return np.array(values)
    measured = np.array([[r['cut_x'],r['still_x']] for r in observations])
    # 0.002 in x conservatively includes RI half-divisions, two-standard
    # calibration propagation (slope >=.06), and cut/still quantization.
    tolerance = .002
    # Global exclusion independent of the numerical optimizer: for an ideal
    # liquid, integrating Rayleigh gives one constant alpha. For fixed initial
    # composition the mean cut composition increases monotonically in alpha;
    # for fixed alpha it increases monotonically in initial composition.
    # Extremizing over BOTH display intervals therefore gives a necessary alpha
    # interval per cut. Disjoint intervals exclude every positive constant alpha,
    # not just a fitted value or the original parameter range.
    def alpha_from_cut(start_x,cut_x,n,amount):
        end_x=(n*start_x-amount*cut_x)/(n-amount)
        log_ratio=np.log((n-amount)/n)
        return float((np.log(end_x/start_x)+log_ratio)/
                     (log_ratio+np.log((1-end_x)/(1-start_x))))
    alpha_intervals=[]
    n,start=.998,x0
    for row in observations[:4]:
        d=row['distilled_moles'];cut=row['cut_x']
        lo=alpha_from_cut(start+tolerance,cut-tolerance,n,d)
        hi=alpha_from_cut(start-tolerance,cut+tolerance,n,d)
        alpha_intervals.append([lo,hi])
        n-=d+.002;start=row['still_x']
    global_excluded=max(r[0] for r in alpha_intervals)>min(r[1] for r in alpha_intervals)
    # Relax original certified alpha to ANY constant within a very broad range;
    # monotone ideal enrichment outside this range cannot cover these cut data.
    bounds = [(max(.001,x0-.002),min(.999,x0+.002)),(np.log(.02),np.log(50.)),(0.,1.)]
    def constraints(p):
        residual = (predict(p[:2],False)[:4]-measured[:4]).ravel()
        return np.r_[p[2]-residual,p[2]+residual]
    guess = least_squares(lambda p:(predict(p,False)[:4]-measured[:4]).ravel(),
                          [x0,np.log(1.6)],bounds=([bounds[0][0],bounds[1][0]],[bounds[0][1],bounds[1][1]]))
    initial = [*guess.x,float(np.max(np.abs(predict(guess.x,False)[:4]-measured[:4])))+.001]
    baseline = minimize(lambda p:p[2],initial,bounds=bounds,constraints={'type':'ineq','fun':constraints},
                        method='SLSQP',options={'ftol':1e-10,'maxiter':150})
    if not baseline.success: raise RuntimeError(baseline.message)
    corrected = least_squares(lambda p:(predict(p,True)[:4]-measured[:4]).ravel(),[x0,1.2],
                              bounds=([bounds[0][0],0.],[bounds[0][1],2.]),xtol=1e-11,ftol=1e-11,gtol=1e-11)
    predictions = predict(corrected.x,True)
    held_error = float(np.max(np.abs(predictions[4:]-measured[4:])))
    return {'task':TASKS[1],'version':'3.0','level':level,'seed':seed,
            'acquisition':'actual-public-tools-quantized-displays',
            'baseline_best_max_residual_x':float(baseline.x[2]),'baseline_tolerance_x':tolerance,
            'baseline_parameters_initial_x_alpha':[float(baseline.x[0]),float(np.exp(baseline.x[1]))],
            'baseline_positive_constant_alpha_intervals':alpha_intervals,
            'baseline_global_interval_exclusion':bool(global_excluded),
            'baseline_rejected':bool(baseline.x[2]>tolerance and global_excluded),
            'corrected_parameters_initial_x_interaction':corrected.x.tolist(),
            'corrected_heldout_max_error_x':held_error,'corrected_tolerance_x':tolerance,
            'corrected_passed':held_error<=tolerance,
            'observations':observations,'predictions':predictions.tolist(),'raw_readings':raw,
            'outlier_events_exposed':sum(bad for _,bad in lab._model._ri_cache.values()),
            'requests':len([e for e in lab.transcript if e['type']=='tool_call']),
            'samples_used':len(lab.samples)}


def baseline_product(api, lab, random_recipe):
    rng = np.random.default_rng(lab.seed+92117)
    if lab.task_id == TASKS[0]:
        ph = float(rng.uniform(4.5,6.)) if random_recipe else 5.0
        for _ in range(3):
            call(lab,'set_ph',ph=ph);call(lab,'add_solvent',volume_ml=10.)
            call(lab,'equilibrate',seconds=10);call(lab,'separate',destination='product')
    else:
        call(lab,'set_cooling',enabled=True);call(lab,'set_power',power_w=250.)
        call(lab,'wait',seconds=60.);call(lab,'set_power',power_w=80.)
        for fid in range(4):
            call(lab,'set_receiver',receiver_id=fid);call(lab,'wait',seconds=100.)
        call(lab,'set_power',power_w=0.)
        for fid in range(4):
            volume = round(float(rng.uniform(.2,12.)),1) if random_recipe else 12.
            call(lab,'transfer_fraction',fraction_id=fid,volume_ml=volume)
        call(lab,'mix_product')
    call(lab,'submit')
    return api.evaluate_episode(lab,lab.submitted_answer)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--reference-seeds',type=int,default=20)
    parser.add_argument('--science-seeds',type=int,default=30)
    parser.add_argument('--baseline-seeds',type=int,default=100)
    args = parser.parse_args(); out=args.output;out.mkdir(parents=True,exist_ok=True)
    rows,science,baselines=[],[],[]
    for seed in range(args.science_seeds):
        for level in ('L3','L4'):
            science.extend([extraction_science(seed,level,out/'science'),distillation_science(seed,level,out/'science')])
    for task in TASKS:
        api=importlib.import_module('phybench.tasks.'+task+'.robot_free')
        for level in ('L1','L2','L3','L4'):
            for visual in (False,True):
                for seed in range(args.reference_seeds):
                    lab=(api.create_visual_lab if visual else api.create_lab)(seed=seed,difficulty=level,output_dir=out/'reference')
                    api.reference_solve(lab);result=api.evaluate_episode(lab,lab.submitted_answer)
                    row={'task':task,'version':result['version'],'level':level,'seed':seed,
                         'track':'cpu-display-oracle' if visual else 'numeric-reference',
                         'scientific_result_correct':result['outcome']['scientific_result_correct'],
                         'complete_task_success':result['passed'],'valid':result['valid'],
                         'budget_compliant':result['outcome']['budget_compliant'],'infra_error':None,
                         'requests':result['diagnostics']['tool_requests'],
                         'anomaly_exposed':lab._anomaly_used if task==TASKS[0] else lab._model.anomaly_id is not None}
                    rows.append(row)
                    if seed==0:
                        episode=out/'sample-episodes'/task/level/row['track'];episode.mkdir(parents=True,exist_ok=True)
                        (episode/'result.json').write_text(json.dumps(result,indent=2),encoding='utf8')
                        (episode/'transcript.json').write_text(json.dumps(lab.transcript,indent=2),encoding='utf8')
            for random_recipe in (False,True):
                passed=0
                for seed in range(200,200+args.baseline_seeds):
                    lab=api.create_lab(seed=seed,difficulty=level,output_dir=out/'baseline')
                    passed+=baseline_product(api,lab,random_recipe)['passed']
                baselines.append({'task':task,'level':level,'strategy':'random-physical-recipe' if random_recipe else 'nominal-physical-recipe',
                                  'seed_start':200,'count':args.baseline_seeds,'passed':passed})
    ok=all(r['complete_task_success'] and (r['level'] not in ('L2','L4') or r['anomaly_exposed']) for r in rows)
    ok &= all(r['baseline_rejected'] and r['corrected_passed'] and r['requests']<=200
              and (r['level']!='L4' or r['outlier_events_exposed']==1) for r in science)
    for name,data in [('reference-matrix',rows),('science-refits',science),('guess-baselines',baselines)]:
        (out/(name+'.json')).write_text(json.dumps(data,indent=2),encoding='utf8')
    summary={'passed':bool(ok),'reference_count':len(rows),'reference_passed':sum(r['complete_task_success'] for r in rows),
             'science_count':len(science),'science_passed':sum(r['baseline_rejected'] and r['corrected_passed'] for r in science),
             'baselines':baselines}
    (out/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf8')
    print(json.dumps(summary,indent=2));return 0 if ok else 1

if __name__=='__main__':raise SystemExit(main())
