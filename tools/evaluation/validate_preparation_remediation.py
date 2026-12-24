"""Remediation-specific CPU evidence: fixed old recipes and new instrument routes."""
from __future__ import annotations
import argparse
import importlib
import json
import os
from pathlib import Path
import sys
import tempfile
import time
import traceback
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/'src'),str(ROOT)]
from phybench.tasks import BUILTIN_TASKS
from tools.evaluation.audit_preparation_comprehensive import write,digest

def old_recipes(tasks,out,seeds,previous):
    rows=[]
    for task in tasks:
        api=importlib.import_module(f'phybench.tasks.{task.id}.robot_free')
        for origin in ('L1','L3'):
            source=previous/'final-v1/tapes'/f'{task.id}-{origin}.json'
            tape=json.loads(source.read_text(encoding='utf8'))
            for level in task.metadata['difficulties']:
                for seed in seeds:
                    with tempfile.TemporaryDirectory() as tmp:
                        lab=api.create_lab(seed=seed,difficulty=level,output_dir=tmp)
                        failures=[]
                        try:
                            for event in tape:
                                response=getattr(lab,event['name'])(**event['arguments'])
                                if not response['success']:failures.append(event['name'])
                            result=api.evaluate_episode(lab,lab.submitted_answer)
                            row=dict(task=task.id,origin=origin,level=level,seed=seed,passed=result['passed'],
                                     failed=result['failed_gates'],tool_errors=failures,calls=result['diagnostics']['tool_requests'],
                                     recipe_source=str(source),recipe_sha256=digest(source),infra_error=None)
                        except Exception:
                            row=dict(task=task.id,origin=origin,level=level,seed=seed,passed=False,exception=traceback.format_exc())
                        rows.append(row)
                print(task.id,origin,'->',level,sum(r['passed'] for r in rows[-len(seeds):]),'/',len(seeds),flush=True)
        write(out/'old-recipe-matrix.json',rows)
    return not any('exception' in row for row in rows)

def new_instruments(tasks,out,seeds,previous):
    from pxr import Usd
    from tools.assets.export_procedural_scene import Context
    rows=[]
    for task in tasks:
        if task.id not in ('buffer_prep','enzyme_fractionation_prep','recrystallization_prep'):continue
        api=importlib.import_module(f'phybench.tasks.{task.id}.robot_free')
        for level in task.metadata['difficulties']:
            with tempfile.TemporaryDirectory() as tmp:
                lab=api.create_lab(seed=seeds[0],difficulty=level,output_dir=tmp)
                saved={};submit=lab.submit
                def capture(*args,**kwargs):saved.update(kwargs);return {'success':True,'observation':{}}
                lab.submit=capture;api.reference_solve(lab);lab.submit=submit
                if task.id=='buffer_prep':
                    lab.measure_capacity();view='capacity'
                    expected=f"{lab._current()['capacity_display']:.2f} mmol/L/pH"
                elif task.id=='enzyme_fractionation_prep':
                    sample=lab.take_sample(lab.product)['observation']['sample_id']
                    lab.assay_native_activity(sample);view='product'
                    expected=f"{lab.reference_readings()[-1]['value']:.2f} U/mgE"
                else:
                    sample=lab.take_product_sample(saved['batch_id'])['observation']['sample_id']
                    lab.assay_residual_solvent(sample);view='chromatography'
                    expected=f"Solv {lab.reference_readings()[-1]['value']:.5f} fraction"
                stage=Usd.Stage.CreateInMemory()
                scene=importlib.import_module(f'phybench.tasks.{task.id}.isaac_scene').create_scene(Context(stage))
                scene.sync(lab.scene_state());scene.camera_view(view)
                bench=scene.bench
                if task.id=='buffer_prep':actual=bench.capacity_face.signature
                else:actual=bench.faces[view].signature
                row=dict(task=task.id,level=level,seed=seeds[0],view=view,expected=expected,
                         actual_display_lines=list(actual),passed=expected in actual,no_rtx=True)
                rows.append(row);print(task.id,level,'new display',row['passed'],flush=True)
    write(out/'new-instrument-matrix.json',rows)
    return len(rows)==12 and all(row['passed'] for row in rows)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('phase',choices=('old_recipes','new_instruments'))
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--previous',type=Path,required=True)
    p.add_argument('--seeds',type=int,nargs='+',default=list(range(200,300)))
    a=p.parse_args();assert all(0<=s<1000 for s in a.seeds)
    tasks=[t for t in BUILTIN_TASKS.values() if t.metadata.get('task_type')=='preparation']
    os.environ['PHYBENCH_ENABLED_TASKS']=','.join(t.id for t in tasks)
    a.output.mkdir(parents=True,exist_ok=True)
    command=a.output/(a.phase+'-command.json');assert not command.exists()
    record=dict(argv=sys.orig_argv,cwd=str(Path.cwd()),interpreter=sys.executable,seeds=a.seeds,
                source_sha256=digest(Path(__file__)),started_unix=time.time(),no_gpu=True,no_provider_calls=True)
    write(command,record);ok=False
    try:ok=globals()[a.phase](tasks,a.output,a.seeds,a.previous)
    finally:
        record.update(elapsed_seconds=time.time()-record['started_unix'],exit_code=int(not ok));write(command,record)
    return record['exit_code']
if __name__=='__main__':raise SystemExit(main())
