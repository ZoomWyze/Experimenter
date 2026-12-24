"""Rebuild current diagnosis apparatus and audit public display textures on CPU.

Canonical scenes are empty apparatus, with content-addressed portable textures.
Event texture pages are developer QA artifacts, never labelled RTX screenshots.
"""
import argparse
import hashlib
import importlib
import json
from pathlib import Path
import shutil
import sys
import tempfile
import time
from PIL import Image,ImageDraw

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/'src'),str(ROOT)]
from pxr import Sdf,Usd,UsdGeom
from phybench.tasks import BUILTIN_TASKS
from phybench.labkit.diagnosis_display import PrecisionFace
from tools.assets.export_procedural_scene import build


def write(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf8')


def identity(task):
    paths=list((ROOT/task.package_dir).glob('*.py'))+list((ROOT/'src/phybench/labkit').glob('*.py'))
    return {p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(paths)}


def export(task,out):
    manifest=identity(task);digest=hashlib.sha256(json.dumps(manifest,sort_keys=True).encode()).hexdigest()[:12]
    asset_root=ROOT/task.assets_dir
    generated=asset_root/'generated'/('diagnosis-'+task.metadata['version']+'-'+digest)
    if (generated/'manifest.json').exists():raise FileExistsError('refusing to replace a completed generated apparatus: '+str(generated))
    generated.mkdir(parents=True,exist_ok=True)
    textures=generated/'textures';textures.mkdir(exist_ok=True)
    stage,_,scene=build(task.id)
    for prim in stage.Traverse():
        for attr in prim.GetAttributes():
            value=attr.Get()
            if isinstance(value,Sdf.AssetPath) and value.path.lower().endswith('.png'):
                source=Path(value.resolvedPath or value.path)
                if not source.is_file():raise FileNotFoundError(source)
                target=textures/(hashlib.sha256(source.read_bytes()).hexdigest()+'.png')
                if not target.exists():shutil.copyfile(source,target)
                attr.Set(Sdf.AssetPath('textures/'+target.name))
    stage.GetRootLayer().customLayerData=dict(task_id=task.id,task_version=task.metadata['version'],
        purpose='current empty apparatus; host generated portable review asset',rtx_acceptance='not_run',
        source_identity_prefix=digest)
    stage.GetRootLayer().Export(str(generated/'bench.usdc'))
    target=ROOT/task.stage_path;current=Usd.Stage.CreateInMemory('current-layout.usda');layer=current.GetRootLayer()
    UsdGeom.SetStageMetersPerUnit(current,1.);UsdGeom.SetStageUpAxis(current,'Z')
    layer.defaultPrim='World'
    layer.subLayerPaths=['../generated/'+generated.name+'/bench.usdc']
    layer.customLayerData=dict(task_id=task.id,task_version=task.metadata['version'],rtx_acceptance='not_run',
        generator='tools/assets/diagnosis_remediation_assets.py')
    layer.Export(str(target))
    opened=Usd.Stage.Open(str(target))
    assert opened.GetDefaultPrim() and not opened.GetCompositionErrors()
    files={p.relative_to(asset_root).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in generated.rglob('*') if p.is_file()}
    record=dict(task=task.id,version=task.metadata['version'],generator=__file__,canonical_layout=task.stage_path,
        source_manifest=manifest,files=files,cpu_usd_composition='passed',rtx='not_run',
        previous_assets='preserved in the remediation batch before/; previous generated directories retained')
    write(generated/'manifest.json',record)
    return record


def faces(bench):
    found={}
    def inspect(value):
        if isinstance(value,PrecisionFace):found[value.name]=value
        elif isinstance(value,dict):
            for item in value.values():inspect(item)
    for value in vars(bench).values():inspect(value)
    return found


def audit(task,out,seed):
    stage,_,scene=build(task.id);api=importlib.import_module('phybench.tasks.'+task.id+'.robot_free')
    directory=out/task.id;directory.mkdir(parents=True,exist_ok=True)
    events=[];saved=set();states=[]
    with tempfile.TemporaryDirectory() as tmp:
        lab=api.create_lab(seed=seed,difficulty='L4',output_dir=tmp)
        original=lab._operation
        def operation(name,args,action):
            anomalies_before=len(lab._model.anomalies)
            result=original(name,args,action)
            if result.get('success'):
                scene.sync(lab.scene_state())
                if name in ('acquire','acquire_scope','acquire_step','measure','measure_peak','wait','set_source'):
                    # First two independent acquisition events, plus at least
                    # one event after a visible anomaly if one is encountered.
                    role='disturbed' if len(lab._model.anomalies)>anomalies_before and 'disturbed' not in saved else 'initial' if len(states)<2 else None
                    if role:
                        states.append(role);saved.add(role);capture(name,role)
            return result
        def capture(operation,role):
            for key,face in faces(scene.bench).items():
                path=Path(face.file_input.Get().path)
                if not path.is_file():continue
                dest=directory/(f'{len(events):03d}-'+role+'-'+key.replace('/','_')+'.png')
                shutil.copyfile(path,dest)
                metrics=getattr(face,'layout_metrics',[])
                for metric in metrics:
                    a,b,c,d=metric['box'];x,y,z,w=metric['ink_box']
                    assert a-1e-6<=x<=z<=c+1e-6 and b-1e-6<=y<=w<=d+1e-6,metric
                events.append(dict(operation=operation,role=role,face=key,file=dest.relative_to(out).as_posix(),
                    sha256=hashlib.sha256(dest.read_bytes()).hexdigest(),texture_pixels=list(Image.open(dest).size),
                    layout_metrics=metrics,source='current quantized public display event; CPU texture, not RTX'))
        lab._operation=operation
        api.reference_solve(lab);scene.sync(lab.scene_state());capture('submit','final')
        result=api.evaluate_episode(lab,lab.submitted_answer)
        assert result['passed'],result['reason']
        views={view:scene.camera_view(view) for view in lab.views if view not in ('instruments','readout')}
    record=dict(task=task.id,version=task.metadata['version'],seed=seed,level='L4',events=events,views=views,
                actual_reference_passed=True,cpu_layout_passed=True,rtx='not_run')
    write(directory/'audit.json',record)
    return record


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('phase',choices=('export','audit'))
    parser.add_argument('--output',type=Path,required=True);parser.add_argument('--tasks',nargs='*');parser.add_argument('--seed',type=int,default=71)
    args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=True)
    tasks=[t for t in BUILTIN_TASKS.values() if t.metadata.get('task_type')=='diagnosis' and (not args.tasks or t.id in args.tasks)]
    command=dict(argv=sys.argv,cwd=str(Path.cwd()),interpreter=sys.executable,started_unix=time.time(),tasks=[t.id for t in tasks],no_rtx=True)
    path=args.output/(args.phase+'-command.json')
    if path.exists():raise FileExistsError(path)
    write(path,command);rows=[];ok=False
    try:
        for task in tasks:
            rows.append(export(task,args.output) if args.phase=='export' else audit(task,args.output,args.seed))
            write(args.output/(args.phase+'-matrix.json'),rows);print(task.id,args.phase,'passed',flush=True)
        ok=True
    finally:
        command.update(exit_code=int(not ok),elapsed_seconds=time.time()-command['started_unix']);write(path,command)
    return int(not ok)


if __name__=='__main__':raise SystemExit(main())
