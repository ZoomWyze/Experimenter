"""Reference policy uses public observations; visual CPU hook is privileged."""
import numpy as np
from scipy.optimize import least_squares
def fit_rows(rows, forward):
    data=np.asarray(rows);c,a,i,v=data.T
    candidate_cache={}
    def solve(p):
        q,h,d=p
        key=tuple(float(x) for x in p)
        if key not in candidate_cache:
            candidate_cache[key]=forward(1.,float(q),float(h),float(d),list(zip(c,a)))
        rr=candidate_cache[key]
        scale=np.column_stack([i*rr,np.ones(len(v))]);coeff=np.linalg.lstsq(scale,v,rcond=None)[0]
        return scale@coeff-v,coeff
    # Reflection symmetry is observable at the mirrored arrays. Fit the
    # symmetric family directly when the paired voltages agree at the display
    # resolution. Otherwise initialize both signs of the interface slope.
    readings = {(center, spacing, current): observed for center, spacing, current, observed in data}
    mirror_differences = [abs(observed-readings[-center, spacing, current])
                          for (center, spacing, current), observed in readings.items()
                          if center > 0 and (-center, spacing, current) in readings]
    options = dict(diff_step=1e-3, xtol=2e-6, ftol=2e-6, gtol=1e-7, max_nfev=60)
    if mirror_differences and max(mirror_differences) <= .001:
        fit = least_squares(lambda x: solve([*x, 0.])[0], [.3, 4.2],
                            bounds=([.08, 2], [.8, 7]), **options)
        p = np.r_[fit.x, 0.]
    else:
        starts = ([.65, 6.3, -11.], [.65, 6.3, 11.], [.3, 4.2, 0.])
        initial = min(starts, key=lambda start: np.linalg.norm(solve(start)[0]))
        fit = least_squares(lambda x: solve(x)[0], initial,
                            bounds=([.08, 2, -18], [.8, 7, 18]), **options)
        p = fit.x
    _, coeff = solve(p)
    return dict(rho_upper=float(coeff[0]),rho_lower=float(coeff[0]*p[0]),depth_m=float(p[1]),dip_deg=float(p[2]),offset_mv=float(coeff[1]),model_class='horizontal' if p[2]==0 else 'sloping')

def reference_solve(lab,alternative=False,submit=True):
    numerical=lab.help()['observation']['numeric_readings_available'];records=[];data=[]
    def call(name,**kwargs):
        result=getattr(lab,name)(**kwargs)
        if not result['success']:raise RuntimeError(name+': '+result['message'])
        rows=result.get('observation',{}).get('readings',[])
        if not numerical:
            oracle={r['reading_id']:r for r in lab.privileged_reference_readings()};rows=[oracle[r['reading_id']] for r in rows]
        records.extend(rows);return {r['instrument']:r['value'] for r in rows}
    def take():
        readings = [call('acquire') for _ in range(5)]
        return {name: float(np.median([row[name] for row in readings])) for name in readings[0]}
    call('set_current',current_ma=1.)
    geometries=[(0,4),(0,8),(0,12),(1,2),(1,6),(1,10),(-5,2),(5,2),(-4,4),(4,4),(-4,8),(4,8)]
    if alternative:geometries=[(0,8),(0,4),(0,12),(-1,2),(-1,6),(-1,10),(-3,2),(3,2),(-6,4),(6,4),(-2,8),(2,8)]
    for c,a in geometries:
        call('select_array',center_m=c,spacing_m=a);v=take()
        data.append(tuple(v[k] for k in ('center_m','spacing_m','current_ma','voltage_mv')))
    call('set_current',current_ma=-1.);v=take();data.append(tuple(v[k] for k in ('center_m','spacing_m','current_ma','voltage_mv')))
    def forward(upper,lower,depth,dip,geometries):
        result=lab.calculate_response(rho_upper=upper,rho_lower=lower,depth_m=depth,dip_deg=dip,
            arrays=[dict(center_m=float(c),spacing_m=float(a)) for c,a in geometries])
        if not result['success']:raise RuntimeError(result['message'])
        return np.array([r['transfer_ohm'] for r in result['observation']['synthetic_responses']])
    params=fit_rows(tuple(data),forward)
    predicted=-1.*forward(params['rho_upper'],params['rho_lower'],params['depth_m'],params['dip_deg'],([(-2,4)] if alternative else [(-2,8)]))[0]+params['offset_mv']
    target=(-2,4) if alternative else (-2,8)
    call('commit_prediction',center_m=target[0],spacing_m=target[1],current_ma=-1.,voltage_mv=predicted)
    call('select_array',center_m=target[0],spacing_m=target[1]);take()

    answer=dict(**params,measurements=[{k:r[k] for k in ('reading_id','instrument','value','unit')} for r in records],reasoning='Joint public-record fit with original/repeat evidence and prospectively validated fresh condition.')
    if submit:
        result=lab.submit(**answer)
        if not result['success']:raise RuntimeError(result['message'])
    return answer
