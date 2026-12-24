"""Restriction-map four-level science, final-result and display regressions."""
import copy,tempfile,unittest
from pathlib import Path
from phybench.tasks.restriction_map_identification.robot_free import create_lab,create_visual_lab,reference_solve,evaluate_episode
from phybench.tasks.restriction_map_identification.evidence import data,assess
from phybench.tasks.restriction_map_identification.inference import resolve,map_error,infer
from phybench.tasks.restriction_map_identification.model import circular_digest,redigest,resolved_groups

class RestrictionAuditTests(unittest.TestCase):
 def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
 def tearDown(self):self.tmp.cleanup()
 def solved(self,level='L1',visual=False,seed=7):
  l=(create_visual_lab if visual else create_lab)(seed=seed,difficulty=level,output_dir=self.root/(level+str(visual)+str(seed)));a=reference_solve(l,submit=False);return l,a
 def test_optional_diagnostics_and_wrong_final_map(self):
  l,a=self.solved();self.assertTrue(evaluate_episode(l,a)['passed'])
  no={**a,'measurements':[]};r=evaluate_episode(l,no);self.assertTrue(r['outcome']['scientific_result_correct']);self.assertIsNone(r['outcome']['evidence_sufficient'])
  scale=1.010001;b=copy.deepcopy(a);b['total_length_bp']*=scale
  for key in ('sites_a_bp','sites_b_bp'):b[key]=[x*scale for x in b[key]]
  r=evaluate_episode(l,b);self.assertFalse(r['outcome']['scientific_result_correct']);self.assertIsNone(r['outcome']['evidence_sufficient'])
  b=copy.deepcopy(a);b['sites_b_bp'][0]+=2*a['total_length_bp']/96;r=evaluate_episode(l,b);self.assertFalse(r['outcome']['scientific_result_correct']);self.assertIsNone(r['outcome']['evidence_sufficient'])
 def test_rotation_reflection_and_report_boundaries(self):
  for level in ('L1','L2','L3','L4'):
   l,a=self.solved(level)
   for length_factor in (.990001,1.009999):
    b=copy.deepcopy(a);L=a['total_length_bp'];b['total_length_bp']=L*length_factor
    for k in ('sites_a_bp','sites_b_bp'):b[k]=[x*length_factor for x in b[k]]
    self.assertTrue(evaluate_episode(l,b)['passed'],(level,length_factor))
   for sign in (-1,1):
    b=copy.deepcopy(a);L=a['total_length_bp'];unit=L/96
    for k in ('sites_a_bp','sites_b_bp'):b[k]=[(sign*x+L*.98321+(-1 if j%2 else 1)*.4499*unit)%L for j,x in enumerate(b[k])]
    self.assertTrue(evaluate_episode(l,b)['passed'],(level,sign))
 def test_forged_duplicate_cross_episode_and_partial_reports_do_not_gate(self):
  l,a=self.solved();other,b=self.solved(seed=8)
  for changed in ('foreign','duplicate','partial','first','parent','validation'):
   rows=copy.deepcopy(a['measurements'])
   if changed=='foreign':rows=b['measurements']
   if changed=='duplicate':rows=[rows[0]]*len(rows)
   if changed=='partial':rows=rows[1:]
   if changed=='first':rows=[r for r in rows if r['reading_id'] not in l.events[1]['reading_ids']]
   if changed=='parent':rows=[r for r in rows if r['reading_id'] not in l.events[2]['reading_ids']]
   if changed=='validation':rows=[r for r in rows if r['reading_id'] not in l.events[-1]['reading_ids']]
   self.assertTrue(evaluate_episode(l,{**a,'measurements':rows})['passed'],changed)
 def test_repeated_images_resolve_anomaly_in_any_position(self):
  from phybench.tasks.restriction_map_identification.baseline import LADDER_BP
  from phybench.core.sparse_observation import sparse_fault
  for seed in range(12):
   for level in ('L2','L4'):
    l=create_lab(seed=seed,difficulty=level,output_dir=self.root/(level+str(seed)))
    t=l.take_aliquot()['observation']['tube'];l.add_enzyme(t,'A');l.incubate(t)
    lane=l.load_lane(t)['observation']['lane'];l.run_gel(lane)
    for _ in range(3):l.image_lane(lane)
    events=data(l,{r['reading_id'] for r in l._displayed});normal,conflicts,excluded,ok=resolve(events)
    self.assertTrue(ok);self.assertEqual(len(excluded),1)
    self.assertEqual([e['anomaly'] for e in l.events],[sparse_fault(seed,l.task_id,i) for i in range(3)])
    self.assertEqual(len(normal),2)

 def test_visual_receipts_bind_original_selected_delivered_table(self):
  l=create_visual_lab(seed=7,output_dir=self.root/'receipt');lane=l.load_lane('ladder')['observation']['lane'];l.run_gel(lane);l.image_lane(lane);old=set(l.events[-1]['reading_ids']);args=dict(view='band_table');frame=dict(view='band_table',image_path=str(self.root/'a.png'))
  l.on_capture_prepared('observe',args,frame);l.image_lane(lane);new=set(l.events[-1]['reading_ids']);l.on_model_images_selected('observe',args,[frame]);self.assertFalse(l._evidence_receipts);l.on_model_inputs_delivered();self.assertEqual(l._evidence_receipts,old);self.assertFalse(new&l._evidence_receipts)
  for view in ('gel','overview','instruments'):
   f=dict(view=view,image_path=str(self.root/(view+'.png')));l.on_capture_prepared('observe',{'view':view},f);l.on_model_images_selected('observe',{'view':view},[f]);l.on_model_inputs_delivered();self.assertEqual(l._evidence_receipts,old)
  l.on_capture_prepared('observe',args,frame);l.on_model_images_selected('observe',args,[frame]);l.on_model_images_discarded();l.on_model_inputs_delivered();self.assertEqual(l._evidence_receipts,old)
  with self.assertRaises(ValueError):l.reference_readings()
 def test_correct_answer_without_receipts_or_prior_prediction_passes(self):
  from tools.evaluation.audit_identification_result_only import truth_answer
  for level in ('L1','L2','L3','L4'):
   l=create_visual_lab(seed=2,difficulty=level,output_dir=self.root/level)
   a=truth_answer(l);a.update(measurements={'wrong':'foreign'},reasoning=False)
   l.predictions=[{'obtained_ids':[],'lengths':['wrong']}]
   r=evaluate_episode(l,a);self.assertTrue(r['passed']);self.assertIsNone(r['outcome']['evidence_sufficient'])
   self.assertEqual(r['failed_gates'],[]);self.assertEqual(l._displayed,[])

 def test_complete_digests_alone_do_not_resolve_map(self):
  l,a=self.solved('L3');events=data(l,{r['reading_id'] for r in l._displayed});normal=resolve(events)[0];base=[e for e in normal if e['recipe']['kind'] in ('base','ladder')];self.assertGreater(infer(base)['compatible_classes'],1);self.assertEqual(infer(normal)['compatible_classes'],1)
 def test_wrong_optional_prediction_does_not_constrain_scientific_operations(self):
  from tools.evaluation.audit_identification_result_only import truth_answer
  l=create_lab(seed=2,difficulty='L4',output_dir=self.root/'prediction')
  # Optional notes may refer to a different tube, but loading another valid
  # sample and a direct final answer remain scientifically valid.
  t=l.take_aliquot()['observation']['tube'];l.add_enzyme(t,'A');l.incubate(t)
  l.predictions=[dict(tube=t,recipe={'wrong':True})]
  u=l.take_aliquot()['observation']['tube'];l.add_enzyme(u,'B');l.incubate(u)
  self.assertTrue(l.load_lane(u)['success']);self.assertTrue(l.load_lane(t)['success'])
  a=truth_answer(l);self.assertTrue(evaluate_episode(l,a)['passed'])

 def test_nearby_resolved_band_center_is_not_ambiguous(self):
  from phybench.tasks.restriction_map_identification.inference import select_group
  from phybench.tasks.restriction_map_identification.model import canonical
  l=create_lab(seed=7,output_dir=self.root/'adjacent');l._model.a=(0,37,75);l._model.b=(10,50,80);l._model.scale_bp=100.;l._model.offset_mm=85.;l._model.slope_mm=18.
  t=l.take_aliquot()['observation']['tube'];l.add_enzyme(t,'A');l.incubate(t);lane=l.load_lane(t)['observation']['lane'];l.run_gel(lane);l.image_lane(lane)
  self.assertTrue(l.select_band(lane,56.8)['success']);t=l.recover_band()['observation']['tube'];events=data(l,{r['reading_id'] for r in l._displayed});selection=l.tubes[t]['recipe']['selection']
  fs=select_group(selection,{e['event_id']:e for e in events},canonical(96,l._model.a,l._model.b),18.,{});self.assertEqual([f.length for f in fs],[37])
 def test_invalid_numbers_budget_and_closed(self):
  l,a=self.solved()
  for field,value in (('total_length_bp',float('nan')),('total_length_bp',True),('total_length_bp',10**400),('sites_a_bp',[0,float('inf'),1000]),('sites_a_bp',[0,0,1000])):
   r=evaluate_episode(l,{**a,field:value});self.assertEqual(r['status'],'invalid')
  from tools.evaluation.audit_identification_result_only import submit_native_answer
  self.assertTrue(submit_native_answer(l,a)['success'])
  with self.assertRaises(ValueError):l.take_aliquot()
  l,a=self.solved(seed=8)
  for _ in range(105):l.help()
  r=evaluate_episode(l,a);self.assertTrue(r['outcome']['scientific_result_correct']);self.assertIsNone(r['outcome']['evidence_sufficient']);self.assertFalse(r['passed'])

if __name__=='__main__':unittest.main()
