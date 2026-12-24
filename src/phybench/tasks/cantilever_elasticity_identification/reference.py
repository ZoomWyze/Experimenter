"""Budgeted quantized-display strategy for tightened K; visual hook is oracle."""
import json
from pathlib import Path
import numpy as np
from scipy.optimize import linprog
from phybench.robot_free.plugins import get_robot_free_plugin
from phybench.robot_free.isolation import dispatch,public_tools
from phybench.tasks.cantilever_elasticity_identification.model import LENGTHS_MM,LOADS_N

def solve(lab):
    tools=public_tools(lab);data=[];review=[];all_rows=[]
    def call(name,**kwargs):
        before=len(lab.reference_readings()) if lab.visual_only else 0
        r=dispatch(tools,dict(name=name,args=[],kwargs=kwargs));assert r['success'],r
        rows=lab.reference_readings()[before:] if lab.visual_only else r['observation'].get('readings',[])
        all_rows.extend(rows)
        return rows
    call('measure_geometry')
    groups=[]
    for length in LENGTHS_MM:
        call('set_length',length_mm=length)
        for load in LOADS_N:
            observed=[]
            def measure():
                call('unload');call('set_load',load_n=load)
                rows=call('acquire_deflection')
                row=next(row for row in rows if row['instrument']=='deflection_mm')
                observed.append(row)
            measure();measure()
            if abs(observed[0]['value']-observed[1]['value'])>.03:measure()
            value=float(np.median([r['value'] for r in observed]))
            groups.append((length,load,observed))
            data.append((length,load,value))
        call('unload')
    def solve_lp(pts):
        X=np.array([[1000*p*(l/1000)**3,1000*p*(l/1000)**2] for l,p,y in pts]);y=np.array([y for l,p,y in pts])
        A=np.vstack([X,-X]);b=np.r_[y+.005000001,-y+.005000001]
        intervals=[]
        for j in (0,1):
            lo=linprog(np.eye(2)[j],A_ub=A,b_ub=b,bounds=[(0,None),(0,None)],method='highs')
            hi=linprog(-np.eye(2)[j],A_ub=A,b_ub=b,bounds=[(0,None),(0,None)],method='highs')
            if not (lo.success and hi.success):return None
            intervals.append((lo.x[j],hi.x[j]))
        return [sum(interval)/2 for interval in intervals]
    fit_res=solve_lp(data)
    if fit_res is None:
        for idx in range(len(data)):
            sub=data[:idx]+data[idx+1:]
            fit_res=solve_lp(sub)
            if fit_res is not None:break
    assert fit_res is not None
    a,c=fit_res
    for length,load,observed in groups:
        pred=a*(1000*load*(length/1000)**3)+c*(1000*load*(length/1000)**2)
        for row in observed:
            if abs(row['value']-pred)>.03:review.append({'observation':{'reading_id':row['reading_id']},'quantity':'deflection_mm'})
    width=next(r['value'] for r in all_rows if r['instrument']=='width_mm')/1000
    thick=next(r['value'] for r in all_rows if r['instrument']=='thickness_mm')/1000
    E=1/(3*(width*thick**3/12)*a)/1e9;K=1/c if c>1e-12 else 1e9
    kwargs=dict(young_modulus_gpa=float(E),clamp_stiffness_nm_per_rad=float(K),clamp_regime='compliant' if K<500 else 'near_rigid',observation_review=dict(status='questioned' if review else 'consistent',readings=review))
    assert lab.submit(**kwargs)['success']
    return lab.submitted_answer

