"""CPU dependency and display-source inventory; never an RTX verification."""
import importlib,json,os,hashlib,tempfile,shutil,sys
from pathlib import Path
from pxr import Usd,UsdUtils
from phybench.tasks import get_task
rows=[]
for task in ('ph_meter_fault','rc_circuit_fault'):
    source=Path(get_task(task).stage_path)
    with tempfile.TemporaryDirectory() as d:
        mirror=Path(d)/task;shutil.copytree(source.parents[1],mirror)
        stage=mirror/'layouts'/source.name
        assert Usd.Stage.Open(str(stage))
        layers,assets,unresolved=UsdUtils.ComputeAllDependencies(str(stage))
        assert set(unresolved).issubset({'OmniGlass.mdl'}),unresolved
        rows.append(dict(task=task,stage=str(source),local_dependencies_resolved=True,
                         layer_count=len(layers),asset_count=len(assets),unresolved=list(unresolved),
                         external_material_status='Isaac built-in OmniGlass.mdl not resolved by CPU OpenUSD',
                         rtx=False,blind_pixel_read=False,rebuilt=False))
    api=importlib.import_module('phybench.tasks.'+task+'.robot_free')
    for level in get_task(task).metadata['difficulties']:
        with tempfile.TemporaryDirectory() as d:
            lab=api.create_visual_lab(seed=3,difficulty=level,output_dir=d)
            response=lab.measure('buffer_7') if task=='ph_meter_fault' else lab.reset_capacitor()
            state=lab.scene_state()
            if task=='ph_meter_fault':assert state['ph_display']==lab._latest['ph']['value']
            else:assert state['instrument_records']==list(lab._latest.values())
            assert all('value' not in r for r in response['observation']['readings'])
    rows[-1]['display_event_mapping_levels']=list(get_task(task).metadata['difficulties'])
out=Path(os.environ.get('DIAGNOSIS_AUDIT_OUTPUT','runs/experiment-audit-20261124-diagnosis-third-two'))
(out/'asset-audit.json').write_text(json.dumps(dict(argv=sys.argv,cwd=str(Path.cwd()),interpreter=sys.executable,tasks=rows),indent=2),encoding='utf8')
print(json.dumps(rows,indent=2))


