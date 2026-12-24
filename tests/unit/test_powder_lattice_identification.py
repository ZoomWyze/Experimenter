"""Scientific controls and adversarial event contract checks."""
import copy
import tempfile
import unittest
from pathlib import Path
import numpy as np
from phybench.tasks.powder_lattice_identification import robot_free as module
class ContractTests(unittest.TestCase):
    def lab(self,seed=3,level='L1',visual=False):
        d=tempfile.TemporaryDirectory();self.addCleanup(d.cleanup)
        return (module.create_visual_lab if visual else module.create_lab)(seed=seed,output_dir=Path(d.name),difficulty=level)
    def test_reference_and_evidence_removal(self):
        lab=self.lab();module.reference_solve(lab)
        result=module.evaluate_episode(lab,lab.submitted_answer)
        self.assertTrue(result['passed'],result['failed_gates'])
        answer=copy.deepcopy(lab.submitted_answer);answer['measurements']=[]
        self.assertFalse(module.evaluate_episode(lab,answer)['passed'])
        answer=copy.deepcopy(lab.submitted_answer)
        first=lab.events[0]['ids']
        answer['measurements']=[r for r in answer['measurements'] if r['reading_id'] not in first]
        self.assertFalse(module.evaluate_episode(lab,answer)['passed'])
        answer=copy.deepcopy(lab.submitted_answer)
        for row in answer['measurements']:row['value']+=1
        self.assertFalse(module.evaluate_episode(lab,answer)['passed'])
    def test_visual_does_not_return_values(self):
        lab=self.lab(visual=True);module.reference_solve(lab)
        for row in lab.transcript:
            if row.get('type')=='tool_result':
                for reading in row.get('result',{}).get('observation',{}).get('readings',[]):self.assertNotIn('value',reading)
    def test_level_public_contract(self):
        for seed in range(5):self.assertEqual(self.lab(seed,'L1').public_setup(),self.lab(seed,'L3').public_setup())
    def test_random_and_fabricated_readings(self):
        for level in ('L1','L2','L3'):
            for seed in range(300):
                lab=self.lab(seed,level);inst=next(iter(lab.measurement_units))
                for value in (float(np.random.default_rng(seed).uniform(0,100)),.5):
                    answer={'measurements':[dict(reading_id='0',instrument=inst,value=value,unit=lab.measurement_units[inst])],'reasoning':'guess'}
                    self.assertFalse(module.evaluate_episode(lab,answer)['passed'])
    def test_wrong_conclusion_fails(self):
        lab=self.lab();module.reference_solve(lab)
        key='centering' if 'centering' in lab.lock else 'mechanism'
        lab.lock[key]='unsupported'
        self.assertFalse(module.evaluate_episode(lab,lab.submitted_answer)['passed'])

    def test_bragg_and_centering(self):
        from phybench.tasks.powder_lattice_identification.model import reflections
        p=reflections(.4,.4,'P');i=reflections(.4,.4,'I')
        self.assertAlmostEqual(p[0][0],2*np.degrees(np.arcsin(.15406/(2*.4))),places=6)
        self.assertAlmostEqual(i[0][0],2*np.degrees(np.arcsin(.15406*np.sqrt(2)/(2*.4))),places=6)
        self.assertGreater(len(reflections(.4,.424,'P')),len(p))
