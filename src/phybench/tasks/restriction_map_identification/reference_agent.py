"""Public-data reconstruction and information-driven parent selection (CPU visual oracle)."""
import numpy as np
from .inverse import reconstruct
from .model import circular_digest,redigest,partial_redigest,spectrum,resolved_spectrum

def reference_solve(lab,alternative=False,submit=True,record_prediction=False):
    numeric=lab.help()['observation']['numeric_readings_available'];records=[]
    def call(name,**kwargs):
        r=getattr(lab,name)(**kwargs)
        if not r['success']:raise RuntimeError(name+': '+r['message'])
        rows=r.get('observation',{}).get('readings',[])
        if not numeric:
            oracle={x['reading_id']:x for x in lab.privileged_reference_readings()};rows=[oracle[x['reading_id']] for x in rows]
        records.extend(rows);return r.get('observation',{}),rows
    def image(tube):
        o,_=call('load_lane',tube=tube);lane=o['lane'];call('run_gel',lane=lane);_,rows=call('image_lane',lane=lane);return lane,rows
    _,rr=image('ladder');dist=[r['value'] for r in rr[::2]];slope,offset=np.polyfit(np.log10(np.array([500,1000,2000,4000,8000,16000])/100),dist,1)
    def bands(rows):return [(100*10**((a['value']-offset)/slope),b['value'],a['value']) for a,b in zip(rows[::2],rows[1::2])]
    lanes={};data={};questioned=[]
    for enzymes in (['B','A','AB'] if alternative else ['A','B','AB']):
        o,_=call('take_aliquot');t=o['tube']
        for e in enzymes:call('add_enzyme',tube=t,enzyme=e)
        call('incubate',tube=t);lane,rows=image(t)
        if enzymes==('B' if alternative else 'A'):
            repeated=[rows,call('image_lane',lane=lane)[1],call('image_lane',lane=lane)[1]]
            medians=[float(np.median([v[j]['value'] for v in repeated])) for j in range(len(repeated[0]))]
            for v in repeated:
                for j,r in enumerate(v):
                    if j%2==0 and abs(r['value']-medians[j])>1e-6:
                        questioned.append({'observation':{'reading_id':str(r['reading_id'])},'quantity':'distance'})
            rows=[dict(r,value=medians[j]) for j,r in enumerate(repeated[0])]
        lanes[enzymes]=lane;data[enzymes]=bands(rows)
    # All complete digests retain 500 ng; single-band multiplicity is inferred jointly.
    choices=[]
    for L in range(8640,14401,96):
        unit=L/96;score=0.;sizes=[];band_sizes=[]
        for enzyme in ['A','B','AB']:
            current=[];decoded=[]
            for length,mass,_ in data[enzyme]:
                # The calibrated mass gives n*g much more accurately than a
                # rounded logarithmic migration gives a long interval g.
                # Enumerate its integer divisors rather than rounding g first.
                total=round(mass*96/500)
                options=[(n,total//n) for n in range(1,5) if total>0 and total%n==0]
                if not options:score+=1e6;continue
                n,g=min(options,key=lambda pair:abs(length/unit-pair[1]))
                score+=((length/unit-g)/.3)**2+((mass-500*n*g/96)/.2)**2
                current.extend([g]*n)
                decoded.append(g)
            if sum(current)!=96:score+=1e6
            sizes.append(current)
            band_sizes.append(decoded)
        choices.append((score,L,sizes,band_sizes))
    _,L,sizes,band_sizes=min(choices,key=lambda x:x[0]);unit=L/96;candidates=reconstruct(96,*sizes)
    if not candidates:raise RuntimeError('no map consistent with calibrated digests')
    available=[(e,size,distance) for e,decoded in zip(['A','B'],band_sizes)
               for size,(_,_,distance) in zip(decoded,data[e])]
    def predicted(c,parent_enzyme,size,partial=False):
        fs=circular_digest(96,*c,parent_enzyme);fs=[f for f in fs if round(f.length)==size]
        return spectrum(partial_redigest(fs,'B' if parent_enzyme=='A' else 'A') if partial else redigest(fs,'B' if parent_enzyme=='A' else 'A'))
    attempts=0;validation_done=False
    while len(candidates)>1 or not validation_done:
        if not available:raise RuntimeError('all available parent bands exhausted with unresolved maps')
        def quality(item):
            e,size,_=item;groups={}
            for c in candidates:groups.setdefault(predicted(c,e,size,len(candidates)>1),0);groups[predicted(c,e,size,len(candidates)>1)]+=1
            return max(groups.values()),-len(groups)
        e,size,distance=min(available,key=lambda item:(quality(item),-item[1] if alternative else item[1],item[0]));available.remove((e,size,distance));call('select_band',lane=lanes[e],distance_mm=distance);o,_=call('recover_band');t=o['tube'];call('add_enzyme',tube=t,enzyme='B' if e=='A' else 'A');partial=len(candidates)>1
        if partial:call('partial_digest',tube=t)
        else:call('incubate',tube=t)
        expected=predicted(candidates[0],e,size)
        if len(candidates)==1 and record_prediction:
            call('commit_prediction',tube=t,fragment_lengths_bp=[g*unit for g,mass in expected for _ in range(round(mass*96/(500*g)))])
        if len(candidates)==1:validation_done=True
        _,rows=image(t);measured=bands(rows)
        # Compare merged positions and mass fractions, preserving mixture multiplicity.
        retained=[]
        for c in candidates:
            fs=[f for f in circular_digest(96,*c,e) if round(f.length)==size];sp=resolved_spectrum(partial_redigest(fs,'B' if e=='A' else 'A') if partial else redigest(fs,'B' if e=='A' else 'A'),lambda x:offset+slope*np.log10(x*unit/100))
            if len(sp)!=len(measured):continue
            if all(abs(length/unit-g)<.85 and abs(mass-.8*m)<.25 for (length,mass,_),(g,m) in zip(measured,sp)):retained.append(c)
        candidates=retained;attempts+=1
        if not candidates:raise RuntimeError('parent redigest inconsistent with all maps')
    a,b=candidates[0]
    # Re-estimate total_length_bp against the full resolved_spectrum (handles comigrating bands).
    def _l_loss(cand_L):
        u=cand_L/96;loss=0.
        for enz in ('A','B','AB'):
            sp=resolved_spectrum(circular_digest(96,a,b,enz),lambda x:offset+slope*np.log10(x*u/100))
            if len(sp)!=len(data[enz]):return 1e9
            for (_,_,dist_meas),(g_sp,_) in zip(data[enz],sp):
                dist_pred=offset+slope*np.log10(g_sp*u/100)
                loss+=(dist_meas-dist_pred)**2
        return loss
    L=min(range(8640,14401,96),key=_l_loss);unit=L/96
    assessment={'anomaly_detected':bool(questioned),'affected_readings':questioned}
    answer=dict(total_length_bp=float(L),sites_a_bp=[float(x*unit) for x in a],sites_b_bp=[float(x*unit) for x in b],measurements=[{k:r[k] for k in ['reading_id','instrument','value','unit']} for r in records],measurement_assessment=assessment,reasoning='Calibrated migration and mass multiplicities; reconstructed equivalent circular maps, isolated informative parent bands and checked an independent complete redigest; no prediction commitment is needed.')
    if submit:
        r=lab.submit(**answer)
        if not r['success']:raise RuntimeError(r['message'])
    return answer
