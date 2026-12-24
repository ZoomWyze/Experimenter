"""Shared fluid-bench construction and camera helpers; geometry in metres."""
from phybench.labkit.asset_finish import author_apparatus_mesh
from pathlib import Path
from pxr import Gf, UsdGeom
from phybench.labkit import geometry as geo
from phybench.labkit.usd import MaterialLibrary, place

BENCH_ORIGIN = (0.,0.,.47)


class FluidBench:
    def __init__(self, stage, root_path, *, texture_dir=None, texture_resolver=None, quality='realtime'):
        self.surface_texture_dir = texture_dir
        self.surface_texture_resolver = texture_resolver or str
        self.stage,self.root_path = stage,root_path
        self.bench_path = root_path+'/Bench'
        UsdGeom.Xform.Define(stage,self.bench_path).AddTranslateOp().Set(Gf.Vec3d(*BENCH_ORIGIN))
        self.materials = MaterialLibrary(stage,root_path+'/Looks',str,quality=quality)
        if texture_dir is not None:
            self.instrument_texture_dir = Path(texture_dir)
        if texture_resolver is not None:
            self.instrument_texture_resolver = texture_resolver

    def _mesh(self,name,data,material):
        return author_apparatus_mesh(self, name, data, material)

    def box(self,name,center,size,material):
        return self._mesh(name,place(geo.rounded_box(size,.002),*center),material)

    def cylinder(self,name,center,radius,height,material):
        return self._mesh(name,place(geo.lathe([(0,-height/2),(radius,-height/2),(radius,height/2),(0,height/2)],segments=48),*center),material)

    def camera_view(self,view):
        if view in self.faces:
            return self.faces[view].camera()
        if view in ('overview','instruments'):
            return ([.85,-1.45,1.35],[0,0,.68])
        raise ValueError('unknown instrument view')
