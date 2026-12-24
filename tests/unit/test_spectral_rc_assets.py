"""Asset state must depict the public circuit and retain instrument identity."""
import unittest
from pxr import UsdGeom
from tools.assets.export_procedural_scene import build
from phybench.tasks.spectral_mixture_prep.assets import instrument_lines
from phybench.tasks.rc_circuit_fault.assets import wire_visibility


class SpectralRCAssetTests(unittest.TestCase):
    def test_dispenser_retains_independent_sample_ids(self):
        lines=instrument_lines({'instrument_records':[
            {'instrument':'aliquot_ml','sample_id':17,'value':9.0},
            {'instrument':'sample_volume_ml','sample_id':16,'value':10.0}]})
        self.assertEqual(lines['dispenser'][:2],['Aliquot #17: 9.00 mL','Vial #16: 10.00 mL'])

    def test_circuit_connections_match_each_mode_in_composed_usd(self):
        stage,_,scene=build('rc_circuit_fault')
        for selection in ('device','reference'):
            for mode in ('isolated','charge','discharge'):
                state={'selection':selection,'mode':mode}
                scene.sync(state)
                active={name for name,visible in wire_visibility(state).items() if visible}
                prefix='Reference' if selection=='reference' else ''
                expected=set() if mode=='isolated' else {prefix+'Node',prefix+('Feed' if mode=='charge' else 'Discharge')}
                self.assertEqual(active,expected)
                for name in wire_visibility(state):
                    prim=stage.GetPrimAtPath(scene.bench.bench_path+'/Wires/'+name)
                    self.assertTrue(prim)
                    self.assertEqual(UsdGeom.Imageable(prim).ComputeVisibility()!='invisible',name in expected)
        self.assertNotEqual(scene.camera_view('circuit'),scene.bench.controls.camera())
        eye,target=scene.camera_view('resistance_meter')
        fraction=(-.12-eye[1])/(target[1]-eye[1])
        ray_height=eye[2]+fraction*(target[2]-eye[2])
        self.assertGreater(ray_height,.47+.142)

    def test_receiving_vial_and_flask_are_present(self):
        stage,_,scene=build('spectral_mixture_prep')
        for path in ('Dispenser/ReceivingVial','Dispenser/VialHolder','Flask/Mark100mL'):
            self.assertTrue(stage.GetPrimAtPath(scene.bench.bench_path+'/'+path))
        scene.sync({'batch_volume_ml':0})
        self.assertEqual(UsdGeom.Imageable(scene.bench.flask_liquid).ComputeVisibility(),'invisible')
        scene.sync({'batch_volume_ml':100})
        self.assertNotEqual(UsdGeom.Imageable(scene.bench.flask_liquid).ComputeVisibility(),'invisible')
