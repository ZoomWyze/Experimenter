"""Display-only response identification, without commitment or evidence gates."""
import numpy as np
from scipy.optimize import least_squares

def reference_solve(lab):
    def call(name,**args):
        before=len(lab.reference_readings());response=getattr(lab,name)(**args)
        if not response['success']:raise RuntimeError(response['message'])
        rows=lab.reference_readings()[before:] if lab.visual_only else response['observation']['readings']
        return {r['instrument']:r['value'] for r in rows}
    def sample():
        values=[call('acquire') for _ in range(3)]
        result={k:float(np.median([row[k] for row in values])) for k in values[0]}
        result['replicates']=values
        return result
    zero=sample()['working_pa']
    call('set_flow',l_min=1.)
    dynamic=[];previous=0.
    for t in (.5,1.,2.,4.,8.,16.,60.):
        call('wait',seconds=t-previous);row=sample()
        dynamic.extend((t,r['working_pa']) for r in row['replicates']);previous=t
    dynamic_pressure=row['reference_pa']
    pressures=[];working=[];flows=[]
    for q in (0.,.35,.65,1.,1.3,1.6,1.9):
        call('set_flow',l_min=q);call('wait',seconds=120.)
        row=sample()
        for r in row['replicates']:
            pressures.append(r['reference_pa']);working.append(r['working_pa']);flows.append(q)
    x=np.array(pressures)/3500;ys=np.array(working)
    design=np.column_stack([x**k for k in range(4)])
    start=np.polynomial.polynomial.polyfit(x,ys,3)
    coeff=least_squares(lambda a:design@a-ys,start,loss='soft_l1',f_scale=.2).x.tolist()
    zero=coeff[0];equilibrium=float(np.polynomial.polynomial.polyval(dynamic_pressure/3500,coeff))
    ts,ys=np.array(dynamic).T
    fitted=least_squares(lambda a:zero+(equilibrium-zero)*(1-np.exp(-ts/a[0]))-ys,[2.],
                         bounds=([.1],[30.]),loss='soft_l1',f_scale=.25)
    tau=float(fitted.x[0])
    a,b=np.linalg.lstsq(np.column_stack([flows,np.array(flows)**2]),pressures,rcond=None)[0]
    from .evaluator import curve_error
    end=2500/3500
    secant=[coeff[0],(float(np.polynomial.polynomial.polyval(end,coeff))-coeff[0])/end,0.,0.]
    nonlinear=curve_error(coeff,secant)>10
    fault='nonlinear_line' if nonlinear else 'zero_offset' if abs(coeff[0])>50 else 'slow_line' if tau>3 else 'normal'
    if fault!='normal':
        call('set_flow',l_min=0.)
        if fault=='zero_offset':call('zero_meter',correction_pa=float(coeff[0]))
        else:call('replace_line')
    return lab.submit(fault,float(a),float(b),tau,coeff)
