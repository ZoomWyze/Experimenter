import copy,json,tempfile,unittest
from pathlib import Path
from phybench.tasks.photoelectric_effect_identification.robot_free import create_lab,create_visual_lab,reference_solve,evaluate_episode
class PhotoAuditTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.tmp=tempfile.TemporaryDirectory();cls.fixtures={}
  for level in ('L1','L2','L3'):
   lab=create_lab(seed=7,difficulty=level,output_dir=cls.tmp.name);reference_solve(lab);cls.fixtures[level]=lab
 @classmethod
 def tearDownClass(cls):cls.tmp.cleanup()
 def fixture(self,level='L1'):
  l=copy.deepcopy(self.fixtures[level]);return l,l.submitted_answer
 def test_independent_booleans(self):
  l,a=self.fixture();a['measurements']=[];r=evaluate_episode(l,a);self.assertTrue(r['outcome']['scientific_result_correct']);self.assertFalse(r['outcome']['evidence_sufficient'])
  l,a=self.fixture();a['h_over_e']=l.truth()['h_over_e']*1.040001;r=evaluate_episode(l,a);self.assertFalse(r['outcome']['scientific_result_correct']);self.assertTrue(r['outcome']['evidence_sufficient'],r['reason'])
 def test_report_scientific_boundaries(self):
  for level in ('L1','L3'):
   l,a=self.fixture(level);truth=l.truth()
   for sign in (-1,1):
    for field,delta in [('h_over_e',.04*truth['h_over_e']),('phi_eV',.08)]+([('space_charge',.04)] if level=='L3' else []):
     b=copy.deepcopy(a);b[field]=truth[field]+sign*delta;self.assertTrue(evaluate_episode(l,b)['passed'],(level,field,sign))
 def test_no_hypothesis_and_no_weights(self):
  l,a=self.fixture('L3');self.assertFalse(l._hypotheses);r=evaluate_episode(l,a);self.assertTrue(r['passed']);self.assertEqual(r['score_weights'],{});self.assertEqual(r['score_components'],{})
 def test_pairing_immutable_anomaly_and_public_setup(self):
  for seed in range(10):
   labs=[create_lab(seed=seed,difficulty=d,output_dir=self.tmp.name) for d in ('L1','L2')];self.assertEqual(labs[0].truth(),labs[1].truth());self.assertEqual(labs[0].public_setup(),labs[1].public_setup())
   m=labs[0]._model;v=round(m.stopping_potential(5e14)-.05,2)
   for lab in labs:lab.apply_voltage(v)
   self.assertGreater(labs[0]._displayed[-1]['value'],0);self.assertEqual(labs[1]._displayed[-1]['value'],0)
   before=copy.deepcopy(labs[1]._displayed);labs[1].read_instruments();self.assertEqual(before,labs[1]._displayed)
   for lab in labs:lab.apply_voltage(v)
   self.assertEqual([r['value'] for r in labs[0]._displayed[-4:]],[r['value'] for r in labs[1]._displayed[-4:]])
 def test_cross_episode_duplicate_forged_partial(self):
  l,a=self.fixture();other=create_lab(seed=7,output_dir=self.tmp.name);reference_solve(other);self.assertFalse(evaluate_episode(other,a)['passed'])
  for mode in ('duplicate','forged','partial'):
   b=copy.deepcopy(a)
   if mode=='duplicate':b['measurements']=b['measurements'][:1]*len(b['measurements'])
   elif mode=='partial':b['measurements']=b['measurements'][1:]
   else:
    for r in b['measurements']:r['reading_id']='forged'
   self.assertFalse(evaluate_episode(l,b)['outcome']['evidence_sufficient'])
 def test_evidence_does_not_read_truth_and_rejects_wrong_claim(self):
  from phybench.tasks.photoelectric_effect_identification.evidence import assess
  l,a=self.fixture();a['phi_eV']+=.4;l.truth=lambda:(_ for _ in ()).throw(AssertionError('truth'))
  checks,_=assess(l,a);self.assertFalse(next(c['passed'] for c in checks if c['id']=='shared_model_supported'))
 def test_invalid_types_units_and_required_c(self):
  l,a=self.fixture()
  for value in (None,False,'4e-15',float('inf'),float('nan')):
   b=copy.deepcopy(a);b['h_over_e']=value;r=evaluate_episode(l,b);self.assertFalse(r['valid']);json.dumps(r,allow_nan=False)
  for field,value in [('instrument',[]),('unit','A'),('reading_id',0),('value',True)]:
   b=copy.deepcopy(a);b['measurements'][0][field]=value;self.assertFalse(evaluate_episode(l,b)['valid'])
  a.pop('space_charge');self.assertFalse(evaluate_episode(l,a)['valid'])
 def test_original_anomaly_and_two_later_controls_required(self):
  l,a=self.fixture('L2');bad=next(e for e in l.events if e['anomaly']);ids=set(bad['reading_ids']);a['measurements']=[r for r in a['measurements'] if r['reading_id'] not in ids];self.assertIn('observed_conflicts_retained',evaluate_episode(l,a)['failed_gates'])
  l,a=self.fixture('L2');bad=next(e for e in l.events if e['anomaly']);later=[e for e in l.events if not e['anomaly'] and (e['frequency_Hz'],e['intensity'],e['voltage_V'])==(bad['frequency_Hz'],bad['intensity'],bad['voltage_V'])];ids={i for e in later[1:] for i in e['reading_ids']};a['measurements']=[r for r in a['measurements'] if r['reading_id'] not in ids];self.assertFalse(evaluate_episode(l,a)['passed'])
 def test_l3_needs_two_separate_frequency_contrasts(self):
  l,a=self.fixture('L3');a['model_class']='nominal';a['space_charge']=0;r=evaluate_episode(l,a);self.assertFalse(r['outcome']['scientific_result_correct']);self.assertIn('shared_model_supported',r['failed_gates'])
  l,a=self.fixture('L3');ids={i for e in l.events if e['frequency_Hz']!=5e14 and e['intensity']==.25 for i in e['reading_ids']};a['measurements']=[r for r in a['measurements'] if r['reading_id'] not in ids];self.assertIn('model_evidence',evaluate_episode(l,a)['failed_gates'])
 def test_later_delivery_cannot_fill_basis(self):
  l,a=self.fixture()
  for p in l.predictions:p['obtained_ids']=[]
  self.assertIn('prior_model_support',evaluate_episode(l,a)['failed_gates'])
 def test_visual_split_receipts_selected_delivery_and_delay(self):
  l=create_visual_lab(seed=7,output_dir=self.tmp.name);l.apply_voltage(1.5);ids={r['instrument']:r['reading_id'] for r in l._displayed};frame=dict(view='light_source',image_path=str(Path(self.tmp.name)/'light.png'))
  l.on_capture_prepared('apply_voltage',{},frame);l.apply_voltage(2.);l.on_model_images_selected('apply_voltage',{},[frame]);self.assertFalse(l._evidence_receipts);l.on_model_inputs_delivered();self.assertEqual(l._evidence_receipts,{ids['frequency_Hz'],ids['intensity']})
  for view,selected in [('overview',True),('ammeter',False)]:
   x=create_visual_lab(seed=7,output_dir=self.tmp.name);x.apply_voltage(1.);f=dict(view=view,image_path=str(Path(self.tmp.name)/'img.png'));x.on_capture_prepared('apply_voltage',{},f);x.on_model_images_selected('apply_voltage',{},[f] if selected else []);x.on_model_inputs_delivered();self.assertFalse(x._evidence_receipts)
  for view,instrument in [('voltmeter','bias_V'),('ammeter','photocurrent')]:
   x=create_visual_lab(seed=7,output_dir=self.tmp.name);x.apply_voltage(1.);f=dict(view=view,image_path=str(Path(self.tmp.name)/'img.png'));x.on_capture_prepared('apply_voltage',{},f);x.on_model_images_selected('apply_voltage',{},[f]);x.on_model_inputs_delivered();self.assertEqual(x._evidence_receipts,{r['reading_id'] for r in x._displayed if r['instrument']==instrument})
 def test_visual_numeric_bypass_and_explicit_oracle(self):
  l=create_visual_lab(seed=7,output_dir=self.tmp.name);r=l.apply_voltage(1.);self.assertTrue(all('value' not in row for row in r['observation']['readings']));self.assertFalse(l.read_instruments()['success'])
  with self.assertRaises(ValueError):l.reference_readings()
  l.privileged_reference_readings();self.assertTrue(l._display_oracle);self.assertEqual(len(l._evidence_receipts),4)
 def test_budget_freeze_and_atomic_controls(self):
  l,a=self.fixture();l._transcript.extend(dict(type='tool_call',name='help',sequence=1000+i,arguments={}) for i in range(201));r=evaluate_episode(l,a);self.assertFalse(r['passed']);self.assertTrue(r['outcome']['scientific_result_correct']);self.assertTrue(r['outcome']['evidence_sufficient'])
  with self.assertRaises(ValueError):l.apply_voltage(1.)
  l=create_lab(seed=7,output_dir=self.tmp.name);before=l.scene_state()
  for value in (True,-1,float('inf'),float('nan')):self.assertFalse(l.apply_voltage(value)['success'])
  self.assertEqual(before,l.scene_state())
  for _ in range(97):l.help()
  self.assertFalse(l.apply_voltage(1.)['success']);self.assertFalse(l.events)
 def test_failed_prediction_recovers_and_keeps_old_validation(self):
  l=create_lab(seed=7,output_dir=self.tmp.name);original=l.commit_prediction;l.commit_prediction=lambda **kw:original(**dict(kw,stopping_V=kw['stopping_V']+.2));a=reference_solve(l,submit=False);self.assertFalse(evaluate_episode(l,a)['passed']);l.commit_prediction=original
  f=7.25e14;I=.25;v=a['h_over_e']*f-a['phi_eV'];l.commit_prediction(f,I,v);l.set_frequency(f);l.set_intensity(I)
  for bias in (round(v-.02,2),round(v+.02,2)):
   r=l.apply_voltage(bias);a['measurements'] += [{k:row[k] for k in ('reading_id','instrument','value','unit')} for row in r['observation']['readings']]
  l.submit(**a);r=evaluate_episode(l,a);self.assertTrue(r['passed'],r['reason']);self.assertEqual([x['passed'] for x in r['diagnostics']['prediction_attempts']],[False,False,True])
  ids={i for e in l.events if e['frequency_Hz']==6.5e14 for i in e['reading_ids']};a['measurements']=[r for r in a['measurements'] if r['reading_id'] not in ids];self.assertIn('validation_records_retained',evaluate_episode(l,a)['failed_gates'])
if __name__=='__main__':unittest.main()
