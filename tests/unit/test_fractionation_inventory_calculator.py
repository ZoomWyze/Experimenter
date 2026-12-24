"""One candidate centrifugation calculation conserves the disclosed liquid inventory."""
import tempfile
import unittest

import numpy as np

from phybench.robot_free.isolation import public_tools
from phybench.tasks.enzyme_fractionation_prep.calculation import liquid_split
from phybench.tasks.enzyme_fractionation_prep.model import Model, Batch, split_phase
from phybench.tasks.enzyme_fractionation_prep.robot_free import create_lab,create_visual_lab
from tests.unit.test_six_task_lifecycle import scientific_state


class FractionationInventoryTests(unittest.TestCase):
    def test_small_pilot_and_large_main_follow_same_physical_rule(self):
        rng=np.random.default_rng(91)
        for volume in [1.35,4.999,5.,5.001,20.,40.,*rng.uniform(.1,40,50)]:
            salt=float(rng.uniform(0,20))
            out=liquid_split(volume,salt)
            actual_supernatant,actual_pellet=split_phase(Model(91,'L1'),Batch(volume,np.array([1.,2.,3.]),salt,4.))
            self.assertAlmostEqual(out['supernatant_volume_ml'],actual_supernatant.volume)
            self.assertAlmostEqual(out['pellet_liquid_volume_ml'],actual_pellet.volume)
            self.assertAlmostEqual(out['supernatant_salt_mmol'],actual_supernatant.salt)
            self.assertAlmostEqual(out['pellet_liquid_salt_mmol'],actual_pellet.salt)
            self.assertAlmostEqual(out['supernatant_volume_ml']+out['pellet_liquid_volume_ml'],volume)
            self.assertAlmostEqual(out['supernatant_salt_mmol']+out['pellet_liquid_salt_mmol'],salt)
        self.assertAlmostEqual(liquid_split(1.35,1.)['pellet_liquid_volume_ml'],.027)

    def test_public_stateless_no_hidden_access_or_measurements(self):
        class NoSpecimen:
            def __getattribute__(self,name):raise AssertionError(name)
        expected=liquid_split(1.35,2.)
        for level in ('L1','L2','L3'):
            for factory in (create_lab,create_visual_lab):
                with tempfile.TemporaryDirectory() as directory:
                    lab=factory(seed=92,difficulty=level,output_dir=directory)
                    lab._model=NoSpecimen()
                    self.assertIn('calculate_liquid_split',public_tools(lab))
                    before=scientific_state(lab);calls=lab._calls
                    result=lab.calculate_liquid_split(1.35,2.)
                    self.assertTrue(result['success'],result)
                    self.assertEqual(result['observation'],dict(expected,readings=[]))
                    self.assertEqual(lab._calls,calls+1)
                    self.assertEqual(scientific_state(lab),before)
                    for volume,salt in [(0,1),(41,1),(1,-1),(1,301),(True,1),(1,float('nan'))]:
                        self.assertFalse(lab.calculate_liquid_split(volume,salt)['success'])
                        self.assertEqual(scientific_state(lab),before)


if __name__=='__main__':unittest.main()
