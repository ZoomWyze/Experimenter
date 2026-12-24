"""Independent kinetics/conservation checks for current coupled assay."""
import tempfile,unittest
import numpy as np
from scipy.integrate import solve_ivp
from phybench.tasks.coupled_assay_diagnosis.model import progress
from phybench.tasks.coupled_assay_diagnosis import robot_free as api
from tests.unit.test_diagnosis_fifth_two_result_only import answer_for,restore
class AssayTests(unittest.TestCase):
    def test_all_species_conserved_and_nonnegative(self):
        for q in (0.,12.):
            p=[.006,3.,.05,q]
            for mode in ('reaction','challenge'):
                t,y=progress(p,mode=mode,concentration=.8,duration=120)
                np.testing.assert_allclose(y[1:].sum(axis=0),.8,atol=1e-8);self.assertGreaterEqual(float(y[1:].min()),-1e-8)
    def test_challenge_analytic_integral_matches_independent_ode(self):
        for q in (0.,8.,15.):
            def ode(t,y):return [-.025*y[0]/(.05+y[0]+q*y[0]**2)]
            independent=solve_ivp(ode,(0,20),[.6],t_eval=[0,5,10,20],rtol=1e-10,atol=1e-12).y[0]
            t,y=progress([.006,40,.05,q],mode='challenge',concentration=.6,reporter_dose=.5,duration=20)
            np.testing.assert_allclose(y[2],independent,atol=1e-9)
    def test_preincubation_changes_target_but_challenge_is_independent(self):
        a=progress([.006,40,.05,12],preincubation=0)[1][3]
        b=progress([.006,40,.05,12],preincubation=90)[1][3];self.assertGreater(b[-1],a[-1])
        a=progress([.006,2,.05,12],mode='challenge')[1][3]
        b=progress([.008,50,.05,12],mode='challenge',preincubation=120,target_dose=2)[1][3]
        np.testing.assert_array_equal(a,b)
    def test_prepared_sample_settings_are_frozen_and_one_use(self):
        with tempfile.TemporaryDirectory() as d:
            lab=api.create_lab(seed=3,output_dir=d);lab.set_reporter(.5);lab.prepare_sample('challenge',.8)
            lab.set_reporter(4);lab.precondition_target(120)
            self.assertEqual(lab.sample['reporter_dose'],.5);self.assertEqual(lab.sample['preincubation'],0)
            lab.start_assay(1);self.assertTrue(lab.acquire(20)['success']);self.assertFalse(lab.acquire(20)['success'])
    def test_intrinsic_slow_activation_preserved_by_reporter_service(self):
        with tempfile.TemporaryDirectory() as d:
            for seed in range(30):
                lab=api.create_lab(seed=seed,difficulty='L4',output_dir=d)
                if lab.truth()['activation']=='slow':break
            before=lab._model.initial.copy();lab.replace_reporter()
            np.testing.assert_array_equal(before[:2],lab._model.current[:2]);self.assertEqual(lab._model.current[3],0)
            self.assertTrue(api.evaluate_episode(lab,answer_for(lab))['passed'])
