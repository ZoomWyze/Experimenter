"""Export task-owned benches, including portable instrument textures.

Host output is a provisional inspection asset, not RTX visual acceptance. Rebuild
inside the pinned Isaac runtime before recording release screenshots and videos.
Run with PYTHONPATH=src:. python tools/assets/export_preparation_diagnosis.py TASK.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import shutil
from pathlib import Path

from pxr import Sdf, Usd, UsdGeom
from tools.assets.export_procedural_scene import build

ROOT=Path(__file__).resolve().parents[2]


def export(task):
    directory=ROOT/'assets'/task
    generated=directory/'generated'
    textures=generated/'textures'
    layouts=directory/'layouts'
    textures.mkdir(parents=True,exist_ok=True)
    layouts.mkdir(parents=True,exist_ok=True)
    stage,_,scene=build(task)
    # Copy only resolved PNG textures, retaining MDL library names as runtime assets.
    for prim in stage.Traverse():
        for attr in prim.GetAttributes():
            value=attr.Get()
            if not isinstance(value,Sdf.AssetPath) or not value.path.lower().endswith('.png'):
                continue
            source=Path(value.resolvedPath or value.path)
            if not source.is_file():
                raise FileNotFoundError(source)
            digest=hashlib.sha256(source.read_bytes()).hexdigest()
            destination=textures/(digest+'.png')
            if not destination.exists():
                shutil.copyfile(source,destination)
            attr.Set(Sdf.AssetPath('textures/'+destination.name))
    stage.GetDefaultPrim().SetCustomDataByKey('visualAcceptance','pending Isaac RTX capture')
    stage.GetRootLayer().Export(str(generated/'bench.usdc'))
    layout_path=layouts/(task+'_scene_layout.usda')
    layout=Usd.Stage.CreateNew(str(layout_path)) if not layout_path.exists() else Usd.Stage.Open(str(layout_path))
    # Remove stale stronger opinions before composing the rebuilt bench.
    layout.GetRootLayer().Clear()
    layout.GetRootLayer().subLayerPaths=['../generated/bench.usdc']
    UsdGeom.SetStageMetersPerUnit(layout,1.)
    UsdGeom.SetStageUpAxis(layout,UsdGeom.Tokens.z)
    layout.SetDefaultPrim(layout.GetPrimAtPath('/World'))
    layout.GetRootLayer().Save()
    reopened=Usd.Stage.Open(str(layout_path))
    assert reopened.GetDefaultPrim() and not reopened.GetCompositionErrors()
    for view in scene.bench.camera_view('overview'):
        assert len(view)==3
    manifest={'task':task,'builder':'tools/assets/export_preparation_diagnosis.py',
              'purpose':'analytic state replay; provisional inspection asset',
              'usd_composition':'passed','rtx_acceptance':'not_run',
              'files':{str(p.relative_to(directory)).replace('\\','/'):hashlib.sha256(p.read_bytes()).hexdigest()
                       for p in sorted(directory.rglob('*')) if p.is_file() and p.name!='manifest.json'}}
    (generated/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    return layout_path


if __name__=='__main__':
    from phybench.tasks import BUILTIN_TASKS
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('task',choices=BUILTIN_TASKS.ids())
    print(export(parser.parse_args().task))
