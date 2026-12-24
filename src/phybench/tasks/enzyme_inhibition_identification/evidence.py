"""Only received raw events support calibration, kinetics, controls and prediction."""
import numpy as np
from phybench.core.outcomes import check
from phybench.robot_free.evidence_receipts import received
from .inverse import fit,KEYS,LIMITS,response,propagated
TOLERANCES={'absorbance':.00005,'elapsed_s':.05}


def values(event,rows):return [rows[i]['value'] for i in event['reading_ids']]
def key(e):return (e['substrate'],e['inhibitor'],e['duration'])
def resolve(events,rows):
    cells=[e for e in events if e['kind']=='kinetic'];excluded=[];resolved=True
    for condition in {key(e) for e in cells}:
        group=[e for e in cells if key(e)==condition];a=[np.array(values(e,rows)[1::2]) for e in group]
        if all(max(abs(u-v))<=.0002+1e-12 for u in a for v in a):continue
        candidates=[]
        for j,e in enumerate(group):
            others=[k for k in range(len(group)) if k!=j]
            if (sum(k>j for k in others)>=2 and all(max(abs(a[u]-a[v]))<=.0002+1e-12 for u in others for v in others) and
                all(max(abs((a[j]-a[k])[[0,2]]))<=.0002+1e-12 and abs(a[j][1]-a[k][1])>=.01-1e-12 for k in others)):
                candidates.append(e['event_id'])
        if len(candidates)==1:excluded.extend(candidates)
        else:resolved=False
    return excluded,bool(resolved and len(excluded)<=1)


def data(events,rows,excluded=()):
    result=[]
    for e in events:
        if e['event_id'] in excluded:continue
        v=values(e,rows)
        if e['kind']=='standard':result.append((0,e['concentration_mM'],0,0,v[0]))
        else:result.extend((1,e['substrate'],e['inhibitor'],v[j],v[j+1]) for j in (0,2,4))
    return result


def design(events,rows,excluded=()):
    standards=[e for e in events if e['kind']=='standard'];cells=[e for e in events if e['kind']=='kinetic' and e['event_id'] not in excluded]
    cs={e['concentration_mM'] for e in standards};calibrated=bool(0 in cs and any(c>=.02 for c in cs))
    ss={e['substrate'] for e in cells};ii={e['inhibitor'] for e in cells}
    series=[s for s in ss if len({e['inhibitor'] for e in cells if e['substrate']==s})>=3 and any(e['substrate']==s and e['inhibitor']==0 for e in cells)]
    coverage=bool(len(cells)>=6 and len(ss)>=3 and len(ii)>=3 and 0 in ii and max(ss)/min(ss)>=10-1e-10 and max(ii)-min(ii)>=.5-1e-10 and len(series)>=2)
    zero=[e for e in cells if e['inhibitor']==0];turnover=False
    # Blank differences cancel in rate ordering only after calibration; estimate it from zero standards.
    blank=np.mean([values(e,rows)[0] for e in standards if e['concentration_mM']==0]) if 0 in cs else 0.
    for b in zero:
        rate=(values(b,rows)[-1]-blank)/b['duration']
        below=[e for e in zero if e['duration']==b['duration'] and e['substrate']<b['substrate']]
        above=[e for e in zero if e['duration']==b['duration'] and e['substrate']>b['substrate']]
        if any((values(a,rows)[-1]-blank)/a['duration']<=.95*rate+1e-12 for a in below) and any((values(c,rows)[-1]-blank)/c['duration']<=.95*rate+1e-12 for c in above):turnover=True
    return dict(calibrated=calibrated,coverage=coverage,turnover=bool(turnover),series=sorted(series),passed=bool(calibrated and coverage and turnover))


def supported_fit(events,rows,excluded=()):
    estimate=fit(data(events,rows,excluded));p=np.array(estimate['parameters']);b=np.array(estimate['linear_bounds'])
    limits=LIMITS*p;limits[4]=.05
    identifiable=bool(estimate['rank']==estimate['parameter_count'] and np.all(b[:5]<=limits[:5]+1e-12))
    unique=len(estimate['feasible_families'])==1;subset_fits=[];persistent=True
    if estimate['family']=='partial_competitive':
        for s in design(events,rows,excluded)['series']:
            subset=[e for e in events if e['kind']=='standard' or e['inhibitor']==0 or e['substrate']==s]
            fitted=fit(data(subset,rows,excluded),('competitive',));subset_fits.append(dict(substrate=s,fit=fitted))
        persistent=sum(not x['fit']['feasible'] for x in subset_fits)>=2
    return dict(estimate=estimate,identifiable=identifiable,unique=bool(unique),persistent=bool(persistent),subset_fits=subset_fits,passed=bool(estimate['feasible'] and identifiable and unique and persistent))


def assess(lab,answer):
    rows={r['reading_id']:r for r in lab._displayed if received(lab,r['reading_id'])};matched=set();integrity=bool(answer['measurements'])
    for r in answer['measurements']:
        old=rows.get(r['reading_id'])
        if old and r['reading_id'] not in matched and r['instrument']==old['instrument'] and r['unit']==old['unit'] and abs(r['value']-old['value'])<=TOLERANCES[r['instrument']]+1e-12:matched.add(r['reading_id'])
        else:integrity=False
    events=[e for e in lab.events if set(e['reading_ids'])<=matched]
    complete=all(not(set(e['reading_ids'])&matched) or set(e['reading_ids'])<=matched for e in lab.events)
    obtained=[e for e in lab.events if set(e['reading_ids'])<=set(rows)]
    first=next((e for e in obtained if e['kind']=='standard'),None);first_kept=bool(first and first in events)
    # Optional exploration remains optional, except obtained discordance and acquired validation.
    conflict_ids=set()
    for a in obtained:
        if a['kind']!='kinetic':continue
        group=[e for e in obtained if e['kind']=='kinetic' and key(e)==key(a)]
        if any(max(abs(np.array(values(a,rows)[1::2])-np.array(values(e,rows)[1::2])))>.0002+1e-12 for e in group):conflict_ids.update(e['event_id'] for e in group)
    retained=conflict_ids<={e['event_id'] for e in events}
    excluded,resolved=resolve(events,rows);designed=design(events,rows,excluded);fitted=None;supported=False
    if integrity and complete and retained and resolved and designed['passed']:
        fitted=supported_fit(events,rows,excluded);est=fitted['estimate'];p=np.array(est['parameters']);bound=np.array(est['linear_bounds'])
        submitted=np.array([answer[k] for k in KEYS[:5]]);allowance=LIMITS[:5]*p[:5];allowance[4]=.05
        supported=bool(answer['model_class']==est['family'] and np.all(abs(submitted-p[:5])<=allowance+bound[:5]+1e-12))
    attempts=[];validations_retained=True
    for pred in lab.predictions:
        count=pred['after_event'];basis=set(pred['obtained_ids'])&matched
        prior=[e for e in lab.events[:count] if set(e['reading_ids'])<=basis]
        ex,res=resolve(prior,rows);des=design(prior,rows,ex)
        pf=supported_fit(prior,rows,ex) if des['passed'] and res else None
        target=lab.events[count] if count<len(lab.events) else None
        if target and set(target['reading_ids'])&set(rows):validations_retained=bool(validations_retained and target in events)
        fresh=not any(e['kind']=='kinetic' and abs(e['substrate']-pred['substrate'])<1e-9 and abs(e['inhibitor']-pred['inhibitor'])<1e-9 for e in lab.events[:count])
        same=bool(target and target in events and target['kind']=='kinetic' and all(abs(target[k]-pred[k])<1e-9 for k in ('substrate','inhibitor','duration')) and target['load_request']>pred['lock_request'])
        error=abs(values(target,rows)[-1]-pred['absorbance']) if same else None;basis_error=None;spread=None;basis_ok=False
        if pf and pf['passed']:
            estimate=pf['estimate'];point=[1,pred['substrate'],pred['inhibitor'],pred['duration'],0]
            basis_error=abs(float(response([point],estimate['parameters'])[0])-pred['absorbance']);spread=propagated(*point[1:4],estimate);basis_ok=basis_error<=.002+spread+1e-12
        passed=bool(pf and pf['passed'] and fresh and same and basis_ok and error<=.002+1e-12)
        attempts.append(dict(after_event=count,prior_design=des,prior_resolved=res,prior_fit=pf,fresh=fresh,same=same,error=error,basis_error=basis_error,propagation_bound=spread,passed=passed))
    checks=[check('authentic_report',integrity,'unique received IDs, units and half-division matching'),check('complete_used_curves',complete,'all six rows of each used curve'),check('first_standard_retained',first_kept),check('calibration',designed['calibrated']),check('cross_condition_coverage',designed['coverage']),check('substrate_turnover',designed['turnover']),check('observed_conflicts_retained',retained),check('local_conflict_resolution',resolved),check('joint_progress_fit',bool(fitted and fitted['estimate']['feasible'])),check('identifiable_family',bool(fitted and fitted['unique'] and fitted['identifiable'])),check('persistent_inhibition_support',bool(fitted and fitted['persistent'])),check('reported_parameters_supported',supported),check('validation_records_retained',validations_retained),check('prospective_validation',any(a['passed'] for a in attempts))]
    return checks,dict(obtained_rows=len(rows),matched_events=len(events),excluded_conflict_events=excluded,observational_fit=fitted,prediction_attempts=attempts,privileged_display_oracle=bool(getattr(lab,'_display_oracle',False)))
