"""Public-operation solver; the visual branch is a privileged CPU display oracle."""
import numpy as np
from .model import advance
from .contract import HOLDOUT
from .inverse import identify

def solve(lab,*,alternative=False,revise=False):
    rows=[];records=[]
    def call(name,**kw):
        n=len(lab.reference_readings()) if lab.visual_only else 0
        result=getattr(lab,name)(**kw)
        if not result['success']:raise RuntimeError(result['message'])
        rr=lab.reference_readings()[n:] if lab.visual_only else result['observation']['readings']
        rows.extend({k:v[k] for k in ('reading_id','instrument','value','unit')} for v in rr)
        return [v['value'] for v in rr]
    def run(c,fresh=True,record=True):
        if fresh:call('replace_cartridge')
        call('set_feed',feed_a=c['feed_a'],feed_b=c['feed_b']);call('set_flow',flow=c['flow'])
        y=call('acquire',duration=c['duration'])
        if record:records.append((tuple(sorted(c.items())),fresh,tuple(y)))
        return y
    base=dict(feed_a=.6,feed_b=0.,flow=.04,duration=6.)
    if alternative:base.update(feed_a=0.,feed_b=.6)
    first=run(base);second=run(base);third=run(base)
    median=tuple(np.median([first,second,third],axis=0))
    records[:3]=[(r[0],True,median) for r in records[:3]]
    run(dict(base,**({'feed_b':1.2} if alternative else {'feed_a':1.2})))
    run(dict(base,feed_a=.6 if alternative else 0.,feed_b=0. if alternative else .6))
    mixed=dict(base,feed_a=.6,feed_b=.6)
    run(mixed);run(dict(mixed,feed_a=0.,feed_b=0.,duration=20.),fresh=False)
    run(dict(mixed,flow=.07))
    p=list(identify(tuple(records)));mechanism='dual_domain' if p[4] else 'single_domain'
    def commit(c,bad=False):
        _,head,state=advance(p,np.zeros((3,3,2)),**c)
        _,tail,_=advance(p,state,feed_a=0.,feed_b=0.,flow=c['flow'],duration=10.)
        prediction=[1.9]*4 if bad else np.r_[head[-1],tail[-1]].tolist()
        call('commit_prediction',mechanism=mechanism,parameters=p,predictions=prediction,validation_condition=c)
        run(c,record=False);run(dict(feed_a=0.,feed_b=0.,flow=c['flow'],duration=10.),fresh=False,record=False)
    commit(HOLDOUT,bad=revise)
    if revise:commit(dict(feed_a=.5,feed_b=.7,flow=.05,duration=7.))
    return lab.submit(rows,'Independent cartridges, feed and flow contrasts, full retained-state desorption '
        'and a new-condition prospective check support this mechanism and its parameters.')
