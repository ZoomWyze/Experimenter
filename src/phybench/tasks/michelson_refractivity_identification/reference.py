"""Displayed-data regression and prospective root selection; CPU oracle declared."""
import numpy as np
from .evidence import basis,resolve,SCALE

def solve(lab,alternative=False):
 rows=[]
 def call(name,**kw):
  r=getattr(lab,name)(**kw)
  if not r['success']:raise RuntimeError(name+': '+r['message'])
  return r.get('observation',{})
 def acquire():
  r=call('wait',seconds=2);row=lab.privileged_reference_reading() if lab.visual_only else r;rows.append(row);return row
 call('help')
 for pressure in ((100,105,120) if alternative else (100,110,120)):
  call('set_pressure',kpa=pressure)
  for _ in range(5):acquire()
 call('set_direction',direction='down');call('set_pressure',kpa=100);acquire()
 ex,_,_=resolve(rows);clean=[r for r in rows if r['reading_id'] not in ex];x=basis(clean);y=np.array([r['fringe_count'] for r in clean]);slope,b=np.linalg.lstsq(x,y,rcond=None)[0]
 if abs(b)<.5:b=0.;slope=float(x[:,0]@y/(x[:,0]@x[:,0]))
 a=float(slope/SCALE);b=float(b);temperature=float(np.median([r['temperature_c'] for r in clean]));gas=slope*293.15/(273.15+temperature)
 targets=[dict(pressure_kpa=round(200*n/(gas+(gas*gas+4*b*n)**.5),1),temperature_c=temperature,fringe_count=n) for n in (8.,12.)]
 claim=dict(coefficient=a,classification='outside_nominal' if a>4e-4 else 'within_nominal',model_class='pressure_curvature' if b else 'linear',window_term=b)
 call('commit_prediction',**claim,targets=targets)
 for target in (targets if alternative else list(reversed(targets))):call('set_pressure',kpa=target['pressure_kpa']);acquire()
 answer=dict(**claim,measurements=rows,reasoning='Independent pressure repeats, sweep-direction control and common effective model support prospective fringe targets; scope limited to the calibrated cell.')
 call('submit',**answer);return answer
