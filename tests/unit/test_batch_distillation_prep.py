"""Conserved still integration, immutable aliquot errors and real blending."""
import copy
import tempfile
import unittest
from phybench.tasks.batch_distillation_prep import robot_free as api
from phybench.tasks.batch_distillation_prep.model import advance_still,vapor_a,ALPHA

class BatchDistillationTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
    def lab(self,seed=0,level='L1',visual=False):
        return (api.create_visual_lab if visual else api.create_lab)(seed=seed,difficulty=level,output_dir=self.tmp.name)
    def test_rayleigh_against_independent_euler_integration(self):
        for x in (.40,.44):
            for interaction in (0.,1.,1.5):
                n,a=1.,x;step=.00001
                for _ in range(80000):
                    a-=step*vapor_a(a/n,ALPHA,interaction);n-=step
                rn,ra,removed=advance_still(1.,x,.8,interaction)
                self.assertAlmostEqual(rn,.2,places=10);self.assertLess(abs(a-ra),.00001)
                self.assertAlmostEqual(ra+removed,x,places=12);self.assertTrue(0<=ra<=rn)
    def test_invalid_integration_and_controls_do_not_change_inventory(self):
        for args in ((1,.4,1,.1),(0,0,0,.1),(1,1.1,.2,.1),(1,.4,float('nan'),.1)):
            with self.assertRaises(ValueError):advance_still(*args)
        lab=self.lab();before=copy.deepcopy(lab.truth())
        for result in (lab.set_power(100),lab.take_sample('fraction',0),lab.wait(-1),lab.set_receiver(True)):
            self.assertFalse(result['success'])
        self.assertEqual(before,lab.truth());self.assertEqual(lab.samples,[])
    def test_all_fault_locations_same_aliquot_fixed_fresh_samples_recover(self):
        for level in ('L2','L4'):
            seen=set()
            for seed in range(150):
                lab=self.lab(seed,level);m=lab._model
                key=m.fault_fraction,m.fault_position,m.fault_delta
                if key in seen:continue
                seen.add(key)
                lab.set_cooling(True);lab.set_power(250);lab.wait(60);lab.set_power(80)
                for fid in range(m.fault_fraction+1):
                    lab.set_receiver(fid);lab.wait(100)
                values=[]
                for _ in range(3):
                    sid=lab.take_sample('fraction',m.fault_fraction)['observation']['sample_id']
                    lab.measure_refractive_index(sid);value=lab.reference_readings()[-1]['value'];values.append(value)
                    lab.measure_refractive_index(sid)
                    self.assertEqual(lab.reference_readings()[-1]['value'],value)
                    before=copy.deepcopy(lab._displayed);lab.read_instruments();self.assertEqual(before,lab._displayed)
                self.assertAlmostEqual(max(values)-min(values),.004,places=4)
                self.assertEqual(sum(v==sorted(values)[1] for v in values),2)
                self.assertEqual(sum(bad for _,bad in m._ri_cache.values()),1)
            self.assertEqual(len(seen),12)
    def test_component_and_total_inventory_conserved_after_preparation(self):
        for level in ('L1','L4'):
            lab=self.lab(level=level);api.reference_solve(lab)
            samples=[s for s in lab.samples if s['source'] not in ('standard_000','standard_050','standard_100')]
            n=lab.still_n+lab.product_n+sum(f['n'] for f in lab.fractions)+sum(s['n'] for s in samples)
            a=lab.still_a+lab.product_a+sum(f['a'] for f in lab.fractions)+sum(s['a'] for s in samples)
            self.assertAlmostEqual(n,1.,places=10);self.assertAlmostEqual(a,lab._model.initial_x,places=10)
    def test_visual_values_match_numeric_and_are_not_returned(self):
        for level in ('L2','L4'):
            labs=[self.lab(level=level,visual=v) for v in (False,True)]
            for lab in labs:api.reference_solve(lab)
            def displays(lab):return [{k:v for k,v in r.items() if k!='reading_id'} for r in lab.reference_readings()]
            self.assertEqual(displays(labs[0]),displays(labs[1]))
            for row in labs[1].transcript:
                if row['type']=='tool_result':
                    self.assertTrue(all('value' not in r for r in row.get('observation',{}).get('readings',[])))
