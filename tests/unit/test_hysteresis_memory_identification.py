"""History, exact time evolution and evidence regressions."""
import copy,tempfile,unittest
from pathlib import Path
from phybench.tasks.hysteresis_memory_identification.model import HysteresisModel
from phybench.tasks.hysteresis_memory_identification.evidence import history_design,supported_design
from phybench.tasks.hysteresis_memory_identification import robot_free as api
from phybench.tasks.hysteresis_memory_identification.robot_free import create_lab,reference_solve,evaluate_episode
from tests.unit.current_contract_fixtures import unsubmitted_reference
class HysteresisScienceTests(unittest.TestCase):
    def test_exact_path_subdivision(self):
        for seed in range(10):
            a=HysteresisModel(seed,'L3');b=copy.deepcopy(a)
            for h,t in [(1700,1),(-750,.3),(400,2),(400,3)]:
                start=b.h;a.advance(h,t)
                for i in range(1,101):b.advance(start+(h-start)*i/100,t/100)
                self.assertAlmostEqual(a.polarization,b.polarization,places=12)
    def test_same_field_is_not_same_history(self):
        a=HysteresisModel(0,'L1');b=copy.deepcopy(a);a.advance(1800,1);a.advance(0,1);b.advance(0,1)
        self.assertNotEqual(a.polarization,b.polarization)
    def test_l2_does_not_change_science(self):self.assertEqual(HysteresisModel(3,'L1').truth(),HysteresisModel(3,'L2').truth())
    def test_wrong_pairing_fails_but_measurements_are_optional(self):
        with tempfile.TemporaryDirectory() as d:
            l=create_lab(seed=0,output_dir=Path(d));a=unsubmitted_reference(l,api);self.assertTrue(evaluate_episode(l,a)['passed'])
            b=copy.deepcopy(a);b['down_fields']=b['down_fields'][::-1];self.assertFalse(evaluate_episode(l,b)['passed'])
            b=copy.deepcopy(a);b['measurements']=[];self.assertTrue(evaluate_episode(l,b)['passed'])
    def test_display_page_does_not_advance_science(self):
        with tempfile.TemporaryDirectory() as d:
            l=create_lab(seed=0,output_dir=Path(d));before=l._model.time;l.set_display_page(1);self.assertEqual(before,l._model.time)
    def test_preparatory_constant_segments_do_not_consume_replay_or_anomaly(self):
        for level in ('L1','L2','L3'):
            with self.subTest(level=level),tempfile.TemporaryDirectory() as d:
                l=create_lab(seed=0,difficulty=level,output_dir=Path(d))
                l.state_hypothesis('Prepare independently before acquiring an informative ramp.')
                l.ramp_field(-1800,1);l.hold_field(20)
                a=reference_solve(l);r=evaluate_episode(l,a)
                self.assertTrue(r['passed'],r['failed_gates'])
                self.assertFalse(any(e['anomaly'] for e in l.events[:2]))
                if level=='L2':
                    anomalous=[e for e in l.events if e['anomaly']]
                    informative=[e for e in l.events if e['kind']=='sample' and e['start']!=e['target']]
                    self.assertEqual(sum(e['anomaly'] for e in informative[:3]),1)
                    self.assertGreater(sum(e['anomaly'] for e in informative),1)
                    self.assertTrue(all(e['start']!=e['target'] for e in anomalous))
    def test_anomaly_point_replays_for_same_seed_and_event_order(self):
        with tempfile.TemporaryDirectory() as left, tempfile.TemporaryDirectory() as right:
            labs=[create_lab(seed=31,difficulty='L2',output_dir=Path(path)) for path in (left,right)]
            for lab in labs:
                for target in (1800,-1800,1200,-1200,1600,-1600,1400,-1400,900):
                    lab.ramp_field(target,1.0)
            points=[[event['anomaly_point'] for event in lab.events] for lab in labs]
            self.assertEqual(points[0],points[1])
            self.assertNotEqual([event['event_id'] for event in labs[0].events],
                                [event['event_id'] for event in labs[1].events])
    def test_history_notes_do_not_gate_a_correct_final_result(self):
        with tempfile.TemporaryDirectory() as d:
            l=create_lab(seed=0,output_dir=Path(d));a=unsubmitted_reference(l,api)
            # Keep every submitted reading intact but invalidate independent preparation.
            for e in l.events:e['history']=[]
            r=evaluate_episode(l,a)
            self.assertTrue(r['passed'],r['failed_gates'])
            self.assertNotIn('history_design',r['failed_gates'])
            self.assertNotIn('key_records',r['failed_gates'])
    def test_optional_measurements_do_not_gate_a_correct_final_result(self):
        with tempfile.TemporaryDirectory() as d:
            l=create_lab(seed=0,output_dir=Path(d));a=unsubmitted_reference(l,api)
            first=next(e for e in l.events if e['kind']=='sample' and e['start']!=e['target'])
            interior=set(first['reading_ids'][2:-2])
            a['measurements']=[r for r in a['measurements'] if r['reading_id'] not in interior]
            result=evaluate_episode(l,a)
            self.assertTrue(result['passed'],result['failed_gates'])
            self.assertNotIn('key_records',result['failed_gates'])
    def test_negative_reversal_paths_are_valid_history_evidence(self):
        with tempfile.TemporaryDirectory() as d:
            l=create_lab(seed=44,output_dir=Path(d))
            l.state_hypothesis('Either branch can reveal the pairing of switching thresholds.')
            l.connect_reference();l.ramp_field(1800,3);l.connect_sample()
            l.ramp_field(1800,12);l.ramp_field(-1800,12);l.hold_field(20);l.ramp_field(1800,12)
            for target in (-450,-650,-925):
                l.ramp_field(target,4);l.ramp_field(1800,4)
            # Truth is deliberately used only to isolate this evidence gate.
            a=dict(l.truth(),reasoning='Test independent reversal evidence.',measurements=[dict(reading_id=r['reading_id'],instrument=r['instrument'],value=r['value'],unit=r['unit']) for r in l._displayed])
            details=history_design(l.events,l.events)
            self.assertTrue(supported_design(details),details)
            self.assertEqual(details['minor_reversals'],3)
            # A monotone split cannot manufacture reversals.
            for e in l.events:
                if e['kind']=='sample' and e['start']<0 and e['target']==1800:
                    e['start']=-1800
            self.assertFalse(supported_design(history_design(l.events,l.events)))
if __name__=='__main__':unittest.main()
