"""Development display oracle; public acquisitions and observation-only inference."""
import math
from .evidence import points,resolve
from .inverse import fit

def reference_solve(lab,*,alternative=False):
    readings=[];events=[];settings=dict(frequency_hz=2.5,drive_amplitude_mm=.2)
    def call(name,**args):
        result=getattr(lab,name)(**args)
        if not result['success']:raise RuntimeError(result['message'])
        rows=result.get('observation',{}).get('readings',[])
        if lab.visual_only:
            ids={r['reading_id'] for r in rows}
            rows=[r for r in lab.reference_readings() if r['reading_id'] in ids]
        readings.extend(rows)
        if name=='set_drive_frequency':settings['frequency_hz']=args['frequency_hz']
        if name=='set_drive_amplitude':settings['drive_amplitude_mm']=args['amplitude_mm']
        if name in ('free_decay','drive_sample'):
            events.append(dict(kind='decay' if name=='free_decay' else 'drive',event_id=result['observation']['event_id'],
                reading_ids=[r['reading_id'] for r in rows],**settings))
        return rows
    def infer():
        lookup={r['reading_id']:r for r in readings};excluded,_=resolve(events,lookup)
        return fit(points(events,lookup,excluded))['parameters']
    call('free_decay',duration_s=.8)
    call('set_drive_amplitude',amplitude_mm=.2)
    for index,f in enumerate((2.1,2.7,3.3,3.9,4.5) if alternative else (2.2,2.8,3.4,4.0,4.6)):
        call('set_drive_frequency',frequency_hz=f);call('drive_sample')
        if index==1:
            call('drive_sample');call('drive_sample')
    f0,zeta=infer()
    # Refine near the observed resonance; no hidden parameter access.
    for f in (round(f0-.12,2),round(f0+.12,2)):
        call('set_drive_frequency',frequency_hz=max(2.,min(5.,f)));call('drive_sample')
    call('set_drive_amplitude',amplitude_mm=.12 if alternative else .10)
    call('set_drive_frequency',frequency_hz=3.0 if alternative else 3.2);call('drive_sample')
    f0,zeta=infer();target=4.9 if alternative else 4.8
    r=target/f0;prediction=.3/math.sqrt((1-r*r)**2+(2*zeta*r)**2)
    call('commit_prediction',frequency_hz=target,amplitude_mm=prediction,drive_amplitude_mm=.3)
    call('set_drive_frequency',frequency_hz=target);call('set_drive_amplitude',amplitude_mm=.3);call('drive_sample')
    answer=dict(natural_frequency_hz=float(f0),damping_ratio=float(zeta),model_family='high' if zeta>.18 else 'baseline',
        measurements=[{k:r[k] for k in ('reading_id','instrument','value','unit')} for r in readings],
        reasoning='One shared envelope, amplitude and phase model supports the cross-domain estimate and new-frequency prediction.')
    call('submit',**answer)
    return answer
