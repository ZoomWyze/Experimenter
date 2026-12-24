"""Portable case finishes retain calibrated geometry and avoid optical samples."""
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from pxr import Usd, UsdGeom, UsdShade
from phybench.labkit import geometry as geo
from phybench.labkit.asset_finish import author_apparatus_mesh
from phybench.labkit.usd import MaterialLibrary
from phybench.labkit.instrument_face import InstrumentFace
from PIL import Image


class ApparatusSurfaceFinish(unittest.TestCase):
    def test_custom_display_pixels_use_task_directory_and_update_both_samplers(self):
        with tempfile.TemporaryDirectory() as directory:
            stage=Usd.Stage.CreateInMemory()
            bench=SimpleNamespace(stage=stage,materials=MaterialLibrary(stage,'/World/Looks',str),
                surface_texture_dir=Path(directory),surface_texture_resolver=lambda p:'../textures/'+p.name)
            bench._mesh=lambda name,data,material: author_apparatus_mesh(
                SimpleNamespace(stage=stage,bench_path='/World/Bench'),name,data,material)
            face=InstrumentFace(bench,'Screen',(0,0,.2),.2,'PUBLIC',emissive=True)
            original=face.file_input.Get().path
            face.set_image(Image.new('RGB',(40,70),(10,200,80)))
            path=face.file_input.Get().path
            self.assertNotEqual(path,original)
            self.assertEqual(path,face.emission_file_input.Get().path)
            self.assertTrue(path.startswith('../textures/'))
            self.assertTrue((Path(directory)/Path(path).name).is_file())

    def test_case_uv_topology_scalar_channel_and_relative_dependency(self):
        with tempfile.TemporaryDirectory() as directory:
            stage=Usd.Stage.CreateInMemory()
            materials=MaterialLibrary(stage,'/World/Looks',str)
            bench=SimpleNamespace(stage=stage,root_path='/World',bench_path='/World/Bench',
                materials=materials,surface_texture_dir=Path(directory),
                surface_texture_resolver=lambda p:'../textures/'+p.name)
            data=geo.rounded_box((.5,.1,.3),.008)
            material=materials.plastic_shell('Shell')
            mesh=author_apparatus_mesh(bench,'Scope/Case',data,material)
            np.testing.assert_allclose(mesh.GetPointsAttr().Get(),data.points,atol=1e-7)
            np.testing.assert_array_equal(mesh.GetFaceVertexIndicesAttr().Get(),data.indices)
            uv=UsdGeom.PrimvarsAPI(mesh).GetPrimvar('st')
            self.assertEqual(uv.GetInterpolation(),'faceVarying')
            self.assertEqual(len(uv.Get()),len(data.indices))
            self.assertTrue(np.isfinite(uv.Get()).all())
            bound=UsdShade.MaterialBindingAPI(mesh).ComputeBoundMaterial()[0]
            surface=UsdShade.Shader(stage.GetPrimAtPath(str(bound.GetPath())+'/Surface'))
            source=surface.GetInput('roughness').GetConnectedSource()
            self.assertEqual(source[1],'r')
            sampler=UsdShade.Shader(source[0])
            self.assertEqual(sampler.GetInput('sourceColorSpace').Get(),'raw')
            self.assertTrue(sampler.GetInput('file').Get().path.startswith('../textures/'))
            self.assertTrue((Path(directory)/'instrument_shell_roughness_v1.png').is_file())
            # Geometry is additive; the original case remains addressable.
            self.assertTrue(stage.GetPrimAtPath('/World/Bench/Scope/Case/Finish/Screw0'))

    def test_transparent_case_and_scientific_body_are_not_rebound(self):
        stage=Usd.Stage.CreateInMemory();materials=MaterialLibrary(stage,'/World/Looks',str)
        bench=SimpleNamespace(stage=stage,root_path='/World',bench_path='/World/Bench',materials=materials)
        material=materials.preview('Transparent',opacity=.4)
        for name in ('Cell/Case','Vessel/Body'):
            mesh=author_apparatus_mesh(bench,name,geo.rounded_box((.1,.1,.2),.002),material)
            self.assertFalse(UsdGeom.PrimvarsAPI(mesh).GetPrimvar('st'))
            self.assertEqual(UsdShade.MaterialBindingAPI(mesh).ComputeBoundMaterial()[0].GetPath(),material.GetPath())


if __name__=='__main__':unittest.main()
