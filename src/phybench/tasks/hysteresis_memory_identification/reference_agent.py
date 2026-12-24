"""Measured switching-region policy, with public-data relaxation estimation."""
import copy
import numpy as np
from scipy.optimize import least_squares
from .model import MU0,HysteresisModel

def switching_fields(rows,component,tau,initial,sign):
    h=np.array([r['value'] for r in rows[::2]]);t=np.array([r['time_s'] for r in rows[::2]]);p=np.array([r['value'] for r in rows[1::2]])-MU0*h
    count=round(abs(p[-1]-initial)/(2*component));count=max(0,min(4,count))
    if not count:return []
    guesses=[]
    for j in range(count):
        crossed=np.flatnonzero(sign*(p-initial)>component*(2*j+1))
        i=int(crossed[0]) if len(crossed) else len(t)-1
        guesses.append(max(0,(t[max(0,i-1)]+t[i])/2-tau*.693))
    if tau:
        def residual(times):
            elapsed=t[:,None]-np.asarray(times)[None,:]
            response=np.where(elapsed>0,1-np.exp(-np.maximum(elapsed,0)/tau),0).sum(axis=1)
            return initial+sign*2*component*response-p
        fit=least_squares(residual,guesses,bounds=(np.zeros(count),np.full(count,t[-1])),xtol=1e-11,ftol=1e-11,gtol=1e-11)
        times=sorted(fit.x)
    else:times=guesses
    return [float(h[0]+(h[-1]-h[0])*v/t[-1]) for v in times]

def reference_solve(lab,alternative=False):
    numeric=lab.help()['observation']['numeric_readings_available'];records=[];history=[];all_rows=[]
    def call(name,**kw):
        r=getattr(lab,name)(**kw)
        if not r['success']:raise RuntimeError(name+': '+r['message'])
        rows=r.get('observation',{}).get('readings',[])
        if not numeric:
            oracle={x['reading_id']:x for x in lab.reference_readings()};rows=[oracle[x['reading_id']] for x in rows]
        all_rows.extend(rows)
        if rows:
            # Public contract requires a small set of raw samples, not transcription of a trace.
            pairs=[rows[i:i+2] for i in range(0,len(rows),2)];chosen={0,len(pairs)//2,len(pairs)-1}
            values=np.array([p[1]['value'] for p in pairs]);jumps=np.argsort(abs(np.diff(values)))[-4:]
            for j in jumps:chosen.update([int(j),int(j)+1])
            for j in sorted(chosen):records.extend(pairs[j])
        return rows
    call('state_hypothesis',statement='Major loops determine marginal switching regions; minor reversals determine their pairing. Test material relaxation independently from reference-channel response.')
    call('connect_reference');call('ramp_field',target_a_m=1800,duration_s=1);call('connect_sample')
    original=call('ramp_field',target_a_m=1800,duration_s=.2)
    call('ramp_field',target_a_m=-1800,duration_s=1);call('hold_field',duration_s=20)
    fast=call('ramp_field',target_a_m=1800,duration_s=.2);hold=call('hold_field',duration_s=2);settled=call('hold_field',duration_s=20)
    if abs(original[len(original)//2]['value']-fast[len(fast)//2]['value'])>.002:
        call('ramp_field',target_a_m=-1800,duration_s=1);call('hold_field',duration_s=20)
        call('ramp_field',target_a_m=1800,duration_s=.2);call('hold_field',duration_s=20)
    w=(settled[-1]['value']-MU0*1800)/4;eq=4*w;start=hold[1]['value']-MU0*1800
    ht=np.array([r['time_s'] for r in hold[::2]]);hp=np.array([r['value'] for r in hold[1::2]])-MU0*1800
    if abs(eq-start)<.0002:tau=0.
    else:tau=float(least_squares(lambda x:eq+(start-eq)*np.exp(-ht/x[0])-hp,[.7],bounds=([.1],[2.])).x[0])
    downrows=call('ramp_field',target_a_m=-1800,duration_s=30 if alternative else 36);call('hold_field',duration_s=20)
    uprows=call('ramp_field',target_a_m=1800,duration_s=30 if alternative else 36);call('hold_field',duration_s=20)
    ups=sorted(switching_fields(uprows,w,tau,-4*w,1));downs=sorted(switching_fields(downrows,w,tau,4*w,-1),reverse=True)
    if len(ups)!=4 or len(downs)!=4:raise RuntimeError('major-loop switching populations unresolved')
    paired=[];previous=[]
    for k in range(1,4):
        call('ramp_field',target_a_m=-1800,duration_s=1);call('hold_field',duration_s=20)
        turn=ups[k-1]+(.45 if alternative else .5)*(ups[k]-ups[k-1]);call('ramp_field',target_a_m=turn,duration_s=12);call('hold_field',duration_s=20)
        rows=call('ramp_field',target_a_m=-1800,duration_s=30 if alternative else 36);call('hold_field',duration_s=20)
        current=switching_fields(rows,w,tau,(-4+2*k)*w,-1)
        new=max(current,key=lambda x:min([abs(x-y) for y in previous] or [9999]))
        paired.append(min(downs,key=lambda x:abs(x-new)));previous=current
    paired.append(next(x for x in downs if x not in paired))
    model=HysteresisModel(0,'L1');model.up=np.asarray(ups);model.down=np.asarray(paired);model.weights=np.full(4,w);model.tau=tau;model.polarization=-4*w;model.states=-np.ones(4);model.h=-1800
    target=(ups[1]+ups[2])/2 if alternative else (ups[2]+ups[3])/2
    duration=1.3 if alternative else 1.7
    _,b,_=model.advance(target,duration)
    call('commit_prediction',target_a_m=target,duration_s=duration,flux_density_t=b);call('ramp_field',target_a_m=target,duration_s=duration)
    result=lab.submit(up_fields=ups,down_fields=paired,component_t=float(w),tau_s=tau,response_family='relaxing' if tau else 'rate_independent',measurements=[{k:r[k] for k in ('reading_id','instrument','value','unit')} for r in records],reasoning='Independent reference, identical-history replay, marginal thresholds and three selected minor reversals; dwell relaxation and prospective endpoint validation.')
    if not result['success']:raise RuntimeError(result['message'])
    return lab.submitted_answer
