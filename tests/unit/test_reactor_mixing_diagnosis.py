"""Conservative physical state, inert transport and real maintenance."""
import tempfile,unittest
import numpy as np
from phybench.tasks.reactor_mixing_diagnosis.model import advance,VOLUMES
from phybench.tasks.reactor_mixing_diagnosis import robot_free as api
class ReactorTests(unittest.TestCase):
    def test_inert_inventory_and_nonnegative_species(self):
        state=np.zeros((3,4));state[:2,3]=.1
        for alpha in (0.,3.):
            t,states,e=advance([1.,.5,.2,alpha],state,feed=0,duration=4)
            self.assertGreaterEqual(float(states.min()),-1e-9)
            self.assertLess((states[-1,:,3]*VOLUMES).sum(),(state[:,3]*VOLUMES).sum())
            np.testing.assert_allclose(states[:,:,0:3],0,atol=1e-12)
    def test_stoichiometric_difference_tracks_inert_dye(self):
        state=np.zeros((3,4));state[:,0]=.2;state[:,1]=.1;state[:,3]=.1
        t,s,e=advance([1.,.5,.2,3.],state,feed=0,duration=3)
        np.testing.assert_allclose(s[:,:,0]-s[:,:,1],s[:,:,3],atol=1e-8)
    def test_segmented_evolution_matches_single_run_and_drain_inventory(self):
        p=[1.,.5,.2,3.];state=np.zeros((3,4));state[:2,3]=.2
        end=advance(p,state,duration=4)[1][-1]
        first=advance(p,state,duration=2)[1][-1];second=advance(p,first,duration=2)[1][-1]
        np.testing.assert_allclose(end,second,atol=2e-8)
        with tempfile.TemporaryDirectory() as d:
            lab=api.create_lab(seed=3,output_dir=d);lab.inject_tracer(.2);lab.acquire(2)
            inventory=(lab.state*VOLUMES[:,None]).sum(axis=0);lab.drain_and_refill()
            np.testing.assert_allclose(lab.waste,inventory);np.testing.assert_array_equal(lab.state,0)
    def test_zero_duration_is_fresh_display_without_state_evolution(self):
        with tempfile.TemporaryDirectory() as d:
            lab=api.create_lab(seed=3,difficulty='L4',output_dir=d);lab.inject_tracer(.3);lab.acquire(1)
            old=lab.state.copy();clock=lab.time;n=len(lab._displayed);lab.acquire(0)
            self.assertEqual(lab.time,clock);np.testing.assert_array_equal(old,lab.state);self.assertGreater(len(lab._displayed),n)
    def test_service_does_not_drain_or_change_other_modules(self):
        with tempfile.TemporaryDirectory() as d:
            lab=api.create_lab(seed=3,difficulty='L4',output_dir=d);lab.inject_tracer(.2);lab.acquire(1)
            state=lab.state.copy();before=lab._model.current.copy();lab.maintain('circulation')
            np.testing.assert_array_equal(state,lab.state);np.testing.assert_array_equal(before[:2],lab._model.current[:2]);self.assertEqual(lab._model.current[3],0)
    def test_scene_table_uses_four_decimals_from_captured_event(self):
        from types import SimpleNamespace
        from phybench.tasks.reactor_mixing_diagnosis.assets import ReactorMixingDiagnosisBench
        class Face:
            def set_plot(self,*a,**k):pass
            def set_table(self,rows,**kw):self.rows=rows
            def set(self,*a,**kw):pass
        with tempfile.TemporaryDirectory() as d:
            lab=api.create_lab(seed=3,output_dir=d);lab.inject_tracer(.1234);lab.acquire(0)
            bench=SimpleNamespace(faces={k:Face() for k in ('readings','reaction_trace','tracer_trace')},status=Face())
            ReactorMixingDiagnosisBench.set_state(bench,lab.scene_state())
            self.assertEqual(bench.faces['readings'].rows[-1][1],'0.1234')
