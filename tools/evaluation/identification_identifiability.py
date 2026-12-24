"""Developer-only local identifiability and display-resolution propagation.

The designs use available controls, not hidden measurements. A Jacobian rank is
local evidence, never proof of global model uniqueness or an agent success gate.
Inactive parameters and nuisance parameters are kept distinct. No renderer,
remote service or model API is used.
"""
from __future__ import annotations
import argparse
import importlib
import json
import sys
import traceback
from dataclasses import dataclass
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT/'src'), str(ROOT)]


def module(task, name='model'):
    return importlib.import_module(f'phybench.tasks.{task}.{name}')


def real_vector(values):
    a = np.asarray(values)
    return np.r_[a.real.ravel(), a.imag.ravel()] if np.iscomplexobj(a) else a.ravel()


@dataclass
class Design:
    keys: list
    parameters: list
    ranges: list
    tolerances: list
    resolution: object
    forward: object
    controls: object
    note: str = ''
    inactive: tuple = ()


TASKS = ('calorimetry', 'cantilever_elasticity_identification', 'circuit',
    'competitive_adsorption_identification', 'conductometric_kinetics',
    'coupled_mode_identification', 'damped_oscillator_identification',
    'double_slit_geometry_identification', 'electrochemical_impedance_identification',
    'enzyme_inhibition_identification', 'hall_transport_identification',
    'isotope_flux_identification', 'membrane_transport_identification',
    'michelson_refractivity_identification', 'nmr_mixture_identification',
    'photoelectric_effect_identification', 'resistivity_interface_identification',
    'string_resonance_identification', 'thermal_conductivity_identification',
    'viscoelastic_recovery_identification')


def design(task, seed, level):
    m = module(task)
    unknown = level in ('L3', 'L4')
    if task == 'calorimetry':
        model=m.CalorimetryModel(seed=seed,difficulty=level)
        times=np.array([0,4,8,12,20,30,45,65,90,130,180,240,300.])
        def forward(p):
            rise,k,s,initial,room=p;cool=np.exp(-k*times)
            return np.r_[room,initial,room+(initial-room)*cool+rise*((1-s)*(cool-np.exp(-times/8))/(1-8*k)+s*(cool-np.exp(-times/45))/(1-45*k))]
        return Design(['rise','cooling','slow_fraction','initial','room'],
            [model.delta_t_k,model.heat_loss_per_s,model.slow_fraction,model.mixed_initial_c,model.room_c],
            [(42/8.36,64/8.36),(.0015,.0025),(.3,.45) if unknown else (0,0),(model.mixed_initial_c,model.mixed_initial_c),(model.room_c,model.room_c)],
            [.2,.0004,.05,.1,.025],.05,forward,dict(times_s=times.tolist()),'Initial and room readings are nuisance observations; enthalpy=-8.36*rise.')
    if task == 'cantilever_elasticity_identification':
        model=m.CantileverElasticityIdentificationModel(seed=seed,difficulty=level)
        controls=[(l,f) for l in m.LENGTHS_MM for f in m.LOADS_N]
        def forward(p):
            e,k,t=p
            return np.r_[t,[m.deflection_mm(f,l,m.WIDTH_MM,t,e,k if k else 1e30) for l,f in controls]]
        return Design(['E','clamp','thickness'],[model.modulus_gpa,model.clamp_nm_per_rad if unknown else 0,model.thickness_mm],
            [(60,90),(70,130) if unknown else (0,0),(1.8,2.2)],
            [.08*model.modulus_gpa,.08*model.clamp_nm_per_rad if unknown else 1,.005],.01,forward,controls,
            'Thickness is separately measured; without it E and thickness^3 cannot be separated.')
    if task == 'circuit':
        model=m.CircuitModel(seed=seed,difficulty=level);rs=np.linspace(2,20,13)
        def forward(p):
            e,r,k=p;curr=2*e/(rs+r+.1+np.sqrt((rs+r+.1)**2+4*k*e))
            return np.r_[e,e-r*curr-k*curr**2,curr]
        return Design(['emf','r','polarization'],[model.emf_v,model.internal_resistance_ohm,model.polarization_ohm_per_a],
            [(1.3,1.62),(.6,3),(4,8) if unknown else (0,0)],[.03,.2*model.internal_resistance_ohm,1.5],
            np.r_[.01,np.full(len(rs),.01),np.full(len(rs),.002)],forward,dict(rheostats_ohm=rs.tolist(),open_circuit=True))
    if task == 'competitive_adsorption_identification':
        model=m.Model(seed,level)
        controls=[(.6,0,.04,6),(1.2,0,.04,6),(0,.6,.04,6),(.6,.6,.04,6),(.6,.6,.07,6),(0,0,.04,30),(.6,.6,.02,12),(0,0,.02,30),(1.2,1.2,.02,30),(0,0,.02,30)]
        def forward(p):
            out=[];state=np.zeros((3,3,2))
            for i,(a,b,q,t) in enumerate(controls):
                if i not in (5,7,9):state=np.zeros((3,3,2))
                _,v,state=m.advance(p,state,a,b,q,t);out.extend(v.ravel())
            return out
        p=model.parameters.tolist()
        return Design(list(m.PARAMETERS),p,[(.65,.95),(1.5,3),(4,7),(.6,1.1),(.25,.45) if unknown else (0,0),(.035,.075) if unknown else (0,0)],
            [p[0]*.1,p[1]*.1,p[2]*.1,p[3]*.15,.05,max(p[5]*.25,.001)],.001,forward,controls,
            'Final desorption continues the preceding high-flow cartridge, preserving its physical state.')
    if task == 'conductometric_kinetics':
        model=m.ConductometricKineticsModel(seed=seed,difficulty=level);h=model.hidden
        controls=[(t,e,b,temp) for e,b,temp in [(30,20,20),(12,38,20),(30,20,40)] for t in (0,60,120,300,600)]
        def forward(p):return [m.conductivity(*c,p[2],p[0],p[1],p[3]) for c in controls]
        return Design(['k_ref','Ea','fraction','offset'],[h[k] for k in ('k_ref','activation_energy_kj_mol','effective_ester_fraction','conductivity_offset')],
            [(.08,.16),(35,55),(.55,.75) if unknown else (1,1),(-.04,.04)],
            [.08*h['k_ref'],.08*h['activation_energy_kj_mol'],.04,.005],.01,forward,controls,'Offset is fitted as a nuisance rather than assumed known.')
    if task == 'coupled_mode_identification':
        model=m.CoupledModel(seed,level)
        controls=[dict(frequency=f,drive=d,force=.001,added_mass=a) for a in (0,.1) for d in (0,1) for f in (.5,.8,1.1,1.35,1.6,1.9,2.3)]
        def forward(p):return real_vector([m.response(p,**c) for c in controls])
        return Design(['k1','k2','k12','k23','k3'],model.parameters,
            [(14,22),(17,26),(5,10),(4,8) if unknown else (0,0),(7,13) if unknown else (10,10)],
            [v*.05 if v else 1 for v in model.parameters],.001,forward,controls,'Disconnected k3 is inactive and not scored; both drive ports and visible coordinates are used.',() if unknown else ('k3',))
    if task == 'damped_oscillator_identification':
        model=m.DampedOscillatorModel(seed=seed,difficulty=level);f=np.linspace(2,5,31)
        def forward(p):
            ratio=f/p[0];z=.2/(1-ratio**2+2j*p[1]*ratio)+.2*p[2]
            # Propagate each instrument's amplitude and phase resolution separately.
            return np.r_[abs(z),-np.angle(z)*180/np.pi]
        return Design(['f0','damping','feedthrough'],[model.natural_frequency_hz,model.damping_ratio,model.feedthrough],
            [(2.45,4.35),(.055,.12),(.4,.7) if unknown else (0,0)],[.06*model.natural_frequency_hz,.15*model.damping_ratio,.05],
            np.r_[np.full(31,.001),np.full(31,.1)],forward,f.tolist())
    if task == 'double_slit_geometry_identification':
        model=m.DoubleSlitModel(seed=seed,difficulty=level)
        controls=[(w,l,y) for w,l in ((500,1.),(650,1.3)) for y in m.SCREEN_POSITIONS_MM]
        def forward(p):return [m.DoubleSlitModel.intensity(y,w,l,*p) for w,l,y in controls]
        return Design(['separation','width','phase'],[model.slit_separation_mm,model.slit_width_mm,model.phase_offset_rad],
            [(model.slit_separation_mm,model.slit_separation_mm),(.105,.145),(.6,1) if unknown else (0,0)],
            [model.slit_separation_mm*.04,model.slit_width_mm*.06,.06],.001,forward,controls,
            'Separation is locally varied even though this corner sweep holds its sampled integer ratio fixed.')
    if task == 'electrochemical_impedance_identification':
        model=m.ImpedanceModel(seed,level);f=np.round(np.logspace(-2,4,37),4);p=[model.rs,model.rct,model.capacitance_uf,model.sigma,model.tau]
        return Design(['rs','rct','C','sigma','tau'],p,[(12,35),(130,350),(25,90),(70,160),(.6,4) if unknown else (0,0)],
            [p[0]*.08,p[1]*.08,p[2]*.1,p[3]*.1,p[4]*.15 if unknown else 1],.1,
            lambda p:real_vector(m.impedance(f,*p)),dict(frequency_hz=f.tolist()),'Complex impedance uses both real and imaginary channels; no microscopic circuit uniqueness claim.')
    if task == 'enzyme_inhibition_identification':
        model=m.EnzymeModel(seed,level);controls=[(s,i,t) for s in (.08,.4,6.4) for i in (0,.3,1.5) for t in (0,60,120)]
        p=[model.vmax,model.km,model.ki,model.rho,model.ks]
        def forward(p):return [model.blank+model.gain*m.product(s,i,t,*p) for s,i,t in controls]
        return Design(['vmax','km','ki','rho','ks'],p,[(.012,.028),(.25,.75),(.25,.75),(.2,.5) if unknown else (0,0),(.7,3)],
            [p[0]*.08,p[1]*.1,p[2]*.12,.05,p[4]*.12],.0001,forward,controls,
            'Gain and blank are independently calibrated controls; concentration and time contrasts separate terms.')
    if task == 'hall_transport_identification':
        m=module(task,'physics');model=m.TransportModel(seed,level);t=model.truth()
        keys=['density_fast','density_slow','mobility_fast','mobility_slow','contact_mix','offset_mv','density_middle','mobility_middle']
        p=[t[k] for k in keys];controls=[(b,i) for i in (-1.,1.) for b in np.linspace(-2,2,17)]
        def forward(p):return np.array([m.voltage(b,i,carrier_family=t['carrier_family'],**dict(zip(keys,p))) for b,i in controls]).ravel()
        ranges=[(.7,1.3),(.8,1.5),(2.7,3.5),(.25,.45),(.015,.06),(-.6,.6),(.6,1.2),(.9,1.4)] if unknown else [(.7,1.5),(.8,1.8),(1.8,2.8),(.35,.65),(.015,.06),(-.6,.6),(0,0),(0,0)]
        return Design(keys,p,ranges,[p[0]*.08,p[1]*.08,p[2]*.08,p[3]*.08,.003,.015,max(p[6]*.08,.001),max(p[7]*.08,.001)],
            .001,forward,controls,'Fast/middle/slow canonical mobility order removes carrier permutations; signed current separates contact offset.')
    if task == 'isotope_flux_identification':
        model=m.IsotopeModel(seed,level);p=[model.f,model.r,model.dilution,model.inactive_pentose]
        controls=[(t,c) for t in ('100000','010000','110000','111111') for c in ('GAP_full','R5P_full','F6P_full')]
        return Design(['ox_flux','reverse_flux','dilution','inactive'],p,[(.2,.65),(.8,2.2) if unknown else (0,0),(.03,.15),(.05,.2)],
            [.015,.06,.01,.015],.0001,lambda p:np.concatenate([m.predict(*c,*p) for c in controls]),controls,
            'Flux is normalized to feed; absolute unobservable flux scale is not scored. Natural-isotope terms are included.')
    if task == 'membrane_transport_identification':
        model=m.Model(seed,level);controls=[dict(pressure=p,crossflow=q,feed=f,duration=t) for p,q,f,t in [(8,.1,0,1),(8,.1,40,1),(8,.2,40,1),(18,.1,40,.5),(8,.1,40,.5),(18,.1,40,2),(8,.1,40,1)]]
        def forward(p):
            z=0.;out=[]
            for i,c in enumerate(controls):
                if i<4:z=0.
                v,z=m.advance(p,z,**c);out.extend(v)
            return out
        p=list(model.parameters)
        return Design(list(m.PARAMETERS),p,[(1.8,2.8),(.25,.45),(16,30),(.025,.045) if unknown else (0,0),(.35,.75) if unknown else (0,0)],
            [max(abs(v)*r,.001) for v,r in zip(p,(.1,.1,.15,.2,.25))],np.tile([.001,.001],len(controls)),forward,controls,
            'Pressure return uses the retained state, not a fresh membrane; pure-water and crossflow contrasts separate permeability/film terms.')
    if task == 'michelson_refractivity_identification':
        model=m.MichelsonRefractivityIdentificationModel(seed=seed,difficulty=level);pressure=np.linspace(80,120,5)
        def forward(p):return 2*.02*p[0]*(pressure/100)*(293.15/(273.15+model.temperature_c))/(632.8e-9)+p[1]*(pressure/100)**2
        return Design(['coefficient','window_term'],[model.coefficient,model.window_term],
            [(model.coefficient,model.coefficient),(1.8,2.6) if model.window_term>0 else (-2.6,-1.8) if unknown else (0,0)],
            [.05*model.coefficient,.35],.01,forward,pressure.tolist(),'All unknown variants have nonzero signed quadratic term, including nominal-coefficient variants.')
    if task == 'nmr_mixture_identification':
        model=m.NmrModel(seed,level);controls=[(a,t,b,-1) for a in (-1,0,1,2,3,4,5) for t,b in ((.023,0),(.061,1.5))]
        def forward(p):
            out=[];fractions=[p[0],p[1],1-p[0]-p[1]]
            for a,t,b,_ in controls:
                v=np.zeros(6)
                for k,g in enumerate(model.groups):
                    if a==-1:x=np.ones(4)
                    elif a in g:x=m.transfer(model.edges[k],t,tuple(g))[:,g.index(a)]
                    else:continue
                    diffusion=p[2+k] if unknown else p[2]
                    v[g]+=1000*fractions[k]*np.exp(-b*diffusion)*x
                out.extend(v)
            return out
        p=[float(model.fractions[0]),float(model.fractions[1]),*model.diffusion] if unknown else [float(model.fractions[0]),float(model.fractions[1]),model.diffusion[0]]
        ranges=[(p[0],p[0]),(p[1],p[1])]+([(.35,.5),(.7,.85),(1.05,1.2)] if unknown else [(.65,.85)])
        return Design(['fraction0','fraction1']+(['D0','D1','D2'] if unknown else ['D']),p,ranges,[.01,.01]+([.02]* (3 if unknown else 1)),
            .1,forward,controls,'Topology is fixed for this continuous local test; component-order and discrete wrong-tree counterexamples are separate.')
    if task == 'photoelectric_effect_identification':
        model=m.PhotoelectricEffectModel(seed=seed,difficulty=level);controls=[(f,i) for f in m.FREQUENCIES_HZ for i in (.25,1.)]
        return Design(['slope','work_function','space_charge'],[model.h_over_e,model.phi_eV,model.space_charge],
            [(3.8e-15,4.5e-15),(1.1,1.4),(.18,.32) if unknown else (0,0)],
            [.04*model.h_over_e,.08,.04],.01,lambda p:[p[0]*f-p[1]-p[2]*np.sqrt(i) for f,i in controls],controls,
            'Stopping-potential resolution is voltage-bracketing 0.01 V, not current display resolution.')
    if task == 'resistivity_interface_identification':
        m=module(task,'physics');model=m.ResistivityModel(seed,level);t=model.truth();keys=['rho_upper','rho_lower','depth_m','dip_deg','offset_mv']
        controls=[(c,a,i) for c,a in ((0,4),(0,8),(0,12),(-4,4),(4,4),(-4,8),(4,8)) for i in (-1,1)]
        def forward(p):return [i*m.resistance(c,a,*p[:4])+p[4] for c,a,i in controls]
        # The lower resistivity corner is constrained by the generated contrast.
        p=[t[k] for k in keys]
        return Design(keys,p,[(p[0],p[0]),(p[0]*.6,p[0]*.7) if unknown else (p[0]*.2,p[0]*.4),(6,6.7) if unknown else (3.2,5.4),(9,14) if p[3]>0 else (-14,-9) if unknown else (0,0),(-.5,.5)],
            [p[0]*.08,p[1]*.08,p[2]*.08,2,.015],.001,forward,controls,
            'Signed currents separate additive offset; symmetric centers expose dip. Contrast corners keep the sampled upper resistivity fixed, avoiding non-generated equal-layer specimens.')
    if task == 'string_resonance_identification':
        model=m.StringModel(seed,level);controls=[(l,force,f) for l,force in ((.8,4),(.6,2)) for f in (10,15,20,25,30,35,40,45,50,55,60)]
        def forward(p):
            mu,zeta,rigidity=p;basis=np.sin(np.pi*np.outer(m.PROFILE_X,m.MODES));out=[]
            for l,force,f in controls:
                r=f/(np.sqrt(force/mu)/(2*l));q=np.sin(m.MODES*np.pi*.12)/(m.MODES**2+rigidity*np.pi**2/(force*l*l)*m.MODES**4-r*r+2j*zeta*m.MODES*r)
                z=basis@q;out.extend(z.real);out.extend(-z.imag)
            return out
        return Design(['density','damping','rigidity'],[model.mu,model.damping,model.bending_rigidity_nm2],[(.001,.002),(.035,.045),(.003,.006) if unknown else (0,0)],
            [.05*model.mu,.005,.001],.02,forward,controls,'Damping is a nuisance; two-phase spatial profiles separate density and rigidity.')
    if task == 'thermal_conductivity_identification':
        model=m.ThermalConductivityModel(seed=seed,difficulty=level);powers=[5,8,12,15]
        if model.model_class=='composite':
            p=[model.kappa_1,model.kappa_2];ranges=[(80,150),(200,350)];keys=['kappa_1','kappa_2'];tol=[v*.05 for v in p]
            forward=lambda p:np.ravel([m.profile(w,'composite',kappa_1=p[0],kappa_2=p[1]) for w in powers])
        else:
            p=[model.kappa,model.alpha];ranges=[(100,180) if unknown else (100,250),(.008,.016) if unknown else (0,0)];keys=['kappa','alpha'];tol=[p[0]*.05,.002]
            forward=lambda p:np.ravel([m.profile(w,model.model_class,kappa=p[0],alpha=p[1]) for w in powers])
        return Design(keys,p,ranges,tol,.1,forward,powers,'Positions include both rod halves; power contrast separates temperature dependence.')
    if task == 'viscoelastic_recovery_identification':
        model=m.RecoveryModel(seed,level);t=model.truth();keys=['j0_per_mpa','j1_per_mpa','tau1_s','j2_per_mpa','tau2_s','fluidity_per_mpa_s']
        times=[0,.5,1,2,4,8,16,30,60,90,120,150,160,180,210,240];history=[(0,.05),(150,-.05)]
        return Design(keys,[t[k] for k in keys],[(.012,.022),(.025,.045),(1.4,3.5),(.018,.032) if model.j2 else (0,0),(18,38) if model.tau2 else (0,0),(.00018,.00032) if model.fluidity else (0,0)],
            [.0015,.002,.25,.002,3,.000025],.0001,lambda p:[m.predict(p,history,x) for x in times],dict(history=history,times_s=times),
            'Uses the public 240-s specimen age, loading then unloading; slowest tau<=38 s is covered by >6 time constants.')
    raise ValueError(task)


def analyze(d, corner=None):
    p=np.array(d.parameters,dtype=float);ranges=np.array(d.ranges,dtype=float)
    if corner is not None:
        bits=[corner%2 if corner<2 else (i+corner)%2 for i in range(len(p))]
        p=np.array([r[b] for r,b in zip(ranges,bits)])
    # Even held-fixed corner parameters are differentiated if they represent an
    # active measured output/nuisance, except truly absent terms.
    active=[i for i,v in enumerate(p) if d.keys[i] not in d.inactive and (ranges[i,0]!=ranges[i,1] or v!=0)]
    y=real_vector(d.forward(p));resolution=np.broadcast_to(d.resolution,y.shape).astype(float)
    tol=np.asarray(d.tolerances,float)
    relative={'E','clamp','r','capacity','affinity_a','affinity_b','fast_rate','slow_rate',
        'k_ref','Ea','k1','k2','k12','k23','k3','f0','separation','width','rs','rct','C',
        'sigma','tau','vmax','km','ki','ks','density_fast','density_slow','mobility_fast',
        'mobility_slow','density_middle','mobility_middle','A0','B0','k0','chi','coefficient',
        'slope','rho_upper','rho_lower','depth_m','density','kappa','kappa_1','kappa_2'}
    if 'f0' in d.keys:relative.add('damping')
    # Relative accuracy scales with the current corner, not with the sampled
    # specimen from which this corner was constructed.
    for i,key in enumerate(d.keys):
        if key in relative and d.parameters[i]!=0:
            tol[i]*=abs(p[i]/d.parameters[i])
    jac=[]
    for i in active:
        step=max(abs(p[i])*1e-5,tol[i]*1e-4,1e-20)
        a=p.copy();b=p.copy();a[i]-=step;b[i]+=step
        if a[i]<0 and p[i]>=0 and ranges[i,0]>=0:
            a[i]=p[i]
        jac.append((real_vector(d.forward(b))-real_vector(d.forward(a)))/(b[i]-a[i])*tol[i]/resolution)
    jac=np.array(jac).T
    u,s,vh=np.linalg.svd(jac,full_matrices=False)
    rank=int(np.linalg.matrix_rank(jac))
    inverse=np.linalg.pinv(jac)
    bounded=np.sum(abs(inverse),axis=1)*.5
    covariance=inverse@inverse.T/12
    std=np.sqrt(np.maximum(np.diag(covariance),0))
    correlation=covariance/np.maximum(std[:,None]*std[None,:],1e-300)
    rounded=np.round(y/resolution)*resolution
    linear_delta=inverse@((rounded-y)/resolution)
    return dict(corner=corner,parameters=dict(zip(d.keys,map(float,p))),active_keys=[d.keys[i] for i in active],
        parameter_scales=dict(zip(d.keys,map(float,tol))),observables=len(y),rank=rank,dimension=len(active),
        singular_values=s.tolist(),condition_number=float(s[0]/s[-1]) if s[-1]>0 else None,
        bounded_rounding_linearized_tolerance_fraction=dict(zip([d.keys[i] for i in active],map(float,bounded))),
        iid_rounding_linearized_std_tolerance_fraction=dict(zip([d.keys[i] for i in active],map(float,std))),
        actual_rounding_linearized_tolerance_fraction=dict(zip([d.keys[i] for i in active],map(float,abs(linear_delta)))),
        correlation=correlation.tolist(),full_local_rank=rank==len(active),
        caution='Local linearization only; bounded rounding is an adversarial LS propagation bound, not a confidence interval or global uniqueness proof.')


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--tasks',nargs='*',default=list(TASKS));parser.add_argument('--seeds',nargs='+',type=int,default=[7,23,61]);parser.add_argument('--corners',action='store_true')
    a=parser.parse_args();a.output.mkdir(parents=True,exist_ok=True)
    (a.output/'command.json').write_text(json.dumps(dict(argv=sys.argv,cwd=str(Path.cwd()),interpreter=sys.executable,mode='developer-forward-design-local-derivatives',tasks=a.tasks,seeds=a.seeds),indent=2)+'\n',encoding='utf8')
    rows=[]
    for task in a.tasks:
        for level in ('L1','L3'):
            for seed in a.seeds:
                for corner in ([None,0,1,2,3] if a.corners and seed==a.seeds[0] else [None]):
                    row=dict(task=task,level=level,seed=seed,corner=corner)
                    try:
                        d=design(task,seed,level);row.update(analyze(d,corner),controls=d.controls,note=d.note)
                    except Exception as exc:row.update(exception=str(exc),traceback=traceback.format_exc(),full_local_rank=False)
                    rows.append(row)
                    (a.output/'matrix.json').write_text(json.dumps(rows,indent=2,allow_nan=False)+'\n',encoding='utf8')
                print(task,level,seed,'processed',flush=True)
    failed=[r for r in rows if not r['full_local_rank']]
    summary=dict(rows=len(rows),rank_failures=len(failed),exceptions=sum('exception' in r for r in rows),exit_code=int(bool(failed)))
    (a.output/'exit.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf8');print(summary)
    return summary['exit_code']


if __name__=='__main__':raise SystemExit(main())
