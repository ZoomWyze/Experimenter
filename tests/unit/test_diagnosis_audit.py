"""Shared science remains paired while observation events may differ."""
import unittest
from phybench.tasks.ammeter_calibration_fault.model import AmmeterModel
class AmmeterAuditTests(unittest.TestCase):
    def test_paired_science_and_random_event_errors(self):
        for seed in (17,43,71):
            for a,b in [('L1','L2'),('L3','L4')]:
                left,right=AmmeterModel(seed,a),AmmeterModel(seed,b)
                self.assertEqual(left.coefficients('low'),right.coefficients('low'))
                self.assertEqual(left.coefficients('high'),right.coefficients('high'))
                differences=0
                for index in range(100):
                    clean,shown=left.display(.4,'low',index),right.display(.4,'low',index)
                    self.assertEqual(clean[0],shown[0])
                    self.assertEqual(shown,right.display(.4,'low',index))
                    differences+=clean!=shown
                self.assertGreater(differences,0);self.assertLess(differences,25)
