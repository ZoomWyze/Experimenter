"""Cross-condition identifiability and physical attainability for pilot 1.6."""
import copy
import math
import unittest
import numpy as np
from scipy.optimize import least_squares
from phybench.tasks.bell_correlation_identification.model import BellModel
from phybench.tasks.battery_polarization_diagnosis.model import BatteryModel
from phybench.tasks.solid_state_spinel_preparation.model import SolidModel


class PilotResearchRegimeTests(unittest.TestCase):
    def test_born_probabilities_remain_physical_across_phase_and_analyzers(self):
        rng=np.random.default_rng(413)
        for seed in range(20):
            for level in ('L1','L3'):
                m=BellModel(seed,level)
                for a,b,p in rng.uniform(0,1,(50,3))*[180,180,360]:
                    probabilities=m.probabilities(a,b,p)
                    self.assertGreaterEqual(float(min(probabilities)),-1e-14)
                    self.assertAlmostEqual(float(sum(probabilities)),1.)
                    self.assertAlmostEqual(float(probabilities@[1,-1,-1,1]),float(m.correlation(a,b,p)))

    def test_bell_any_single_spectral_response_fails_cross_phase_prediction(self):
        phases=np.linspace(0,2*math.pi,65)
        for seed in range(20):
            m=BellModel(seed,'L3');values=m.phase_coherence(phases*180/math.pi)
            # Relax the known unit frequency too: strongest numerical baseline,
            # not a fixed nominal phase/visibility and not a global certificate.
            fits=[least_squares(lambda p:p[0]*np.cos(p[2]*phases+p[1])+p[3]-values,
                    [.8,0,f,0],bounds=([0,-math.pi,.1,-1],[2,math.pi,3,1]),max_nfev=1000)
                  for f in (.3,.7,1.,1.4,1.9,2.5)]
            best=min(fits,key=lambda fit:np.linalg.norm(fit.fun))
            self.assertGreater(float(max(abs(best.fun))),.025)
            low=BellModel(seed,'L1')
            expected=math.sin(2*low.entanglement_angle)*np.cos(phases+low.phase_offset)
            np.testing.assert_allclose(low.phase_coherence(phases*180/math.pi),expected,atol=1e-14)

    def test_battery_all_shared_linear_current_models_are_excluded(self):
        # Permit an arbitrary time response f(t), broader than any shared RC
        # family. The best minimax line through the origin at these two currents
        # has an analytic residual; no particular RC optimizer is relied on.
        for seed in range(40):
            m=BatteryModel(seed,'L3');currents=np.array([.2,1.5]);t=3.
            drop=m.ocv-m.voltage(currents,t,original=True)
            slope=float(sum(drop)/sum(currents))
            residual=float(max(abs(currents*slope-drop)))
            self.assertGreater(residual,.004)
            low=BatteryModel(seed,'L1')
            np.testing.assert_allclose((low.ocv-low.voltage(currents,t))/currents,np.repeat((low.ocv-low.voltage(.2,t))/.2,2),atol=1e-14)

    def test_instantaneous_resistance_no_longer_perfectly_classifies_fault(self):
        samples=sorted((BatteryModel(seed).rs,BatteryModel(seed).fault) for seed in range(200))
        labels=[fault=='connector' for _,fault in samples]
        minimum=min(sum(labels[:cut])+sum(not x for x in labels[cut:]) for cut in range(201))
        self.assertGreater(minimum,10)

    def test_responsible_replacement_meets_actual_load_target(self):
        for seed in range(100):
            for level in ('L1','L3'):
                m=BatteryModel(seed,level);original=float(m.voltage(1.,60.,original=True))
                m.replacement=m.fault
                self.assertLessEqual(m.ocv-float(m.voltage(1.,60.)),.25)
                self.assertEqual(original,float(m.voltage(1.,60.,original=True)))

    def test_solid_barrier_is_temperature_dependent_and_history_is_retained(self):
        for seed in range(20):
            m=SolidModel(seed,'L3')
            self.assertGreater(m.barrier(1200),m.barrier(1400))
            base=dict(mgo=.4,alumina=1.,spinel=0.,volatiles=.1,clock=0.,growth_dose=0.)
            one=copy.deepcopy(base);two=copy.deepcopy(base)
            m.advance(one,1250,.4);prior=one['progress'];m.advance(one,1400,.6)
            # Advance the actual existing h at the second temperature.
            b=m.barrier(1400);d=prior+b*prior**2+m.rate(1400)*.6
            self.assertAlmostEqual(one['progress'],2*d/(1+math.sqrt(1+4*b*d)))
            m.advance(two,1400,.6);m.advance(two,1250,.4)
            self.assertNotAlmostEqual(one['progress'],two['progress'],places=6)

    def test_isothermal_solid_reference_progress_matches_segment_integrator(self):
        for seed in range(20):
            m=SolidModel(seed,'L3')
            for temperature in (1150.,1275.,1375.,1450.):
                b=dict(mgo=.4,alumina=1.,spinel=0.,volatiles=0.,clock=0.,growth_dose=0.)
                m.advance(b,temperature,.75);m.advance(b,temperature,1.25)
                self.assertAlmostEqual(b['progress'],m.reaction_extent_clock(m.rate(temperature)*2,temperature),places=12)
