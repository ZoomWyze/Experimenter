"""Camera rays must clear the actual USD casework, not just point at a face."""
import unittest
import numpy as np


class AmmeterCameraTests(unittest.TestCase):
    def test_reference_display_rays_clear_source_case(self):
        try:
            from pxr import Usd, UsdGeom
        except ImportError:
            self.skipTest('USD runtime required')
        from phybench.tasks.ammeter_calibration_fault.assets import AmmeterBench

        stage = Usd.Stage.CreateInMemory()
        bench = AmmeterBench(stage, '/World').build()
        cache = UsdGeom.BBoxCache(0, ['default'])
        case = stage.GetPrimAtPath('/World/Bench/Source/Case')
        box = cache.ComputeWorldBound(case).ComputeAlignedRange()
        low, high = np.array(box.GetMin()), np.array(box.GetMax())

        def intersects(eye, target):
            # Sample the entire near-to-face segment at sub-mm spacing.
            ray = np.linspace(eye, target, 2001)
            return ((ray > low - .002) & (ray < high + .002)).all(axis=1).any()

        old_eye, target = bench.reference.camera()
        self.assertTrue(intersects(old_eye, target), 'regression fixture must expose old obstruction')
        eye, target = bench.camera_view('reference_meter')
        width = bench.reference.width
        # Center plus all four corners: protecting only the center ray can
        # leave the actual reading hidden behind the source roof.
        for dx, dz in [(0, 0)] + [(x, z) for x in (-width/2, width/2) for z in (-width/4, width/4)]:
            corner = np.asarray(target) + [dx, 0, dz]
            self.assertFalse(intersects(eye, corner), f'obstructed display ray: {dx}, {dz}')


if __name__ == '__main__':
    unittest.main()
