"""Scientific invariants and task-specific contract regressions; RTX is separate."""
import copy
import tempfile
import unittest
from pathlib import Path
import numpy as np
from phybench.tasks.isotope_flux_identification import robot_free as m

class ContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory();cls.cases=[]
        for level in ('L1','L2','L3','L4'):
            for visual in (False,True):
                lab=(m.create_visual_lab if visual else m.create_lab)(seed=7,difficulty=level,output_dir=Path(cls.temp.name)/f'{level}-{visual}')
                answer=m.reference_solve(lab);cls.cases.append((lab,answer))
    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()
    def test_reference_both_interfaces(self):
        for lab,a in self.cases:
            r=m.evaluate_episode(lab,a)
            self.assertTrue(r['passed'],r['failed_gates']);self.assertLessEqual(lab._calls,200)
    def test_optional_notes_do_not_replace_required_review_or_correct_model(self):
        for lab,a in self.cases:
            notes=dict(a,measurements=[{'value':100}]*2)
            self.assertTrue(m.evaluate_episode(lab,notes)['passed'])
            missing=copy.deepcopy(notes);missing.pop('measurement_assessment')
            self.assertFalse(m.evaluate_episode(lab,missing)['valid'])
            bad=copy.deepcopy(a)
            outputs=bad['response_model']['outputs']
            outputs[next(iter(outputs))]='-10000'
            self.assertFalse(m.evaluate_episode(lab,bad)['passed'])
    def test_predictions_are_optional(self):
        for lab,a in self.cases:
            old=lab.predictions;lab.predictions=[]
            try:self.assertTrue(m.evaluate_episode(lab,a)['passed'])
            finally:lab.predictions=old
    def test_order_and_no_measurement_guess(self):
        for level in ('L1','L2','L3','L4'):
            lab=m.create_lab(seed=8,difficulty=level,output_dir=Path(self.temp.name)/level)
            lab.measure_reference();a=m.reference_solve(lab)
            r=m.evaluate_episode(lab,a)
            self.assertTrue(r['passed'],r['reason']);self.assertEqual(r['hard_gates'],[])
            bad=copy.deepcopy(a);bad['measurements']=[]
            self.assertTrue(m.evaluate_episode(lab,bad)['passed'])
    def test_level_blind_and_local_anomaly_only(self):
        labs=[m.create_lab(seed=19,difficulty=x,output_dir=Path(self.temp.name)/x) for x in ('L1','L2','L3')]
        self.assertEqual(labs[0].public_setup(),labs[1].public_setup());self.assertEqual(labs[0].public_setup(),labs[2].public_setup())
        self.assertEqual(labs[0].truth(),labs[1].truth())
        for lab in labs:lab.state_hypothesis(statement='Test repeatability');lab.prepare_sample(pattern='110000');lab.inject(sample_id=0);lab.inject(sample_id=0)
        for lab in labs:
            lab.inject(sample_id=0)
            lab.inject(sample_id=0)
        changes=[i for i,(x,y) in enumerate(zip(labs[0]._displayed,labs[1]._displayed))
                 if x['value']!=y['value']]
        self.assertEqual(len(changes),1)
        self.assertEqual(changes[0]%4,1)
        self.assertLess(changes[0],12)

if __name__=='__main__':unittest.main()
