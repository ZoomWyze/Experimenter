"""CPU exported dependencies and live face mapping, not a rendered pixel audit."""
import json,os,sys,tempfile,shutil
from pathlib import Path
from pxr import Usd,UsdUtils
from phybench.tasks import get_task
from phybench.tasks.fruit_amino_acid_diagnosis import robot_free as api
from phybench.tasks.fruit_amino_acid_diagnosis.assets import FruitPrepBench
source=Path(get_task('fruit_amino_acid_diagnosis').stage_path)
with tempfile.TemporaryDirectory() as d:
 target=Path(d)/'assets';shutil.copytree(Path('assets/fruit_amino_acid_diagnosis'),target/'fruit_amino_acid_diagnosis');shutil.copytree(Path('assets/titration'),target/'titration');stage=target/'fruit_amino_acid_diagnosis/layouts'/source.name
 assert Usd.Stage.Open(str(stage));layers,assets,missing=UsdUtils.ComputeAllDependencies(str(stage));assert set(missing).issubset({'OmniGlass.mdl'}),missing
class Face:
 def set(self,rows):self.rows=rows
faces=[]
for level in get_task('fruit_amino_acid_diagnosis').metadata['difficulties']:
 with tempfile.TemporaryDirectory() as d:
  lab=api.create_visual_lab(seed=3,difficulty=level,output_dir=d);s=lab.take_sample('fruit')['observation']['sample_id'];s=lab.extract_sample(s,'shake')['observation']['extract_sample_id'];lab.dilute_sample(s,2.);lab.measure_color(s,450);r=lab.measure_peak(s)
  assert all('value' not in x for x in r['observation']['readings'])
  bench=object.__new__(FruitPrepBench)
  for name in ('extractor','column','analyzer','rack'):setattr(bench,name,Face())
  bench.set_state(lab.scene_state());peak=lab._latest['peak_area']['value'];color=lab._latest['color_au']['value'];assert bench.analyzer.rows[0].startswith(f'{peak:.0f} area');assert bench.analyzer.rows[1].startswith(f'{color:.3f} AU');assert bench.column.rows[0]=='7.0 mL';faces.append(dict(level=level,analyzer=bench.analyzer.rows,column=bench.column.rows))
record=dict(argv=sys.argv,cwd=str(Path.cwd()),interpreter=sys.executable,local_dependencies_resolved=True,layers=len(layers),assets=len(assets),unresolved=list(missing),external_material_status='OmniGlass.mdl belongs to Isaac and is unresolved by CPU OpenUSD',display_event_mapping=faces,rtx=False,pixel_read=False,rebuilt=False)
(Path(os.environ['DIAGNOSIS_AUDIT_OUTPUT'])/'asset-audit.json').write_text(json.dumps(record,indent=2),encoding='utf8');print(json.dumps(record,indent=2))
