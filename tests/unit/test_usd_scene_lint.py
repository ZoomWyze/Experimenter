"""Real OpenUSD checks: parsing, geometry, and apparatus contact regressions."""
import importlib.util
import tempfile
import unittest
from pathlib import Path

from pxr import Gf, Usd, UsdGeom

ROOT = Path(__file__).resolve().parents[2]


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT/'tools/assets'/f'{name}.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class SceneLintRegression(unittest.TestCase):
    def test_every_new_demo_actually_opens_and_has_slab_geometry(self):
        for task in load('generate_demo_overlays').TASKS:
            with self.subTest(task=task):
                stage = Usd.Stage.Open(str(ROOT/'assets'/task/'layouts'/f'{task}_scene_demo.usda'))
                self.assertFalse(stage.GetCompositionErrors())
                if task.startswith('resistivity'):
                    self.assertTrue(stage.GetPrimAtPath('/World/Backdrop/BackWall'))
                    continue  # Outdoor scene uses its formal terrain.
                cube = UsdGeom.Cube(stage.GetPrimAtPath('/World/Backdrop/Ground'))
                # Derive positions from Cube size and transform, not extent metadata.
                half = cube.GetSizeAttr().Get()/2
                matrix = UsdGeom.Xformable(cube).ComputeLocalToWorldTransform(Usd.TimeCode.Default())
                low = matrix.Transform(Gf.Vec3d(-half))
                high = matrix.Transform(Gf.Vec3d(half))
                self.assertLess(high[2]-low[2], .1)
                self.assertGreater(high[0]-low[0], 2.)
                self.assertAlmostEqual(high[2], -.47 if task.startswith('resistivity') else 0., places=5)

    def test_old_nested_float2_extent_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'broken.usda'
            path.write_text('#usda 1.0\ndef Cube "Ground" {\nfloat2[] extent = ((-1, 1), (-1, 1), (-.02, 0))\n}\n')
            result = load('usd_scene_lint').inspect(path)
            self.assertIn('USD_OPEN', [f['code'] for f in result['findings']])

    def test_cantilever_probe_touches_strip_and_follows_public_deflection(self):
        from phybench.tasks.cantilever_elasticity_identification.assets import CantileverElasticityIdentificationBench
        with tempfile.TemporaryDirectory() as folder:
            stage = Usd.Stage.CreateInMemory()
            bench = CantileverElasticityIdentificationBench(stage, '/World/Experiment', texture_dir=Path(folder)).build()
            for load, deflection in ((0.,0.), (1., .5), (2., 1.)):
                bench.set_state(dict(free_length_mm=100, thickness_mm=2, load_n=load,
                    instrument_records=[dict(instrument='deflection_mm', value=deflection, unit='mm')]))
                cache = UsdGeom.BBoxCache(Usd.TimeCode.Default(), ['default'])
                probe = cache.ComputeWorldBound(stage.GetPrimAtPath(bench.bench_path+'/Gauge/Probe')).ComputeAlignedRange()
                beam = UsdGeom.Mesh(stage.GetPrimAtPath(bench.bench_path+'/Beam/Strip'))
                matrix = UsdGeom.Xformable(beam).ComputeLocalToWorldTransform(Usd.TimeCode.Default())
                points = [matrix.Transform(Gf.Vec3d(p)) for p in beam.GetPointsAttr().Get()]
                tip_top = max(p[2] for p in points if abs(p[0]) < 1e-5)
                self.assertAlmostEqual(probe.GetMin()[2], tip_top, places=5)

    def test_thermal_rod_support_reaches_rod(self):
        stage = Usd.Stage.Open(str(ROOT/'assets/thermal_conductivity_identification/layouts/thermal_conductivity_identification_scene_layout.usda'))
        root = '/World/Experiment/Bench/'
        cache = UsdGeom.BBoxCache(Usd.TimeCode.Default(), ['default'])
        rod = cache.ComputeWorldBound(stage.GetPrimAtPath(root+'Rod')).ComputeAlignedRange()
        # Rod includes scale children, so use the tube's authored geometry extent.
        rod_bottom = UsdGeom.Mesh(stage.GetPrimAtPath(root+'Rod')).GetExtentAttr().Get()[0][2] + .47
        for name in ('RodSupportLeft', 'RodSupportRight'):
            support = cache.ComputeWorldBound(stage.GetPrimAtPath(root+name)).ComputeAlignedRange()
            self.assertAlmostEqual(support.GetMax()[2], rod_bottom, places=5)


if __name__ == '__main__':
    unittest.main()
