"""Scientific model-family exclusion and final-model validation in new conditions."""
import tempfile
import unittest
import numpy as np
from phybench.tasks.gravity.robot_free import create_lab,reference_solve,evaluate_episode
from phybench.tasks.gravity.model import GravityModel
from phybench.tasks.gravity.validation import verification_queries,displacement,window_means
from tests.unit.test_gravity_audit import correct_answer


class GravityLocalModelTests(unittest.TestCase):
    def test_entire_unknown_parameter_box_excludes_best_constant_model(self):
        # D is maximum-height flight time. Monotonic displacement bounds D for
        # the entire g/r/q box, rather than only the sampled development seeds.
        from scipy.optimize import brentq
        duration=lambda g,r,q: brentq(lambda t:g*(t*t/2+r*t**3/6+q*t**4/12)-2.25,0.,4.)
        d_min=duration(13.5,4.,2.)
        d_max=duration(4.,2.5,.8)
        u=np.linspace(0.,1.,181);basis=u*u
        residual=lambda power:u**power-basis*(basis@u**power)/(basis@basis)
        r3,r4=residual(3),residual(4)
        self.assertGreater(float(r3@r4),0.)
        # Removing the best t^2 term leaves positive correlated cubic/quartic
        # residuals. Dropping the quartic residual gives a conservative bound.
        y_min=2.5*d_min
        cubic_amplitude=.9**3*2.25*y_min/(.5+y_min/6+2*d_max*d_max/12)/6
        lower_rms=cubic_amplitude*np.sqrt(np.mean(r3*r3))
        # Even if the remaining 72 verification errors were zero, no constant
        # can satisfy the public .01 m RMS across the full 253 query set.
        self.assertGreater(lower_rms*np.sqrt(181/253),.01)
    def test_scientific_axes_are_paired_for_all_development_seeds(self):
        for seed in range(100):
            for levels in [('L1','L2'),('L3','L4')]:
                a,b=[GravityModel(seed=seed,difficulty=l) for l in levels]
                self.assertEqual(a.simulate_drop(2.25),b.simulate_drop(2.25))
    def test_repeated_cross_height_observations_reject_best_constant_and_predict_new_height(self):
        with tempfile.TemporaryDirectory() as tmp:
            for seed in range(100):
                lab=create_lab(seed=seed,difficulty='L3',output_dir=tmp)
                groups=[]
                for h in (2.25,2.25,2.05):
                    lab.set_drop_height(h);lab.release_apple();rows=lab.read_trajectory()['observation']
                    t=np.array(rows['t_s']);y=np.array(rows['height_m'])
                    use=(t>0)&(y>0);groups.append((t[use],h-y[use]))
                np.testing.assert_allclose(groups[0][1],groups[1][1],atol=1e-12)
                t=np.concatenate([g[0] for g in groups]);d=np.concatenate([g[1] for g in groups])
                basis=.5*t*t;best_g=basis@d/(basis@basis)
                self.assertGreater(np.sqrt(np.mean((d-best_g*basis)**2)),.025)
                # Train a corrected relation only on the first height; validate at a new height.
                train_t,train_d=groups[0]
                coefficients=np.linalg.lstsq(train_t[:,None]**np.arange(2,5),train_d,rcond=None)[0]
                lab.set_drop_height(1.85);lab.release_apple();rows=lab.read_trajectory()['observation']
                test_t=np.array(rows['t_s']);test_y=np.array(rows['height_m']);use=(test_t>0)&(test_y>0)
                predicted=test_t[use,None]**np.arange(2,5)@coefficients
                self.assertLess(np.sqrt(np.mean((1.85-test_y[use]-predicted)**2)),.01)
    def test_replay_does_not_redraw_anomalies_and_new_acquisition_varies_them(self):
        with tempfile.TemporaryDirectory() as tmp:
            for level in ('L2','L4'):
                lab=create_lab(seed=0,difficulty=level,output_dir=tmp)
                lab.set_drop_height(2.25);lab.release_apple()
                first=lab.read_trajectory()['observation'];again=lab.read_trajectory()['observation']
                self.assertEqual(first,again)
                offsets=lab._drops[-1]['timer_error_offsets_s']
                self.assertIn(sum(x!=0 for x in offsets),(3,4))
                lab.release_apple();next_offsets=lab._drops[-1]['timer_error_offsets_s']
                self.assertNotEqual(offsets,next_offsets)
    def test_final_queries_do_not_depend_on_agent_acquisition_or_self_declared_domain(self):
        with tempfile.TemporaryDirectory() as tmp:
            lab=create_lab(seed=0,difficulty='L3',output_dir=tmp)
            before=verification_queries(lab)
            lab.set_drop_height(1.25);lab.release_apple();lab.read_trajectory()
            self.assertEqual(before,verification_queries(lab))
            self.assertEqual(len(before),253)
            a=correct_answer(lab);a['fit_coefficients']=[a['fit_coefficients'][0],0.]
            a['fit_time_range_s']=[0.,.001]
            self.assertFalse(evaluate_episode(lab,a)['passed'])
    def test_accurate_position_does_not_hide_bad_acceleration(self):
        from numpy.polynomial import Polynomial,Legendre
        with tempfile.TemporaryDirectory() as tmp:
            lab=create_lab(seed=0,difficulty='L3',output_dir=tmp)
            h=.9*lab._model.longest_fall_s()
            perturb=Legendre.basis(7).convert(kind=Polynomial)(Polynomial([-1.,2/h])).coef
            times=np.array([q[1] for q in verification_queries(lab)])
            # Scale a rapidly varying acceleration to small integrated position error.
            delta=displacement(perturb,times)
            perturb*=.008/np.sqrt(np.mean(delta**2))
            a=correct_answer(lab);c=np.zeros(len(perturb));c[:3]=a['fit_coefficients'];c+=perturb
            a['fit_coefficients']=c.tolist()
            r=evaluate_episode(lab,a)
            self.assertLess(r['outcome']['errors']['position_rms_m'],.01)
            self.assertGreater(r['outcome']['errors']['acceleration_window_relative_rms'],.10)
            self.assertFalse(r['passed'])

if __name__=='__main__':unittest.main()
