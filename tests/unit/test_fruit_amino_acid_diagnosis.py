"""Conservation, detector physics and public control precision for task3.0."""
import copy,tempfile,unittest
import numpy as np
from phybench.tasks.fruit_amino_acid_diagnosis import robot_free as api
class FruitPhysicsTests(unittest.TestCase):
 def make(self,level='L4'):
  d=tempfile.TemporaryDirectory();self.addCleanup(d.cleanup);return api.create_lab(seed=3,difficulty=level,output_dir=d.name)
 def test_native_spike_and_pigment_conservation_through_all_transfers(self):
  lab=self.make();raw=lab.take_sample('fruit')['observation']['sample_id'];standard=lab.take_sample('certified_standard')['observation']['sample_id'];lab.transfer_standard(raw,standard)
  initial={k:sum(s[k] for s in lab.samples) for k in ('native','spike','pigment')}
  ex=lab.extract_sample(raw,'shake')['observation'];c=lab.condition_column(4.5,'anion_exchange')['observation']['column_id'];flow=lab.load_column(c,ex['extract_sample_id'])['observation']['flowthrough_sample_id']
  lab.dilute_sample(flow,2.);lab.take_aliquot(flow,.5);lab.elute_column(c,'strong',4.)
  for k,v in initial.items():self.assertAlmostEqual(v,sum(s[k] for s in lab.samples)+sum(c.get(k,0.) for c in lab.columns),places=10)
 def test_residue_ultrasound_and_pigment_partition(self):
  lab=self.make();raw=lab.take_sample('fruit')['observation']['sample_id'];n=lab.samples[raw]['native'];x=lab.extract_sample(raw,'shake')['observation'];res=lab.samples[x['residue_sample_id']];remaining=res['native'];r=lab.extract_sample(res['id'],'ultrasound')['observation']
  self.assertAlmostEqual(lab.samples[x['extract_sample_id']]['native']+remaining,n)
  self.assertAlmostEqual(lab.samples[r['extract_sample_id']]['native'],.98*remaining)
 def test_dilution_only_changes_volume_and_conserves_matrix(self):
  lab=self.make();raw=lab.take_sample('fruit')['observation']['sample_id'];s=lab.extract_sample(raw,'shake')['observation']['extract_sample_id'];before=copy.deepcopy(lab.samples[s]);lab.dilute_sample(s,5.)
  for k in ('native','spike','pigment','amount'):self.assertEqual(lab.samples[s][k],before[k])
  self.assertEqual(lab.samples[s]['volume'],10.);self.assertGreater(lab._model.response_factor(before['pigment'],10),lab._model.response_factor(before['pigment'],5))
 def test_invalid_precision_and_empty_samples_are_atomic(self):
  lab=self.make();self.assertFalse(lab.take_sample('fruit',.555)['success']);self.assertEqual(lab.samples,[])
  s=lab.take_sample('solvent_blank')['observation']['sample_id'];before=copy.deepcopy(lab.samples)
  for v in (.15,True,float('nan'),-1,30):self.assertFalse(lab.dilute_sample(s,v)['success']);self.assertEqual(lab.samples,before)
  standard=lab.take_sample('certified_standard')['observation']['sample_id'];lab.take_aliquot(standard,.5);self.assertFalse(lab.measure_peak(standard)['success'])
 def test_ideal_detector_quantization_without_random_noise(self):
  lab=self.make('L3');s=lab.take_sample('certified_standard')['observation']['sample_id']
  for i in range(4):lab.measure_peak(s);self.assertEqual(lab._displayed[-1]['value'],32012.)
