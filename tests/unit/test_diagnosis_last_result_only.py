"""Result-only acceptance, four-condition pairing and instrument boundaries."""
from tests.unit.current_contract_fixtures import evaluate_fixture
import copy,json,tempfile,unittest
from pathlib import Path
from phybench.tasks import get_task
from phybench.tasks.fruit_amino_acid_diagnosis import robot_free as api
from phybench.tasks.fruit_amino_acid_diagnosis.evaluator import rational_error
from phybench.robot_free.isolation import public_tools
from phybench.studio.catalog import get_task_config,system_instructions_for
TASK='fruit_amino_acid_diagnosis'
def make_product(lab,ph=2.,method='ultrasound',column_type='high_capacity',mass=1.):
 raw=lab.take_sample('fruit',mass)['observation']['sample_id'];ex=lab.extract_sample(raw,method)['observation']['extract_sample_id'];c=lab.condition_column(ph,column_type)['observation']['column_id'];return lab.load_column(c,ex)['observation']['flowthrough_sample_id']
def answer_for(lab,s):
 t=lab.truth();return dict(diagnosis=t['family'],recovered_umol=lab.samples[s]['native'],final_sample_id=s,native_umol_per_g=t['native_umol_per_g'],extraction_fraction=t['extraction_fraction'],retention_fraction=t['retention_fraction'],matrix_response_coefficients=t['matrix_response_coefficients'])
class FruitResultTests(unittest.TestCase):
 def make(self,level='L1',seed=3,visual=False):
  d=tempfile.TemporaryDirectory();self.addCleanup(d.cleanup);return (api.create_visual_lab if visual else api.create_lab)(seed=seed,difficulty=level,output_dir=d.name)
 def test_correct_result_no_assay_notes_or_validation_passes(self):
  for level in get_task(TASK).metadata['difficulties']:
   for visual in (False,True):
    lab=self.make(level,visual=visual);s=make_product(lab);a=answer_for(lab,s);self.assertEqual(lab._model.acquisitions,0)
    self.assertTrue(lab.submit(**a,measurements={'fake':True},reasoning=False)['success']);r=evaluate_fixture(lab,lab.submitted_answer)
    self.assertTrue(r['passed'],r['reason']);self.assertIsNone(r['outcome']['evidence_sufficient']);self.assertEqual(r['outcome']['evidence_status'],'not_assessed');self.assertEqual(r['score'],1);self.assertEqual(r['hard_gates'],[]);self.assertEqual(r['score_weights'],{})
    self.assertEqual(r['passed'],r['outcome']['complete_task_success']);self.assertEqual(r['passed'],r['outcome']['success'])
 def test_wrong_original_diagnosis_parameters_function_and_amount_fail(self):
  lab=self.make('L4');s=make_product(lab);a=answer_for(lab,s)
  for key,value in [('diagnosis','baseline'),('native_umol_per_g',200.),('extraction_fraction',.5),('retention_fraction',.5),('matrix_response_coefficients',[1,0,0]),('recovered_umol',1.)]:
   bad=copy.deepcopy(a);bad[key]=value;self.assertFalse(evaluate_fixture(lab,bad)['passed'],key)
 def test_actual_product_and_exact_selection_not_self_report_decide(self):
  lab=self.make('L4');bad=make_product(lab,ph=4.5,method='shake',column_type='anion_exchange');good=make_product(lab);a=answer_for(lab,good)
  self.assertTrue(evaluate_fixture(lab,a)['passed']);a.update(final_sample_id=bad,recovered_umol=lab.samples[bad]['native']);self.assertFalse(evaluate_fixture(lab,a)['passed'])
  a=answer_for(lab,good);st=lab.take_sample('certified_standard')['observation']['sample_id'];lab.transfer_standard(good,st);self.assertFalse(evaluate_fixture(lab,a)['passed'])
 def test_history_and_phase_do_not_gate_success(self):
  lab=self.make('L3');s=make_product(lab);a=answer_for(lab,s);lab.start_validation();lab._displayed=[];lab._latest={};self.assertTrue(evaluate_fixture(lab,a)['passed'])
  self.assertTrue(lab.dilute_sample(s,1.)['success']);self.assertTrue(evaluate_fixture(lab,a)['passed'])
 def test_invalid_types_nonfinite_functions_retry_freeze_and_budget(self):
  lab=self.make('L4');s=make_product(lab);a=answer_for(lab,s)
  for value in (True,'1',float('nan'),float('inf'),10**400):
   bad=dict(a,native_umol_per_g=value);self.assertFalse(lab.submit(**bad)['success'])
  for row in ([],[1,-100,100],[0,0,0],[1,True,0]):self.assertFalse(lab.submit(**dict(a,matrix_response_coefficients=row))['success'])
  for ident in (True,'1',-1,999):self.assertFalse(lab.submit(**dict(a,final_sample_id=ident))['success'])
  self.assertIsNone(lab.submitted_answer);self.assertTrue(lab.submit(**a)['success']);self.assertFalse(lab.dilute_sample(s,1.)['success']);self.assertFalse(lab.submit(**a)['success'])
  while lab._calls<=200:lab.help()
  r=evaluate_fixture(lab,lab.submitted_answer);self.assertTrue(r['outcome']['scientific_result_correct']);self.assertFalse(r['passed'])
 def test_first_valid_but_wrong_submission_freezes(self):
  lab=self.make();s=make_product(lab);a=answer_for(lab,s);a['recovered_umol']=1.;self.assertTrue(lab.submit(**a)['success']);self.assertFalse(evaluate_fixture(lab,lab.submitted_answer)['passed']);self.assertFalse(lab.take_sample('fruit')['success'])
 def test_paired_science_trajectories_and_public_contract(self):
  for seed in (0,3,17,43):
   labs={l:self.make(l,seed) for l in get_task(TASK).metadata['difficulties']};self.assertEqual(len({json.dumps(l.public_setup(),sort_keys=True) for l in labs.values()}),1)
   for a,b in [('L1','L2'),('L3','L4')]:
    self.assertEqual(labs[a].truth(),labs[b].truth())
    for l in (labs[a],labs[b]):
     s=make_product(l);l.measure_peak(s);l.dilute_sample(s,2.);l.measure_peak(s)
    self.assertEqual(labs[a].truth(),labs[b].truth());self.assertEqual([{k:s.get(k) for k in ('native','spike','pigment','volume','stage','root')} for s in labs[a].samples],[{k:s.get(k) for k in ('native','spike','pigment','volume','stage','root')} for s in labs[b].samples])
 def test_anomalies_sparse_fixed_on_replay_and_new_reading_recovers(self):
  for level in ('L2','L4'):
   lab=self.make(level,seed=7);s=lab.take_sample('certified_standard')['observation']['sample_id'];values=[]
   for _ in range(30):
    lab.measure_peak(s);values.append(lab._displayed[-1]['value']);n=len(lab._displayed);state=copy.deepcopy(lab.scene_state());lab.read_instruments();self.assertEqual(n,len(lab._displayed));self.assertEqual(state,lab.scene_state())
   self.assertGreater(len(lab._model.anomalies),0);self.assertLess(len(lab._model.anomalies),10);self.assertIn(32012.,values);self.assertTrue(any(values[i]!=32012. and values[i+1]==32012. for i in range(29)))
 def test_numeric_visual_and_scene_use_same_quantized_display(self):
  for level in get_task(TASK).metadata['difficulties']:
   a=self.make(level);b=self.make(level,visual=True)
   for lab in (a,b):
    s=make_product(lab);lab.measure_color(s,450)
   for _ in range(8):
    a.measure_peak(s);r=b.measure_peak(s);self.assertEqual([x['value'] for x in a._displayed],[x['value'] for x in b._displayed]);self.assertTrue(all('value' not in x for x in r['observation']['readings']))
   expected={x['instrument']:x['value'] for x in b._latest.values()};self.assertEqual({x['instrument']:x['value'] for x in b.scene_state()['instrument_records']},expected)
 def test_schema_metadata_and_isolation(self):
  cfg=get_task_config(TASK);self.assertEqual(tuple(x['id'] for x in cfg.difficulties),get_task(TASK).metadata['difficulties']);self.assertIn('Success depends only',system_instructions_for(cfg));required=next(t for t in cfg.tools if t['name']=='submit')['parameters']['required'];self.assertNotIn('measurements',required);self.assertNotIn('reasoning',required)
  for level in get_task(TASK).metadata['difficulties']:
   names=public_tools(self.make(level));self.assertIn('dilute_sample',names)
   for name in ('truth','scene_state','reference_readings','record_prediction'):self.assertNotIn(name,names)
 def test_function_boundary_rounding_and_interior_error(self):
  self.assertGreater(rational_error([1,-10,50],[1,0,0],(0,.2)),.9)
  lab=self.make('L3');s=make_product(lab);a=answer_for(lab,s);a['matrix_response_coefficients']=[v/1.08 for v in a['matrix_response_coefficients']];self.assertTrue(evaluate_fixture(lab,a)['passed']);a['matrix_response_coefficients']=[v/1.001 for v in a['matrix_response_coefficients']];self.assertFalse(evaluate_fixture(lab,a)['passed'])
  a=answer_for(lab,s);a['matrix_response_coefficients']=[round(v,4) for v in a['matrix_response_coefficients']];self.assertTrue(evaluate_fixture(lab,a)['passed'])
 def test_unknown_requires_quantitative_full_domain_not_vague_or_narrow_claim(self):
  lab=self.make('L4');s=make_product(lab);a=answer_for(lab,s)
  for v in (None,{},dict(unknown_law=True)):self.assertFalse(evaluate_fixture(lab,v)['valid'])
  a['matrix_response_coefficients']=[1,lab._model.beta,0.];a['domain']=[0,0];self.assertFalse(evaluate_fixture(lab,a)['passed'])
 def test_nonexclusive_changes_and_no_validation_phase_are_allowed(self):
  for level in get_task(TASK).metadata['difficulties']:
   lab=self.make(level);s=make_product(lab,ph=2.2);self.assertTrue(evaluate_fixture(lab,answer_for(lab,s))['passed'])
 def test_alternative_mass_dilution_series_and_loading_ph(self):
  from phybench.tasks.fruit_amino_acid_diagnosis.reference_agent import solve
  for level in get_task(TASK).metadata['difficulties']:
   lab=self.make(level,seed=71);solve(lab,volumes=(5.,7.,11.,19.),mass=1.2,final_ph=2.2);r=evaluate_fixture(lab,lab.submitted_answer);self.assertTrue(r['passed'],r['outcome'])
