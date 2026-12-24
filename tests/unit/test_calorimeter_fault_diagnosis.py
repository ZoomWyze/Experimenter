"""Current thermal dynamics and final-only contracts; historical gates are retired."""
import tempfile,unittest
import numpy as np
from scipy.integrate import solve_ivp
from phybench.tasks.calorimeter_fault_diagnosis import robot_free as api
from phybench.tasks.calorimeter_fault_diagnosis.model import advance
class CalorimeterFaultDiagnosisTests(unittest.TestCase):
    def setUp(self):
        self.directory=tempfile.TemporaryDirectory();self.addCleanup(self.directory.cleanup)
    def test_probe_convolution_matches_independent_energy_ode(self):
        for q in (0.,.016):
            for power in (0.,12.,20.):
                capacity,loss,tau=230.,.08,4.
                def ode(t,state):
                    T,z=state;x=T-20
                    return [(power-loss*x-q*x*x)/capacity,(T-z)/tau]
                truth=solve_ivp(ode,(0,300),[25.,21.],rtol=1e-10,atol=1e-11).y[:,-1]
                np.testing.assert_allclose(advance(25,21,300,capacity,loss,tau,power,q),truth,rtol=0,atol=1e-6)
    def test_probe_equal_time_constant_limit_is_finite(self):
        T,z=advance(25,21,4,8,.4,20,3)
        self.assertTrue(np.isfinite(T) and np.isfinite(z))
    def test_solid_requires_fresh_unheated_water_but_no_validation_phase(self):
        with tempfile.TemporaryDirectory() as d:
            lab=api.create_lab(seed=3,output_dir=d);lab.fill_water(50);lab.set_heater(10);lab.wait(10);lab.set_heater(0)
            self.assertFalse(lab.add_solid(50,60)['success']);lab.fill_water(50)
            self.assertTrue(lab.add_solid(50,60)['success'])
    def test_heating_safety_rejection_does_not_change_physical_state(self):
        with tempfile.TemporaryDirectory() as d:
            lab=api.create_lab(seed=3,output_dir=d);lab.loss=.04;lab.quadratic=0
            lab.fill_water(50);lab.set_heater(20);state=lab.scene_state()
            self.assertFalse(lab.wait(1800)['success']);self.assertEqual(state,lab.scene_state())
    def test_water_volume_boundary_geometry(self):
        import math
        from pxr import Usd, UsdGeom
        from phybench.tasks.calorimeter_fault_diagnosis.assets import (
            CalorimeterFaultDiagnosisBench, CUP_RADIAL_SCALE,
            CUP_BOTTOM_RADIUS, CUP_TOP_RADIUS, CUP_HEIGHT, BENCH_TOP)
        stage = Usd.Stage.CreateInMemory()
        bench = CalorimeterFaultDiagnosisBench(stage,'/World/Task').build()
        r0=(CUP_BOTTOM_RADIUS-.004)*.80
        slope=(CUP_TOP_RADIUS-CUP_BOTTOM_RADIUS)*.80/CUP_HEIGHT
        for mass in (50.,75.,150.):
            bench.set_records({'mass_g':mass})
            points=UsdGeom.Mesh(bench.mixed_liquid).GetPointsAttr().Get()
            h=max(p[2] for p in points)-(BENCH_TOP+.012)
            self.assertLess(h,CUP_HEIGHT-.004)
            volume=math.pi*(r0*r0*h+r0*slope*h*h+slope*slope*h**3/3)*CUP_RADIAL_SCALE**2
            self.assertAlmostEqual(volume*1e6,mass,places=3)
