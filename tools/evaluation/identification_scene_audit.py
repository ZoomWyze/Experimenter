"""Actual task-owned scene construction and L4 state synchronization on USD CPU.

This covers custom scene builders as well as assets.py benches. It does not
launch Isaac or validate rendered pixels, MDL runtime loading or image delivery.
"""
import argparse
import importlib
import json
import os
import sys
import tempfile
import traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/'src'),str(ROOT)]
from phybench.tasks import BUILTIN_TASKS
from pxr import Sdf,Usd,UsdGeom,UsdShade
from tools.assets.export_procedural_scene import Context


def audit(task,seed,output):
    row=dict(task=task.id,seed=seed,level='L4',method='task-owned create_scene, reference operations, sync and every camera on CPU USD; no RTX')
    stage=Usd.Stage.CreateInMemory();UsdGeom.SetStageUpAxis(stage,'Z');UsdGeom.SetStageMetersPerUnit(stage,1.)
    context=Context(stage);scene=importlib.import_module(f'phybench.tasks.{task.id}.isaac_scene').create_scene(context)
    api=importlib.import_module(f'phybench.tasks.{task.id}.robot_free')
    with tempfile.TemporaryDirectory() as tmp:
        lab=api.create_lab(seed=seed,difficulty='L4',output_dir=tmp)
        visual=api.create_visual_lab(seed=seed,difficulty='L4',output_dir=Path(tmp)/'capture-contract')
        scene.sync(lab.scene_state())
        api.reference_solve(lab)
        scene.sync(lab.scene_state())
        if task.id=='gravity':
            result=api.evaluate_episode(lab,lab.submitted_answer)
        else:
            from tools.evaluation.audit_identification_result_only import evaluate
            result=evaluate(lab,lab.submitted_answer)
        cameras={}
        for view in getattr(lab,'views',getattr(api,'VISUAL_VIEWS',('overview',))):
            # A public multi-image alias such as titration.readout is expanded
            # by the capture dispatcher and is not itself a physical camera.
            request=visual.capture_request('observe',{'view':view,'tag':'cpu-audit'},{'success':True}) if hasattr(visual,'capture_request') else None
            physical=request.get('views',[view]) if request else [view]
            poses={}
            for physical_view in physical:
                camera=scene.camera_view(physical_view)
                if len(camera)!=2 or any(len(x)!=3 for x in camera):raise ValueError('invalid camera: '+physical_view)
                poses[physical_view]=[list(map(float,x)) for x in camera]
            cameras[view]=dict(physical_views=physical,poses=poses)
        row.update(scene_built=True,l4_state_synced=True,reference_passed=result['passed'],
            calls=result['diagnostics']['tool_requests'],cameras=cameras,prims=sum(1 for _ in stage.Traverse()))
        # Keep a small state record rather than exporting mutable display textures
        # from the temporary live builder as canonical assets.
        row['state_keys']=sorted(lab.scene_state())
    original=Usd.Stage.Open(str(ROOT/task.stage_path));missing=[];external=[]
    for prim in original.Traverse():
        for attr in prim.GetAttributes():
            value=attr.Get()
            if not isinstance(value,Sdf.AssetPath) or not value.path or value.resolvedPath:continue
            if value.path=='OmniGlass.mdl':
                material=UsdShade.Material(prim.GetParent());fallback=material.GetSurfaceOutput().GetConnectedSource()
                external.append(dict(module=value.path,attribute=str(attr.GetPath()),
                    classification='Isaac-standard-MDL-runtime-dependency',
                    preview_surface_connected=bool(fallback),rtx_resolution='not_tested'))
            else:missing.append(dict(asset=value.path,attribute=str(attr.GetPath())))
    row.update(stage_opened=bool(original),missing_repository_assets=missing,external_runtime_dependencies=external)
    row['passed']=row['reference_passed'] and not missing
    return row


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);p.add_argument('--seed',type=int,default=23);p.add_argument('--tasks',nargs='*');a=p.parse_args()
    tasks=[t for t in BUILTIN_TASKS.values() if t.metadata.get('task_type')=='identification']
    if a.tasks:tasks=[t for t in tasks if t.id in a.tasks]
    os.environ.setdefault('PHYBENCH_ENABLED_TASKS',','.join(t.id for t in tasks))
    os.environ.setdefault('PHYBENCH_STUDIO_ACCESS_TOKEN','test-token-'+'x'*32)
    a.output.mkdir(parents=True,exist_ok=True)
    (a.output/'command.json').write_text(json.dumps(dict(argv=sys.argv,cwd=str(Path.cwd()),interpreter=sys.executable,tasks=[t.id for t in tasks],level='L4',no_rtx=True),indent=2)+'\n',encoding='utf8')
    rows=[]
    for task in tasks:
        try:row=audit(task,a.seed,a.output)
        except Exception as exc:row=dict(task=task.id,seed=a.seed,level='L4',passed=False,exception=str(exc),traceback=traceback.format_exc())
        rows.append(row);print(task.id,row['passed'],row.get('exception',''),flush=True)
        (a.output/'matrix.json').write_text(json.dumps(rows,indent=2)+'\n',encoding='utf8')
    failed=sum(not r['passed'] for r in rows)
    (a.output/'exit.json').write_text(json.dumps(dict(rows=len(rows),failed=failed,exit_code=int(bool(failed)),no_rtx=True),indent=2)+'\n',encoding='utf8')
    return int(bool(failed))


if __name__=='__main__':raise SystemExit(main())
