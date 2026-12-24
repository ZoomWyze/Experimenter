"""Composed geometry and connections behind the 2026-11-11 asset repairs."""
from pathlib import Path
import unittest

from pxr import Usd, UsdGeom, UsdShade
from tools.assets.usd_scene_lint import inspect

ROOT = Path(__file__).resolve().parents[2]


class AssetComplianceReview(unittest.TestCase):
    def test_friction_composes_with_real_shader_outputs(self):
        path = ROOT/'assets/friction/layouts/friction_scene_demo.usda'
        result = inspect(path)
        self.assertFalse([f for f in result['findings'] if f['severity'] == 'ERROR'])
        self.assertNotIn('MATERIAL_UNBOUND', [f['code'] for f in result['findings']])
        stage = Usd.Stage.Open(str(path))
        self.assertTrue(stage.GetPrimAtPath('/World'))
        self.assertFalse(stage.GetCompositionErrors())

    def test_review_cabinets_support_instead_of_covering_worktops(self):
        # The recrystallization overlay still has a cabinet directly below its
        # worktop. Other review scenes now use a separate backdrop cabinet.
        for task in ('recrystallization_prep',):
            with self.subTest(task=task):
                path = ROOT/'assets'/task/'layouts'/f'{task}_scene_demo.usda'
                stage = Usd.Stage.Open(str(path))
                cache = UsdGeom.BBoxCache(Usd.TimeCode.Default(), ['default'])
                cabinet = stage.GetPrimAtPath('/World/BenchCabinet')
                top = next(p for p in stage.Traverse() if p.GetName() == 'Worktop')
                cabinet_bounds = cache.ComputeWorldBound(cabinet).ComputeAlignedRange()
                top_bounds = cache.ComputeWorldBound(top).ComputeAlignedRange()
                self.assertAlmostEqual(cabinet_bounds.GetMin()[2], 0., places=6)
                self.assertAlmostEqual(cabinet_bounds.GetMax()[2], top_bounds.GetMin()[2], places=6)
                self.assertTrue(UsdShade.MaterialBindingAPI(cabinet).ComputeBoundMaterial()[0])

    def test_new_overlays_compose_their_real_layouts(self):
        for task in ('enzyme_fractionation_prep', 'membrane_transport_identification'):
            with self.subTest(task=task):
                path = ROOT/'assets'/task/'layouts'/f'{task}_scene_demo.usda'
                stage = Usd.Stage.Open(str(path))
                self.assertFalse(stage.GetCompositionErrors())
                self.assertTrue(stage.GetPrimAtPath('/World/Review/OverviewCamera'))
                self.assertGreater(sum(p.IsA(UsdGeom.Gprim) for p in stage.Traverse()), 20)
                # The overlay references the actual scoring layout. Backdrop
                # geometry is allowed, but local overrides are not.
                local = stage.GetRootLayer().ExportToString()
                self.assertNotIn('over "', local)
                self.assertIn(f'{task}_scene_layout.usda', local)
                self.assertTrue(stage.GetPrimAtPath('/World/ReviewLayer/OverviewCamera'))


if __name__ == '__main__':
    unittest.main()
