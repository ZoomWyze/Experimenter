"""Conservative parameter-box bounds independent of reference episode scores."""
import math
import unittest
from itertools import product
from phybench.tasks.venturi_meter_fault_diagnosis.model import VenturiModel


class FluidScientificBoundsTests(unittest.TestCase):
    def test_venturi_fault_separation_and_calibration_resolution(self):
        # An allowed alternative design collects for 60 s, with exact time control.
        # Volume quantization and bounded noise give |dQ| <= .0007 L/min.
        largest_a_error = largest_b_error = 0.
        for a,b,dq1,dq2,dp1,dp2 in product((80.,120.),(600.,800.),(-.0007,.0007),(-.0007,.0007),(-.7,.7),(-.7,.7)):
            q1,q2 = 1+dq1,2+dq2
            p1,p2 = a+b+dp1,2*a+4*b+dp2
            fitted_b = (p2/q2-p1/q1)/(q2-q1)
            fitted_a = p1/q1-fitted_b*q1
            largest_a_error = max(largest_a_error,abs(fitted_a-a))
            largest_b_error = max(largest_b_error,abs(fitted_b-b))
        self.assertLess(largest_a_error,20)
        self.assertLess(largest_b_error,15)
        self.assertLess(920*math.exp(-2)+1.4,300)
        self.assertGreater(680*math.exp(-2/10)-1.4,300)
        self.assertGreater(150-.7,50)
        self.assertLess(.7,50)
        # Post-replacement normal channel is within 5 Pa after the settled wait.
        self.assertLess(1920*math.exp(-60)+1.4,5)

    def test_channel_semigroup(self):
        one,many = VenturiModel(1,'L3'),VenturiModel(1,'L3')
        one.flow = many.flow = 1.5
        one.advance(20)
        for _ in range(20):
            many.advance(1)
        self.assertAlmostEqual(one.channel,many.channel)
