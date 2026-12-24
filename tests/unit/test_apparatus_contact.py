"""Geometric regressions for attached loads and a real bumper-to-bumper replay."""
import importlib.util
from pathlib import Path
import tempfile
import unittest

import numpy as np
from pxr import Usd, UsdGeom

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('scene_export', ROOT / 'tools/assets/export_procedural_scene.py')
exporter = importlib.util.module_from_spec(spec)
spec.loader.exec_module(exporter)


class ApparatusContactTests(unittest.TestCase):
    def test_collision_contact_velocity_and_separation(self):
        from phybench.tasks.collision_1d.robot_free import create_lab
        stage, context, scene = exporter.build('collision_1d')
        with tempfile.TemporaryDirectory() as directory:
            lab = create_lab(seed=0, difficulty='L1', output_dir=Path(directory))
            for mass in (200, 350, 500):
                self.assertTrue(lab.calibrate_mass(mass)['success'])
            # Head-on, stationary target and overtaking: direction must survive replay.
            for ma, mb, va, vb in [(200, 200, .4, -.4), (350, 200, .6, 0.), (200, 500, .7, .2)]:
                self.assertTrue(lab.configure_collision(ma, mb, va, vb)['success'])
                self.assertTrue(lab.run_collision()['success'])
                scene.sync(lab.scene_state())
                scene.begin_capture_replay()
                poses = []
                for t in np.linspace(0., 2.4, 73):
                    scene.capture_at(t)
                    cache = UsdGeom.BBoxCache(Usd.TimeCode.Default(), ['default'])
                    a = cache.ComputeWorldBound(stage.GetPrimAtPath(scene.root_path + '/A_Cart/Bumper')).ComputeAlignedRange()
                    b = cache.ComputeWorldBound(stage.GetPrimAtPath(scene.root_path + '/B_Cart/Bumper')).ComputeAlignedRange()
                    gap = b.GetMin()[0] - a.GetMax()[0]
                    self.assertGreaterEqual(gap, -1e-7)
                    if abs(t - 1.2) < 1e-8:
                        self.assertAlmostEqual(gap, 0., places=7)
                    poses.append(context.handles[scene.root_path + '/A_Cart/Body'].translate.Get()[0])
                self.assertAlmostEqual((poses[1] - poses[0]) * 30, va, places=6)
                self.assertAlmostEqual((poses[-1] - poses[-2]) * 30,
                                       lab._trial_truth[-1]['post_velocity_a_m_s'], places=6)
                scene.end_capture_replay()
                # Private renderer values must never become candidate observations.
                for row in lab.transcript:
                    if row.get('type') == 'tool_result':
                        self.assertNotIn('post_velocity_a_m_s', str(row))

    def test_friction_load_stays_seated_for_every_angle_mass_and_position(self):
        stage, context, scene = exporter.build('friction')
        for angle in (0., 20., 45.):
            normal = np.array([-np.sin(np.radians(angle)), 0., np.cos(np.radians(angle))])
            for grams, height in [(50, .045), (100, .055), (200, .070), (400, .090)]:
                for distance in (0., 3., 6.):
                    scene.sync({'angle_deg': angle, 'mass_g': grams, 'position_m': distance,
                                'apparatus_state': 'observed'})
                    handles = context.handles
                    body = np.array(handles[scene.root_path + '/Block/Body'].translate.Get())
                    tray = np.array(handles[scene.root_path + '/Block/MassTray'].translate.Get())
                    mass = np.array(handles[scene.root_path + f'/CalibrationMasses/Mass{grams}g'].translate.Get())
                    body_height = float(handles[scene.root_path + '/Block/Body'].scale.Get()[2])
                    tray_height = float(UsdGeom.Cylinder(stage.GetPrimAtPath(scene.root_path + '/Block/MassTray')).GetHeightAttr().Get())
                    mass_height = float(UsdGeom.Cylinder(stage.GetPrimAtPath(scene.root_path + f'/CalibrationMasses/Mass{grams}g')).GetHeightAttr().Get())
                    np.testing.assert_allclose(tray - body, normal * (body_height + tray_height) / 2, atol=1e-8)
                    np.testing.assert_allclose(mass - tray, normal * (tray_height + mass_height) / 2, atol=1e-8)
                    self.assertFalse(UsdGeom.Gprim(stage.GetPrimAtPath(scene.root_path + '/Block')))

    def test_friction_new_trial_returns_to_release_end(self):
        from phybench.tasks.friction.robot_free import create_visual_lab
        with tempfile.TemporaryDirectory() as directory:
            lab = create_visual_lab(seed=0, difficulty='L1', output_dir=Path(directory))
            lab.set_mass(100)
            lab.set_angle(40)
            lab.hold_position()
            lab.release_block()
            lab.wait_until_stable()
            self.assertTrue(lab.observe_motion()['success'])
            state = lab.scene_state()
            self.assertGreater(state['position_m'], 0)
            _, context, scene = exporter.build('friction')
            scene.sync(state)
            scene.begin_capture_replay()
            scene.capture_at(0.)
            start = np.array(context.handles[scene.root_path + '/Block/Body'].translate.Get())
            scene.capture_at(state['trajectory_t_s'][-1])
            end = np.array(context.handles[scene.root_path + '/Block/Body'].translate.Get())
            self.assertGreater(np.linalg.norm(end - start), .01)
            lab.set_angle(30)
            self.assertEqual(lab.scene_state()['position_m'], 0.)
            self.assertNotIn('trajectory_t_s', lab.scene_state())


if __name__ == '__main__':
    unittest.main()
