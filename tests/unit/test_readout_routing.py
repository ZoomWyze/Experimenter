"""Recorded values must be observable on the instrument named by the visual API."""
import math
import tempfile
import unittest
from pathlib import Path
import numpy as np
from pxr import Usd, UsdGeom


class ReadoutRoutingTests(unittest.TestCase):
    def test_refraction_contrast_is_task_local_and_preserves_ray_geometry(self):
        from tools.assets.export_procedural_scene import Context
        from phybench.tasks.refraction.isaac_scene import RefractionIsaacScene
        from pxr import UsdShade
        stage = Usd.Stage.CreateInMemory()
        scene = RefractionIsaacScene(Context(stage))
        root = scene.root_path
        for suffix in ('/Protractor/Ticks/Tick020','/Protractor/Labels/North0/D0/a'):
            prim = stage.GetPrimAtPath(root+suffix)
            material,_ = UsdShade.MaterialBindingAPI(prim).ComputeBoundMaterial()
            self.assertEqual(str(material.GetPath()),root+'/ReadoutLooks/ScaleInk')
        for wavelength in (450,532,650):
            prim = stage.GetPrimAtPath(root+f'/Rays/W{wavelength}/transmitted/Core')
            material,_ = UsdShade.MaterialBindingAPI(prim).ComputeBoundMaterial()
            self.assertEqual(str(material.GetPath()),root+f'/ReadoutLooks/Ray{wavelength}')
        segment = ((0.,0.),(.5,.866))
        scene._set_segment(scene.rays[650]['transmitted'],segment)
        # Contrast changes do not move the ray endpoints or encode an index.
        prim = stage.GetPrimAtPath(root+'/Rays/W650/transmitted/Core')
        position = UsdGeom.Xformable(prim).GetOrderedXformOps()[0].Get()
        expected = scene.context.point((np.array([.5,.866,0.])*scene.ray_scale/2+scene.center))
        expected[2] = scene.context.point((0,0,scene.ray_z))[2]
        np.testing.assert_allclose(position,expected)

    def test_buffer_uses_calibrated_meniscus_at_full_burette_range(self):
        from phybench.tasks.buffer_prep.isaac_scene import BufferBench
        from phybench.tasks.titration.assets import burette_z
        bench = BufferBench(Usd.Stage.CreateInMemory(), '/World',quality='realtime').build()
        self.assertFalse(hasattr(bench,'ph_digit_slant'))
        for volume in (0.,.05,9.95,10.,24.35,49.95,50.):
            points = np.asarray(bench._meniscus_mesh(volume).points)
            self.assertAlmostEqual(points[:,2].min(),burette_z(volume),places=10)
            self.assertLess(np.ptp(points[:,1]),1e-10)

    def test_distillation_operation_record_not_remaining_product(self):
        from phybench.tasks.batch_distillation_prep.assets import BatchDistillationPrepBench
        from phybench.tasks.batch_distillation_prep.robot_free import create_visual_lab, reference_solve
        with tempfile.TemporaryDirectory() as directory:
            lab = create_visual_lab(seed=7, difficulty='L2', output_dir=Path(directory))
            reference_solve(lab)
            bench = BatchDistillationPrepBench(Usd.Stage.CreateInMemory(), '/World').build()
            volumes = [r for r in lab._displayed if r['instrument'] == 'volume_ml']
            self.assertEqual({r['operation'] for r in volumes}, {'sample', 'transfer', 'mixed_product'})
            for row in volumes:
                state = {'instrument_records': [row], 'product_volume_ml': 88.8}
                bench.set_state(state)
                lines = bench.product_face.signature
                self.assertIn(f"{row['value']:.1f} mL", lines)
                self.assertIn(f"Record {row['reading_id']}", lines)
                self.assertNotIn('88.8 mL', lines)
                bench.set_state(state)
                self.assertEqual(lines, bench.product_face.signature)
            bench.set_state({})
            self.assertEqual(bench.product_face.signature, ('No volume record',))

    def test_ammeter_scale_inverse_and_face_normal_camera(self):
        from phybench.tasks.ammeter_calibration_fault.assets import AmmeterBench, dial_point
        from phybench.tasks.circuit.textures import DIAL_WIDTH_M, DIAL_HEIGHT_M, PX_PER_M, PIVOT_ABOVE_BOTTOM_M
        points = np.array([dial_point(i) for i in range(-10,121)])
        cx = DIAL_WIDTH_M * PX_PER_M / 2
        cy = (DIAL_HEIGHT_M - PIVOT_ABOVE_BOTTOM_M) * PX_PER_M
        angles = np.degrees(np.arctan2(points[:,0]-cx, cy-points[:,1]))
        np.testing.assert_allclose((angles+70)/140*130-10, np.arange(-10,121), atol=1e-12)
        self.assertGreater(np.linalg.norm(np.diff(points,axis=0),axis=1).min(), 7.)
        bench = AmmeterBench(Usd.Stage.CreateInMemory(), '/World').build()
        shader = bench.materials.shaders['AmmeterDial']
        self.assertFalse(shader.GetInput('diffuseColor').HasConnectedSource())
        np.testing.assert_allclose(shader.GetInput('diffuseColor').Get(), (0,0,0))
        self.assertTrue(shader.GetInput('emissiveColor').HasConnectedSource())
        eye, target = map(np.asarray, bench.camera_view('ammeter'))
        np.testing.assert_allclose((eye-target)[[0,2]], 0.)
        for value in (-10,0,7.25,55.5,100,120):
            bench.set_state({'instrument_records':[{'instrument':'deflection_div','value':value}]})
            rotation = bench.live.needles['ammeter'].Get()
            self.assertAlmostEqual((rotation+70)/140*130-10, value, delta=1e-5)

    def test_ph_digit_switches_preserve_display_including_outlier(self):
        from phybench.tasks.titration.readout_assets import TitrationReadoutBench
        from phybench.tasks.titration.assets import TitrationBench, SEGMENT_PATTERNS
        bench = TitrationReadoutBench(Usd.Stage.CreateInMemory(), '/World').build()
        self.assertEqual(bench.ph_digit_slant, 0.)
        for value in (1.56,4.04,7.38,11.96,0.,14.,None,4.04):
            bench.set_ph_display(value)
            text = '----' if value is None else f'{value:5.2f}'.replace('.','').rjust(4)[-4:]
            for slot, char in zip(bench.live.digits, text):
                lit = {key for key, op in slot.items() if np.allclose(op.Get(), (0,0,0))}
                self.assertEqual(lit, set(SEGMENT_PATTERNS.get(char,'')))
        # Ordinary benches keep the established pH camera/layout unless opted in.
        self.assertFalse(hasattr(TitrationBench, 'ph_digit_slant'))


if __name__ == '__main__':
    unittest.main()
