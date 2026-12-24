"""Display-only finite synthesis-map enumeration and common calibration witnesses."""
import itertools,json,math
from functools import lru_cache
from scipy.optimize import linprog
from .model import Fragment,circular_digest,redigest,partial_redigest,canonical,resolved_groups
from .inverse import reconstruct
EPS=1e-8;HALF=.050000001
LADDER=(500,1000,2000,4000,8000,16000)

def map_error(length,a,b,candidate):
    """Circular Chebyshev registration: no artificial zero-boundary penalty."""
    aa=[96*x/length for x in a];bb=[96*x/length for x in b];ta,tb=candidate
    if len(aa)!=len(ta) or len(bb)!=len(tb):return math.inf
    best=math.inf
    for sign in (-1,1):
        x=sorted((sign*v)%96 for v in aa);y=sorted((sign*v)%96 for v in bb)
        for ia in range(len(x)):
            for ib in range(len(y)):
                deltas=sorted([(ta[j]-x[(j+ia)%len(x)])%96 for j in range(len(x))]+[(tb[j]-y[(j+ib)%len(y)])%96 for j in range(len(y))])
                width=96-max((deltas[(j+1)%len(deltas)]+(96 if j==len(deltas)-1 else 0)-deltas[j]) for j in range(len(deltas)))
                best=min(best,width/2 if width>EPS else 0.)
    return best

def state_key(e):return (e['lane'],e['revision'])
def resolve(events):
    excluded=[];conflicts=set();ok=True
    for key in {state_key(e) for e in events}:
        group=[e for e in events if state_key(e)==key]
        def disagree(a,b):return len(a['pairs'])!=len(b['pairs']) or any(abs(x-y)>.1+EPS for p,q in zip(a['pairs'],b['pairs']) for x,y in zip(p,q))
        if not any(disagree(a,b) for a,b in itertools.combinations(group,2)):continue
        conflicts.update(e['event_id'] for e in group);choices=[]
        for j,old in enumerate(group):
            rest=group[:j]+group[j+1:]
            if sum(disagree(old,e) for e in rest)>=2 and all(not disagree(a,b) for a,b in itertools.combinations(rest,2)):choices.append(old['event_id'])
        if len(choices)==1:excluded.extend(choices)
        else:ok=False
    return [e for e in events if e['event_id'] not in excluded],conflicts,excluded,ok and len(excluded)<=1

def calibration(events):
    A=[];B=[]
    for e in events:
        if e['recipe']['kind']!='ladder':continue
        if len(e['pairs'])!=6:return None
        for bp,(d,m) in zip(LADDER,e['pairs']):
            if abs(m-50)>HALF:return None
            row=[1.,-math.log10(bp/100.),0.];A.extend([row,[-v for v in row]]);B.extend([d+HALF,-d+HALF])
    if not A:return None
    bounds=[(None,None),(.0001,None),(None,None)]
    results=[linprog([0.,sign,0.],A_ub=A,b_ub=B,bounds=bounds,method='highs') for sign in (1,-1)]
    if not all(r.success for r in results):return None
    return A,B,(results[0].x[1],results[1].x[1])

def feasible(cal,rows,ulo=90.,uhi=150.,slope=None):
    if ulo>uhi:return None
    A,B,srange=cal;A=list(A);B=list(B)
    # k=offset-slope*log10(unit/100), so the unit interval is linear.
    A.extend([[-1.,math.log10(ulo/100.),1.],[1.,-math.log10(uhi/100.),-1.] ]);B.extend([0.,0.])
    for g,d in rows:
        row=[0.,-math.log10(g),1.];A.extend([row,[-v for v in row]]);B.extend([d+HALF,-d+HALF])
    result=linprog([0.,0.,0.],A_ub=A,b_ub=B,bounds=[(None,None),slope or srange,(None,None)],method='highs')
    if not result.success:return None
    o,s,k=map(float,result.x);u=100*10**((o-k)/s)
    return dict(offset_mm=o,slope_mm=s,unit_bp=u)

@lru_cache(maxsize=512)
def partitions(total,count,min_slope):
    ratio=10**(.2/min_slope);out=[]
    def visit(remaining,n,previous,items):
        if n==1:
            if remaining>=previous and (not previous or remaining<previous*ratio+1e-10):out.append(tuple(items+[remaining]))
            return
        for g in range(max(1,previous),remaining//n+1):
            if previous and g>=previous*ratio+1e-10:break
            visit(remaining-g,n-1,g,items+[g])
    visit(total,count,0,[]);return tuple(out)

def digest_options(event,count_range,cal):
    options=[];min_slope=max(.001,cal[2][0])
    per_band=[]
    for d,m in event['pairs']:
        total=round(m*96/500)
        if total<1 or abs(m-500*total/96)>HALF:return []
        choices=[]
        for n in range(1,max(count_range)+1):
            for p in partitions(total,n,min_slope):
                g=math.exp(sum(x*math.log(x) for x in p)/total)
                if feasible(cal,[(g,d)]) is not None:choices.append((p,(g,d)))
        per_band.append(choices)
    for combination in itertools.product(*per_band):
        sizes=tuple(x for p,r in combination for x in p)
        if len(sizes) not in count_range or sum(sizes)!=96:continue
        if tuple(sorted(sizes))!=sizes:continue
        rows=[r for p,r in combination]
        if feasible(cal,rows) is not None:options.append((sizes,rows))
    return options

def spectrum_groups(fs,slope):return resolved_groups(fs,lambda x:-slope*math.log10(x))
def select_group(selection,lookup,candidate,slope,memo):
    event=lookup.get(selection['parent_event'])
    if event is None or not set(event['reading_ids'])<=set(selection['obtained_ids']):raise ValueError('parent not received before selection')
    if event['acquired_request']>=selection['selected_request']:raise ValueError('parent was not previously imaged')
    pairs=event['pairs'];distances=[abs(d-selection['distance_mm']) for d,m in pairs]
    nearest=min(distances,default=math.inf);indices=[j for j,d in enumerate(distances) if d<=.25+EPS and abs(d-nearest)<EPS]
    if len(indices)!=1:raise ValueError('selection must identify a received band center')
    fs=event_fragments(event,lookup,candidate,slope,memo);groups=spectrum_groups(fs,slope)
    if len(groups)!=len(pairs):raise ValueError('parent spectrum mismatch')
    lengths={x for x,m in groups[indices[0]]}
    return [f for f in fs if round(f.length,8) in lengths]

def recipe_fragments(recipe,lookup,candidate,slope,memo):
    if recipe['kind']=='ladder':return [Fragment(x,(),(),50.) for x in LADDER]
    if recipe['kind']=='base':return circular_digest(96,*candidate,recipe['enzymes'])
    parents=select_group(recipe['selection'],lookup,candidate,slope,memo)
    parents=[Fragment(f.length,f.sites_a,f.sites_b,.8*f.mass_ng) for f in parents]
    return partial_redigest(parents,recipe['enzymes']) if recipe['partial'] else redigest(parents,recipe['enzymes'])

def event_fragments(event,lookup,candidate,slope,memo):
    key=event['event_id']
    if key in memo:return memo[key]
    fs=list(recipe_fragments(event['recipe'],lookup,candidate,slope,memo))
    for selection in event['excisions']:
        for f in select_group(selection,lookup,candidate,slope,memo):fs.remove(f)
    memo[key]=fs;return fs

def candidate_witness(events,candidate,cal,ulo=90.,uhi=150.,prediction=None):
    lookup={e['event_id']:e for e in events};lo,hi=cal[2]
    # Every possible integer-species resolution switch; no candidate-specific missed cut.
    cuts={lo,hi}
    for a in range(1,96):
        for b in range(a+1,97):
            value=.2/math.log10(b/a)
            if lo<value<hi:cuts.add(value)
    cuts=sorted(cuts);segments=[(x,x) for x in cuts]+[(a+1e-9,b-1e-9) for a,b in zip(cuts,cuts[1:]) if b-a>2e-9]
    for interval in segments:
        slope=sum(interval)/2;rows=[];memo={};valid=True
        try:
            for e in events:
                if e['recipe']['kind']=='ladder':continue
                fs=event_fragments(e,lookup,candidate,slope,memo);groups=spectrum_groups(fs,slope)
                if len(groups)!=len(e['pairs']):valid=False;break
                for group,(d,m) in zip(groups,e['pairs']):
                    mass=sum(v for g,v in group)
                    if abs(m-mass)>HALF:valid=False;break
                    g=math.exp(sum(v*math.log(g) for g,v in group)/mass);rows.append((g,d))
                if not valid:break
            pu,qu=ulo,uhi
            if valid and prediction:
                fs=recipe_fragments(prediction['recipe'],lookup,candidate,slope,memo);sizes=sorted(f.length for f in fs);values=prediction['lengths']
                if len(sizes)!=len(values):valid=False
                else:
                    pu=max([pu]+[v/(1.02*g) for v,g in zip(values,sizes)]);qu=min([qu]+[v/(.98*g) for v,g in zip(values,sizes)])
        except (ValueError,KeyError,IndexError,RecursionError):valid=False
        if valid:
            witness=feasible(cal,rows,pu,qu,interval)
            if witness is not None:return witness
    return None

@lru_cache(maxsize=256)
def enumerate_models(serialized):
    events=json.loads(serialized);cal=calibration(events)
    if cal is None:return (),0
    full={}
    for e in events:
        r=e['recipe']
        if r['kind']=='base' and not r['partial'] and not e['excisions']:full.setdefault(''.join(sorted(r['enzymes'])),e)
    if not all(k in full for k in ('A','B','AB')):return (),0
    options=[digest_options(full[k],(3,4) if k!='AB' else (6,7,8),cal) for k in ('A','B','AB')]
    candidates=set()
    for a,b,ab in itertools.product(*options):
        if len(ab[0])!=len(a[0])+len(b[0]):continue
        if feasible(cal,a[1]+b[1]+ab[1]) is None:continue
        candidates.update(reconstruct(96,a[0],b[0],ab[0]))
    full_events=[e for e in events if e['recipe']['kind']=='ladder' or (e['recipe']['kind']=='base' and not e['excisions'])]
    candidates={c for c in candidates if candidate_witness(full_events,c,cal) is not None}
    valid=[]
    for candidate in sorted(candidates):
        witness=candidate_witness(events,candidate,cal)
        if witness is not None:valid.append((candidate,witness))
    return tuple(valid),len(candidates)

def infer(events,answer=None,prediction=None):
    serialized=json.dumps(events,sort_keys=True,separators=(',',':'))
    try:models,initial=enumerate_models(serialized)
    except ValueError as exc:return dict(initial_candidates=0,compatible_classes=0,models=(),supported=False,witness=None,search_error=str(exc))
    result=dict(initial_candidates=initial,compatible_classes=len(models),models=models,supported=False,witness=None)
    if len(models)!=1:return result
    candidate,witness=models[0]
    if answer is None and prediction is None:result.update(supported=True,witness=witness);return result
    ulo,uhi=90.,150.
    if answer is not None:
        if map_error(answer['total_length_bp'],answer['sites_a_bp'],answer['sites_b_bp'],candidate)>.45+EPS:return result
        ulo=max(ulo,answer['total_length_bp']/(96*1.01));uhi=min(uhi,answer['total_length_bp']/(96*.99))
    witness=candidate_witness(events,candidate,calibration(events),ulo,uhi,prediction)
    if witness is not None:result.update(supported=True,witness=witness)
    return result
