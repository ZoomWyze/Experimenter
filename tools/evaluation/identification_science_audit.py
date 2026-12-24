"""Developer baseline-family refits and parameter-independent exclusion witnesses.

This checks scientific environment design, never an agent's discovery process.
Numerical multi-start fits are empirical exclusions on recorded grids, not global
continuous-domain uniqueness proofs. Symmetry/conservation witnesses hold for
every parameter in the stated baseline family.
"""
import argparse, importlib, json, math, sys, time, traceback
from pathlib import Path
import numpy as np
from scipy.optimize import least_squares, linprog
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/'src'),str(ROOT)]
from tools.evaluation.audit_identification_result_only import tasks


def module(task,name='model'):
    return importlib.import_module(f'phybench.tasks.{task}.{name}')


def linear_envelope(x,y):
    """Exact finite-grid minimax refit of all linear nuisance coefficients."""
    x=np.atleast_2d(x);y=np.asarray(y)
    if x.shape[0]!=len(y):x=x.T
    result=linprog([0.]*x.shape[1]+[1.],A_ub=np.vstack([np.c_[x,-np.ones(len(y))],np.c_[-x,-np.ones(len(y))]]),
                   b_ub=np.r_[y,-y],bounds=[(None,None)]*x.shape[1]+[(0,None)],method='highs')
    if not result.success:raise RuntimeError(result.message)
    return float(result.x[-1]),result.x[:-1].tolist()


def nonlinear(predict,y,initials,lo,hi):
    y=np.asarray(y)
    fits=[least_squares(lambda p:np.asarray(predict(p)).ravel()-y.ravel(),x,bounds=(lo,hi),
                        x_scale='jac',max_nfev=600,ftol=1e-10,xtol=1e-10,gtol=1e-10) for x in initials]
    fit=min(fits,key=lambda f:float(f.fun@f.fun))
    # RMS itself is a lower bound on maximum error for this optimized LS fit.
    # It is explicitly reported as numerical best-found, never a global proof.
    return float(np.sqrt(np.mean(fit.fun**2))),fit.x.tolist()


def audit(task,seed,level):
    m=module(task);p=None;method='parameter-independent baseline invariant';unit='display units'
    if task=='calorimetry':
        model=m.CalorimetryModel(seed=seed,difficulty=level);t=np.array([2,4,8,12,20,35,60,90,150,240,360.])
        y=np.array([model.mixture_temperature(v) for v in t])
        def curve(p):
            initial,rise,k=p;c=np.exp(-k*t)
            return model.room_c+(initial-model.room_c)*c+rise*(c-np.exp(-t/8))/(1-8*k)
        bound,p=nonlinear(curve,y,[[model.mixed_initial_c,6,.002],[model.mixed_initial_c,7,.006]],
                          [model.room_c-2,1,.00001],[model.room_c+2,12,.012]);limit=.05;unit='C';method='multi-start baseline single-channel refit, shared initial/rise/k'
    elif task=='cantilever_elasticity_identification':
        model=m.CantileverElasticityIdentificationModel(seed=seed,difficulty=level)
        x=np.array([float(l)**3*f for l in m.LENGTHS_MM for f in m.LOADS_N]);y=np.array([m.deflection_mm(f,l,m.WIDTH_MM,model.thickness_mm,model.modulus_gpa,model.clamp_nm_per_rad) for l in m.LENGTHS_MM for f in m.LOADS_N])
        bound,p=linear_envelope(x,y);limit=.01;unit='mm';method='exact minimax rigid-beam refit of unrestricted shared 1/(E I)'
    elif task=='circuit':
        model=m.CircuitModel(seed=seed,difficulty=level);v=np.array([model.true_readings(r) for r in np.linspace(2,20,17)])
        bound,p=linear_envelope(np.c_[np.ones(len(v)),v[:,1]],v[:,0]);limit=.015;unit='V';method='exact minimax refit of shared EMF and internal resistance'
    elif task=='collision_1d':
        # Restitution cannot alter the isolated family's conserved momentum.
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:truth=module(task,'robot_free').create_lab(seed=seed,difficulty=level,output_dir=tmp).truth()
        bound=abs(truth['external_impulse_n_s']);limit=.005;unit='N s';method='isolated-family momentum invariant after independently calibrated drag'
    elif task=='competitive_adsorption_identification':
        model=m.Model(seed,level);conditions=[dict(feed_a=a,feed_b=b,flow=q,duration=d) for a,b,q,d in [(.6,0,.04,6),(1.2,0,.04,6),(0,.6,.04,6),(.6,.6,.04,6),(.6,.6,.07,6),(0,0,.04,20)]]
        def pred(p):
            state=np.zeros((3,3,2));out=[]
            for j,c in enumerate(conditions):
                if j!=5:state=np.zeros((3,3,2))
                _,v,state=m.advance(p,state,**c);out.extend(v.ravel())
            return out
        y=pred(model.parameters)
        bound,p=nonlinear(lambda p:pred([*p,0,0]),y,[[.8,2.25,5.5,.85],[.65,3,4,.6]], [.5,1,3,.4],[1.1,4,9,1.4]);limit=.0015;unit='mmol/L';method='multi-start single-domain refit of capacity/both affinities/LDF rate'
    elif task=='conductometric_kinetics':
        model=m.ConductometricKineticsModel(seed=seed,difficulty=level)
        conditions=[(t,e,b,temp) for e,b,temp in [(30,20,20),(12,38,20),(30,20,40)] for t in (0,120,480,1200,2400)]
        y=[model.value(*c) for c in conditions]
        bound,p=nonlinear(lambda p:[m.conductivity(*c,1.,*p) for c in conditions],y,[[.12,45,0],[.2,60,.1]],[.03,20,-.3],[.3,80,.3]);limit=.01;unit='mS/cm';method='multi-start nominal reactive-stock refit of shared rate/Ea/offset across ratios and temperatures'
    elif task=='coupled_mode_identification':
        model=m.CoupledModel(seed,level);conditions=[dict(frequency=f,drive=d,force=.001,added_mass=a) for a in (0,.1) for d in (0,1) for f in (.5,.8,1.1,1.35,1.6,1.9,2.3)]
        def values(p):
            z=np.array([m.response(p,**c) for c in conditions]);return np.r_[z.real.ravel(),z.imag.ravel()]
        bound,p=nonlinear(lambda p:values([*p,0.,10.]),values(model.parameters),[[18,22,7],[14,17,5],[22,26,10]], [8,8,1],[32,36,16]);limit=.001;unit='mm';method='multi-start two-visible-mode refit of three shared stiffnesses across drive ports and added masses'
    elif task=='damped_oscillator_identification':
        model=m.DampedOscillatorModel(seed=seed,difficulty=level);f=np.linspace(2,5,31)
        def values(p):
            r=f/p[0];z=.2/(1-r*r+2j*p[1]*r)+.2*p[2];return np.r_[z.real,z.imag]
        bound,p=nonlinear(lambda p:values([*p,0]),values([model.natural_frequency_hz,model.damping_ratio,model.feedthrough]),[[2.6,.08],[3.5,.15],[4.3,.08]], [2,.01],[5,.5]);limit=.004;unit='mm';method='multi-start baseline complex-response refit of shared f0 and damping'
    elif task=='double_slit_geometry_identification':
        model=m.DoubleSlitModel(seed=seed,difficulty=level);y=np.array(model.pattern(500,1.0));bound=float(max(abs(y-y[::-1]))/2);limit=.001;unit='relative intensity';method='all zero-phase widths/separations give even detector response: half antisymmetric span'
    elif task=='electrochemical_impedance_identification':
        model=m.ImpedanceModel(seed,level);f=np.logspace(-2,4,37)
        def values(p):z=m.impedance(f,*p);return np.r_[z.real,z.imag]
        bound,p=nonlinear(lambda p:values([*p,0]),values([model.rs,model.rct,model.capacitance_uf,model.sigma,model.tau]),[[20,200,50,100],[40,300,80,60]], [1,30,5,1],[80,600,200,400]);limit=.1;unit='ohm';method='multi-start semi-infinite diffusion refit of Rs/Rct/C/sigma'
    elif task=='enzyme_inhibition_identification':
        model=m.EnzymeModel(seed,level)
        compositions=[(s,0.) for s in (.08,.4,1.5,6.8)]+[(s,i) for i in (.3,1.3) for s in (.08,.4)]
        # Eight physically preparable cuvettes, each returning both progress
        # times. This is the budgeted public reference design, not a 48-cuvette
        # Cartesian grid outside the 200-request episode.
        conditions=[(s,i,t) for s,i in compositions for t in (60,120)]
        y=[model.absorbance(*c) for c in conditions]
        def values(p):return [model.blank+model.gain*m.product(s,i,t,p[0],p[1],p[2],0.,p[3]) for s,i,t in conditions]
        bound,p=nonlinear(values,y,[[.02,.5,.5,1.5],[.03,.8,1,3]], [.005,.05,.05,.2],[.06,2,3,8]);limit=.001;unit='absorbance';method='multi-start competitive baseline refit of Vmax/Km/Ki/Ks; independently calibrated gain/blank'
    elif task=='friction':
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:truth=module(task,'robot_free').create_lab(seed=seed,difficulty=level,output_dir=tmp).truth()
        theta=math.radians(40);a=9.81*(math.sin(theta)-truth['mu_0']*math.cos(theta));b=9.81*truth['velocity_coefficient_s_per_m']*math.cos(theta);t=np.linspace(.04,.5,15)
        y=a/b*t+a/b**2*np.expm1(-b*t);bound,p=linear_envelope(t*t,y);limit=.0001;unit='m';method='exact minimax shared Coulomb acceleration refit of complete trajectory, not nominal mu'
    elif task=='hall_transport_identification':
        phys=module(task,'physics');model=phys.TransportModel(seed,level);rows=[]
        for current in (-1.,1.):
            for b in np.linspace(-2,2,17):
                x,y=model.response(b,current);rows.append((b,current,float(x),float(y)))
        fits=module(task,'inference').fit_rows(tuple(rows),('two_electron',))['candidates'];best=min(fits,key=lambda x:x['cost']);bound=best['rms_mv'];p=best['parameters'];limit=.001;unit='mV';method='multi-start complete two-electron tensor refit of densities/mobilities/contact mixing/offset'
    elif task=='hysteresis_memory_identification':
        model=m.HysteresisModel(seed,level);_,start,_=model.advance(1500,.1);_,end,_=model.advance(1500,8);bound=abs(start-end)/2;limit=.0001;unit='T';method='any rate-independent relay thresholds/weights predict a constant field hold; half relaxation span'
    elif task=='isotope_flux_identification':
        model=m.IsotopeModel(seed,level);conditions=[(t,c) for t in ('100000','010000','110000','111111') for c in ('GAP_full','R5P_full','F6P_full')];y=np.concatenate([model.measure(*c) for c in conditions])
        def values(p):return np.concatenate([m.predict(*c,p[0],0,p[1],p[2]) for c in conditions])
        bound,p=nonlinear(values,y,[[.4,.1,.1],[.6,.2,.3]], [.1,0,0],[.8,.6,.6]);limit=.00015;unit='mass fraction';method='multi-start zero-reverse-edge refit of oxidative flux/feed dilution/inactive pool across tracers and channels'
    elif task=='membrane_transport_identification':
        model=m.Model(seed,level);p=model.parameters;c=dict(pressure=8,crossflow=.1,feed=40,duration=.5)
        fresh,_=m.advance(p,0.,**c);_,z=m.advance(p,0.,pressure=18,crossflow=.1,feed=40,duration=2);conditioned,_=m.advance(p,z,**c)
        bound=float(abs(fresh[0]-conditioned[0])/2);limit=.003;unit='mL';method='any stationary A/B/film coefficients predict identical flux at identical controls regardless of prior pressure'
    elif task=='michelson_refractivity_identification':
        model=m.MichelsonRefractivityIdentificationModel(seed=seed,difficulty=level);x=np.array([80,90,100,110,120.]);y=[model.fringe_count(v) for v in x]
        bound,p=linear_envelope(np.c_[np.ones(len(x)),x],y);limit=.01;unit='fringe';method='exact minimax pressure-linear refit allowing both arbitrary coefficient and a nuisance intercept'
    elif task=='nmr_mixture_identification':
        model=m.NmrModel(seed,level);bs=np.array([0,.5,1,1.5,2.]);y=np.array([model.signal(-1,.023,b,-1) for b in bs])
        def values(p):return np.exp(-bs[:,None]*p[0])*np.asarray(p[1:])[None,:]
        bound,p=nonlinear(values,y,[[.7,*y[0]],[1.,*y[0]]],[0.,*([0]*6)],[2.,*([1500]*6)]);limit=.1;unit='signal a.u.';method='multi-start shared-diffusion refit with six arbitrary window amplitudes (a superset of every baseline topology/fraction)'
    elif task=='photoelectric_effect_identification':
        model=m.PhotoelectricEffectModel(seed=seed,difficulty=level);bound=abs(model.stopping_potential(6.5e14,.25)-model.stopping_potential(6.5e14,1))/2;limit=.01;unit='V';method='any baseline slope/work function predicts intensity-independent stopping potential'
    elif task=='powder_lattice_identification':
        model=m.Model(seed,level);obs=tuple((.15406,lo,hi,.06,tuple(m.spectrum(model.a,model.c,model.centering,.15406,lo,hi,.06,model.offset))) for lo,hi in [(18,48),(48,78),(70,100)])
        fits=module(task,'inference').candidates(obs,(model.offset-.005,model.offset+.005));cubic=[r for r in fits if r['symmetry']=='cubic'];viable=[r for r in cubic if r['peak_counts_match']];bound=min([r['maximum_residual'] for r in viable],default=1000.);limit=.01;unit='deg or incompatible line count';method='finite reciprocal-index enumeration and multi-start cubic metric/centering/zero refit; calibration-bounded zero'
    elif task=='refraction':
        model=m.RefractionModel(seed=seed,difficulty=level);w=m.WAVELENGTHS_NM;maxn=max(model.refractive_index(v) for v in w);angle=math.degrees(math.asin(.94/maxn));r=[model.solve(incident_angle_deg=angle,wavelength_nm=v,incident_side='medium_to_air').refracted_angle_deg for v in w];bound=(max(r)-min(r))/2;limit=.5;unit='deg';method='any wavelength-independent index predicts identical reverse-incidence angles for all wavelengths'
    elif task=='resistivity_interface_identification':
        phys=module(task,'physics');model=phys.ResistivityModel(seed,level);d=[abs(model.response(c,a,1)-model.response(-c,a,1))/2 for c,a in [(4,4),(4,8),(6,4),(2,8)]];bound=max(d);limit=.001;unit='mV';method='horizontal-family lateral reflection symmetry for every rho/depth and common offset'
    elif task=='restriction_map_identification':
        model=m.RestrictionModel(seed,level)
        certificate=max(model.baseline_certificates(),key=lambda c:c['certificate']['exclusion_margin'])
        bound=certificate['certificate']['exclusion_margin'];limit=0.;unit='dimensionless daughter/parent length excess'
        p=certificate
        method='conservative interval certificate over all shared ladder calibrations and arbitrary pure-parent cut sites; 0.1-mm display quantization included'
    elif task=='string_resonance_identification':
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:model=module(task,'robot_free').create_lab(seed=seed,difficulty=level,output_dir=tmp)._model
        rigidity=model.bending_rigidity_nm2;density=model.mu
        # Same tension/length, two modal poles; damping is separately observable
        # through the complex response and cannot change the undamped pole ratio.
        n=np.array([1.,2.,3.]);length=.6;force=2.;f=np.sqrt(force/density)/(2*length)*np.sqrt(n*n+rigidity*np.pi**2*n**4/(force*length**2));bound,p=linear_envelope(n,f);limit=.2;unit='Hz';method='exact minimax shared flexible-wave speed refit over three spatially resolved modal poles'
    elif task=='thermal_conductivity_identification':
        model=m.ThermalConductivityModel(seed=seed,difficulty=level);x=np.tile((200-np.array(m.THERMOCOUPLE_POSITIONS_MM))*.001,2)*np.repeat([5,15],5);y=np.r_[model.temperature_profile(5),model.temperature_profile(15)]-20
        bound,p=linear_envelope(x,y);limit=.1;unit='C';method='exact minimax uniform-conductivity refit with shared k across positions and powers'
    elif task=='titration':
        model=m.TitrationModel(seed=seed,difficulty=level);v=np.array([0,2,5,8,12,16,20,25,30,35,40.]);y=[model.ph(x) for x in v]
        bound,p=nonlinear(lambda p:[m.solution_ph(m.AcidComposition(model_family='strong_monoprotic',strong_acid_M=p[0]),x) for x in v],y,[[.05],[.1],[.15]],[.001],[.2]);limit=.01;unit='pH';method='multi-start strong-monoprotic concentration refit of complete titration curve'
    elif task=='viscoelastic_recovery_identification':
        model=m.RecoveryModel(seed,level);truth=model.truth();p=[truth[k] for k in ('j0_per_mpa','j1_per_mpa','tau1_s','j2_per_mpa','tau2_s','fluidity_per_mpa_s')];t=np.array([0,1,3,8,20,40,42,50,70,110.])
        def values(p):return [m.predict(p,[(0,.05),(40,-.05)],x) for x in t]
        bound,p=nonlinear(lambda p:values([*p,0,0,0]),values(p),[[.017,.035,2.4],[.02,.06,6]], [.005,.01,.5],[.04,.08,7]);limit=.0001;unit='mm';method='multi-start single-retardation refit of shared instantaneous/delayed compliance and time constant across loading/recovery'
    else:raise ValueError(task)
    variant = {}
    if 'model' in locals() and hasattr(model,'truth'):
        variant = {k:v for k,v in model.truth().items() if k in ('variant','model_class','response_family','carrier_family','symmetry','centering','model_family')}
    return dict(task=task,seed=seed,difficulty=level,variant=variant,method=method,best_parameters=p,
                baseline_error=bound,exclusion_envelope=limit,unit=unit,excluded=bool(bound>limit+1e-10))


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);p.add_argument('--seeds',nargs='+',type=int,default=[7,23,61]);p.add_argument('--tasks',nargs='*');a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True)
    (a.output/'command.json').write_text(json.dumps(dict(argv=sys.argv,cwd=str(Path.cwd()),interpreter=sys.executable,seeds=a.seeds,selection=a.tasks or [t.id for t in tasks()]),indent=2)+'\n',encoding='utf8')
    rows=[]
    for task in tasks():
        if a.tasks and task.id not in a.tasks:continue
        for seed in a.seeds:
            # L4 scientific state is separately paired in unit tests. Still run
            # the combined-level constructor here, not a relabeled L3 row.
            for level in ('L3','L4'):
                try:r=audit(task.id,seed,level)
                except Exception as exc:r=dict(task=task.id,seed=seed,difficulty=level,exception=str(exc),traceback=traceback.format_exc(),excluded=False)
                rows.append(r);print(task.id,seed,level,r.get('baseline_error'),r.get('exception') or r['excluded'],flush=True)
                (a.output/'matrix.json').write_text(json.dumps(rows,indent=2)+'\n',encoding='utf8')
    failed=sum(not r['excluded'] for r in rows);(a.output/'exit.json').write_text(json.dumps(dict(exit_code=int(bool(failed)),rows=len(rows),failed=failed))+'\n',encoding='utf8');return int(bool(failed))

if __name__=='__main__':raise SystemExit(main())
