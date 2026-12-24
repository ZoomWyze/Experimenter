"""CPU USD and display-routing checks, explicitly not RTX acceptance."""
import importlib
import json
import tempfile
from pathlib import Path
from pxr import Usd

ROOT=Path(__file__).resolve().parents[2]
results=[]
for task,stem in [('fruit_amino_acid_diagnosis','FruitAminoAcidDiagnosis'),('batch_distillation_prep','BatchDistillationPrep')]:
    module=importlib.import_module('phybench.tasks.'+task+'.assets')
    with tempfile.TemporaryDirectory() as directory:
        stage=Usd.Stage.CreateInMemory()
        bench=getattr(module,stem+'Bench')(stage,'/World/Test',texture_dir=Path(directory),texture_resolver=lambda p:'../textures/'+p.name).build()
        records=([{'instrument':'mass_g','value':1.23,'sample_id':4},{'instrument':'volume_ml','value':5.5},{'instrument':'peak_area','value':12345,'sample_id':4},{'instrument':'color_au','value':.123,'sample_id':7}] if task.startswith('fruit') else [{'instrument':'temperature_c','value':76.5},{'instrument':'refractive_index','value':1.3456,'sample_id':4},{'instrument':'receiver_ml','value':12.3}])
        state={'instrument_records':records,'sample_id':4,'column_id':2,'samples':[{'id':4,'stage':'flowthrough'}],'product_volume_ml':23.4,'product_mixed':True,'still_volume_ml':30}
        bench.set_state(state)
        if task.startswith('fruit'):
            expected=[(bench.extractor,('1.23 g','Sample 4')),(bench.column,('5.5 mL','Cartridge 2')),(bench.analyzer,('12345 area / S4','0.123 AU / S7')),(bench.rack,('Sample 4','flowthrough'))]
        else:
            expected=[(bench.temperature_face,('76.5 degC',)),(bench.refractometer_face,('1.3456 RI','Sample 4')),(bench.receiver_face,('Receiver 01','12.3 mL')),(bench.product_face,('23.4 mL','Mixed'))]
        for face,lines in expected:
            assert face.signature==lines,(face.name,face.signature)
            value=face.file_input.Get()
            assert value.path.startswith('../textures/')
            assert (Path(directory)/Path(value.path).name).is_file()
        views=importlib.import_module('phybench.tasks.'+task+'.robot_free').VISUAL_VIEWS
        for view in views:
            eye,target=bench.camera_view(view)
            assert len(eye)==3 and len(target)==3 and eye!=target
        bench.set_state({})
        results.append({'task':task,'status':'passed','checks':['real USD build','display values routed to matching physical instrument textures','portable texture resolver','distinct camera eye and target','empty-state reset'],'not_verified':['RTX pixels and half-division readability','Isaac5.0 fonts','occlusion and lighting']})
path=ROOT/'runs/two-chemistry-assets-development-20261027/asset-cpu-checks.json'
path.write_text(json.dumps(results,indent=2),encoding='utf-8')
print(json.dumps(results,indent=2))
