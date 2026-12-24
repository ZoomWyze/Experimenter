import copy,json,tempfile,unittest
from pathlib import Path
from phybench.tasks.powder_lattice_identification.robot_free import create_lab,create_visual_lab,reference_solve,evaluate_episode
from phybench.tasks.powder_lattice_identification.model import spectrum
class PowderAuditTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.tmp=tempfile.TemporaryDirectory();cls.fixtures={}
  for level in ('L1','L2','L3'):
   l=create_lab(seed=7,difficulty=level,output_dir=cls.tmp.name);reference_solve(l);cls.fixtures[level]=l
 @classmethod
 def tearDownClass(cls):cls.tmp.cleanup()
 def fixture(self,level='L1'):
  l=copy.deepcopy(self.fixtures[level]);return l,l.submitted_answer
 def test_independent_booleans(self):
  l,a=self.fixture();a['measurements']=[];r=evaluate_episode(l,a);self.assertTrue(r['outcome']['scientific_result_correct']);self.assertFalse(r['outcome']['evidence_sufficient'])
  l,a=self.fixture();l.lock['a_nm']=l.lock['c_nm']=l.truth()['a_nm']*1.005001;r=evaluate_episode(l,a);self.assertFalse(r['outcome']['scientific_result_correct']);self.assertTrue(r['outcome']['evidence_sufficient'],r['reason'])
 def test_scientific_report_boundaries(self):
  for level in ('L1','L3'):
   l,a=self.fixture(level);t=l.truth()
   for sign in (-1,1):
    for field in ('a_nm','c_nm','zero_deg'):
     ll=copy.deepcopy(l)
     if field=='zero_deg':ll.lock[field]=t[field]+sign*.02
     elif level=='L1':ll.lock['a_nm']=ll.lock['c_nm']=t['a_nm']*(1+sign*.005)
     else:ll.lock[field]=t[field]*(1+sign*.005)
     self.assertTrue(evaluate_episode(ll,a)['passed'],(level,field,sign))
 def test_science_pairing_local_fixed_anomaly(self):
  for seed in range(10):
   labs=[create_lab(seed=seed,difficulty=d,output_dir=self.tmp.name) for d in ('L1','L2')];self.assertEqual(labs[0].truth(),labs[1].truth());self.assertEqual(labs[0].public_setup(),labs[1].public_setup())
   for lab in labs:lab.set_scan(18,48,'fine');lab.acquire()
   self.assertAlmostEqual(labs[1]._displayed[0]['value']-labs[0]._displayed[0]['value'],.24)
   old=copy.deepcopy(labs[1]._displayed);labs[1].read_instruments();self.assertEqual(old,labs[1]._displayed)
   for lab in labs:lab.acquire()
   self.assertEqual([r['value'] for r in labs[0]._displayed[len(labs[0].events[0]['ids']):]],[r['value'] for r in labs[1]._displayed[len(labs[1].events[0]['ids']):]])
 def test_no_hypothesis_and_no_weights(self):
  l,a=self.fixture('L3');self.assertFalse(l._hypotheses);r=evaluate_episode(l,a);self.assertTrue(r['passed']);self.assertEqual(r['score_weights'],{});self.assertEqual(r['score_components'],{})
 def test_cross_episode_forged_duplicate_partial(self):
  l,a=self.fixture();other=create_lab(seed=7,output_dir=self.tmp.name);reference_solve(other);self.assertFalse(evaluate_episode(other,a)['passed'])
  for mode in ('duplicate','forged','partial'):
   b=copy.deepcopy(a)
   if mode=='duplicate':b['measurements']=b['measurements'][:1]*len(b['measurements'])
   elif mode=='partial':b['measurements']=b['measurements'][1:]
   else:
    for r in b['measurements']:r['reading_id']='forged'
   self.assertFalse(evaluate_episode(l,b)['outcome']['evidence_sufficient'])
 def test_truth_independence_and_wrong_lattice_rejected(self):
  from phybench.tasks.powder_lattice_identification.evidence import assess
  l,a=self.fixture();l.truth=lambda:(_ for _ in ()).throw(AssertionError('truth'));l.lock['a_nm']=l.lock['c_nm']=.45
  checks,_=assess(l,a);self.assertFalse(next(c['passed'] for c in checks if c['id']=='shared_lattice_supported'))
 def test_original_and_two_later_controls(self):
  l,a=self.fixture('L2');first=l.events[1];ids=set(first['ids']);a['measurements']=[r for r in a['measurements'] if r['reading_id'] not in ids];self.assertIn('observed_conflicts_retained',evaluate_episode(l,a)['failed_gates'])
  l,a=self.fixture('L2');ids=set(l.events[3]['ids']);a['measurements']=[r for r in a['measurements'] if r['reading_id'] not in ids];self.assertFalse(evaluate_episode(l,a)['passed'])
 def test_wrong_family_and_single_window(self):
  l,a=self.fixture('L3');l.lock['centering']='P';self.assertFalse(evaluate_episode(l,a)['passed'])
  l,a=self.fixture('L3');l.lock['symmetry']='cubic';l.lock['c_nm']=l.lock['a_nm'];r=evaluate_episode(l,a);self.assertFalse(r['outcome']['scientific_result_correct']);self.assertFalse(r['outcome']['evidence_sufficient'])
  l,a=self.fixture('L3');ids={i for e in l.events if e['sample']=='unknown' and e['start']!=18 for i in e['ids']};a['measurements']=[r for r in a['measurements'] if r['reading_id'] not in ids];self.assertIn('indexing_design',evaluate_episode(l,a)['failed_gates'])
 def test_frozen_basis_later_images_cannot_fill(self):
  l,a=self.fixture();l.predictions[0]['obtained_ids']=[];self.assertIn('prospective_peaks',evaluate_episode(l,a)['failed_gates'])
 def test_visual_selection_delivery_delay_and_oracle(self):
  l=create_visual_lab(seed=7,output_dir=self.tmp.name);r=l.acquire();self.assertTrue(all('value' not in row for row in r['observation']['readings']));ids=set(l.events[-1]['ids']);frame=dict(view='peak_readings',image_path=str(Path(self.tmp.name)/'a.png'));l.on_capture_prepared('acquire',{},frame);l.set_scan(48,78,'fine');l.acquire();l.on_model_images_selected('acquire',{},[frame]);self.assertFalse(l._evidence_receipts);l.on_model_inputs_delivered();self.assertEqual(l._evidence_receipts,ids)
  for view,selected in [('diffractogram',True),('goniometer',True),('overview',True),('peak_readings',False)]:
   ll=create_visual_lab(seed=7,output_dir=self.tmp.name);ll.acquire();f=dict(view=view,image_path=str(Path(self.tmp.name)/'b.png'));ll.on_capture_prepared('acquire',{},f);ll.on_model_images_selected('acquire',{},[f] if selected else []);ll.on_model_inputs_delivered();self.assertFalse(ll._evidence_receipts)
  self.assertFalse(l.read_instruments()['success'])
  with self.assertRaises(ValueError):l.reference_readings()
  l.privileged_reference_readings();self.assertTrue(l._display_oracle)
 def test_invalid_json_units_and_closed_submission(self):
  l,a=self.fixture()
  for value in (True,'0.4',None,float('inf'),float('nan')):
   ll=copy.deepcopy(l);ll.lock['a_nm']=value;r=evaluate_episode(ll,a);self.assertFalse(r['valid']);json.dumps(r,allow_nan=False)
  for field,value in [('unit','nm'),('reading_id',0),('value',False)]:
   b=copy.deepcopy(a);b['measurements'][0][field]=value;self.assertFalse(evaluate_episode(l,b)['valid'])
  with self.assertRaises(ValueError):l.acquire()
 def test_budget_allowance_and_atomic_invalid_scan(self):
  l,a=self.fixture();l._transcript.extend(dict(type='tool_call',name='help',sequence=1000+i,arguments={}) for i in range(201));r=evaluate_episode(l,a);self.assertFalse(r['passed']);self.assertTrue(r['outcome']['scientific_result_correct']);self.assertTrue(r['outcome']['evidence_sufficient'])
  l=create_lab(seed=7,output_dir=self.tmp.name);old=l.scene_state();self.assertFalse(l.set_scan(48,18,'fine')['success']);self.assertEqual(old,l.scene_state())
  for _ in range(16):self.assertTrue(l.acquire()['success'])
  self.assertFalse(l.acquire()['success']);self.assertEqual(len(l.events),16)
 def test_failed_prediction_can_recover_in_new_band(self):
  l=create_lab(seed=7,output_dir=self.tmp.name);original=l.commit_prediction
  def wrong(**kw):return original(**dict(kw,predictions=[v+.2 for v in kw['predictions']]))
  l.commit_prediction=wrong;a=reference_solve(l,submit=False);self.assertFalse(evaluate_episode(l,a)['passed']);l.commit_prediction=original
  claim={k:l.lock[k] for k in ('a_nm','c_nm','zero_deg','centering','symmetry')};pred=spectrum(claim['a_nm'],claim['c_nm'],claim['centering'],.13,48,78,.06,claim['zero_deg'])[:2].tolist();l.commit_prediction(**claim,predictions=pred,start_deg=48.,stop_deg=78.);l.set_scan(48,78,'fine');r=l.acquire();a['measurements'] += [{k:row[k] for k in ('reading_id','instrument','value','unit')} for row in r['observation']['readings']];l.submit(**a);r=evaluate_episode(l,a);self.assertTrue(r['passed'],r['reason']);self.assertEqual([x['passed'] for x in r['diagnostics']['prediction_attempts']],[False,True])
  ids=set(l.events[l.predictions[0]['event_count']]['ids']);a['measurements']=[r for r in a['measurements'] if r['reading_id'] not in ids];self.assertIn('validation_records_retained',evaluate_episode(l,a)['failed_gates'])
if __name__=='__main__':unittest.main()
