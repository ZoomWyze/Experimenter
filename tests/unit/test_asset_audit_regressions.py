"""USD geometry checks for independently confirmed asset-audit findings."""
import importlib.util
from pathlib import Path
import tempfile
import unittest

import numpy as np
from pxr import Gf, Sdf, Usd, UsdGeom, UsdShade

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location('audit_exporter', ROOT / 'tools/assets/export_procedural_scene.py')
exporter = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(exporter)


def bounds(stage, path):
    return UsdGeom.BBoxCache(Usd.TimeCode.Default(), ['default']).ComputeWorldBound(
        stage.GetPrimAtPath(path)).ComputeAlignedRange()


class AssetAuditRegressions(unittest.TestCase):
    def test_updated_layouts_compose_with_portable_textures(self):
        from phybench.tasks import get_task
        tasks = ('gravity', 'friction', 'collision_1d', 'refraction', 'circuit', 'calorimetry',
                 'ammeter_calibration_fault', 'titration',
                 'buffer_prep', 'ph_meter_fault')
        for task in tasks:
            with self.subTest(task=task):
                stage = Usd.Stage.Open(str(ROOT / get_task(task).stage_path))
                self.assertTrue(stage.GetDefaultPrim())
                self.assertFalse(stage.GetCompositionErrors())
                self.assertTrue(any(prim.IsA(UsdGeom.Gprim) for prim in stage.Traverse()))
                for prim in stage.Traverse():
                    for attr in prim.GetAttributes():
                        value = attr.Get()
                        if isinstance(value, Sdf.AssetPath) and value.path.lower().endswith('.png'):
                            self.assertTrue(value.resolvedPath, (task, value.path))
                            self.assertFalse(Path(value.path).is_absolute(), value.path)

    def test_legacy_collision_cameras_point_at_the_contact_zone(self):
        stage = Usd.Stage.Open(str(ROOT / 'assets/collision_1d/layouts/collision_cart_scene.usda'))
        self.assertFalse(stage.GetCompositionErrors())
        for name in ('OverviewCamera', 'GateCloseupCamera', 'StrobeCollisionCamera'):
            camera = UsdGeom.Camera(stage.GetPrimAtPath('/World/Cameras/' + name))
            self.assertTrue(camera.GetCamera(Usd.TimeCode.Default()).frustum.Intersects(Gf.Vec3d(0., 0., .22)))

    def test_refraction_video_replays_recorded_visual_displays(self):
        from types import SimpleNamespace
        from phybench.tasks.refraction.robot_free import create_visual_lab
        from phybench.tasks.refraction.isaac_replay import render_episode

        class Recorder(exporter.Context):
            def __init__(self, *args, **kwargs):
                super().__init__(Usd.Stage.CreateInMemory())
                self.frame_index = 0
                self.ready = False

            def initialize(self):
                self.ready = True

            def hold(self, frames, *args):
                self.frame_index += frames

            def save(self):
                pass

        def results(episode, name):
            return [row['observation'] for row in episode.get('transcript', [])
                    if row.get('type') == 'tool_result' and row.get('name') == name and row.get('success')]

        runtime = SimpleNamespace(RenderScene=Recorder, tool_results=results)
        with tempfile.TemporaryDirectory() as directory:
            lab = create_visual_lab(seed=1, difficulty='L2', output_dir=directory)
            for angle in (20., 35., 50., 65.):
                lab.set_incident_angle(angle)
                lab.emit_laser()
                result = lab.observe(view='measurement')
                expected = lab.scene_state()
                args = {'view': 'measurement'}
                frame = {'view': 'measurement', 'image_path': str(Path(directory) / 'measurement.png')}
                lab.on_capture_prepared('observe', args, frame)
                lab.on_model_images_selected('observe', args, [frame])
                self.assertEqual(len(lab.export_episode()['render_replay']), (20., 35., 50., 65.).index(angle))
                lab.on_model_inputs_delivered()
                self.assertEqual(lab.export_episode()['render_replay'][-1], expected)
            self.assertNotIn('render_replay', str(lab.transcript))
            self.assertNotIn('transmitted_segment', str(lab.transcript))
            self.assertEqual(render_episode(runtime, lab.export_episode()), 16 + 4 * 10 + 22)

    def test_friction_scale_and_pivot_clear_the_full_slide(self):
        stage, _, scene = exporter.build('friction')
        root = scene.root_path
        for angle in (0., 20., 45.):
            for position in (0., .5, 1.):
                scene.sync({'angle_deg': angle, 'position_m': position})
                body = bounds(stage, root + '/Block/Body')
                for name in ['ReleaseOrigin', *[f'Tick{i:02d}' for i in range(11)]]:
                    tick = bounds(stage, root + '/DistanceScale/' + name)
                    self.assertLess(tick.GetMax()[1], body.GetMin()[1])
                if angle == 0.:
                    self.assertLessEqual(bounds(stage, root + '/Pivot/Pin').GetMax()[2],
                                         body.GetMin()[2])

    def test_collision_wheels_clear_at_contact_and_ride_on_rails(self):
        stage, _, scene = exporter.build('collision_1d')
        scene.sync({'replay_pose': {'x_a': -.1325, 'x_b': .1325}})
        root = scene.root_path
        for side in ('A', 'B'):
            wheels = [bounds(stage, root + f'/{side}_Cart/Wheel{i}') for i in range(4)]
            rail = bounds(stage, root + '/GuideRail/SideNeg')
            for wheel in wheels:
                self.assertAlmostEqual(wheel.GetMin()[2], rail.GetMax()[2], places=7)
        a = bounds(stage, root + '/A_Cart/Wheel2')
        b = bounds(stage, root + '/B_Cart/Wheel0')
        self.assertLess(a.GetMax()[0], b.GetMin()[0])
        foot = bounds(stage, root + '/Photogates/A_Pre/Base')
        self.assertLessEqual(foot.GetMax()[2], bounds(stage, root + '/GuideRail/Center').GetMin()[2])

    def test_refraction_full_dial_is_inside_both_top_views(self):
        stage, _, scene = exporter.build('refraction')
        dial = bounds(stage, scene.root_path + '/Protractor/Dial')
        for name in ('OverviewCamera', 'MeasurementCamera'):
            camera = UsdGeom.Camera(stage.GetPrimAtPath('/World/' + name)).GetCamera(Usd.TimeCode.Default())
            frustum = camera.frustum
            for x in (dial.GetMin()[0], dial.GetMax()[0]):
                for y in (dial.GetMin()[1], dial.GetMax()[1]):
                    self.assertTrue(frustum.Intersects(Gf.Vec3d(x, y, dial.GetMax()[2])))
            eye, target = scene.camera_view('overview' if name == 'OverviewCamera' else 'measurement')
            np.testing.assert_allclose(np.asarray(eye)[:2], np.asarray(target)[:2])
        self.assertFalse(stage.GetPrimAtPath(scene.root_path + '/Rays/W650/incident/Glow'))
        medium = UsdShade.Shader(stage.GetPrimAtPath(scene.root_path + '/Medium/Looks/OpticalMedium/Surface'))
        self.assertGreater(medium.GetInput('opacityThreshold').Get(), 0.)

    def test_gravity_timer_fits_glass_and_camera_has_support(self):
        stage, _, scene = exporter.build('gravity')
        root = scene.root_path
        glass = bounds(stage, root + '/Timing/DigitalTimer/DisplayGlass')
        for index in range(5):
            for segment in ('a', 'b', 'c', 'd', 'e', 'f'):
                path = root + f'/Timing/DigitalTimer/Display/Slot{index}/Segment{segment}'
                box = bounds(stage, path)
                self.assertGreaterEqual(box.GetMin()[0], glass.GetMin()[0])
                self.assertLessEqual(box.GetMax()[0], glass.GetMax()[0])
                self.assertAlmostEqual(box.GetMax()[1], glass.GetMin()[1], places=7)
        foam = bounds(stage, root + '/CatchTray/FoamInsert')
        self.assertGreater(bounds(stage, root + '/Ruler/Body').GetMin()[2], foam.GetMax()[2])
        body = bounds(stage, root + '/Imaging/Camera/Body')
        post = bounds(stage, root + '/Imaging/Camera/StandPost')
        self.assertAlmostEqual(post.GetMax()[2], body.GetMin()[2], places=7)
        lens = bounds(stage, root + '/Imaging/Camera/Lens')
        panel = bounds(stage, root + '/Safety/RightPanel')
        self.assertGreater(lens.GetMin()[0], panel.GetMax()[0])

    def test_cell_negative_spring_bridges_both_contacts(self):
        from phybench.tasks.circuit.assets import CircuitBench
        with tempfile.TemporaryDirectory() as directory:
            stage = Usd.Stage.CreateInMemory()
            bench = CircuitBench(stage, '/World/Circuit', texture_dir=directory).build()
            root = bench.bench_path
            spring = bounds(stage, root + '/Cell/NegativeSpring')
            plate = bounds(stage, root + '/Cell/ContactNeg')
            cell = bounds(stage, root + '/Cell/BaseNegative')
            self.assertLessEqual(spring.GetMin()[0], plate.GetMax()[0])
            self.assertGreaterEqual(spring.GetMax()[0], cell.GetMin()[0])

    def test_circuit_leads_rest_on_table_and_clear_instrument_cases(self):
        from phybench.tasks.circuit.assets import CircuitBench, BENCH_TOP
        with tempfile.TemporaryDirectory() as directory:
            stage = Usd.Stage.CreateInMemory()
            bench = CircuitBench(stage, '/World/Circuit', texture_dir=directory).build()
            cases = ['Meters/Ammeter/Case', 'Meters/Voltmeter/Case', 'Switch/Base', 'Cell/Body']
            cache = UsdGeom.BBoxCache(Usd.TimeCode.Default(), ['default'])
            for prim in stage.Traverse():
                if not str(prim.GetPath()).startswith(bench.bench_path + '/Wires/') or not prim.IsA(UsdGeom.Mesh):
                    continue
                vertices = np.asarray(UsdGeom.Mesh(prim).GetPointsAttr().Get())
                self.assertGreaterEqual(vertices[:,2].min(), BENCH_TOP - 1e-6)
                self.assertGreater(np.count_nonzero(vertices[:,2] < BENCH_TOP + .004), 50)
                for case in cases:
                    box = cache.ComputeLocalBound(stage.GetPrimAtPath(bench.bench_path + '/' + case)).ComputeAlignedRange()
                    low, high = np.array(box.GetMin()), np.array(box.GetMax())
                    self.assertFalse(((vertices > low + .0002) & (vertices < high - .0002)).all(axis=1).any(),
                                     f'{prim.GetName()} crosses {case}')

    def test_realtime_meniscus_meets_the_single_wall(self):
        from phybench.tasks.titration.assets import TitrationBench, BURETTE_AXIS, BURETTE_OUTER_R
        with tempfile.TemporaryDirectory() as directory:
            for quality in ('realtime', 'pathtraced'):
                bench = TitrationBench(Usd.Stage.CreateInMemory(), '/World/Lab', quality=quality,
                                       texture_dir=directory)
                for reading in (0., 25., 50.):
                    mesh = bench._meniscus_mesh(reading)
                    radius = np.linalg.norm(mesh.points[:, :2] - np.asarray(BURETTE_AXIS), axis=1).max()
                    if quality == 'realtime':
                        self.assertAlmostEqual(radius, BURETTE_OUTER_R - .00004, places=6)
                    else:
                        self.assertLess(radius, BURETTE_OUTER_R - .001)


if __name__ == '__main__':
    unittest.main()
