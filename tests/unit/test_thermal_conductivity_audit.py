"""Final-result, design and display checks for steady thermal profiles."""
import copy,tempfile,unittest
from pathlib import Path
from phybench.tasks.thermal_conductivity_identification.robot_free import create_lab,create_visual_lab,reference_solve,evaluate_episode
from phybench.tasks.thermal_conductivity_identification.evidence import data
from phybench.tasks.thermal_conductivity_identification.inference import resolve,baseline_exclusion,witness
from phybench.tasks.thermal_conductivity_identification.model import profile
class ThermalAuditTests(unittest.TestCase):
 def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
 def tearDown(self):self.tmp.cleanup()
 def solved(self,level='L1',seed=7):
  l=create_lab(seed=seed,difficulty=level,output_dir=self.root/(level+str(seed)));a=reference_solve(l,submit=False);return l,a
 def test_independent_booleans_and_wrong_model(self):
  l,a=self.solved();r=evaluate_episode(l,{**a,'measurements':[]});self.assertTrue(r['outcome']['scientific_result_correct']);self.assertTrue(r['passed']);self.assertIsNone(r['outcome']['evidence_sufficient'])
  r=evaluate_episode(l,{**a,'kappa':l.truth()['kappa']*1.050001});self.assertFalse(r['outcome']['scientific_result_correct']);self.assertFalse(r['passed']);self.assertIsNone(r['outcome']['evidence_sufficient'])
  r=evaluate_episode(l,{**a,'measurements':{'arbitrary':'diagnostic'},'reasoning':None});self.assertTrue(r['outcome']['scientific_result_correct']);self.assertTrue(r['passed'])
 def test_conditional_scientific_parameters_are_required_and_schema_declares_them(self):
  from phybench.tasks.thermal_conductivity_identification.spec import TASK
  from phybench.studio.catalog import get_task_config
  submit=next(t for t in get_task_config(TASK.id).tools if t['name']=='submit')['parameters']
  self.assertEqual(len(submit['anyOf']),3)
  for level,required in (('L1',('kappa',)),('L3',('kappa_1','kappa_2'))):
   lab,a=self.solved(level,seed=8 if level=='L3' else 7)
   expected=lab.truth()['model_class']
   self.assertTrue(set(required)<=set(a))
   for field in required:
    bad=dict(a);bad.pop(field)
    self.assertFalse(evaluate_episode(lab,bad)['valid'],(expected,field))
  lab,a=self.solved('L3',seed=7)
  for field in ('kappa','alpha'):
   bad=dict(a);bad.pop(field)
   self.assertFalse(evaluate_episode(lab,bad)['valid'],field)
 def test_huge_integer_is_invalid_without_overflowing(self):
  lab,a=self.solved('L1')
  self.assertEqual(evaluate_episode(lab,{**a,'kappa':10**400})['status'],'invalid')
 def test_scientific_report_boundaries(self):
  for seed,level in ((7,'L1'),(7,'L3'),(8,'L3')):
   l,a=self.solved(level,seed);t=l.truth()
   for key in ('kappa','kappa_1','kappa_2','alpha'):
    if key not in t or (key=='alpha' and level=='L1'):continue
    for sign in (-1,1):
     value=t[key]+sign*(.001999 if key=='alpha' else t[key]*.049999)
     self.assertTrue(evaluate_episode(l,{**a,key:value})['passed'],(seed,key,sign))
 def test_forged_duplicate_cross_episode_partial_missing_controls(self):
  l,a=self.solved('L2');other,b=self.solved(seed=8)
  for mutation in ('foreign','duplicate','partial','anomaly','control','validation'):
   rows=copy.deepcopy(a['measurements'])
   if mutation=='foreign':rows=b['measurements']
   if mutation=='duplicate':rows=[rows[0]]*len(rows)
   if mutation=='partial':rows=rows[1:]
   if mutation=='anomaly':rows=[r for r in rows if r['reading_id'] not in next(e for e in l.events if e['anomaly'])['reading_ids']]
   if mutation=='control':rows=[r for r in rows if r['reading_id'] not in l.events[3]['reading_ids']]
   if mutation=='validation':rows=[r for r in rows if r['reading_id'] not in l.events[-1]['reading_ids']]
   result=evaluate_episode(l,{**a,'measurements':rows})
   self.assertTrue(result['outcome']['scientific_result_correct'],mutation)
   self.assertTrue(result['passed'],mutation)
   self.assertIsNone(result['outcome']['evidence_sufficient'])
 def test_two_normal_controls_and_no_hidden_state(self):
  l,a=self.solved('L2');self.assertEqual(sum(e['anomaly'] for e in l.events),1)
  self.assertTrue(evaluate_episode(l,a)['passed'])
 def test_two_powers_exclude_uniform_independently(self):
  for seed in (7,8):
   l,a=self.solved('L3',seed);events=resolve(data(l,{r['reading_id'] for r in l._displayed}))[0];self.assertTrue(baseline_exclusion(events,a['model_class'])[0]);self.assertFalse(baseline_exclusion(events[:1],a['model_class'])[0]);self.assertTrue(all(witness([e],'uniform') is None for e in events))
 def test_visual_per_panel_receipts_and_original_binding(self):
  l=create_visual_lab(seed=7,output_dir=self.root/'receipt');l.set_power(5);l.wait_steady();old=l.events[-1]['reading_ids'];args=dict(view='temperature_values');f=dict(view='temperature_values',image_path=str(self.root/'a.png'));l.on_capture_prepared('observe',args,f);l.set_power(15);l.wait_steady();l.on_model_images_selected('observe',args,[f]);self.assertFalse(l._evidence_receipts);l.on_model_inputs_delivered();self.assertEqual(l._evidence_receipts,set(old[1:4]))
  for view,count in (('temperature_values_2',2),('power_meter',1),('heater',0),('thermocouple_array',0),('overview',0)):
   before=len(l._evidence_receipts);args=dict(view=view);f=dict(view=view,image_path=str(self.root/(view+'.png')));l.on_capture_prepared('observe',args,f);l.on_model_images_selected('observe',args,[f]);l.on_model_inputs_delivered();self.assertEqual(len(l._evidence_receipts)-before,count)
  with self.assertRaises(ValueError):l.reference_readings()
 def test_prediction_notes_never_change_correct_science(self):
  l=create_visual_lab(seed=7,output_dir=self.root/'late');a=reference_solve(l,submit=False)
  self.assertTrue(evaluate_episode(l,a)['passed'])
  l.predictions=[];self.assertTrue(evaluate_episode(l,a)['passed'])
 def test_failed_prediction_recovery_and_old_validation_kept(self):
  l=create_lab(seed=7,output_dir=self.root/'recover');original=l.commit_prediction;l.commit_prediction=lambda power_W,temperatures_C:original(power_W,[20.]*5);a=reference_solve(l,submit=False);l.commit_prediction=original;self.assertTrue(evaluate_episode(l,a)['passed']);l.commit_prediction(12.,profile(12.,a['model_class'],kappa=a['kappa']));l.set_power(12.);l.wait_steady();self.assertTrue(evaluate_episode(l,a)['passed']);a['measurements']=[];self.assertTrue(evaluate_episode(l,a)['passed'])
 def test_nonfinite_budget_closed(self):
  l,a=self.solved()
  for value in (True,float('nan'),float('inf')):self.assertEqual(evaluate_episode(l,{**a,'kappa':value})['status'],'invalid')
  self.assertTrue(l.submit(**a)['success'])
  with self.assertRaises(ValueError):l.wait_steady()
  l,a=self.solved(seed=8)
  for _ in range(201):l.help()
  r=evaluate_episode(l,a);self.assertFalse(r['passed']);self.assertTrue(r['outcome']['scientific_result_correct']);self.assertIsNone(r['outcome']['evidence_sufficient'])
if __name__=='__main__':unittest.main()
