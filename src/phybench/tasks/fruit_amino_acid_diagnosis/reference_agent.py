"""Public-display inference; no seed, hidden parameters or anomaly flags."""
from collections import Counter
import numpy as np
from scipy.optimize import least_squares

def solve(lab,*,volumes=(5.,8.,12.,20.),mass=1.,final_ph=2.,replicates=3):
    def call(name,**kw):
        before=len(lab.reference_readings());r=getattr(lab,name)(**kw)
        if not r['success']:raise RuntimeError(r['message'])
        rows=lab.reference_readings()[before:] if lab.visual_only else r['observation']['readings']
        return r['observation'],rows
    def value(name,instrument,**kw):return next(r['value'] for r in call(name,**kw)[1] if r['instrument']==instrument)
    def peak(s,count=replicates):
        values=[value('measure_peak','peak_area',sample_id=s) for _ in range(count)]
        while True:
            groups=Counter(values).most_common()
            if groups[0][1]>=2 and (len(groups)==1 or groups[0][1]>groups[1][1]):return [groups[0][0]]
            if len(values)>=9:raise RuntimeError('no stable quantized reading cluster within the remaining design budget')
            values.append(value('measure_peak','peak_area',sample_id=s))
    def color(s):return value('measure_color','color_au',sample_id=s,wavelength_nm=450)
    def raw_extract(method='shake'):
        raw=call('take_sample',source='fruit',mass_g=mass)[0]['sample_id']
        return call('extract_sample',sample_id=raw,method=method)[0]
    first=raw_extract();s=first['extract_sample_id'];pigment=color(s)*5.;observed=[];v=5.
    for desired in volumes:
        if desired>v:call('dilute_sample',sample_id=s,solvent_ml=round(desired-v,1));v=desired
        observed.extend((v,0.,y) for y in peak(s))
    standard=call('take_sample',source='certified_standard')[0]['sample_id'];call('transfer_standard',sample_id=s,standard_id=standard)
    observed.extend((v+.5,20.,y) for y in peak(s))
    rows=np.array(observed);V,spike,y=rows.T
    def residual(x):
        A,b,c=x*np.array([100.,5.,30.]);return 12+800*(A+spike)/(V+b*pigment+c*pigment**2/V)-y
    baseline=least_squares(lambda x:residual(np.r_[x,0.]),[1,1],bounds=([.1,0],[2,3]),loss='soft_l1',f_scale=.5,x_scale='jac',max_nfev=150)
    if np.quantile(abs(baseline.fun),.6)<1.:
        x=np.r_[baseline.x,0.]
    else:
        fits=[least_squares(residual,start,bounds=([.1,0,0],[2,3,3]),loss='soft_l1',f_scale=.5,x_scale='jac',max_nfev=200) for start in (np.r_[baseline.x,1.],[1.,1.,1.5])]
        x=min(fits,key=lambda r:r.cost).x
    A,b,c=x*np.array([100.,5.,30.])
    def amount(s,count=replicates):
        p=color(s);z=np.median(peak(s,count));return (z-12)/800*5*(1+b*p+c*p*p),p
    secondary=call('extract_sample',sample_id=first['residue_sample_id'],method='ultrasound')[0]['extract_sample_id']
    residue,_=amount(secondary);total=A+residue/.98;eta=A/total
    original=raw_extract();column=call('condition_column',ph=4.5,column_type='anion_exchange')[0]['column_id']
    flow=call('load_column',column_id=column,sample_id=original['extract_sample_id'])[0]['flowthrough_sample_id']
    passed,p=amount(flow);retention=1-passed/A
    diagnosis='nonlinear_matrix_response' if c>8 else 'extraction_loss' if eta<.8 else 'unwanted_retention' if retention>.2 else 'matrix_suppression' if 1/(1+b*p+c*p*p)<.8 else 'baseline'
    final=raw_extract('ultrasound');column=call('condition_column',ph=final_ph,column_type='high_capacity')[0]['column_id']
    selected=call('load_column',column_id=column,sample_id=final['extract_sample_id'])[0]['flowthrough_sample_id']
    recovered,_=amount(selected,5)
    return lab.submit(diagnosis=diagnosis,recovered_umol=float(recovered),final_sample_id=selected,
        native_umol_per_g=float(total/mass),extraction_fraction=float(eta),retention_fraction=float(np.clip(retention,0,1)),
        matrix_response_coefficients=[1.,float(b),float(c)])
