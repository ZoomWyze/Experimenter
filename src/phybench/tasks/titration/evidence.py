"""Common-model support, aliquot independence and actually delivered prior evidence."""
import copy
from phybench.core.outcomes import check
from .inference import witness,resolve,cover

def data(lab,ids):
 rows=[]
 for sid in {r['sample_id'] for r in lab._displayed}:
  group=[r for r in lab._displayed if r['sample_id']==sid];initial=group[0]
  if initial['reading_id'] not in ids:continue
  for r in group:
   if r['reading_id'] in ids:rows.append(dict(r,volume=r['burette_reading_ml']-initial['burette_reading_ml']))
 return sorted(rows,key=lambda r:r['sequence'])

def rejects_strong(rows):
 return [sid for sid in sorted({r['sample_id'] for r in rows}) if witness([r for r in rows if r['sample_id']==sid],'strong_monoprotic') is None]

def replicated(rows,endpoints):
 groups={sid:[r for r in rows if r['sample_id']==sid] for sid in {r['sample_id'] for r in rows}}
 primary=[sid for sid,rs in groups.items() if cover(rs,endpoints)]
 return any(cover(rs,endpoints,window=1.2,dense=False,overshoot=False) for sid,rs in groups.items() if any(p!=sid for p in primary))

def assess(lab,a):
 shown={r['reading_id']:r for r in lab._displayed if lab.snapshot_received(r['reading_id'])};ids=set();matches=0
 for r in a['measurements']:
  d=shown.get(r['reading_id'])
  if d and r['reading_id'] not in ids and r['sample_id']==d['sample_id'] and abs(r['burette_reading_ml']-d['burette_reading_ml'])<=.05+1e-10 and abs(r['ph']-d['ph'])<=.005+1e-10:ids.add(r['reading_id']);matches+=1
 reported=data(lab,ids);observed=data(lab,set(shown));kind=a['model_family'];shape=dict(strong_monoprotic=(0,1),weak_monoprotic=(1,1),diprotic=(2,2),strong_weak_mixture=(1,2))[kind]
 supported_shape=len(a['pka_values'])==shape[0] and len(a['equivalence_volumes_ml'])==shape[1] and (kind!='strong_weak_mixture' or a.get('second_component_concentration_M') is not None)
 if supported_shape:normal,excluded,w=resolve(observed,kind,a)
 else:normal,excluded,w=observed,None,None
 endpoints=w['equivalence_volumes_ml'] if w else a['equivalence_volumes_ml'];normal_ids={r['reading_id'] for r in normal};retained=[r for r in reported if r['reading_id'] in normal_ids]
 initial_ok=len(reported)==len(ids)
 conflict_ok=True
 if excluded:
  conflict_ok=excluded['reading_id'] in ids and any(cover([r for r in retained if r['sample_id']==sid],endpoints) and any(abs(r['volume']-excluded['volume'])<=2.5 for r in retained if r['sample_id']==sid) for sid in {r['sample_id'] for r in retained if r['sample_id']>excluded['sample_id']})
 attempts=[];validation_ids=set()
 for p in lab.predictions:
  target=[r for r in observed if r['sample_id']==p['sample_id']];validation_ids.update(r['reading_id'] for r in target)
  basis=data(lab,ids&set(p['obtained_ids']));basis=[r for r in basis if r['sequence']<p['lock_sequence']]
  bn,be,bw=resolve(basis,kind,a) if supported_shape else (basis,None,None)
  bendpoints=bw['equivalence_volumes_ml'] if bw else endpoints
  prior=bool(bw and sum(cover([r for r in bn if r['sample_id']==sid],bendpoints,window=1.2,dense=False,overshoot=False) for sid in {r['sample_id'] for r in bn})>=2 and len(rejects_strong(bn))>=2)
  if be and be['reading_id'] not in ids:prior=False
  fresh=any(s['sample_id']==p['sample_id'] and s['prepared_sequence']>p['lock_sequence'] for s in lab.samples)
  windows=([(0.,endpoints[0]),(endpoints[0],endpoints[-1])] if kind=='diprotic' and len(endpoints)==2 else [(endpoints[0] if kind=='strong_weak_mixture' and endpoints else 0.,endpoints[-1] if endpoints else 0.)]*2)
  window_ok=all(lo+.25*(hi-lo)<=p[f'volume_{i}_ml']<=lo+.75*(hi-lo) for i,(lo,hi) in enumerate(windows,1))
  if kind!='diprotic':window_ok &= p['volume_2_ml']-p['volume_1_ml']>=.2*(windows[0][1]-windows[0][0])
  predicted=all(any(r['sample_id']==p['sample_id'] and r['sequence']>p['lock_sequence'] and abs(r['volume']-p[f'volume_{i}_ml'])<=.05+1e-8 and abs(r['ph']-p[f'ph_{i}'])<=.10+1e-10 for r in retained) for i in (1,2))
  attempts.append(dict(sample_id=p['sample_id'],prior_ok=prior,window_ok=bool(window_ok),prediction_correct=predicted,passed=bool(prior and fresh and window_ok and predicted)))
 nonstrong=kind!='strong_monoprotic';excluded_models=rejects_strong(normal) if nonstrong else []
 checks=[check('authentic_report',bool(ids) and matches/max(1,len(a['measurements']))>=.8 and initial_ok),check('common_acid_model',w is not None),check('endpoints_resolved_in_replicate',bool(endpoints) and replicated(retained,endpoints)),check('local_display_rechecked',conflict_ok),check('persistent_structure',not nonstrong or len(excluded_models)>=2),check('prior_model_support',not nonstrong or any(p['prior_ok'] for p in attempts)),check('fresh_aliquot_prediction',not nonstrong or any(p['passed'] for p in attempts)),check('validation_records_retained',validation_ids<=ids)]
 return checks,dict(matched_rows=matches,reported_rows=len(a['measurements']),support=w,excluded_snapshot=excluded['reading_id'] if excluded else None,strong_excluded_aliquots=excluded_models,prediction_attempts=attempts)
