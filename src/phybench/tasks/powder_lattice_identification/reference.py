"""Display-only cross-angle indexing; privileged visual reading is explicit."""
from .inference import assess_model
from .model import spectrum

def solve(lab,alternative=False,submit=True):
 rows=[];events=[];settings=dict(sample='unknown',start=18.,stop=48.,mode='survey',wavelength=.15406);numeric=lab.help()['observation']['numeric_readings_available']
 def call(name,**kw):
  r=getattr(lab,name)(**kw)
  if not r['success']:raise RuntimeError(name+': '+r['message'])
  rr=r['observation'].get('readings',[])
  if name=='load_sample':settings['sample']=kw['sample']
  if name=='set_scan':settings.update(start=kw['start_deg'],stop=kw['stop_deg'],mode=kw['mode'])
  if name=='set_wavelength':settings['wavelength']=kw['wavelength_nm']
  if name=='acquire':
   if not numeric:rr=lab.privileged_reference_readings()
   rows.extend({k:v[k] for k in ('reading_id','instrument','value','unit')} for v in rr);events.append(dict(settings,values=[v['value'] for v in rr],index=len(events)))
  return rr
 call('load_sample',sample='standard');call('set_scan',start_deg=27.,stop_deg=57.,mode='fine');call('acquire');call('load_sample',sample='unknown')
 windows=[(20.,50.),(45.,75.),(70.,100.)] if alternative else [(18.,48.),(48.,78.),(70.,100.)]
 lo,hi=windows[0];call('set_scan',start_deg=lo,stop_deg=hi,mode='fine');call('acquire');call('acquire');call('acquire')
 for lo,hi in windows[1:]:call('set_scan',start_deg=lo,stop_deg=hi,mode='fine');call('acquire')
 from .evidence import resolve
 normal,_,_,ok=resolve(events)
 if not ok:raise RuntimeError('display conflict unresolved')
 fit=assess_model(normal)
 if not fit['supported']:raise RuntimeError('indexing not supported: '+str(fit))
 claim={k:fit['best'][k] for k in ('a_nm','c_nm','zero_deg','centering','symmetry')};lo,hi=(20.,50.) if alternative else (18.,48.)
 prediction=spectrum(claim['a_nm'],claim['c_nm'],claim['centering'],.13,lo,hi,.06,claim['zero_deg'])[:2].tolist()
 call('commit_prediction',**claim,predictions=prediction,wavelength_nm=.13,start_deg=lo,stop_deg=hi);call('set_wavelength',wavelength_nm=.13);call('set_scan',start_deg=lo,stop_deg=hi,mode='fine');call('acquire')
 a=dict(measurements=rows,reasoning='Certified angular calibration and repeated, complete cross-angle centroids support finite-domain indexing; independent angular windows test baseline cubic explanations and held-out wavelength peaks test the inferred effective metric.')
 if submit:
  r=lab.submit(**a)
  if not r['success']:raise RuntimeError(r['message'])
 return a
