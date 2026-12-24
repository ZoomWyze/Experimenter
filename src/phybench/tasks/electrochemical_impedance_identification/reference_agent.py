"""Two public measurement policies; visual access is an explicit development display oracle."""
import numpy as np
from .inverse import fit,response,KEYS

def fit_spectrum(frequencies,values):
    estimate=fit(list(zip(frequencies,values)));answer=dict(zip(KEYS,estimate['parameters']));answer['model_class']=estimate['family'];return answer

def reference_solve(lab,*,alternative=False):
    numerical=lab.help()['observation']['numeric_readings_available'];records=[];samples=[]
    def call(name,**kwargs):
        result=getattr(lab,name)(**kwargs)
        if not result['success']:raise RuntimeError(name+': '+result['message'])
        rows=result.get('observation',{}).get('readings',[])
        if rows and not numerical:
            oracle={r['reading_id']:r for r in lab.reference_readings()};rows=[oracle[r['reading_id']] for r in rows]
        records.extend(rows);return rows
    def take():
        r=call('acquire',cycles=4 if alternative else 3);return complex(r[1]['value'],r[2]['value'])
    def repeat():
        values = np.array([take() for _ in range(5)])
        return complex(np.median(values.real), np.median(values.imag))
    call('connect_standard');take();call('load_cell')
    frequencies=[.01,.025,.08,.25,.8,4,15,60,400,4000,9000] if alternative else [10000,3000,100,30,10,3,1,.3,.1,.03,.01]
    for f in frequencies:
        call('set_frequency',frequency_hz=f)
        samples.append((f, repeat()))
    call('set_amplitude',amplitude_mv=10 if alternative else 9)
    samples.append((frequencies[-1], repeat()))
    estimate=fit(samples);params=dict(zip(KEYS,estimate['parameters']));params['model_class']=estimate['family']
    f=.045 if alternative else .06;z=complex(response(f,estimate['parameters']))
    call('commit_prediction',frequency_hz=f,z_real=z.real,z_imag=z.imag)
    call('set_frequency',frequency_hz=f);repeat()
    answer=dict(params,measurements=[{k:r[k] for k in ('reading_id','instrument','value','unit')} for r in records],
        reasoning='Certified reference and joint complex multi-band fit, amplitude linearity, independent discordance controls and a fresh prospective frequency.')
    result=lab.submit(**answer)
    if not result['success']:raise RuntimeError(result['message'])
    return lab.submitted_answer
