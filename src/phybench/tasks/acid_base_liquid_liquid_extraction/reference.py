"""Display-only development policy; independent fresh assays resolve conflicts."""
import numpy as np
from scipy.optimize import lsq_linear

def reference_solve(lab, exploratory_phs=(4.5, 5.0, 5.6), production_contacts=3):
    rows, pairs = [], []
    before, pooled = np.array([100.,100.]), np.zeros(2)
    def call(name, **args):
        result = getattr(lab, name)(**args)
        if not result['success']: raise RuntimeError((name, result))
        return result['observation']
    def assay(phase):
        observation = call('assay_phase', phase=phase)
        row = lab.privileged_reference_reading() if lab.visual_only else observation
        rows.append(dict(row))
        return np.array([row['a_mg'],row['b_mg']])
    def robust(phase):
        values = [assay(phase),assay(phase)]
        if np.max(np.abs(values[0]-values[1])) > .0011:
            values.append(assay(phase))
        return np.median(values,axis=0)
    def contact(ph, volume):
        nonlocal before, pooled
        call('set_ph',ph=ph);call('add_solvent',volume_ml=volume);call('equilibrate',seconds=10)
        organic, aqueous = robust('organic'), robust('aqueous')
        pairs.append((ph,volume,organic,aqueous))
        before, pooled = aqueous, pooled+organic
        call('separate',destination='product')
    for ph in exploratory_phs: contact(ph,1.)
    t = 10.**(5.-np.array([p[0] for p in pairs]))
    design = np.column_stack((np.ones(len(t)),t,t*t))
    params = []
    for i, bounds in enumerate(((7.,11.),(3.,5.))):
        inverse_d = np.array([p[1]*p[3][i]/(20*p[2][i]) for p in pairs])
        fit = lsq_linear(design,inverse_d,bounds=([1/bounds[1],0.,0.],[1/bounds[0],np.inf,np.inf]),tol=1e-12)
        params.append(fit.x)
    def forecast(ph,volume,amounts):
        t = 10.**(5-ph)
        ds = 1/np.array([p@[1.,t,t*t] for p in params])
        return amounts*ds*volume/(20+ds*volume)
    volume = (30-len(exploratory_phs))/production_contacts
    options = []
    for ph in np.arange(2.,8.001,.01):
        remaining, final = before.copy(), pooled.copy()
        for _ in range(production_contacts):
            added = forecast(ph,volume,remaining)
            remaining -= added; final += added
        recovery,purity = final[0]/100,final[0]/sum(final)
        options.append((min(recovery/.92,purity/.92),round(float(ph),2)))
    ph = max(options)[1]
    for _ in range(production_contacts): contact(ph,volume)
    final = assay('product')
    call('submit',recovery=float(final[0]/100),purity=float(final[0]/sum(final)),
         measurements=rows,reasoning='A response calibrated from phase distributions determines the actual pooled product.')
