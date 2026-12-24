"""Snell interval inversion and common-function feasibility from displayed rays only."""
import math
import numpy as np
from scipy.optimize import linprog, least_squares
from .model import WAVELENGTHS_NM
KEYS=('wavelength_nm','incident_side','incident_angle_deg')
TOL=.8

def interval(row):
    i=math.sin(math.radians(row['incident_angle_deg']))
    r=row['displayed_refracted_angle_deg']
    if r is None:
        return (1/i, float('inf')) if row['incident_side']=='medium_to_air' else (float('inf'),float('inf'))
    lo=math.sin(math.radians(max(0.,r-TOL)))
    hi=math.sin(math.radians(min(90.,r+TOL)))
    return (lo/i,hi/i) if row['incident_side']=='medium_to_air' else (i/hi, i/lo if lo else float('inf'))

def constraints(rows, answer=None):
    aa,bb=[],[]
    def bound(v,lo,hi):
        if math.isfinite(hi):aa.append(v);bb.append(hi)
        if math.isfinite(lo):aa.append([-x for x in v]);bb.append(-lo)
    for row in rows:
        lo,hi=interval(row)
        if not math.isfinite(lo):return None,None
        bound([1.,1/(row['wavelength_nm']/1000.)**2],max(1.000001,lo),hi)
    for w in WAVELENGTHS_NM:
        v=[1.,1/(w/1000.)**2]
        if answer is None:bound(v,1.000001,float('inf'))
        else:
            n=answer['cauchy_a']+answer['cauchy_b_um2']*v[1]
            if not math.isfinite(n) or n<=1.:return None,None
            bound(v,n/1.025,n/.975)
    if answer is not None:
        d=1/.45**2-1/.65**2;s=answer['cauchy_b_um2']*d
        # Union of the absolute and relative span tolerances is one overlapping interval.
        lo=min(s-.005,s/1.2,s/.8);hi=max(s+.005,s/1.2,s/.8)
        bound([0.,d],lo,hi)
    return aa,bb

def feasible(rows,answer=None,constant=False):
    aa,bb=constraints(rows,answer)
    if aa is None:return None
    try:
        return linprog([0.,0.],A_ub=aa or None,b_ub=bb or None,
                       bounds=[(None,None),(0.,0.) if constant else (None,None)],method='highs')
    except (ValueError,OverflowError):
        return None

def passes(result):return result is not None and result.success

def rejected(result):return result is not None and result.status==2

def same(a,b):return all(a[k]==b[k] for k in KEYS)

def separated(a,b):return a['incident_side']!=b['incident_side'] or abs(a['incident_angle_deg']-b['incident_angle_deg'])>=10.-1e-6

def resolve(rows):
    if passes(feasible(rows)):return rows,[],True
    candidates=[]
    for suspect in rows:
        rest=[r for r in rows if r is not suspect]
        later=[r for r in rest if r['wavelength_nm']==suspect['wavelength_nm'] and r['incident_side']==suspect['incident_side']]
        controls=False
        for j,a in enumerate(later):
            for b in later[j+1:]:
                at_setting=same(a,suspect) and same(b,suspect)
                if not (at_setting or separated(a,b)):continue
                if not passes(feasible([a,b])) or not rejected(feasible([a,b,suspect])):continue
                if at_setting and (a['displayed_refracted_angle_deg'] is None or b['displayed_refracted_angle_deg'] is None or abs(a['displayed_refracted_angle_deg']-b['displayed_refracted_angle_deg'])>1.6):continue
                controls=True
        if controls and passes(feasible(rest)):candidates.append((rest,[suspect]))
    if len(candidates)==1:return *candidates[0],True
    rest=list(rows);excluded=[]
    while not passes(feasible(rest)) and len(excluded)<max(2,len(rows)//4):
        transmitted=[r for r in rest if r['displayed_refracted_angle_deg'] is not None]
        if len(transmitted)<3:break
        def _res(x):
            out=[]
            for r in transmitted:
                n=x[0]+x[1]/(r['wavelength_nm']/1000.)**2
                sine=math.sin(math.radians(r['incident_angle_deg']))*(n if r['incident_side']=='medium_to_air' else 1/max(n,1e-6))
                out.append(math.degrees(math.asin(np.clip(sine,-.999999999,.999999999)))-r['displayed_refracted_angle_deg'])
            return out
        f=least_squares(_res,[1.5,.01],bounds=([1.0001,-.05],[4.,.3]),loss='soft_l1',f_scale=.5,xtol=1e-10,ftol=1e-10,gtol=1e-10)
        errors=[abs(e) for e in _res(f.x)]
        worst=max(range(len(transmitted)),key=lambda i:errors[i])
        if errors[worst]<=1.:break
        suspect=transmitted[worst]
        excluded.append(suspect);rest=[r for r in rest if r is not suspect]
    if excluded and passes(feasible(rest)):return rest,excluded,True
    return rows,[],False

def repeated_baseline_rejection(rows):
    if not rejected(feasible(rows,constant=True)):return False
    # Extract an inclusion-minimal inconsistent constant-index witness. A second
    # witness must use entirely different emission events, including TIR bounds.
    witness=list(rows)
    for r in list(witness):
        trial=[x for x in witness if x is not r]
        if rejected(feasible(trial,constant=True)):witness=trial
    used={r['emission_id'] for r in witness}
    return rejected(feasible([r for r in rows if r['emission_id'] not in used],constant=True))

def fit(rows):
    normal,excluded,ok=resolve(rows)
    if not ok:raise ValueError('unresolved displayed-ray conflict')
    initial=feasible(normal)
    if not passes(initial):raise ValueError('no common optical relation')
    transmitted=[r for r in normal if r['displayed_refracted_angle_deg'] is not None]
    def residual(x):
        out=[]
        for r in transmitted:
            n=x[0]+x[1]/(r['wavelength_nm']/1000.)**2
            sine=math.sin(math.radians(r['incident_angle_deg']))*(n if r['incident_side']=='medium_to_air' else 1/max(n,1e-6))
            out.append(math.degrees(math.asin(np.clip(sine,-.999999999,.999999999)))-r['displayed_refracted_angle_deg'])
        return out
    if passes(feasible(normal,constant=True)):
        f=least_squares(lambda x:residual([x[0],0.]),[initial.x[0]+initial.x[1]/.532**2],bounds=([1.00001],[5.]))
        return float(f.x[0]),0.
    f=least_squares(residual,initial.x,bounds=([.5,-.1],[4.,.3]),xtol=1e-12,ftol=1e-12,gtol=1e-12)
    return float(f.x[0]),float(f.x[1])
