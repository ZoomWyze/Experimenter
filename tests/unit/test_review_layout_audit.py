"""Composition-aware regression checks for the review asset auditor."""
import importlib.util
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path


@unittest.skipUnless(importlib.util.find_spec('pxr'), 'usd-core required')
class ReviewLayoutAuditTests(unittest.TestCase):
    def auditor(self):
        path = Path(__file__).resolve().parents[2] / 'tools/assets/audit_review_layouts.py'
        spec = importlib.util.spec_from_file_location('review_layout_audit', path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def test_binary_sublayer_is_geometry_and_repair_is_idempotent(self):
        from pxr import Usd, UsdGeom
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            binary = Usd.Stage.CreateNew(str(root / 'bench.usdc'))
            world = UsdGeom.Xform.Define(binary, '/World')
            binary.SetDefaultPrim(world.GetPrim())
            UsdGeom.Cube.Define(binary, '/World/Apparatus')
            binary.GetRootLayer().Save()
            layout = root / 'scene.usda'
            stage = Usd.Stage.CreateNew(str(layout))
            stage.GetRootLayer().subLayerPaths = ['bench.usdc']
            stage.GetRootLayer().Save()
            auditor = self.auditor()
            first = auditor.inspect(layout, repair=True)
            second = auditor.inspect(layout, repair=True)
            self.assertEqual(first, second)
            self.assertEqual(first['geometry'], 1)
            self.assertEqual(first['cameras'], 1)
            self.assertEqual(first['dome_lights'], 1)
            self.assertEqual(first['default_prim'], '/World')

    def test_placeholder_is_rejected(self):
        from pxr import Usd, UsdGeom
        with tempfile.TemporaryDirectory() as folder:
            layout = Path(folder) / 'empty.usda'
            stage = Usd.Stage.CreateNew(str(layout))
            UsdGeom.Xform.Define(stage, '/World')
            stage.GetRootLayer().Save()
            with self.assertRaisesRegex(RuntimeError, 'No composed geometry'):
                self.auditor().inspect(layout)

    def test_manifest_refresh_preserves_array_manifests(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            assets = root / 'assets'
            assets.mkdir()
            manifest = assets / 'manifest.json'
            original = '[{"path": "apparatus.usda"}]\n'
            manifest.write_text(original, encoding='utf-8')
            auditor = self.auditor()
            with patch.object(auditor, 'ROOT', root):
                auditor.refresh_manifest_hashes()
            self.assertEqual(manifest.read_text(encoding='utf-8'), original)
