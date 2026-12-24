"""Build review layouts without claiming Isaac 5.0 texture acceptance.

Run with --draft on a host with usd-core, numpy and Pillow. Final publication
must regenerate textures in the required Isaac 5.0 runtime and use the standard
export_bench_layout entry point. Source geometry lives in each task assets.py.
"""
import argparse
import hashlib
import json
from pathlib import Path
from pxr import Usd, UsdGeom
from export_bench_layout import find_bench, class_stem

TASKS=('fruit_amino_acid_diagnosis','batch_distillation_prep')

def build(root,task):
    directory=root/'assets'/task
    for name in ('source','generated','layouts','textures'):
        (directory/name).mkdir(parents=True,exist_ok=True)
    layout=directory/'layouts'/f'{task}_scene_layout.usda'
    stage=Usd.Stage.CreateNew(str(layout))
    UsdGeom.SetStageUpAxis(stage,UsdGeom.Tokens.z)
    UsdGeom.SetStageMetersPerUnit(stage,1.)
    world=UsdGeom.Xform.Define(stage,'/World')
    stage.SetDefaultPrim(world.GetPrim())
    root_path='/World/'+class_stem(task)
    UsdGeom.Xform.Define(stage,root_path)
    bench=find_bench(task)(stage,root_path,texture_dir=directory/'textures',texture_resolver=lambda p:'../textures/'+p.name).build()
    cameras={view:bench.camera_view(view) for view in __import__('importlib').import_module('phybench.tasks.'+task+'.robot_free').VISUAL_VIEWS}
    stage.GetRootLayer().customLayerData={'phybench_exporter':'export_bench_layout','texture_acceptance':'draft_host_generated_not_Isaac_5_0'}
    stage.GetRootLayer().Save()
    reopened=Usd.Stage.Open(str(layout))
    unresolved=[]
    for prim in reopened.Traverse():
        for attribute in prim.GetAttributes():
            if str(attribute.GetTypeName())=='asset':
                value=attribute.Get()
                # Standard renderer MDL modules resolve through Isaac search paths.
                if value and value.path and value.path not in ('OmniGlass.mdl', 'OmniPBR.mdl') and not (layout.parent/value.path).is_file():
                    unresolved.append(value.path)
    source=root/'src'/'phybench'/'tasks'/task/'assets.py'
    record={'task':task,'status':'draft_composition_checked','renderer':'none','textures':'host Pillow; not accepted Isaac5.0 textures','source':source.relative_to(root).as_posix(),'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'prim_count':sum(1 for _ in reopened.Traverse()),'unresolved_assets':unresolved,'cameras':cameras}
    (directory/'generated'/'build-manifest.json').write_text(json.dumps(record,indent=2),encoding='utf-8')
    (directory/'source'/'README.md').write_text('Editable procedural source: `'+source.relative_to(root).as_posix()+'`. Rebuild: `PYTHONPATH=src python tools/assets/build_chemistry_preparation_assets.py --draft`. Draft host textures require Isaac 5.0 regeneration before acceptance.',encoding='utf-8')
    if unresolved:
        raise RuntimeError(unresolved)
    print(task,record['prim_count'],'prims; portable composition checked; draft only',flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--draft',action='store_true',required=True)
    args=parser.parse_args()
    for task in TASKS: build(Path(__file__).resolve().parents[2],task)
