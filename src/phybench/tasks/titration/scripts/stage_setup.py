"""Shared Kit-side stage helpers for the titration review tools.

The Agent Studio room (floor, walls, table and lights) is rebuilt here so
offline stills and recorded demos match what the streamed studio shows.
Import this from a script executed inside Isaac Sim, after ``SimulationApp``.
"""

from __future__ import annotations

from pxr import Gf, Sdf, UsdGeom, UsdLux, UsdShade

ROOM_COLORS = {
    "navy": (0.025, 0.055, 0.105),
    "table": (0.22, 0.115, 0.055),
}


def preview_material(stage, path: str, color, roughness: float, metallic: float = 0.0):
    material = UsdShade.Material.Define(stage, path)
    shader = UsdShade.Shader.Define(stage, path + "/Surface")
    shader.CreateIdAttr("UsdPreviewSurface")
    shader.CreateInput("diffuseColor", Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(*color))
    shader.CreateInput("roughness", Sdf.ValueTypeNames.Float).Set(float(roughness))
    shader.CreateInput("metallic", Sdf.ValueTypeNames.Float).Set(float(metallic))
    material.CreateSurfaceOutput().ConnectToSource(shader.ConnectableAPI(), "surface")
    return material


def cube(stage, path: str, position, scale, material) -> None:
    prim = UsdGeom.Cube.Define(stage, path)
    prim.CreateSizeAttr(1.0)
    xform = UsdGeom.Xformable(prim)
    xform.AddTranslateOp().Set(Gf.Vec3d(*position))
    xform.AddScaleOp().Set(Gf.Vec3f(*scale))
    UsdShade.MaterialBindingAPI.Apply(prim.GetPrim()).Bind(material)


def build_room(stage) -> None:
    """Recreate the shared studio room (see phybench.studio.isaac_runtime)."""

    UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)
    UsdGeom.SetStageMetersPerUnit(stage, 1.0)
    navy = preview_material(stage, "/World/Looks/Navy", ROOM_COLORS["navy"], 0.8)
    table = preview_material(stage, "/World/Looks/Table", ROOM_COLORS["table"], 0.42)
    cube(stage, "/World/Room/Floor", (0, 0, -0.08), (8.0, 8.0, 0.12), navy)
    cube(stage, "/World/Room/BackWall", (0, 2.6, 2.1), (8.0, 0.10, 4.4), navy)
    cube(stage, "/World/Room/SideWall", (-3.0, 0.1, 2.1), (0.10, 5.2, 4.4), navy)
    cube(stage, "/World/Room/Table", (0, 0.15, 0.38), (4.5, 2.4, 0.18), table)
    dome = UsdLux.DomeLight.Define(stage, "/World/Lights/Dome")
    dome.CreateIntensityAttr(650.0)
    dome.CreateColorAttr(Gf.Vec3f(0.62, 0.72, 0.92))
    key = UsdLux.RectLight.Define(stage, "/World/Lights/Key")
    key.CreateIntensityAttr(3400.0)
    key.CreateWidthAttr(3.0)
    key.CreateHeightAttr(2.0)
    key.AddTranslateOp().Set(Gf.Vec3f(-1.5, -1.2, 4.5))
    fill = UsdLux.SphereLight.Define(stage, "/World/Lights/WarmFill")
    fill.CreateIntensityAttr(1100.0)
    fill.CreateRadiusAttr(0.42)
    fill.CreateColorAttr(Gf.Vec3f(1.0, 0.68, 0.42))
    fill.AddTranslateOp().Set(Gf.Vec3f(2.3, -1.4, 2.7))


def task_root(stage):
    def root(task: str) -> str:
        path = f"/World/Experiments/{task}"
        UsdGeom.Xform.Define(stage, path)
        return path

    return root


def review_camera(stage, width: int, height: int, path: str = "/World/ReviewCamera"):
    camera = UsdGeom.Camera.Define(stage, path)
    camera.CreateClippingRangeAttr(Gf.Vec2f(0.005, 100.0))
    camera.CreateHorizontalApertureAttr(20.955)
    camera.CreateVerticalApertureAttr(20.955 * height / width)
    camera.CreateFocalLengthAttr(18.147)
    return camera
