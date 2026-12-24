"""Public detector fitting with two reproducible optical sampling strategies."""
from .inverse import fit,value

BASE_POSITIONS=(-6.,-4.,-3.,-2.4,-1.2,-.8,-.4,.4,.8,1.2,2.4,3.,4.,6.)
ALTERNATIVE_POSITIONS=(-7.2,-5.,-3.6,-2.,-1.4,-.6,-.2,.2,.6,1.4,2.,3.6,5.,7.2)

def reference_solve(lab,alternative=False,submit=True,wrong_prediction=False):
    readings=[];records=[]
    def call(name,**args):
        result=getattr(lab,name)(**args)
        if not result['success']:raise RuntimeError(result['message'])
        rows=result.get('observation',{}).get('readings',[])
        if lab.visual_only and rows:
            ids={r['reading_id'] for r in rows}; rows=[r for r in lab.reference_readings() if r['reading_id'] in ids]
        readings.extend(rows)
        if name=='capture_pattern':
            wavelength=next(r['value'] for r in rows if r['instrument']=='wavelength_nm')
            distance=next(r['value'] for r in rows if r['instrument']=='screen_distance_m')
            records.append([dict(position_mm=r['position_mm'],wavelength_nm=wavelength,distance_m=distance,value=r['value']) for r in rows if r['instrument']=='intensity'])
        return rows
    grid=ALTERNATIVE_POSITIONS if alternative else BASE_POSITIONS
    if alternative:
        call('set_wavelength',wavelength_nm=600);call('set_screen_distance',distance_m=1.1)
    call('capture_pattern');call('capture_pattern')
    conflict=any(abs(a['value']-b['value'])>.012 for a,b in zip(records[0],records[1]))
    if conflict or not alternative:call('capture_pattern')
    normal=records[1:]
    call('set_wavelength',wavelength_nm=500 if alternative else 600)
    call('set_screen_distance',distance_m=.9 if alternative else 1.2);call('capture_pattern')
    estimate=fit([p for record in normal+[records[-1]] for p in record]);d,a=estimate['parameters']
    wavelength,distance=(600,1.3) if alternative else (650,1.3)
    position=max((p for p in grid if abs(p)>=.6),key=lambda p:float(value(p,wavelength,distance,[d,a])))
    predicted=float(value(position,wavelength,distance,[d,a]));locked=(0. if predicted>.5 else 1.) if wrong_prediction else predicted
    call('commit_prediction',wavelength_nm=wavelength,distance_m=distance,position_mm=position,intensity=locked)
    call('set_wavelength',wavelength_nm=wavelength);call('set_screen_distance',distance_m=distance);call('capture_pattern')
    measurements=[r for r in readings if r['instrument'] in ('wavelength_nm','screen_distance_m') or
        round(r.get('position_mm',r['value']),2) in grid]
    ratio=estimate['ratio'];orders=[m for m in range(-12,13) if m and m%ratio==0]
    answer=dict(separation_mm=d,width_mm=a,missing_orders=orders,measurements=measurements,
        reasoning='Independent detector samples support the carrier, envelope and missing-order set; a frozen forecast tests a new optical scale.')
    if submit:call('submit',**answer)
    return answer
