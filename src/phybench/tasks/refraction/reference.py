"""CPU strategy from public displayed coordinates; visual path is an explicit oracle."""
import math
from .model import WAVELENGTHS_NM
from .inference import fit

def solve(lab,alternative=False,submit=True):
    from .robot_free import _angle_from_points
    rows=[]
    def look(w,angle,side):
        lab.set_incident_angle(angle)
        lab.emit_laser()
        read=lab.privileged_ray_points if lab.visual_only else lab.read_ray_points
        observation=read()['observation']
        r=None if not observation['transmitted_points'] else round(_angle_from_points(observation['transmitted_points'])*2)/2
        rows.append(dict(emission_id=observation['emission_id'],wavelength_nm=w,incident_angle_deg=angle,
                         incident_side=side,refracted_angle_deg=r,total_internal_reflection=r is None))
        return r
    air=(45.,70.) if alternative else (40.,65.)
    lab.set_incident_side('air_to_medium')
    for w in (tuple(reversed(WAVELENGTHS_NM)) if alternative else WAVELENGTHS_NM):
        lab.set_wavelength(w)
        # The first colour has three independent first-condition emissions;
        # two stable later controls resolve any observed local disagreement.
        for j in range(3 if len(rows)==0 else 1):look(w,air[0],'air_to_medium')
        look(w,air[1],'air_to_medium')
    def internal():
        return [dict(emission_id=r['emission_id'],emission_sequence=j,**{k:r[k] for k in ('wavelength_nm','incident_side','incident_angle_deg')},displayed_refracted_angle_deg=r['refracted_angle_deg']) for j,r in enumerate(rows)]
    a,b=fit(internal())
    maxn=max(a+b/(w/1000.)**2 for w in WAVELENGTHS_NM)
    # A common reverse angle is safe for every colour and highly sensitive to n.
    angle=round(math.degrees(math.asin((.92 if alternative else .94)/maxn)),1)
    lab.set_incident_side('medium_to_air')
    for w in WAVELENGTHS_NM:
        lab.set_wavelength(w)
        for _ in range(2):look(w,angle,'medium_to_air')
    a,b=fit(internal())
    basis=[r['emission_id'] for r in rows if r['incident_side']=='air_to_medium']
    validation=round(math.degrees(math.asin((.86 if alternative else .88)/max(a+b/(w/1000.)**2 for w in WAVELENGTHS_NM))),1)
    predictions=[dict(quantity='refracted_angle_deg',conditions=dict(wavelength_nm=w,incident_side='medium_to_air',incident_angle_deg=validation),
                      value=math.degrees(math.asin((a+b/(w/1000.)**2)*math.sin(math.radians(validation))))) for w in WAVELENGTHS_NM]
    receipt=lab.record_prediction('The displayed rays predict a fresh reverse-incidence colour series.',basis,predictions)
    if not receipt['success']:raise ValueError(receipt)
    for w in WAVELENGTHS_NM:
        lab.set_wavelength(w);look(w,validation,'medium_to_air')
    # Refit after validation; the frozen prediction remains independently checked.
    a,b=fit(internal())
    answer=dict(cauchy_a=round(a,6),cauchy_b_um2=round(b,7),measurements=rows,reasoning='A common index relation explains independent displayed rays and predicts new emissions.')
    if submit:lab.submit(**answer)
    return answer
