"""Optional USD structural checks; these never certify rendered pixel readability."""
import importlib.util
import tempfile
import unittest
import os
import shutil
from pathlib import Path
import numpy as np

HAS_USD = importlib.util.find_spec('pxr') is not None


@unittest.skipUnless(HAS_USD,'usd-core is required for asset composition checks')
class IndependentAssetTests(unittest.TestCase):
    def test_benches_cameras_geometry_and_display_bindings(self):
        from pxr import Gf,Sdf,Usd,UsdGeom
        from phybench.tasks.string_resonance_identification.assets import StringResonanceIdentificationBench
        from phybench.tasks.gas_seal_diagnosis.assets import GasSealDiagnosisBench,CELL_AREA_M2
        from phybench.robot_free.plugins import get_robot_free_plugin
        root = Path(__file__).resolve().parents[2]
        for task,cls in [('string_resonance_identification',StringResonanceIdentificationBench),
                         ('gas_seal_diagnosis',GasSealDiagnosisBench)]:
            only=os.environ.get('PHYBENCH_CONFORMANCE_TASKS','').split(',')
            if only!=[''] and task not in only:continue
            with self.subTest(task=task),tempfile.TemporaryDirectory() as directory:
                stage = Usd.Stage.CreateInMemory()
                bench = cls(stage,'/World/Test').build()
                lab = get_robot_free_plugin(task).create_lab(seed=0,difficulty='L2',output_dir=Path(directory))
                lab.wait(seconds=2 if task.startswith('string') else 0)
                bench.set_state(lab.scene_state())
                for view in lab.views:
                    eye,target = map(np.array,bench.camera_view(view))
                    self.assertTrue(np.isfinite(eye).all() and np.isfinite(target).all())
                    self.assertGreater(np.linalg.norm(eye-target),.1)
                if task.startswith('string'):
                    points = np.array(bench.curve.GetPointsAttr().Get())
                    self.assertAlmostEqual(points[-1,0]-points[0,0],.8,places=6)
                    np.testing.assert_allclose(points[:,2],.23+.001*np.array(lab.records[-1]['y0']),atol=1e-7)
                    self.assertIn('24.0 Hz',bench.generator.signature[0])  # includes the L2 display error
                    lab.set_length(1.);bench.set_state(lab.scene_state())
                    self.assertAlmostEqual(bench.carriage_op.Get()[0],.5)
                else:
                    initial_z = bench.piston_op.Get()[2]
                    lab.set_volume(110);bench.set_state(lab.scene_state())
                    self.assertAlmostEqual((initial_z-bench.piston_op.Get()[2])*CELL_AREA_M2,40e-6)
                    lab.replace_seal();bench.set_state(lab.scene_state())
                    self.assertEqual(bench.seal_op.Get(),0)
                    lab.set_seal_compression(.63);bench.set_state(lab.scene_state())
                    self.assertAlmostEqual(bench.seal_op.Get(),226.8,places=4)
                    self.assertIn('COMPRESSION 0.63',bench.status.signature)
                    self.assertNotIn(str(lab._model.optimal_compression),str(bench.status.signature))
                self.assertFalse(stage.GetCompositionErrors())
                layout = root/'assets'/task/'layouts'/(task+'_scene_layout.usda')
                # CPU OpenUSD on this host cannot open the non-ASCII workspace path.
                mirror=Path(directory)/task
                shutil.copytree(layout.parents[1],mirror)
                loaded = Usd.Stage.Open(str(mirror/'layouts'/layout.name))
                self.assertTrue(loaded.GetDefaultPrim())
                self.assertEqual(UsdGeom.GetStageUpAxis(loaded),'Z')
                self.assertEqual(UsdGeom.GetStageMetersPerUnit(loaded),1.)
                for prim in loaded.Traverse():
                    for attr in prim.GetAttributes():
                        value = attr.Get()
                        if isinstance(value,Sdf.AssetPath) and value.path:
                            self.assertFalse(Path(value.path).is_absolute())
                            if value.path.endswith('.png'):
                                # Relative assets resolve against their authoring layer,
                                # including generated sublayers below the task directory.
                                self.assertTrue(value.resolvedPath)
                                actual = Path(value.resolvedPath).resolve()
                                self.assertTrue(actual.is_file())
                                self.assertTrue(actual.is_relative_to(mirror.resolve()))
                for view in lab.views:
                    self.assertTrue(loaded.GetPrimAtPath('/World/Cameras/'+view).IsA(UsdGeom.Camera))


if __name__=='__main__': unittest.main()
