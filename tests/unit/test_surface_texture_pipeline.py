"""Scalar texture semantics, UV persistence and portable pilot regeneration."""
import importlib
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from PIL import Image
from pxr import Sdf, Usd, UsdGeom, UsdShade

from phybench.labkit import geometry as geo
from phybench.labkit.surface_textures import ensure_shell_textures, SHELL_TILE_METRES
from phybench.labkit.usd import MaterialLibrary, author_mesh, update_mesh
from tools.assets.export_bench_layout import export
from tools.assets.render_task_textures import render_textures
from tools.assets.usd_scene_lint import inspect


TASKS = ('opamp_distortion_diagnosis',)


class SurfaceTexturePipeline(unittest.TestCase):
    def test_nested_crate_root_and_review_siblings_survive_export(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder); task = 'dummy'
            directory = root/'assets'/task/'layouts'; directory.mkdir(parents=True)
            crate = Usd.Stage.CreateNew(str(directory/'bench.usdc'))
            crate.DefinePrim('/World/Experiments/Dummy/Bench', 'Xform')
            crate.DefinePrim('/World/Experiments/Dummy/Looks', 'Scope')
            crate.DefinePrim('/World/Experiments/Other', 'Xform')
            crate.DefinePrim('/World/ReviewCamera', 'Camera')
            crate.GetRootLayer().Save(); del crate
            layout = directory/'dummy_scene_layout.usda'
            layer = Sdf.Layer.CreateNew(str(layout)); layer.subLayerPaths = ['bench.usdc']; layer.Save(); del layer
            class Bench:
                def __init__(self, stage, path, **kwargs): self.stage, self.path = stage, path
                def build(self):
                    self.stage.DefinePrim(self.path+'/Bench/NewMesh', 'Mesh')
                    self.stage.DefinePrim(self.path+'/Looks', 'Scope')
            with patch('tools.assets.export_bench_layout.find_bench', return_value=Bench):
                export(root, task, force=True)
                initial = layout.read_bytes()
                export(root, task, force=True)
                self.assertEqual(initial, layout.read_bytes())
            stage = Usd.Stage.Open(str(layout))
            for path in ('/World/Experiments/Dummy/Bench/NewMesh', '/World/Experiments/Other', '/World/ReviewCamera'):
                self.assertTrue(stage.GetPrimAtPath(path), path)
            self.assertFalse(stage.GetPrimAtPath('/World/Dummy'))

    def test_metric_uvs_preserve_geometry_and_density_through_transforms_and_merge(self):
        plain = geo.rounded_box((.52,.09,.27), .008, corner_segments=8)
        mapped = geo.rounded_box((.52,.09,.27), .008, corner_segments=8,
                                 uv=True, uv_tile_size=SHELL_TILE_METRES)
        for field in ('points','counts','indices','normals'):
            np.testing.assert_array_equal(getattr(plain, field), getattr(mapped, field))
        self.assertEqual(mapped.uvs.shape, (len(mapped.points),2))
        self.assertTrue(np.isfinite(mapped.uvs).all())
        # Away from curved corners, UV distance corresponds to real metres.
        n = len(mapped.points)//6
        points, uvs = mapped.points[:n], mapped.uvs[:n]
        central = np.flatnonzero((np.abs(points[:,1]) <= .037+1e-12) &
                                 (np.abs(points[:,2]) <= .127+1e-12))
        self.assertGreaterEqual(len(central),4)
        a,b = central[:2]
        self.assertAlmostEqual(np.linalg.norm(points[a]-points[b]),
                               np.linalg.norm(uvs[a]-uvs[b])*SHELL_TILE_METRES)
        moved = mapped.transformed(geo.translate(1,2,3) @ geo.rotate('z',90))
        np.testing.assert_array_equal(mapped.uvs, moved.uvs)
        np.testing.assert_array_equal(geo.merge(mapped,moved).uvs, np.vstack([mapped.uvs,mapped.uvs]))
        with self.assertRaisesRegex(ValueError,'with and without UVs'):
            geo.merge(mapped,plain)
        with self.assertRaises(ValueError):
            geo.rounded_box((1,1,1),.1,uv=True,uv_tile_size=0)

    def test_uv_updates_remove_stale_coordinates_and_reject_invalid_arrays(self):
        stage=Usd.Stage.CreateInMemory()
        data=geo.rounded_box((1,2,3),.1,uv=True)
        mesh=author_mesh(stage,'/Box',data)
        primvar=UsdGeom.PrimvarsAPI(mesh).GetPrimvar('st')
        self.assertFalse(primvar.IsIndexed())
        np.testing.assert_allclose(primvar.ComputeFlattened(),data.uvs)
        data.uvs=data.uvs+.5
        update_mesh(mesh,data)
        np.testing.assert_allclose(primvar.ComputeFlattened(),data.uvs)
        data.uvs=None
        update_mesh(mesh,data)
        self.assertFalse(UsdGeom.PrimvarsAPI(mesh).GetPrimvar('st'))
        data.uvs=np.zeros((1,2))
        with self.assertRaises(ValueError): update_mesh(mesh,data)

    def test_roughness_is_raw_scalar_colour_is_srgb_and_cache_conflicts_fail(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'channels.png'
            Image.new('RGBA',(8,8),(80,120,160,255)).save(path)
            stage=Usd.Stage.CreateInMemory()
            m=MaterialLibrary(stage,'/Looks',lambda _:str(path))
            material=m.plastic_shell('Shell',texture='colour',roughness_texture='scalar',wrap='repeat')
            surface=m.shaders['Shell']
            rough=surface.GetInput('roughness').GetConnectedSource()
            diffuse=surface.GetInput('diffuseColor').GetConnectedSource()
            self.assertEqual(rough[1],'r')
            self.assertEqual(rough[0].GetInput('sourceColorSpace').Get(),'raw')
            self.assertEqual(diffuse[0].GetInput('sourceColorSpace').Get(),'sRGB')
            self.assertEqual(rough[0].GetInput('wrapS').Get(),'repeat')
            opacity=surface.GetInput('opacity')
            self.assertTrue(not opacity or not opacity.HasConnectedSource())
            self.assertEqual(material.GetPath(),m.plastic_shell('Shell',texture='colour',roughness_texture='scalar',wrap='repeat').GetPath())
            with self.assertRaises(ValueError): m.plastic_shell('Shell',roughness_texture='different')
            with self.assertRaises(ValueError): m.preview('Bad',roughness_channel='rgb')
            missing=MaterialLibrary(stage,'/Other',lambda _:str(Path(folder)/'missing.png'))
            with self.assertRaises(FileNotFoundError): missing.preview('Bad',roughness_texture='missing')

    def test_scalar_map_is_deterministic_subtle_and_not_an_alpha_mask(self):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            left=ensure_shell_textures(Path(a))['instrument_shell_roughness']
            right=ensure_shell_textures(Path(b))['instrument_shell_roughness']
            self.assertEqual(left.read_bytes(),right.read_bytes())
            with Image.open(left) as image:
                self.assertEqual(image.mode,'L')
                values=np.asarray(image)/255
            self.assertGreaterEqual(values.min(),.38)
            self.assertLessEqual(values.max(),.54)
            self.assertGreater(values.std(),.005)
            self.assertLess(values.std(),.03)
            # Repetition boundary has no large strip or baked edge shadow.
            self.assertLess(abs(float(values[:,0].mean()-values[:,-1].mean())),.005)

    def test_texture_refresh_preserves_unowned_files_and_failed_generation_changes_nothing(self):
        with tempfile.TemporaryDirectory() as folder:
            target=Path(folder)/'textures';target.mkdir()
            sentinel=target/'imported.png';sentinel.write_bytes(b'keep imported')
            dynamic=target/'dynamic.png';dynamic.write_bytes(b'keep readout')
            def generate(staging):
                image=staging/'generated.png';image.write_bytes(b'new');return {'map':image}
            module=types.SimpleNamespace(__name__='test_generator',ensure_textures=generate)
            render_textures(module,target)
            self.assertEqual(sentinel.read_bytes(),b'keep imported')
            self.assertEqual(dynamic.read_bytes(),b'keep readout')
            before={p.name:p.read_bytes() for p in target.iterdir()}
            def fail(_): raise RuntimeError('generator failed')
            module.prepare_layout_textures=fail
            with self.assertRaises(RuntimeError): render_textures(module,target)
            self.assertEqual(before,{p.name:p.read_bytes() for p in target.iterdir()})

    def test_pilots_rebuild_portably_preserve_paths_and_handle_missing_maps(self):
        for task,body in zip(TASKS,('scope','generator')):
            with self.subTest(task=task), tempfile.TemporaryDirectory() as folder:
                root=Path(folder)
                textures=root/'assets'/task/'textures'
                module=importlib.import_module(f'phybench.tasks.{task}.textures')
                render_textures(module,textures)
                # Existing semantic root and an attached review camera must survive export.
                layout=root/'assets'/task/'layouts'/f'{task}_scene_layout.usda'
                layout.parent.mkdir(parents=True)
                initial=Usd.Stage.CreateNew(str(layout))
                initial.DefinePrim('/World','Xform');initial.DefinePrim('/World/Experiment')
                initial.DefinePrim('/World/Experiment/Bench','Xform')
                initial.DefinePrim('/World/Experiment/Looks','Scope')
                initial.DefinePrim('/World/ReviewCamera','Camera')
                initial.GetRootLayer().Save();del initial
                export(root,task,force=True)
                s=Usd.Stage.Open(str(layout))
                self.assertTrue(s.GetPrimAtPath('/World/ReviewCamera'))
                prim=s.GetPrimAtPath(f'/World/Experiment/Bench/{body}/Case')
                self.assertTrue(prim)
                self.assertEqual(len(UsdGeom.PrimvarsAPI(prim).GetPrimvar('st').ComputeFlattened()),
                                 len(UsdGeom.Mesh(prim).GetPointsAttr().Get()))
                material=UsdShade.MaterialBindingAPI(prim).ComputeBoundMaterial()[0]
                shader=UsdShade.Shader(s.GetPrimAtPath(str(material.GetPath())+'/Surface'))
                self.assertTrue(shader.GetInput('roughness').HasConnectedSource())
                errors=[f for f in inspect(layout)['findings'] if f['severity']=='ERROR']
                self.assertFalse(errors,errors)
                before=layout.read_bytes()
                export(root,task)
                self.assertEqual(before,layout.read_bytes())
                # Even if runtime generation recreates a missing file, exporter
                # rejects host-side generation and keeps the old layout intact.
                shell=textures/'instrument_shell_roughness_v1.png';shell.unlink()
                with self.assertRaises(SystemExit): export(root,task)
                self.assertEqual(before,layout.read_bytes())
                self.assertFalse(shell.exists())


if __name__=='__main__': unittest.main()
