"""Targeted physical-domain and equivalence boundary checks from the review."""
import argparse
import importlib
import json
import math
import os
import sys
import tempfile
import traceback
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/'src'),str(ROOT)]


def powder():
    from phybench.tasks.powder_lattice_identification.model import spectrum,reflections
    from phybench.tasks.powder_lattice_identification.inference import candidates
    rows=[]
    for a,ratio,center,offset in ((a,r,c,z) for a in (.38,.43) for r in (1.035,1.075) for c,z in (('P',-.12),('I',.12))):
        obs=tuple((.15406,lo,hi,.06,tuple(spectrum(a,a*ratio,center,.15406,lo,hi,.06,offset))) for lo,hi in ((18,48),(48,78),(70,100)))
        fits=candidates(obs,(offset-.005,offset+.005))
        cubic=[r for r in fits if r['symmetry']=='cubic' and r['peak_counts_match']]
        error=min((r['maximum_residual'] for r in cubic),default=None)
        corrected=[r for r in fits if r['symmetry']=='tetragonal' and r['centering']==center and r['supported']]
        split=[]
        for w in (.130,.15406):
            # 200 versus 002 are guaranteed allowed for P and I, and show the
            # minimum admitted tetragonal metric well above 0.06-deg resolution.
            x=2*np.degrees(np.arcsin(w/a));y=2*np.degrees(np.arcsin(w/(a*ratio)))
            split.append(float(abs(x-y)))
        rows.append(dict(task='powder_lattice_identification',a_nm=a,ratio=ratio,centering=center,offset_deg=offset,
            cubic_best_found_max_error_deg=error,cubic_counts_incompatible=not cubic,
            corrected_supported=bool(corrected),two_wavelength_200_002_split_deg=split,
            passed=bool(corrected) and (not cubic or error>.01) and min(split)>.06,
            method='Finite-index candidate enumeration with calibrated zero interval; two wavelengths and minimum admitted c/a; not a global continuous-domain proof.'))
        print('powder',a,ratio,center,rows[-1]['passed'],flush=True)
    return rows


def hysteresis():
    from phybench.tasks.hysteresis_memory_identification.model import HysteresisModel
    from phybench.tasks.hysteresis_memory_identification.robot_free import create_lab,reference_solve,evaluate_episode
    rows=[]
    for tau,component in ((0.,.055),(0.,.085),(.3,.055),(1.4,.085)):
        level='L4' if tau else 'L2'
        with tempfile.TemporaryDirectory() as tmp:
            lab=create_lab(seed=23,difficulty=level,output_dir=tmp)
            model=lab._model;model.up=np.array([180.,510.,850.,1200.]);model.down=np.array([-500.,-1200.,-180.,-850.])
            model.weights=np.full(4,component);model.tau=tau;model.states=-np.ones(4);model.h=-1800.;model.polarization=-4*component
            reference_solve(lab);result=evaluate_episode(lab,lab.submitted_answer)
            rows.append(dict(task='hysteresis_memory_identification',tau_s=tau,component_t=component,
                level=level,passed=result['passed'],calls=lab._calls,errors=result['outcome']['errors'],
                method='Current public-operation reference on generated-domain threshold/amplitude/relaxation corners, with L2/L4 display disturbance.'))
    return rows


def friction():
    from phybench.tasks.friction import robot_free as api
    from tools.evaluation.audit_identification_result_only import truth_answer
    rows=[]
    for seed in range(20):
        for level in ('L1','L2','L3','L4'):
            with tempfile.TemporaryDirectory() as tmp:
                lab=api.create_lab(seed=seed,difficulty=level,output_dir=tmp);answer=truth_answer(lab)
                good=api.evaluate_episode(lab,{**answer,'theta_c_deg':answer['theta_c_deg']+.25})['passed']
                bad=api.evaluate_episode(lab,{**answer,'theta_c_deg':answer['theta_c_deg']+.250001})['passed']
                for field in ('mass_invariant','mu_k_less_mu_s'):
                    if api.evaluate_episode(lab,{**answer,field:False})['passed']:raise AssertionError(field)
                rows.append(dict(task='friction',seed=seed,level=level,passed=good and not bad,
                    angle_boundary_deg=.25,noisy_observations_used=False,
                    method='Final scientific boundary and boolean counterexamples; intentionally zero observations.'))
    return rows


def refraction():
    from phybench.tasks.refraction.model import RefractionModel,WAVELENGTHS_NM
    rows=[]
    for level in ('L1','L3'):
        for seed in (7,23,61):
            model=RefractionModel(seed=seed,difficulty=level);errors=[]
            for w in WAVELENGTHS_NM:
                n=model.refractive_index(w)
                for theta in (20,40,60,75):
                    solution=model.solve(incident_angle_deg=theta,wavelength_nm=w,incident_side='air_to_medium')
                    angle=solution.refracted_angle_deg
                    # The protractor quantizes angles to 0.5 deg. Invert Snell
                    # only at actually available wavelengths, with no extrapolation.
                    displayed=round(angle/.5)*.5
                    estimate=math.sin(math.radians(theta))/math.sin(math.radians(displayed))
                    errors.append((theta,abs(estimate/n-1)))
            informative=[err for theta,err in errors if theta>=40]
            rows.append(dict(task='refraction',seed=seed,level=level,angles_deg=[20,40,60,75],wavelengths_nm=list(WAVELENGTHS_NM),
                max_index_relative_error_at_angles_ge40=max(informative),passed=max(informative)<.025,
                method='Normal 0.5-degree quantization propagated through Snell inversion; grazing/critical-angle singularities not claimed uniformly accurate.'))
    return rows


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True)
    os.environ.setdefault('PHYBENCH_ENABLED_TASKS','powder_lattice_identification,hysteresis_memory_identification,friction,refraction')
    (a.output/'command.json').write_text(json.dumps(dict(argv=sys.argv,cwd=str(Path.cwd()),interpreter=sys.executable,checks=['powder','hysteresis','friction','refraction']),indent=2)+'\n',encoding='utf8')
    rows=[]
    for function in (powder,hysteresis,friction,refraction):
        try:rows.extend(function())
        except Exception as exc:rows.append(dict(task=function.__name__,passed=False,exception=str(exc),traceback=traceback.format_exc()))
        (a.output/'matrix.json').write_text(json.dumps(rows,indent=2)+'\n',encoding='utf8')
    failed=sum(not r['passed'] for r in rows)
    summary=dict(rows=len(rows),failed=failed,exit_code=int(bool(failed)))
    (a.output/'exit.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf8');print(summary)
    return int(bool(failed))


if __name__=='__main__':raise SystemExit(main())
