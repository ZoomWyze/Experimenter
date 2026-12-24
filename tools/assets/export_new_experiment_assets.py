"""Export neutral, portable review layouts using the selected Isaac runtime."""
import argparse
import glob
import hashlib
import importlib
import json
import sys
from pathlib import Path

for directory in glob.glob('/isaac-sim/extscache/omni.usd.libs-*'):
    sys.path.insert(0,directory)
from pxr import Usd, UsdGeom


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-root',type=Path,required=True)
    args=parser.parse_args()
    for task in ('cantilever_elasticity_identification','column_chromatography_prep'):
        module=importlib.import_module('phybench.tasks.'+task+'.assets')
        cls=getattr(module,''.join(word.title() for word in task.split('_'))+'Bench')
        root=args.output_root/task
        layout=root/'layouts'/f'{task}_scene_layout.usda'
        layout.parent.mkdir(parents=True,exist_ok=True)
        stage=Usd.Stage.CreateInMemory()
        UsdGeom.SetStageUpAxis(stage,UsdGeom.Tokens.z)
        UsdGeom.SetStageMetersPerUnit(stage,1.0)
        world=UsdGeom.Xform.Define(stage,'/World')
        stage.SetDefaultPrim(world.GetPrim())
        cls(stage,'/World/Experiment',texture_dir=root/'textures',texture_resolver=lambda p:'../textures/'+p.name).build()
        stage.GetRootLayer().Export(str(layout))
        reopened=Usd.Stage.Open(str(layout))
        if not reopened or reopened.GetCompositionErrors():raise RuntimeError('USD reopen failed: '+task)
        files={str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(root.rglob('*')) if p.is_file() and p.name!='export-manifest.json'}
        result={'task':task,'usd_version':Usd.GetVersion(),'state':'neutral; no development seed or hidden parameters','source_sha256':hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest(),'files':files,'export_reopen':'passed'}
        (root/'export-manifest.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
        print(task,len(files),'files; export and reopen passed')


if __name__=='__main__':main()
