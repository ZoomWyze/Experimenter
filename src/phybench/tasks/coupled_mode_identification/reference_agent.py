"""Development display oracle; not a pixel-reading model evaluation."""
import numpy as np
from .inverse import fit,values,KEYS

def reference_solve(lab, *, alternative=False):
    rows=[];observations=[];settings=dict(frequency=.5,drive=0,force=.001,added_mass=0.)
    def take():
        repeated = []
        for _ in range(3):
            result=lab.acquire();assert result['success'],result
            recent=lab.reference_readings()[-4:] if lab.visual_only else result['observation']['readings'];rows.extend(recent)
            repeated.append([r['value'] for r in recent])
        values = np.median(repeated, axis=0)
        values[2] = np.min(np.asarray(repeated)[:, 2])
        observations.append((dict(settings), values))
    lab.state_hypothesis('Test observable network order with independent repeats, both drive ports and known mass perturbation.','A valid network must predict both complex probes after changing mass.')
    take()
    for drive in ([1,0] if alternative else [0,1]):
        lab.set_drive(drive);settings['drive']=drive
        for f in ([.75,1.,1.25,1.5,2.2] if alternative else [.8,1.1,1.35,1.6,2.3]):
            lab.set_frequency(f);settings['frequency']=f;take()
    mass=.13 if alternative else .1
    lab.set_added_mass(mass);settings['added_mass']=mass
    for f in ([.85,1.15,1.75] if alternative else [.9,1.2,1.8]):
        lab.set_frequency(f);settings['frequency']=f;take()
    family,parameters=fit(observations)
    lab.state_hypothesis('The complex displacement response supports '+family+'.','Predict a previously unmeasured mass and frequency.')
    mass=.075 if alternative else .07;frequency=1.08 if alternative else 1.05
    lab.set_added_mass(mass);settings['added_mass']=mass;lab.set_frequency(frequency);settings['frequency']=frequency
    prediction=values(parameters,settings);lab.commit_prediction(*map(float,prediction));take()
    if family=='two_visible_modes':parameters[-1]=0.
    answer=dict(zip(KEYS,map(float,parameters)));answer.update(response_family=family,measurements=[{k:r[k] for k in ('reading_id','instrument','value','unit')} for r in rows],reasoning='Joint passive-network fit to both probe quadratures, drive ports and known mass perturbation; prospective check.')
    lab.submit(**answer);return answer
