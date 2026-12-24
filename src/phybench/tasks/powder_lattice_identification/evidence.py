"""Received complete spectra, local conflict control and prospective indexing evidence."""
import itertools
import numpy as np
from phybench.core.outcomes import check
from phybench.robot_free.evidence_receipts import received
from .inference import assess_model
from .model import spectrum
KEYS=('sample','start','stop','mode','wavelength')
def data(lab,ids):
 lookup={r['reading_id']:r['value'] for r in lab._displayed}
 return [dict(e,values=[lookup[i] for i in e['ids']]) for e in lab.events if e['ids'] and set(e['ids'])<=ids]
def distance(x,y):return float(max(abs(np.array(x['values'])-y['values']))) if len(x['values'])==len(y['values']) else 1000.
def resolve(events):
 conflicts=set();excluded=[];ok=True
 for settings in {tuple(e[k] for k in KEYS) for e in events}:
  group=[e for e in events if tuple(e[k] for k in KEYS)==settings]
  if not any(distance(x,y)>.02+1e-10 for x,y in itertools.combinations(group,2)):continue
  conflicts.update(e['index'] for e in group);candidates=[]
  for k,original in enumerate(group):
   normal=[e for e in group if e is not original]
   if all(distance(x,y)<=.01+1e-10 for x,y in itertools.combinations(normal,2)) and sum(distance(original,e)>.02+1e-10 for e in normal)>=2:candidates.append(original['index'])
  if len(candidates)!=1:ok=False
  else:excluded.extend(candidates)
 return [e for e in events if e['index'] not in excluded],conflicts,excluded,ok and len(excluded)<=1

def design(events,first):
 fine=[e for e in events if e['sample']=='unknown' and e['mode']=='fine'];span=max((e['stop'] for e in fine),default=0)-min((e['start'] for e in fine),default=0);positions={round(v,1) for e in fine for v in e['values']}
 repeated=bool(first and sum(all(e[k]==first[k] for k in KEYS) for e in events)>=2)
 return bool(repeated and len(fine)>=3 and span>=40 and len(positions)>=5)

def assess(lab,answer):
 shown={r['reading_id']:r for r in lab._displayed if received(lab,r['reading_id'])};ids=set();matches=0
 for r in answer['measurements']:
  d=shown.get(r['reading_id'])
  if d and r['reading_id'] not in ids and abs(r['value']-d['value'])<=.005+1e-10:ids.add(r['reading_id']);matches+=1
 complete=data(lab,ids);all_received=data(lab,set(shown));_,conflicts,excluded,local_ok=resolve(all_received);normal=[e for e in complete if e['index'] not in excluded];retained={e['index'] for e in complete};first=next((e for e in lab.events if e['sample']=='unknown' and e['ids']),None)
 partial=any(bool(set(e['ids'])&ids) and not set(e['ids'])<=ids for e in lab.events);current=assess_model(normal,lab.lock);attempts=[];validation_kept=True
 for p in lab.predictions:
  i=p['event_count'];v=lab.events[i] if i<len(lab.events) else None
  if v and v['index'] not in retained:validation_kept=False
  basis=[e for e in data(lab,ids&set(p['obtained_ids'])) if e['index']<i];bn,bc,be,bok=resolve(basis);prior=assess_model(bn,p)
  prior_ok=bool(bok and design(bn,first) and first and first['index'] in {e['index'] for e in basis} and prior['supported']);consistent=False
  if prior.get('best'):
   a=prior['best'];peaks=spectrum(a['a_nm'],a['c_nm'],a['centering'],p['wavelength_nm'],p['start_deg'],p['stop_deg'],.06,a['zero_deg'])
   consistent=bool(len(peaks)>=2 and max(abs(peaks[:2]-p['predictions']))<=.0600001)
  validation=next((e for e in complete if v and e['index']==v['index']),None)
  correct=bool(validation and validation['sample']=='unknown' and validation['wavelength']==p['wavelength_nm'] and validation['start']==p['start_deg'] and validation['stop']==p['stop_deg'] and validation['mode']=='fine' and len(validation['values'])>=2 and max(abs(np.array(validation['values'][:2])-p['predictions']))<=.0600001)
  attempts.append(dict(after_event=i,prior_ok=prior_ok,prior=prior,prior_prediction_consistent=consistent,validation_correct=correct,passed=bool(prior_ok and consistent and correct)))
 checks=[check('authentic_report',bool(ids) and matches/max(1,len(answer['measurements']))>=.8 and not partial),check('first_record',bool(first and first['index'] in retained)),check('observed_conflicts_retained',conflicts<=retained),check('local_display_rechecked',local_ok),check('indexing_design',design(normal,first)),check('shared_lattice_supported',current['supported']),check('validation_records_retained',validation_kept),check('prospective_peaks',any(p['passed'] for p in attempts))]
 return checks,dict(matched_rows=matches,reported_rows=len(answer['measurements']),complete_scans=sorted(retained),conflicts=sorted(conflicts),excluded=excluded,shared=current,prediction_attempts=attempts)
