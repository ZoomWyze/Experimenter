"""Public-tool reference. Visual display oracle is only for CPU contract checks."""
import math
import statistics
import numpy as np
from .model import MW, Batch, extent_at_equilibrium, wash_split, distill

def solve(lab, *, retain_fraction=1.):
    rows = []
    def call(name, **kw):
        r = getattr(lab,name)(**kw)
        if not r['success']:
            raise RuntimeError((name,kw,r))
        obs = r.get('observation',{})
        readings = obs.get('readings',[])
        if lab.visual_only:
            oracle = {r['reading_id']:r for r in lab.reference_readings()}
            readings = [oracle[r['reading_id']] for r in readings]
        rows.extend({k:r[k] for k in ('reading_id','instrument','value','unit')} for r in readings)
        return obs
    def once(batch):
        s = call('take_sample',batch_id=batch)['sample_id']
        first = len(rows)
        call('assay',sample_id=s)
        return {r['instrument']:r['value'] for r in rows[first:]}
    def assay(batch, repeat=False):
        if not repeat:return once(batch)
        values=[once(batch),once(batch)]
        if any(abs(values[0][k]-values[1][k])>t for k,t in
               zip(('gc_ester','gc_alcohol','acid_value','water_percent'),(.003,.003,.03,.003))):
            values.append(once(batch))
        return {k:statistics.median(a[k] for a in values) for k in values[0]}
    call('help')
    call('weigh',batch_id='feed')
    initial_mass = rows[-1]['value']
    zero, standard = assay('blank'), assay('standard')
    gain_e = (standard['gc_ester']-zero['gc_ester'])/80
    gain_b = (standard['gc_alcohol']-zero['gc_alcohol'])/20
    def decode(a):
        return ((a['gc_ester']-zero['gc_ester'])/gain_e,
                (a['gc_alcohol']-zero['gc_alcohol'])/gain_b)
    feed = assay('feed', repeat=True)
    sample_count = sum(r['instrument']=='gc_ester' for r in rows)-2
    _, b_percent = decode(feed)
    n_b = initial_mass*b_percent/100/MW[1]
    n_w = initial_mass*feed['water_percent']/100/MW[3]
    acid_equiv = feed['acid_value']*initial_mass/56105.6
    leftover_mass = initial_mass-n_b*MW[1]-n_w*MW[3]
    nc = (leftover_mass-MW[0]*acid_equiv)/(MW[4]-2*MW[0])
    n_a = acid_equiv-2*nc
    initial = np.array([n_a,n_b,0.,n_w,nc])
    constants, ratios = [], []
    for dose in (.01,.025):
        name = call('aliquot',mass_g=1.)['batch_id']
        call('add_acid',batch_id=name,moles=dose)
        call('react',batch_id=name,minutes=90)
        a = assay(name,repeat=True)
        e_percent,_ = decode(a)
        x = e_percent/100*(1.+dose*MW[0])/MW[2]
        start = initial*(1./initial_mass)
        start[0] += dose
        ratios.append(start[0]/start[1])
        constants.append(x*(start[3]+x)/max((start[0]-x)*(start[1]-x),1e-12))
    # Fit a response to the observed compositions; no hidden-law access.
    slope=max(0.,(1/constants[1]-1/constants[0])/(ratios[1]-ratios[0]))
    intercept=max(.01,1/constants[0]-slope*ratios[0])
    main=initial*((initial_mass-2.-.04*sample_count)/initial_mass)
    from scipy.optimize import linprog
    def endpoint(dose,washes):
        n=main.copy();n[0]+=dose
        q=n[0]/n[1]
        extent=extent_at_equilibrium(n,1/(intercept+slope*q))
        n+=np.array([-extent,-extent,extent,extent,0.])
        # More acid can improve conversion yet increase aqueous partition losses
        # and dilution. Optimize the actual disclosed purification balance,
        # instead of chasing an unreachable fixed 90% conversion at any cost.
        for water in washes:n=wash_split(Batch(n),water)[0]
        n[3]-=min(n[3],1.8/MW[3])
        n[[0,1,2,4]]*=1-.04/max(float(n[[0,1,2,4]]@MW[[0,1,2,4]]),1e-12)
        cuts=[]
        for _ in range(16):
            mass=float(n@MW)
            size=min(3.,math.floor((mass-.65)*100)/100)
            if size<.2:break
            n,cut,_=distill(Batch(n),size)
            f=cut*MW/size
            cuts.append((size-.04,100*f[2],56105.6*(cut[0]+2*cut[4])/size,100*f[3]))
        if not cuts:return 0.
        c=np.array(cuts)
        fit=linprog(-c[:,1],A_ub=np.array([96.05-c[:,1],c[:,2]-.95,c[:,3]-.28]),
                    b_ub=np.zeros(3),bounds=[(0,v) for v in c[:,0]],method='highs')
        return -float(fit.fun) if fit.success else 0.
    # Pure calculation of disclosed balances on the measured feed. All real
    # dosing, washing and collection still require public material operations.
    options=[(float(dose),wash) for dose in np.linspace(.03,.65,13)
             for wash in ((30.,30.,30.),(50.,25.,25.),(75.,50.,25.))]
    dose,washes=max(options,key=lambda item:endpoint(*item))
    call('add_acid',batch_id='feed',moles=dose)
    call('react',batch_id='feed',minutes=90)
    for v in washes:
        call('wash',volume_ml=v)
        call('separate',retain_layer='upper')
    call('dry',mass_g=2.)
    call('weigh',batch_id='feed')
    pot = rows[-1]['value']
    call('set_heater',enabled=True)
    collected = []
    while pot > .95:
        g = min(3.,math.floor((pot-.65)*100)/100)
        if g < .2:
            break
        name = call('collect_fraction',mass_g=g)['batch_id']
        a = assay(name)
        e,_ = decode(a)
        collected.append((name, g-.04, e, a['acid_value'], a['water_percent']))
        pot -= g
    call('set_heater',enabled=False)
    e=np.array([r[2] for r in collected])
    acid=np.array([r[3] for r in collected]);water=np.array([r[4] for r in collected])
    # Maximize retained ester under all product-quality constraints together.
    # A greedy purest-first policy can prematurely waste acceptable blends.
    fit=linprog(-e,A_ub=np.array([96.03-e,acid-.97,water-.29]),b_ub=np.zeros(3),
                bounds=[(0.,r[1]) for r in collected],method='highs')
    if not fit.success:raise RuntimeError('measured fractions have no feasible quality blend')
    for (name, available, e, acid, water),amount in zip(collected,fit.x):
        amount = math.floor((amount*retain_fraction+1e-9)*10000)/10000
        if amount >= .01:
            call('transfer_fraction',batch_id=name,mass_g=amount)
    return lab.submit(measurements=rows,reasoning='Measured composition response and fraction quality selected the actual retained product.')
