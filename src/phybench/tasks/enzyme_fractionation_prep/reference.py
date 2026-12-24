"""Public displays guide a finite pilot; temperature is revised only after pilot failure."""
import math
from .model import salt_mass,MW
def solve(lab):
    rows=[];vol={'feed':20.};salt={'feed':0.};temp={'feed':4.}
    def call(name,**kw):
        n=len(lab.reference_readings()) if lab.visual_only else 0
        r=getattr(lab,name)(**kw)
        if not r['success']:raise RuntimeError(name+': '+r['message'])
        rr=lab.reference_readings()[n:] if lab.visual_only else r['observation']['readings']
        rows.extend({k:v[k] for k in ('reading_id','instrument','value','unit')} for v in rr)
        return r['observation'],[v['value'] for v in rr]
    def sample_once(b):
        o,_=call('take_sample',batch_id=b);vol[b]-=.05
        # proportional dissolved salt loss; no hidden concentration access.
        salt[b]*=vol[b]/(vol[b]+.05)
        _,v=call('assay',sample_id=o['sample_id']);return (v[0]-.01)/.1,(v[2]-v[1])/.3
    def sample(b):
        import statistics
        samples=[sample_once(b) for _ in range(3)]
        return tuple(statistics.median(r[i] for r in samples) for i in (0,1))
    def aliquot(v):
        o,_=call('aliquot',batch_id='feed',volume_ml=v);b=o['batch_id'];vol[b]=v;salt[b]=0.;temp[b]=4.;vol['feed']-=v;return b
    def heat(b,t):call('set_temperature',batch_id=b,temperature=t);temp[b]=t
    def cut(b,s):
        g=salt_mass(vol[b],salt[b],temp[b],s);call('add_salt',batch_id=b,mass_g=g);vol[b]+=.54*g;salt[b]+=g/MW*1000
        o,_=call('centrifuge',batch_id=b);a,p=o['supernatant_id'],o['pellet_id'];e=min(.1,.02*vol[b]);f=e/vol[b]
        for key,v,part in [(a,vol[b]-e,1-f),(p,e,f)]:vol[key]=v;salt[key]=salt[b]*part;temp[key]=temp[b]
        return a,p
    def buffer(b,v):call('add_buffer',batch_id=b,volume_ml=v);vol[b]+=v
    _,e0=sample('feed');original_E=e0*20
    selected=None
    for t in (4.,20.):
        probe=aliquot(.5);heat(probe,t);sup,_=cut(probe,.75);_,ce=sample(sup)
        theta=.75+math.log(max(ce,1e-8))/18
        lo,hi=theta-.12,theta+.14
        pilot=aliquot(.8);heat(pilot,t);low,_=cut(pilot,lo);_,pel=cut(low,hi);buffer(pel,.8)
        total,ce=sample(pel);purity=ce/max(total,1e-12);yield_=ce*vol[pel]/(e0*.8)
        if purity>=.85 and yield_>=.70:selected=(t,lo,hi,purity,yield_);break
    if selected is None:raise RuntimeError('no successful development pilot')
    t,lo,hi,pp,yy=selected
    # Main pilot scaling predicts recovery; resuspension/sample losses explicitly estimated.
    main_v=vol['feed'];recovery=yy*(main_v/20)*(.8/(.8-.05))*.97
    heat('feed',t);low,_=cut('feed',lo);_,pel=cut(low,hi);buffer(pel,3.)
    call('load_dialysis',batch_id=pel);call('replace_bath',volume_ml=100.);call('wait_dialysis',duration=20.);call('replace_bath',volume_ml=100.);call('wait_dialysis',duration=20.);call('recover_dialysis')
    # Salt state no longer needed for controls; physical diffusion is lab-owned.
    call('designate_product',batch_id=pel)
    return lab.submit()
