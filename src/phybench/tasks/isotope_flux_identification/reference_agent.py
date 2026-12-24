"""Public-record inverse; visual hook is a declared CPU display oracle."""
import numpy as np
from scipy.optimize import least_squares
from .model import predict

def reference_solve(lab,alternative=False,submit=True):
    numeric=lab.help()['observation']['numeric_readings_available'];records=[]
    def call(name,**kw):
        result=getattr(lab,name)(**kw)
        if not result['success']:raise RuntimeError(name+': '+result['message'])
        rows=result.get('observation',{}).get('readings',[])
        if not numeric:
            oracle={r['reading_id']:r for r in lab.reference_readings()};rows=[oracle[r['reading_id']] for r in rows]
        records.extend(rows);return rows,result.get('observation',{})
    
    call('measure_reference');_,o=call('prepare_sample',pattern='110000');first=o['sample_id']
    repeated=[call('inject',sample_id=first)[0] for _ in range(3)]
    rows=[dict(r,value=float(np.median([v[j]['value'] for v in repeated]))) for j,r in enumerate(repeated[0])]
    samples=[('110000','GAP_full',np.array([r['value'] for r in rows])/10000)]
    _,o=call('prepare_sample',pattern='010000');sid=o['sample_id'];rows,_=call('inject',sample_id=sid);samples.append(('010000','GAP_full',np.array([r['value'] for r in rows])/10000))
    call('select_channel',channel='R5P_full');rows,_=call('inject',sample_id=sid);samples.append(('010000','R5P_full',np.array([r['value'] for r in rows])/10000))
    if alternative:
        call('select_channel',channel='F6P_full');rows,_=call('inject',sample_id=sid);samples.append(('010000','F6P_full',np.array([r['value'] for r in rows])/10000));call('select_channel',channel='R5P_full')
    # Fully labelled input separates source dilution from pool-specific reservoir mixing.
    _,o=call('prepare_sample',pattern='111111');sid=o['sample_id']
    rows,_=call('inject',sample_id=sid);samples.append(('111111','R5P_full',np.array([r['value'] for r in rows])/10000))
    call('select_channel',channel='GAP_full');rows,_=call('inject',sample_id=sid);samples.append(('111111','GAP_full',np.array([r['value'] for r in rows])/10000))
    def residual(x):return np.concatenate([predict(t,c,*x)-v for t,c,v in samples])
    fits=[least_squares(residual,x,bounds=([.1,0,0,0],[.8,3,.6,.6]),diff_step=1e-4) for x in [[.4,.1,.1,.1],[.4,1.5,.35,.35]]];fit=min(fits,key=lambda x:np.sum(x.fun*x.fun));f,r,d,m=map(float,fit.x)
    
    _,o=call('prepare_sample',pattern='000001' if alternative else '100000');sid=o['sample_id'];call('select_channel',channel='GAP_C1' if alternative else 'GAP_C23');pred=10000*predict('000001' if alternative else '100000','GAP_C1' if alternative else 'GAP_C23',f,r,d,m);call('commit_prediction',sample_id=sid,areas=pred.tolist());call('inject',sample_id=sid)
    answer=dict(ox_flux=f,reverse_flux=r,feed_dilution=d,inactive_pentose=m,network_class='strong_recycling' if r>.5 else 'limited_recycling',measurements=[{k:row[k] for k in ('reading_id','instrument','value','unit')} for row in records],reasoning='Joint atom-mapped fit, independent initial reinjection, and prospective third-tracer fragment verification.')
    if submit:
        result=lab.submit(**answer)
        if not result['success']:raise RuntimeError(result['message'])
    return answer

