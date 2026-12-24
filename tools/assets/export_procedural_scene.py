"""Export task-owned primitive scene builders without launching Isaac.

PYTHONPATH=src python tools/assets/export_procedural_scene.py friction
The context implements the visual primitive API used by the scene plugins.
"""
from __future__ import annotations

import argparse
import ast
import importlib
from pathlib import Path

import numpy as np
from pxr import Gf, Sdf, Usd, UsdGeom, UsdLux, UsdShade

ROOT = Path(__file__).resolve().parents[2]


class Handle:
    def __init__(self, shape, position, orientation=None, scale=(1., 1., 1.)):
        self.prim = shape.GetPrim()
        xf = UsdGeom.Xformable(self.prim)
        self.translate = xf.AddTranslateOp()
        self.orient = xf.AddOrientOp(UsdGeom.XformOp.PrecisionDouble)
        self.scale = xf.AddScaleOp()
        self.set_world_pose(position, orientation)
        self.set_local_scale(scale)

    def set_world_pose(self, position, orientation=None):
        # All builder parents are neutral Xforms, so local and world poses agree.
        self.translate.Set(Gf.Vec3d(*map(float, position)))
        if orientation is not None:
            q = list(map(float, orientation))
            self.orient.Set(Gf.Quatd(q[0], Gf.Vec3d(*q[1:])))
        elif not self.orient.GetAttr().HasAuthoredValueOpinion():
            self.orient.Set(Gf.Quatd(1.))

    def set_local_scale(self, scale):
        self.scale.Set(Gf.Vec3f(*map(float, scale)))


class Context:
    @staticmethod
    def quat_from_z(direction):
        v=np.asarray(direction,dtype=float)
        v=v/max(np.linalg.norm(v),1e-12)
        if v[2]<-.999999:
            return np.array([0.,1.,0.,0.])
        q=np.r_[1+v[2],np.cross([0,0,1],v)]
        return q/max(np.linalg.norm(q),1e-12)

    def __init__(self, stage):
        self.stage = stage
        self.handles = {}
        self.materials = {}
        # Read the literal palette, never execute the Isaac runtime on the host.
        tree = ast.parse((ROOT / 'src/phybench/studio/isaac_runtime.py').read_text(encoding='utf-8'))
        palette = next(n.value for n in tree.body if isinstance(n, ast.Assign)
                       and any(isinstance(t, ast.Name) and t.id == 'COLORS' for t in n.targets))
        self.colors = {ast.literal_eval(k): ast.literal_eval(v.args[0])
                       for k, v in zip(palette.keys, palette.values)}

    def root(self, task):
        path = '/World/Experiments/' + task
        UsdGeom.Xform.Define(self.stage, path)
        return path

    def finish(self, shape, position, color, orientation=None, scale=(1., 1., 1.), **props):
        handle = Handle(shape, position, orientation, scale)
        self.handles[str(shape.GetPath())] = handle
        rgb = self.colors[color]
        UsdGeom.Gprim(shape.GetPrim()).CreateDisplayColorAttr([Gf.Vec3f(*rgb)])
        key = (color, props.get('metallic', 0.), props.get('roughness', .45),props.get('opacity',1.),props.get('emissive',0.))
        if key not in self.materials:
            path = '/World/Looks/Material' + str(len(self.materials))
            mat = UsdShade.Material.Define(self.stage, path)
            shader = UsdShade.Shader.Define(self.stage, path + '/Surface')
            shader.CreateIdAttr('UsdPreviewSurface')
            shader.CreateInput('diffuseColor', Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(*rgb))
            for name, value in zip(('metallic', 'roughness'), key[1:]):
                shader.CreateInput(name, Sdf.ValueTypeNames.Float).Set(float(value))
            shader.CreateInput('opacity',Sdf.ValueTypeNames.Float).Set(float(key[3]))
            shader.CreateInput('emissiveColor',Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(*(np.asarray(rgb)*key[4])))
            mat.CreateSurfaceOutput().ConnectToSource(shader.ConnectableAPI(), 'surface')
            self.materials[key] = mat
        UsdShade.MaterialBindingAPI.Apply(shape.GetPrim()).Bind(self.materials[key])
        return handle

    def box(self, path, position, scale, color, **props):
        shape = UsdGeom.Cube.Define(self.stage, path)
        shape.CreateSizeAttr(1.)
        return self.finish(shape, position, color, scale=scale, **props)

    def cylinder(self, path, position, radius, height, color, orientation=None, **props):
        shape = UsdGeom.Cylinder.Define(self.stage, path)
        shape.CreateRadiusAttr(radius)
        shape.CreateHeightAttr(height)
        shape.CreateAxisAttr('Z')
        return self.finish(shape, position, color, orientation, **props)

    def sphere(self, path, position, radius, color, **props):
        shape = UsdGeom.Sphere.Define(self.stage, path)
        shape.CreateRadiusAttr(radius)
        return self.finish(shape, position, color, **props)


def build(task):
    stage = Usd.Stage.CreateInMemory()
    UsdGeom.SetStageUpAxis(stage, 'Z')
    UsdGeom.SetStageMetersPerUnit(stage, 1.)
    world = UsdGeom.Xform.Define(stage, '/World')
    stage.SetDefaultPrim(world.GetPrim())
    context = Context(stage)
    scene = importlib.import_module(f'phybench.tasks.{task}.isaac_scene').create_scene(context)
    views = {'OverviewCamera': scene.overview_camera}
    if hasattr(scene, 'measurement_camera'):
        views['MeasurementCamera'] = scene.measurement_camera
    if task == "gas_seal_diagnosis":
        from phybench.tasks.gas_seal_diagnosis.robot_free import VISUAL_VIEWS
        views.update({f"Cameras/{key}": scene.camera_view(key) for key in VISUAL_VIEWS})
    for name, (eye, target) in views.items():
        camera = UsdGeom.Camera.Define(stage, '/World/' + name)
        direction = np.asarray(target) - np.asarray(eye)
        up = (0, 1, 0) if np.linalg.norm(np.cross(direction, (0, 0, 1))) < 1e-8 else (0, 0, 1)
        matrix = Gf.Matrix4d().SetLookAt(Gf.Vec3d(*map(float,eye)), Gf.Vec3d(*map(float,target)), Gf.Vec3d(*up))
        camera.AddTransformOp().Set(matrix.GetInverse())
        camera.CreateFocalLengthAttr(28.)
        camera.CreateHorizontalApertureAttr(28.8)
        camera.CreateVerticalApertureAttr(16.2)
        camera.CreateClippingRangeAttr(Gf.Vec2f(.001, 100.))
    light = UsdLux.DomeLight.Define(stage, '/World/Light')
    light.CreateIntensityAttr(700.)
    world.GetPrim().SetCustomDataByKey('source', f'src/phybench/tasks/{task}/isaac_scene.py')
    world.GetPrim().SetCustomDataByKey('purpose', 'Analytic state replay; no solver-driven physics')
    if task == 'gravity':
        from phybench.tasks import get_task
        version = get_task(task).metadata['version']
        stage.GetRootLayer().customLayerData = {
            'task_id': 'gravity', 'task_version': version,
            'contract_document': 'src/phybench/tasks/gravity/README.md',
            'asset_role': 'apparatus review snapshot; no hidden condition',
            'rtx_acceptance': 'not_run_for_' + version,
        }
    return stage, context, scene


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('task', choices=['friction', 'collision_1d', 'refraction', 'gravity'])
    args = parser.parse_args()
    stage, _, _ = build(args.task)
    out = ROOT / f'assets/{args.task}/layouts/{args.task}_scene_layout.usda'
    out.parent.mkdir(parents=True, exist_ok=True)
    staging = out.with_name('.' + out.name + '.new.usda')
    stage.GetRootLayer().Export(str(staging))
    assert Usd.Stage.Open(str(staging))
    staging.replace(out)
    assert Usd.Stage.Open(str(out))
    print(out)
