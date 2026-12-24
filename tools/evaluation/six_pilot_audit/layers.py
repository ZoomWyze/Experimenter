"""Local audit layers. Never performs RTX, network, paid model or deployment work."""
import argparse
import copy
import hashlib
import importlib
import inspect
import json
import re
import tempfile
from pathlib import Path
from urllib.parse import unquote

import numpy as np
from six_audit_artifacts import run_episode

ROOT=Path(__file__).resolve().parents[3]
OUT=None  # Set explicitly by the CLI; never overwrite historical evidence.
TASKS=('buffer_prep','spectral_mixture_prep','gravity','refraction','ph_meter_fault','rc_circuit_fault')
HEADINGS=['类型','科学问题','仪器与工具','视角','题面','难度','通过要求','可比性说明']


def save(name,data):
    (OUT/(name+'.json')).write_text(json.dumps(data,ensure_ascii=False,indent=2,default=str)+'\n',encoding='utf-8')


def assets():
    from pxr import Usd, UsdGeom, UsdUtils
    from PIL import Image
    rows=[];errors=[];external=[]
    for task in TASKS:
        counts=dict(usd=0,images=0)
        for path in (ROOT/'assets'/task).rglob('*'):
            if not path.is_file():continue
            try:
                if path.suffix.lower() in ('.usd','.usda','.usdc'):
                    stage=Usd.Stage.Open(str(path))
                    assert stage and stage.GetDefaultPrim(),'missing stage/default prim'
                    assert UsdGeom.GetStageMetersPerUnit(stage)==1.,'not metre units'
                    assert UsdGeom.GetStageUpAxis(stage)=='Z','not Z-up'
                    layers,files,unresolved=UsdUtils.ComputeAllDependencies(str(path))
                    for ref in unresolved:
                        if ref.startswith('OmniGlass.mdl') or ref.startswith('OmniPBR.mdl'):
                            external.append(dict(file=path.relative_to(ROOT).as_posix(),reference=ref,requires='Isaac built-in MDL; not verified by CPU resolver'))
                        else:raise ValueError('unresolved dependency '+ref)
                    counts['usd']+=1
                elif path.suffix.lower() in ('.png','.jpg','.jpeg'):
                    with Image.open(path) as img:img.verify()
                    counts['images']+=1
            except Exception as exc:errors.append(dict(file=path.relative_to(ROOT).as_posix(),error=repr(exc)))
        rows.append(dict(task=task,**counts))
    data=dict(kind='CPU USD composition/dependency and image decode; not RTX',rows=rows,external_dependencies=external,errors=errors,passed=not errors)
    save('assets',data);print('assets',data['passed'],rows,errors)
    return data['passed']


def state(lab,task):
    m=lab._model
    if task=='buffer_prep':return [[b['delivered_ml'],m.ph(b['delivered_ml'])] for b in lab._beakers]
    if task=='spectral_mixture_prep':return dict(stocks=m.stocks.tolist(),samples=[(s['volume'],s['amount'].tolist()) for s in lab.samples],batch=[lab.batch_volume,lab.batch_amount.tolist()])
    if task=='gravity':return [d['trajectory'] for d in lab._drops]
    if task=='refraction':return [m.cauchy_a,m.cauchy_b_um2,lab._incident_angle_deg,lab._wavelength_nm,lab._incident_side]
    if task=='ph_meter_fault':return [m.offset,m.slope,m.sample_ph]
    return [m.r,m.c,m.leak_ohm,m.sensor_offset,m.contact_ohm,m.source_gain,lab.voltage]


def displays(lab,task):
    if task=='buffer_prep':return [r['ph_display'] for b in lab._beakers for r in b['readings']]
    if task=='gravity':return [r['time_s'] for r in lab.displayed if r['time_s']>0]
    if task=='refraction':return [r['displayed_refracted_angle_deg'] for r in lab.measurements]
    if task=='ph_meter_fault':return [r['ph_display'] for r in lab.measurements]
    return [r['value'] for r in lab._displayed]


def pair():
    rows=[]
    with tempfile.TemporaryDirectory() as tmp:
        for task in TASKS:
            api=importlib.import_module(f'phybench.tasks.{task}.robot_free')
            for seed in range(20):
                reference=api.create_lab(seed=seed,difficulty='L1',output_dir=Path(tmp)/task/str(seed)/'ref')
                api.reference_solve(reference)
                calls=[r for r in reference.transcript if r['type']=='tool_call' and r['name'] not in ('submit','state_hypothesis','record_prediction')]
                labs=[api.create_lab(seed=seed,difficulty=l,output_dir=Path(tmp)/task/str(seed)/l) for l in ('L1','L2')]
                matching=True
                for call in calls:
                    results=[getattr(lab,call['name'])(**call['arguments']) for lab in labs]
                    matching=matching and results[0]['success']==results[1]['success'] and state(labs[0],task)==state(labs[1],task)
                a,b=[displays(lab,task) for lab in labs]
                differing=[i for i,(x,y) in enumerate(zip(a,b)) if x!=y]
                # Gravity clock fault affects multiple samples of one release; all other
                # tasks introduce precisely one acquisition anomaly, with paired later noise.
                if task=='gravity':
                    visible = [[r for r in lab.displayed if r['time_s']>0] for lab in labs]
                    same_identity = len(a)==len(b) and all(
                        (x['drop_id'],x['height_m'])==(y['drop_id'],y['height_m'])
                        for x,y in zip(*visible))
                    expected = [i for i,r in enumerate(visible[0]) if r['drop_id']==0]
                    noise_paired=same_identity and bool(expected) and differing==expected
                else:
                    noise_paired=len(a)==len(b) and len(differing)==1
                rows.append(dict(task=task,seed=seed,actions=len(calls),science_paired=matching,
                    normal_noise_paired=noise_paired,display_difference_indices=differing,
                    differing_drop_ids=sorted({visible[0][i]['drop_id'] for i in differing}) if task=='gravity' else None,
                    passed=matching and noise_paired))
            print('pair',task,all(r['passed'] for r in rows if r['task']==task),flush=True)
    save('paired-trajectories',dict(rows=rows,passed=all(r['passed'] for r in rows)))
    return all(r['passed'] for r in rows)


def alternatives(task_filter=None):
    """Public-tool reference variants vary actual measurement/delivery conditions."""
    changes={
        'buffer_prep': [('next_volume=round(reading_ml + 0.50,2)','next_volume=round(reading_ml + 0.35,2)'),('lab.add_titrant(0.50)','lab.add_titrant(0.35)')],
        'spectral_mixture_prep': [('aliquot_ml=2.','aliquot_ml=1.5'),('for aliquot_ml in (2.,2.,3.)','for aliquot_ml in (2.5,2.5,3.5)')],
        'gravity':[('2.25','2.20')],
        'refraction':[('REFERENCE_ANGLES_DEG','(35., 50., 65.)')],
        'ph_meter_fault':[],
        'rc_circuit_fault':[('times=(2.,8.,25.,120.,200.)','times=(3.,10.,30.,130.,220.)'),("charge('device',3.)","charge('device',2.8)"),("charge('reference',3.)","charge('reference',2.8)"),("supply_v']/3.","supply_v']/2.8"),("steady=4.*source_gain","steady=4.5*source_gain"),("charge('device',4.)","charge('device',4.5)")],
    }
    rows=[]
    with tempfile.TemporaryDirectory() as tmp:
        for task in TASKS:
            if task_filter and task!=task_filter:continue
            api=importlib.import_module(f'phybench.tasks.{task}.robot_free')
            source=inspect.getsource(api.reference_solve)
            for old,new in changes[task]:
                if old not in source:raise ValueError((task,'missing strategy edit',old))
                source=source.replace(old,new)
            if task=='spectral_mixture_prep':
                source=source.replace('    product=np.mean(products,axis=0)', '''    product=np.mean(products,axis=0)
    expected=blank+response@np.array(setup['target_concentrations_mm'])
    observed=np.array([np.median([r['value'] for r in readings if r['instrument']=='absorbance'
        and lab.samples[r['sample_id']]['source']=='product' and r['wavelength_nm']==w]) for w in WAVELENGTHS])
    if np.max(np.abs(observed-expected))>.003:
        # A failed forecast is revised from the two newly acquired product spectra;
        # the third vial is generated only after this revised relation is locked.
        basis=[e['id'] for e in lab.evidence_events()]
        next_sample=len(lab.samples)
        lab.record_prediction(statement='Measured product feedback revises the predicted spectrum for a fresh aliquot.',
            evidence_ids=basis,predictions=[dict(quantity='absorbance',conditions=dict(sample_id=next_sample,wavelength_nm=w),
                value=float(observed[i])) for i,w in enumerate(WAVELENGTHS)])
        assay('product')''')
            # pH uses a different calibration/validation split and repeats.
            if task=='ph_meter_fault':
                source='''def reference_solve(lab):
    for solution in ('buffer_4','buffer_7'):
        for _ in range(2):lab.measure(solution)
    rows=lab.measurements
    low=np.mean([r['ph_display'] for r in rows if r['solution']=='buffer_4'])
    mid=np.mean([r['ph_display'] for r in rows if r['solution']=='buffer_7'])
    slope=float((mid-low)/3.);offset=float(mid-7.)
    lab.record_prediction(statement='Two low/middle standards predict a fresh high standard.',
        evidence_ids=[str(r['index']) for r in rows],predictions=[dict(quantity='ph',conditions=dict(solution='buffer_10'),value=7.+3*slope+offset)])
    for _ in range(2):lab.measure('buffer_10')
    standards=lab.measurements
    x=np.array([{'buffer_4':4.,'buffer_7':7.,'buffer_10':10.}[r['solution']]-7. for r in standards])
    slope,offset=np.linalg.lstsq(np.column_stack([x,np.ones(len(x))]),np.array([r['ph_display']-7. for r in standards]),rcond=None)[0]
    for _ in range(3):lab.measure('sample')
    sample=np.median([r['ph_display'] for r in lab.measurements if r['solution']=='sample'])
    lab.submit(fault_type=classify_fault(offset,slope),offset_ph=float(offset),slope=float(slope),
        corrected_sample_ph=float(7.+(sample-7.-offset)/slope),measurements=[])
'''
            ns=dict(api.__dict__);exec(compile(source,'<public-alternate-conditions>','exec'),ns)
            solver=ns['reference_solve']
            for level in ('L1','L2','L3'):
                for seed in (71,89,137):
                    batch=OUT/('feedback-episodes' if task_filter else 'alternative-episodes')
                    r=run_episode(batch,task,level,'numeric',seed,solver=solver)
                    rows.append(dict(r,science=r['scientific_result_correct'],evidence=r['evidence_sufficient'],
                                     success=r['passed'],failures=r['failed_gates']))
            print('alternate',task,sum(r['success'] for r in rows if r['task']==task),'/9',flush=True)
    save('alternate-conditions' if task_filter is None else 'alternate-'+task_filter+'-feedback',dict(kind='Public-tool numerical strategies; changed conditions on independent development seeds, not real agents',rows=rows,passed=all(r['success'] for r in rows)))
    return all(r['success'] for r in rows)


def variants():
    from phybench.tasks.rc_circuit_fault.model import RCModel,COMPONENT_FAULTS,FAULT_PAIRS
    required={f for f in COMPONENT_FAULTS if f in ('capacitor_leakage','sensor_offset','poor_contact')}
    required|={'+'.join(p) for p in FAULT_PAIRS if set(p)&{'capacitor_leakage','sensor_offset','poor_contact'}}
    seeds={}
    for seed in range(1000):seeds.setdefault(RCModel(seed,'L3').fault,[]).append(seed)
    rows=[]
    with tempfile.TemporaryDirectory() as tmp:
        api=importlib.import_module('phybench.tasks.rc_circuit_fault.robot_free')
        for variant in sorted(required):
            for seed in seeds[variant][:2]:
                for track in ('numeric','privileged_visual'):
                    r=run_episode(OUT/'variant-episodes','rc_circuit_fault','L3',track,seed)
                    rows.append(dict(r,variant=variant,science=r['scientific_result_correct'],
                        evidence=r['evidence_sufficient'],success=r['passed'],failures=r['failed_gates']))
    data=dict(required=sorted(required),seed_categories={k:v[:2] for k,v in seeds.items()},rows=rows,passed=required==set(seeds) and all(r['success'] for r in rows))
    save('rc-all-variants',data);print('variants',data['passed'],len(required),sum(r['success'] for r in rows),'/',len(rows),flush=True)
    return data['passed']


