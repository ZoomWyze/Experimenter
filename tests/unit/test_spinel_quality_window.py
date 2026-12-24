"""Irreversible product quality and scientific structure regressions."""
import copy
import math
import tempfile
import unittest
import numpy as np
from scipy.optimize import minimize_scalar
from phybench.tasks.solid_state_spinel_preparation.model import SolidModel
from phybench.tasks.solid_state_spinel_preparation.robot_free import create_lab


class SpinelQualityWindowTests(unittest.TestCase):
    def batch(self):
        return dict(mgo=.4,alumina=1.,spinel=0.,volatiles=.1,clock=0.,growth_dose=0.)

    def test_mass_conservation_and_segment_invariance(self):
        for level in ('L1','L3'):
            model=SolidModel(13,level)
            one=self.batch();two=copy.deepcopy(one)
            model.advance(one,1325,2)
            model.advance(two,1325,.5);model.advance(two,1325,1.5)
            for key in one:self.assertAlmostEqual(one[key],two[key],places=12)
            self.assertAlmostEqual(sum(one[k] for k in ('mgo','alumina','spinel')),1.4)
            self.assertTrue(all(one[k]>=0 for k in ('mgo','alumina','spinel')))

    def test_grinding_cannot_reverse_coarsening(self):
        with tempfile.TemporaryDirectory() as tmp:
            lab=create_lab(seed=0,difficulty='L3',output_dir=tmp)
            lab.mix_batch(.4,1.);lab.calcine(0,1450,1.)
            before=lab._model.surface_area(lab.batches[0])
            self.assertTrue(lab.grind(0)['success'])
            self.assertEqual(before,lab._model.surface_area(lab.batches[0]))
            lab.calcine(0,1450,.25)
            self.assertLess(lab._model.surface_area(lab.batches[0]),before)

    def test_high_purity_alone_does_not_pass(self):
        from phybench.tasks.solid_state_spinel_preparation.robot_free import evaluate_episode
        with tempfile.TemporaryDirectory() as tmp:
            lab=create_lab(seed=0,output_dir=tmp)
            from tests.unit.test_solid_state_spinel_preparation import SolidStateSpinelPreparationTests
            fixture=SolidStateSpinelPreparationTests()
            answer=fixture.unobserved_fixture(lab)
            lab.batches[0]=dict(mgo=0.,alumina=0.,spinel=1.1,volatiles=0.,clock=10.,growth_dose=100.)
            result=evaluate_episode(lab,dict(batch_id=0,response_model=answer['response_model'],measurement_assessment={'anomaly_detected':False,'affected_readings':[]}))
            self.assertTrue(result['valid']);self.assertFalse(result['passed'])
            self.assertIn('specific_surface_area',result['failed_gates'])

    def test_l3_excludes_best_first_order_rate_and_predicts_new_times(self):
        times=np.array([.25,.5,1,2,4,6])
        for seed in range(20):
            model=SolidModel(seed,'L3');k=model.rate(1300)
            hazards=np.array([model.reaction_extent_clock(k*t) for t in times])
            y=np.exp(-hazards)
            fit=minimize_scalar(lambda logk:np.mean((np.exp(-math.exp(logk)*times)-y)**2),bounds=(-15,15),method='bounded')
            # Model-family rejection at calibrated peak display scale; private.
            self.assertGreater(np.max(np.abs(np.exp(-math.exp(fit.x)*times)-y)),.001)
            h=-np.log(y)
            fitted=np.linalg.lstsq(np.column_stack((h,h*h)),times,rcond=None)[0]
            hold=np.array([.37,.82,1.7,3.1,5.3])
            fitted_k=1/fitted[0];barrier=fitted[1]/fitted[0]
            dose=fitted_k*hold
            predicted=np.exp(-2*dose/(1+np.sqrt(1+4*barrier*dose)))
            expected=np.exp(-np.array([model.reaction_extent_clock(k*t) for t in hold]))
            np.testing.assert_allclose(predicted,expected,atol=1e-12)

    def test_surface_display_fault_is_fixed_and_new_acquisition_recovers(self):
        with tempfile.TemporaryDirectory() as tmp:
            lab=create_lab(seed=1,difficulty='L4',output_dir=tmp)
            lab.mix_batch(.4,1.)
            for _ in range(7):lab.measure_surface_area(0)
            self.assertEqual(len(lab.private_measurement_targets()),1)
            before=copy.deepcopy(lab.scene_state())
            lab.read_instruments();lab.observe(view='meter')
            self.assertEqual(before,lab.scene_state())
            self.assertEqual(before['readings'][0]['value'],round(lab._model.surface_area(lab.batches[0]),3))
