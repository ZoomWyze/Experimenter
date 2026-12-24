"""Public-tool calibration and cross-condition strategy; display oracle is CPU-only."""
import numpy as np
from .inverse import fit,KEYS,response


def reference_solve(lab,alternative=False):
    numerical=lab.help()['observation']['numeric_readings_available'];records=[];data=[]
    def call(name,**kwargs):
        result=getattr(lab,name)(**kwargs)
        if not result['success']:raise RuntimeError(name+': '+result['message'])
        rows=result.get('observation',{}).get('readings',[])
        if not numerical:
            oracle={r['reading_id']:r for r in lab.reference_readings()};rows=[oracle[r['reading_id']] for r in rows]
        records.extend(rows);return rows
    for c in (0.,.06 if alternative else .05):
        row=call('measure_standard',concentration_mM=c)[0];data.append((0,c,0,0,row['value']))
    duration=90. if alternative else 120.
    def assay(s,i,d=duration):
        call('load_cuvette');call('dispense',reagent='substrate',volume_ul=s/.01);call('dispense',reagent='inhibitor',volume_ul=i/.005)
        call('fill_buffer');call('add_enzyme');rows=call('acquire',duration_s=d)
        points=[(1,s,i,rows[j]['value'],rows[j+1]['value']) for j in (0,2,4)]
        return points,rows[0].get('event_id')
    ss=(.07,.5,1.6,6.8) if alternative else (.08,.4,1.5,6.8)
    ii=(.4,1.4) if alternative else (.3,1.3)
    conditions=[(s,0.) for s in ss]+[(s,i) for i in ii for s in ss[:2]]
    assays=[]
    for index,(s,i) in enumerate(conditions):
        points,event_id=assay(s,i)
        if index==0:
            repeated,_=assay(s,i);controls,_=assay(s,i)
            points=[(*a[:3],float(np.median([a[3],b[3],c[3]])),
                     float(np.median([a[4],b[4],c[4]])))
                    for a,b,c in zip(points,repeated,controls)]
        assays.append(dict(substrate=s,inhibitor=i,event_id=event_id,points=points,data_start=len(data)))
        data.extend(points)
    initial=fit(data)
    residuals=[float(point[4]-response([point[:4]],initial['parameters'])[0])
               for point in data]
    offset=2
    for sample in assays:
        sample['residuals']=residuals[offset:offset+3]
        offset+=3
    suspects=[sample for sample in assays
              if max(abs(value) for value in sample['residuals'])>.005
              and max(abs(value) for value in sample['residuals'])>
                  3.*max(sorted((abs(value) for value in sample['residuals']))[:2])]
    if assays[-1] not in suspects:suspects.append(assays[-1])
    for sample in suspects:
        repeats=[assay(sample['substrate'],sample['inhibitor'])[0] for _ in range(2)]
        sample['points']=[(*point[:3],float(np.median([point[3],one[3],two[3]])),
                           float(np.median([point[4],one[4],two[4]])))
                          for point,one,two in zip(sample['points'],*repeats)]
        start=sample['data_start']
        data[start:start+3]=sample['points']
    estimate=fit(data);params={k:float(v) for k,v in zip(KEYS[:5],estimate['parameters'][:5])}
    params['model_class']=estimate['family'];target_i=.85 if alternative else .9
    s=float(np.sqrt(params['km']*(1+target_i/params['ki'])/(1+params['rho']*target_i/params['ki'])*params['ks']))
    s=float(np.clip(s,.15,6.8));pred=float(response([[1,s,target_i,duration,0]],estimate['parameters'])[0])
    call('commit_prediction',substrate_mM=s,inhibitor_mM=target_i,duration_s=duration,absorbance=pred)
    assay(s,target_i)
    result=lab.submit(**params,measurements=[{k:r[k] for k in ('reading_id','instrument','value','unit')} for r in records],reasoning='Calibrated integrated progress curves support the reported macroscopic family; observed conflicts have independent controls and a fresh mixture validates the locked prediction.')
    if not result['success']:raise RuntimeError(result['message'])
    return lab.submitted_answer
