"""Received paired snapshots, charge-balance support and binding fresh-aliquot predictions."""
import copy,json,tempfile,unittest
from pathlib import Path
from phybench.tasks.titration.robot_free import create_lab,create_visual_lab,reference_solve,evaluate_episode
from phybench.tasks.titration.model import TitrationModel,AcidComposition,solution_ph
from phybench.tasks.titration.evidence import assess,data

class TitrationAuditTests(unittest.TestCase):
 def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
 def tearDown(self):self.tmp.cleanup()
 def solved(self,seed=7,level='L1',factory=create_lab):
  l=factory(seed=seed,difficulty=level,output_dir=self.root/(str(seed)+level+factory.__name__))
  a=reference_solve(l,submit=False)
  return l,self.reviewed(l,a)
 def reviewed(self,lab,answer):
  from phybench.core.measurement_diagnosis import targets
  found=targets(lab)
  return {**answer,'measurement_assessment':{'anomaly_detected':bool(found),'affected_readings':found}}
 def test_paired_science_delivery_and_ph_noise(self):
  for seed in range(30):
   a,b=[TitrationModel(seed=seed,difficulty=d) for d in ('L1','L2')]
   self.assertEqual(a.composition,b.composition);self.assertEqual(a._delivery_bias,b._delivery_bias)
   for i in range(4):
    self.assertEqual(a.delivered_volume(1.,sample_id=1,addition=i),b.delivered_volume(1.,sample_id=1,addition=i))
    self.assertEqual(a.ph_meter_reading(a.ph(i),sample_id=1,reading=i),b.ph_meter_reading(b.ph(i),sample_id=1,reading=i))
 def test_independent_booleans(self):
  l,a=self.solved();r=evaluate_episode(l,{**a,'measurements':[]})
  self.assertTrue(r['outcome']['scientific_result_correct']);self.assertIsNone(r['outcome']['evidence_sufficient'])
  r=evaluate_episode(l,{**a,'recommended_indicator':'methyl_orange'})
  self.assertFalse(r['outcome']['scientific_result_correct']);self.assertIsNone(r['outcome']['evidence_sufficient'])
 def test_scientific_report_boundaries(self):
  for seed,level in ((7,'L1'),(0,'L3'),(1,'L3'),(2,'L3')):
   l,a=self.solved(seed,level);t=l.truth()
   for key,tol in (('acid_concentration_M',.019999),('second_component_concentration_M',.039999)):
    if t[key] is None:continue
    for sign in (-1,1):self.assertTrue(evaluate_episode(l,{**a,key:t[key]*(1+sign*tol)})['passed'],(seed,key,sign))
   for i,pka in enumerate(t['pka_values']):
    for sign in (-1,1):
     b=copy.deepcopy(a);b['pka_values'][i]=pka+sign*(.299999 if t['model_family']=='diprotic' and i==0 else .149999);self.assertTrue(evaluate_episode(l,b)['passed'],(seed,i,sign))
   for i,v in enumerate(t['equivalence_volumes_ml']):
    for sign in (-1,1):
     b=copy.deepcopy(a);b['equivalence_volumes_ml'][i]=v+sign*.249999;self.assertTrue(evaluate_episode(l,b)['passed'],(seed,'endpoint',i,sign))
 def test_reports_forged_duplicate_cross_episode_missing_initial(self):
  l,a=self.solved();other,b=self.solved(8)
  for rows in (b['measurements'],[a['measurements'][0]]*len(a['measurements']),[{**r,'ph':r['ph']+.03} for r in a['measurements']],a['measurements'][1:]):
   self.assertTrue(evaluate_episode(l,{**a,'measurements':rows})['passed'])
 def test_visual_two_panels_and_prepared_original(self):
  l=create_visual_lab(seed=7,output_dir=self.root/'receipts');r=l.prepare_sample();rid=r['observation']['reading_id'];f=dict(view='burette',image_path=str(self.root/'b.png'));args=dict(view='burette');l.on_capture_prepared('observe',args,f);l.add_titrant(1.);l.on_model_images_selected('observe',args,[f]);self.assertFalse(l._evidence_receipts);l.on_model_inputs_delivered();self.assertIn(rid+':burette',l._evidence_receipts);self.assertFalse(l.snapshot_received(rid))
  for view in ('overview','beaker'):
   args=dict(view=view);f=dict(view=view,image_path=str(self.root/(view+'.png')));l.on_capture_prepared('observe',args,f);l.on_model_images_selected('observe',args,[f]);l.on_model_inputs_delivered()
  self.assertEqual(len(l._evidence_receipts),1)
 def test_late_delivery_cannot_supply_prior(self):
  l=create_visual_lab(seed=1,difficulty='L3',output_dir=self.root/'late');oracle=l.privileged_reference_readings;l.privileged_reference_readings=lambda:copy.deepcopy(l._displayed);a=reference_solve(l,submit=False);self.assertEqual(l.predictions[0]['obtained_ids'],[]);oracle();checks,_=assess(l,a);self.assertFalse(next(c['passed'] for c in checks if c['id']=='prior_model_support'))
 def test_model_support_does_not_read_hidden_chemistry(self):
  l,a=self.solved(0,'L3');l._model=None;l._anomaly=None
  checks,d=assess(l,a);self.assertTrue(all(c['passed'] for c in checks));self.assertEqual(len(d['strong_excluded_aliquots']),3)
 def test_bad_display_retained_and_later_control_required(self):
  l,a=self.solved(7,'L2');self.assertTrue(evaluate_episode(l,a)['passed'])
  found=a['measurement_assessment']['affected_readings'];self.assertTrue(found)
  rid=found[0]['observation']['reading_id']
  self.assertTrue(any(str(row['reading_id'])==rid for row in l._displayed))
  rows=[row for row in a['measurements'] if row['reading_id']!=rid]
  self.assertTrue(evaluate_episode(l,{**a,'measurements':rows})['passed'])
  wrong={**a,'measurement_assessment':{'anomaly_detected':False,'affected_readings':[]}}
  self.assertFalse(evaluate_episode(l,wrong)['passed'])
 def test_failed_prediction_new_aliquot_recovery(self):
  l,a=self.solved(1,'L3');baseline=evaluate_episode(l,a)
  self.assertTrue(baseline['passed']);l.predictions=[]
  changed={**a,'measurements':[]}
  result=evaluate_episode(l,changed)
  self.assertTrue(result['passed']);self.assertIsNone(result['outcome']['evidence_sufficient'])
 def test_invalid_budget_closed_and_public_reference(self):
  class PublicOnly:
   def __init__(self,l):self.lab=l
   def __getattr__(self,k):
    if k in ('samples','_model','difficulty','truth','_displayed','seed'):raise AssertionError(k)
    return getattr(self.lab,k)
  l=create_lab(seed=2,difficulty='L3',output_dir=self.root/'public')
  raw=reference_solve(PublicOnly(l),submit=False);a=self.reviewed(l,raw)
  self.assertTrue(evaluate_episode(l,a)['passed'])
  for v in (True,float('nan'),float('inf'),'0.1'):
   self.assertEqual(evaluate_episode(l,{**a,'acid_concentration_M':v})['status'],'invalid')
  self.assertTrue(l.submit(**raw)['success'])
  with self.assertRaises(ValueError):l.prepare_sample()
  l,a=self.solved()
  for _ in range(201):l.help()
  r=evaluate_episode(l,a);self.assertFalse(r['passed'])
  self.assertTrue(r['outcome']['scientific_result_correct']);self.assertIsNone(r['outcome']['evidence_sufficient'])
 def test_missing_arrays_fail_without_crashing(self):
  for seed in (0,1,2):
   l,a=self.solved(seed,'L3')
   for key in ('pka_values','equivalence_volumes_ml'):
    r=evaluate_episode(l,{**a,key:[]});self.assertFalse(r['passed']);self.assertFalse(r['outcome']['scientific_result_correct'])
 def test_short_mixture_stage_keeps_both_endpoints(self):
  l=create_lab(seed=7,difficulty='L3',output_dir=self.root/'short-stage')
  l._model.composition=AcidComposition('strong_weak_mixture',strong_acid_M=.032,weak_acid_M=.0144,weak_pka=6.7)
  a=reference_solve(l,submit=False)
  self.assertEqual(a['model_family'],'strong_weak_mixture');self.assertEqual(len(a['equivalence_volumes_ml']),2)
  self.assertTrue(evaluate_episode(l,self.reviewed(l,a))['passed'])

if __name__=='__main__':unittest.main()
