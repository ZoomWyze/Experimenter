from tests.unit.thermal_photo_contract_cases import ContractCases
import copy,tempfile,importlib,unittest
from pathlib import Path
class PhotoelectricContractTests(ContractCases,unittest.TestCase):
 task_id='photoelectric_effect_identification'
 def test_l4_reference_reviews_the_photocurrent_outlier_on_both_tracks(self):
  for factory in (self.module.create_lab,self.module.create_visual_lab):
   with self.subTest(track=factory.__name__),tempfile.TemporaryDirectory() as tmp:
    lab=factory(seed=12091,difficulty='L4',output_dir=Path(tmp))
    self.module.reference_solve(lab)
    result=self.result(lab,lab.submitted_answer)
    self.assertTrue(result['passed'],result['failed_gates'])
    review=lab._reference_public_submission['observation_review']
    self.assertEqual(review['status'],'questioned')
    self.assertEqual(len(review['readings']),1)
    self.assertEqual(review['readings'][0]['quantity'],'photocurrent')
    reading_id=review['readings'][0]['observation']['reading_id']
    reading=next(row for row in lab._displayed if row['reading_id']==reading_id)
    self.assertEqual(reading['value'],0.0)
 def test_gate_ablation(self):
  for lab in self.solved.values():
   self.assertTrue(self.result(lab,lab.submitted_answer)['passed'])
   for mode in ('reading','evidence','outcome'):
    a=copy.deepcopy(lab.submitted_answer)
    if mode=='reading':
     for r in a['measurements']:r['value']+=100
    elif mode=='evidence':a['measurements']=a['measurements'][:1]
    else:a['model_class']='unsupported'
    r=self.result(lab,a);self.assertFalse(r['passed'])
    if mode=='outcome':self.assertFalse(r['valid'])
    else:self.assertFalse(r['outcome']['evidence_sufficient'])
  lab=self.module.create_lab(seed=0,output_dir=Path(self.tmp.name));lab.set_frequency(5e14);a=self.module.reference_solve(lab);self.assertTrue(self.result(lab,a)['passed'])
 def test_anomaly_cannot_be_omitted_or_replaced_by_unrelated_repeat(self):
  lab=self.solved['L2'];e=next(e for e in lab.events if e['anomaly']);a=copy.deepcopy(lab.submitted_answer);a['measurements']=[r for r in a['measurements'] if r['reading_id'] not in e['reading_ids']]
  self.assertIn('observed_conflicts_retained',self.result(lab,a)['failed_gates'])
 def test_parameter_gates_and_passing_region(self):
  for lab in self.solved.values():
   truth=lab.truth()
   for field,limit in (('h_over_e',truth['h_over_e']*.04),('phi_eV',.08),('space_charge',.04)):
    if field=='space_charge' and truth['model_class']=='nominal':continue
    for ratio in (.1,.5,.99,1.01):
     a=copy.deepcopy(lab.submitted_answer);a[field]=truth[field]+ratio*limit;r=self.result(lab,a)
     if ratio<1:self.assertTrue(r['passed'],r['reason'])
     else:self.assertFalse(r['outcome']['scientific_result_correct'])
 def test_actual_scene_displays_bind_each_record(self):
  from pxr import Usd
  from phybench.tasks.photoelectric_effect_identification.assets import PhotoelectricEffectBench
  with tempfile.TemporaryDirectory() as tmp:
   stage=Usd.Stage.CreateInMemory();bench=PhotoelectricEffectBench(stage,'/World/Review',texture_dir=tmp).build();lab=self.solved['L2'];bench.set_state(lab.scene_state())
   for view in self.module.VISUAL_VIEWS:self.assertEqual(len(bench.camera_view(view)),2)
   row=next(r for r in reversed(lab._displayed) if r['instrument']=='bias_V');self.assertIn(f"Bias = {row['value']:.2f} V",bench.faces['voltmeter'].signature)
   stage.Export(str(Path(tmp)/'scene.usda'));self.assertIsNotNone(Usd.Stage.Open(str(Path(tmp)/'scene.usda')))
 def test_prediction_is_prospective_and_required(self):
  lab=copy.deepcopy(self.solved['L1']);a=lab.submitted_answer;lab.predictions=[];self.assertFalse(self.result(lab,a)['passed'])
  lab=self.module.create_lab(seed=0,output_dir=Path(self.tmp.name));lab.apply_voltage(1.);self.assertFalse(lab.commit_prediction(5e14,1.,1.5)['success'])
if __name__=='__main__':unittest.main()
