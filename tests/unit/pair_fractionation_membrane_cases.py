"""Shared adversarial checks for the new scientific pair, not a candidate solver."""
import copy,importlib,tempfile,unittest
from pathlib import Path
import numpy as np
class PairContract:
    task=''
    def lab(self,seed=0,level='L1',visual=False):
        d=tempfile.TemporaryDirectory();self.addCleanup(d.cleanup)
        m=importlib.import_module('phybench.tasks.'+self.task+'.robot_free')
        return (m.create_visual_lab if visual else m.create_lab)(seed=seed,difficulty=level,output_dir=Path(d.name))
    def reference(self,lab):
        m=importlib.import_module('phybench.tasks.'+self.task+'.robot_free');m.reference_solve(lab)
        return m.evaluate_episode(lab,lab.submitted_answer)
    def evaluate(self,lab,answer):return importlib.import_module('phybench.tasks.'+self.task+'.evaluator').evaluate_episode(lab,answer)
    def test_all_levels_tracks_reference(self):
        for seed in range(20):
            for level in __import__('phybench.tasks',fromlist=['get_task']).get_task(self.task).metadata['difficulties']:
                for visual in (False,True):
                    lab=self.lab(seed,level,visual);r=self.reference(lab)
                    self.assertTrue(r['passed'],(seed,level,visual,r['failed_gates'],r['details']))
                    self.assertLessEqual(lab._calls,200)
    def test_key_rows_misreads_and_wrong_outcome(self):
        lab=self.lab(level='L2');self.assertTrue(self.reference(lab)['passed'])
        baseline=copy.deepcopy(lab.submitted_answer)
        if self.task=='enzyme_fractionation_prep':
            for optional in (None,{},False,'wrong',[] ):
                self.assertTrue(self.evaluate(lab,dict(measurements=optional,reasoning=optional))['passed'])
            b=lab.batches[lab.product];b.protein[0]=.01
            self.assertFalse(self.evaluate(lab,baseline)['passed'])
            return
        for instrument in lab.measurement_units:
            answer=copy.deepcopy(baseline);answer['measurements']=[r for r in answer['measurements'] if r['instrument']!=instrument]
            self.assertFalse(self.evaluate(lab,answer)['passed'],instrument)
        answer=copy.deepcopy(baseline)
        for row in answer['measurements']:row['value']+=1
        self.assertFalse(self.evaluate(lab,answer)['passed'])
        if self.task.startswith('membrane'):
            lock=copy.deepcopy(lab.lock)
            for j in range(3):
                lab.lock=copy.deepcopy(lock);lab.lock['parameters'][j]*=1.5
                self.assertFalse(self.evaluate(lab,baseline)['passed'],j)
            lab.lock=copy.deepcopy(lock);lab.lock['mechanism']='history_dependent'
            self.assertFalse(self.evaluate(lab,baseline)['passed'])
            lab.lock=copy.deepcopy(lock);lab.lock['predictions']=[100.]*4;lab.predictions[-1]=lab.lock
            self.assertFalse(self.evaluate(lab,baseline)['passed'])
        else:
            b=lab.batches[lab.product];old=b.protein.copy();b.protein[0]=.01
            self.assertFalse(self.evaluate(lab,baseline)['passed']);b.protein=old
            b.revision+=1
            self.assertFalse(self.evaluate(lab,baseline)['passed'])
    def test_operation_before_hypothesis(self):
        lab=self.lab()
        if self.task.startswith('membrane'):lab.load_feed(0.)
        else:lab.read_instruments()
        self.reference(lab);r=self.evaluate(lab,lab.submitted_answer)
        self.assertTrue(r['passed'],r['reason'])
    def test_level_blind_and_visual_boundary(self):
        labs=[self.lab(1,l) for l in __import__('phybench.tasks',fromlist=['get_task']).get_task(self.task).metadata['difficulties']]
        self.assertEqual(labs[0].public_setup(),labs[1].public_setup());self.assertEqual(labs[0].public_setup(),labs[2].public_setup())
        v=self.lab(visual=True);self.reference(v)
        for e in v.transcript:
            if e['type']=='tool_result':
                for r in e.get('result',{}).get('observation',{}).get('readings',[]):self.assertNotIn('value',r)
    def test_300_seed_random_and_fabricated_controls(self):
        for level in __import__('phybench.tasks',fromlist=['get_task']).get_task(self.task).metadata['difficulties']:
            for seed in range(300):
                lab=self.lab(seed,level);rng=np.random.default_rng(seed)
                # Both controls supply all channels with internally plausible IDs, but no actual experiment.
                for random in (True,False):
                    rows=[dict(reading_id=str(j),instrument=k,value=float(rng.uniform(0,10)) if random else .5,unit=u) for j,(k,u) in enumerate(lab.measurement_units.items())]
                    self.assertFalse(self.evaluate(lab,dict(measurements=rows,reasoning='textbook candidate'))['passed'])
