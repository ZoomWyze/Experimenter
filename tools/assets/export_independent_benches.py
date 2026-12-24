"""Export the two independent benches with portable textures and named cameras.

Run inside Isaac's Python for accepted runtime glyphs. --cpu-preview explicitly
marks exports made without Isaac; it does not constitute RTX visual acceptance.
"""
from __future__ import annotations
import argparse
import hashlib
import importlib
import json
import shutil
from pathlib import Path
from pxr import Gf, Sdf, Usd, UsdGeom

TASKS = ('string_resonance_identification','gas_seal_diagnosis')


def export(task, root, cpu_preview=False):
    if not cpu_preview:
        import omni.usd  # noqa: F401: refuse to label a plain-host export as Isaac-generated.
    module = importlib.import_module('phybench.tasks.'+task+'.assets')
    lab_module = importlib.import_module('phybench.tasks.'+task+'.robot_free')
    stem = ''.join(w.title() for w in task.split('_'))
    folder = root/'assets'/task
    layout = folder/'layouts'/(task+'_scene_layout.usda')
    textures = folder/'generated'/'textures'
    layout.parent.mkdir(parents=True,exist_ok=True)
    textures.mkdir(parents=True,exist_ok=True)
    stage = Usd.Stage.CreateInMemory()
    UsdGeom.SetStageMetersPerUnit(stage,1.)
    UsdGeom.SetStageUpAxis(stage,UsdGeom.Tokens.z)
    world = UsdGeom.Xform.Define(stage,'/World')
    stage.SetDefaultPrim(world.GetPrim())
    bench = getattr(module,stem+'Bench')(stage,'/World/'+stem).build()
    lab = lab_module.create_lab(seed=0,output_dir=root/'runs'/'independent-benches-development-20261025')
    lab.wait(seconds=2 if task.startswith('string') else 0)
    bench.set_state(lab.scene_state())
    for view in lab.views:
        eye,target = bench.camera_view(view)
        camera = UsdGeom.Camera.Define(stage,'/World/Cameras/'+view)
        camera.CreateFocalLengthAttr(24.)
        camera.CreateHorizontalApertureAttr(20.955)
        camera.CreateVerticalApertureAttr(20.955)
        camera.CreateClippingRangeAttr(Gf.Vec2f(.01,100))
        matrix = Gf.Matrix4d().SetLookAt(Gf.Vec3d(*eye),Gf.Vec3d(*target),Gf.Vec3d(0,0,1)).GetInverse()
        camera.AddTransformOp().Set(matrix)
    files = {}
    for prim in stage.Traverse():
        for attr in prim.GetAttributes():
            value = attr.Get()
            if isinstance(value,Sdf.AssetPath) and value.path:
                src = Path(value.path)
                if src.is_file():
                    dest = textures/src.name
                    shutil.copyfile(src,dest)
                    attr.Set(Sdf.AssetPath('../generated/textures/'+dest.name))
                    files[str(dest.relative_to(folder))] = hashlib.sha256(dest.read_bytes()).hexdigest()
    stage.GetRootLayer().customLayerData = {'phybench_exporter':'export_independent_benches',
        'texture_runtime':'CPU preview; Isaac regeneration required' if cpu_preview else 'Isaac runtime',
        'scientific_state':'seed 0 initial acquisition; no hidden parameter labels'}
    stage.GetRootLayer().Export(str(layout))
    check = Usd.Stage.Open(str(layout))
    if check.GetCompositionErrors():
        raise RuntimeError(check.GetCompositionErrors())
    files[str(layout.relative_to(folder))] = hashlib.sha256(layout.read_bytes()).hexdigest()
    (folder/'generated'/'manifest.json').write_text(json.dumps({'task':task,'cpu_preview':cpu_preview,
        'rtx_verified':False,'files':files},indent=2)+'\n',encoding='utf-8')
    print(layout)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--cpu-preview',action='store_true')
    args = p.parse_args()
    root = Path(__file__).resolve().parents[2]
    for task in TASKS:
        export(task,root,args.cpu_preview)


if __name__=='__main__':
    main()
