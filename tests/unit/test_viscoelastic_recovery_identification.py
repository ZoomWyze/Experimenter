"""Independent science and adversarial evidence regressions."""
import unittest,tempfile,copy
from pathlib import Path
import numpy as np
from phybench.tasks.viscoelastic_recovery_identification import robot_free as task
class ContractTests(unittest.TestCase):
    def make_lab(self,level='L1'):
        return task.create_lab(seed=7,difficulty=level,output_dir=Path(tempfile.mkdtemp()))
    def test_public_setup_and_display_only_anomaly(self):
        labs=[self.make_lab(x) for x in ('L1','L2','L3')]
        self.assertEqual(labs[0].public_setup(),labs[1].public_setup());self.assertEqual(labs[0].public_setup(),labs[2].public_setup())
        self.assertEqual(labs[0].truth(),labs[1].truth())
    def test_parameter_and_evidence_gates(self):
        lab=self.make_lab('L3');answer=task.reference_solve(lab);self.assertTrue(task.evaluate_episode(lab,answer)['passed'])
        bad=copy.deepcopy(answer);bad['measurements']=bad['measurements'][1:];self.assertFalse(task.evaluate_episode(lab,bad)['passed'])
        for key,value in lab.truth().items():
            if key=='response_family':continue
            bad=copy.deepcopy(answer);bad[key]=value*2+.1
            self.assertFalse(task.evaluate_episode(lab,bad)['passed'],key)
    def test_invalid_operations_preserve_state(self):
        lab=self.make_lab();before=lab.scene_state();self.assertFalse(lab.set_force(float('nan'))['success']);self.assertEqual(before,lab.scene_state())

    def test_exact_history_and_partition_invariance(self):
        from phybench.tasks.viscoelastic_recovery_identification.model import RecoveryModel,predict
        for seed in range(20):
            m=RecoveryModel(seed,'L3');truth=m.truth();params=[truth[k] for k in ('j0_per_mpa','j1_per_mpa','tau1_s','j2_per_mpa','tau2_s','fluidity_per_mpa_s')]
            m.set_stress(.05);m.advance(25);m.set_stress(0);m.advance(70)
            self.assertAlmostEqual(m.displacement,predict(params,[(0,.05),(25,-.05)],95),places=12)
            n=RecoveryModel(seed,'L3');n.set_stress(.05)
            for _ in range(250):n.advance(.1)
            n.set_stress(0)
            for _ in range(700):n.advance(.1)
            self.assertAlmostEqual(m.displacement,n.displacement,places=12)
