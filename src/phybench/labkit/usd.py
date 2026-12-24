"""USD authoring helpers shared by the laboratory benches.

Materials come in two render profiles because the real-time RTX translucency
pass renders nested refraction almost black: ``pathtraced`` uses solid
refractive OmniGlass, ``realtime`` keeps glassware thin-walled and draws
liquids as tinted partial-coverage surfaces.
"""

from __future__ import annotations

from pathlib import Path
from typing import Callable

import numpy as np
from pxr import Gf, Sdf, UsdGeom, UsdShade, Vt

from . import geometry as geo


def _vec3_array(values: np.ndarray):
    return Vt.Vec3fArray.FromNumpy(np.ascontiguousarray(values, dtype=np.float32))


def author_mesh(stage, path: str, data: geo.MeshData, material=None, *, double_sided: bool = False):
    mesh = UsdGeom.Mesh.Define(stage, path)
    mesh.CreateSubdivisionSchemeAttr(UsdGeom.Tokens.none)
    mesh.CreateFaceVertexCountsAttr(Vt.IntArray.FromNumpy(np.ascontiguousarray(data.counts, dtype=np.int32)))
    mesh.CreateFaceVertexIndicesAttr(Vt.IntArray.FromNumpy(np.ascontiguousarray(data.indices, dtype=np.int32)))
    update_mesh(mesh, data)
    mesh.SetNormalsInterpolation(UsdGeom.Tokens.vertex)
    if double_sided:
        mesh.CreateDoubleSidedAttr(True)
    if material is not None:
        UsdShade.MaterialBindingAPI.Apply(mesh.GetPrim()).Bind(material)
    return mesh


def update_mesh(mesh, data: geo.MeshData) -> None:
    if data.uvs is not None:
        if np.shape(data.uvs) != (len(data.points), 2) or not np.isfinite(data.uvs).all():
            raise ValueError("vertex UVs must contain one finite pair per point")
        primvar = UsdGeom.PrimvarsAPI(mesh).CreatePrimvar(
            "st", Sdf.ValueTypeNames.TexCoord2fArray, UsdGeom.Tokens.vertex)
        primvar.BlockIndices()
        primvar.Set(Vt.Vec2fArray.FromNumpy(np.ascontiguousarray(data.uvs, dtype=np.float32)))
    else:
        # A changed mesh must not inherit coordinates from its previous shape.
        UsdGeom.PrimvarsAPI(mesh).RemovePrimvar("st")
    mesh.GetPointsAttr().Set(_vec3_array(data.points)) if mesh.GetPointsAttr() else mesh.CreatePointsAttr(_vec3_array(data.points))
    if mesh.GetNormalsAttr():
        mesh.GetNormalsAttr().Set(_vec3_array(data.normals))
    else:
        mesh.CreateNormalsAttr(_vec3_array(data.normals))
    low, high = data.points.min(axis=0), data.points.max(axis=0)
    extent = [Gf.Vec3f(*map(float, low)), Gf.Vec3f(*map(float, high))]
    if mesh.GetExtentAttr():
        mesh.GetExtentAttr().Set(extent)
    else:
        mesh.CreateExtentAttr(extent)


class MaterialLibrary:
    """Material factory with two render profiles.

    ``pathtraced`` uses refractive solid OmniGlass for glassware and liquids.
    ``realtime`` (Agent Studio streaming) keeps glassware thin-walled and draws
    liquids as tinted translucent surfaces, because nested refraction is
    rendered almost black by the real-time RTX translucency pass.
    """

    def __init__(self, stage, looks_path: str, texture_path: Callable[[str], str], *, quality: str = "realtime"):
        if quality not in {"realtime", "pathtraced"}:
            raise ValueError(f"unknown render quality: {quality}")
        self.quality = quality
        self.stage = stage
        self.looks_path = looks_path
        self.texture_path = texture_path
        self._cache: dict[str, UsdShade.Material] = {}
        self._textured_preview_specs = {}
        self.shaders: dict[str, UsdShade.Shader] = {}
        UsdGeom.Scope.Define(stage, looks_path)

    def plastic_shell(self, name, color=(0.09, 0.16, 0.22), **overrides):
        """Opaque moulded housing; callers may retain calibrated legacy colours."""
        return self.preview(name, color, **{"roughness": 0.42, "clearcoat": 0.12, **overrides})

    def brushed_metal(self, name, color=(0.60, 0.64, 0.68), **overrides):
        """Isotropic metal approximation, without claiming a directional scratch map."""
        return self.preview(name, color, **{"roughness": 0.35, "metallic": 1.0, **overrides})

    def glass_window(self, name, color=(0.985, 0.995, 1.0), **overrides):
        """Optical glass; depth is an optical parameter, not a mesh wall constraint."""
        return self.glass(name, color, **{"ior": 1.474, "depth": 0.001, **overrides})

    @property
    def screen_emission_gain(self):
        return 1.5 if self.quality == "realtime" else 2.0

    def screen(self, name, color=(0.02, 0.05, 0.04), **overrides):
        """Dark powered display. Live faces supply their own public readout texture."""
        emission = tuple(v * self.screen_emission_gain for v in color)
        return self.preview(name, color, **{"roughness": 0.65, "emissive": emission, **overrides})

    def rubber_foot(self, name, color=(0.025, 0.025, 0.03), **overrides):
        return self.preview(name, color, **{"roughness": 0.82, "metallic": 0.0, **overrides})

    def preview(
        self,
        name: str,
        color=(0.8, 0.8, 0.8),
        *,
        roughness: float = 0.5,
        metallic: float = 0.0,
        opacity: float = 1.0,
        clearcoat: float = 0.0,
        emissive=(0.0, 0.0, 0.0),
        texture: str | None = None,
        roughness_texture: str | None = None,
        roughness_channel: str = "r",
        cutout: bool = False,
        wrap: str = "clamp",
        fractional: bool = False,
    ) -> UsdShade.Material:
        if roughness_channel not in {"r", "g", "b", "a"}:
            raise ValueError("roughness_channel must be r, g, b or a")
        spec = (tuple(color), roughness, metallic, opacity, clearcoat, tuple(emissive),
                texture, roughness_texture, roughness_channel, cutout, wrap, fractional)
        if name in self._cache:
            if (roughness_texture or name in self._textured_preview_specs) and self._textured_preview_specs.get(name) != spec:
                raise ValueError(f"material {name!r} already exists with different texture settings; use a unique name")
            return self._cache[name]
        roughness_asset = None
        if roughness_texture:
            roughness_asset = str(self.texture_path(roughness_texture))
            if not roughness_asset or (Path(roughness_asset).is_absolute() and not Path(roughness_asset).is_file()):
                raise FileNotFoundError(f"roughness texture not found: {roughness_asset!r}")
        material = UsdShade.Material.Define(self.stage, f"{self.looks_path}/{name}")
        shader = UsdShade.Shader.Define(self.stage, f"{self.looks_path}/{name}/Surface")
        shader.CreateIdAttr("UsdPreviewSurface")
        shader.CreateInput("diffuseColor", Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(*color))
        shader.CreateInput("roughness", Sdf.ValueTypeNames.Float).Set(float(roughness))
        shader.CreateInput("metallic", Sdf.ValueTypeNames.Float).Set(float(metallic))
        shader.CreateInput("clearcoat", Sdf.ValueTypeNames.Float).Set(float(clearcoat))
        shader.CreateInput("clearcoatRoughness", Sdf.ValueTypeNames.Float).Set(0.04)
        shader.CreateInput("emissiveColor", Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(*emissive))
        if opacity < 1.0:
            shader.CreateInput("opacity", Sdf.ValueTypeNames.Float).Set(float(opacity))
            if fractional:
                # Cutout path: RTX real-time blends it as partial coverage
                # instead of routing it through the refractive translucency pass.
                shader.CreateInput("opacityThreshold", Sdf.ValueTypeNames.Float).Set(0.001)
        if texture or roughness_texture:
            reader = UsdShade.Shader.Define(self.stage, f"{self.looks_path}/{name}/StReader")
            reader.CreateIdAttr("UsdPrimvarReader_float2")
            reader.CreateInput("varname", Sdf.ValueTypeNames.Token).Set("st")
        if texture:
            sampler = UsdShade.Shader.Define(self.stage, f"{self.looks_path}/{name}/Texture")
            sampler.CreateIdAttr("UsdUVTexture")
            sampler.CreateInput("file", Sdf.ValueTypeNames.Asset).Set(Sdf.AssetPath(self.texture_path(texture)))
            sampler.CreateInput("sourceColorSpace", Sdf.ValueTypeNames.Token).Set("sRGB")
            sampler.CreateInput("wrapS", Sdf.ValueTypeNames.Token).Set(wrap)
            sampler.CreateInput("wrapT", Sdf.ValueTypeNames.Token).Set(wrap)
            sampler.CreateInput("st", Sdf.ValueTypeNames.Float2).ConnectToSource(reader.ConnectableAPI(), "result")
            sampler.CreateOutput("rgb", Sdf.ValueTypeNames.Float3)
            sampler.CreateOutput("a", Sdf.ValueTypeNames.Float)
            shader.GetInput("diffuseColor").ConnectToSource(sampler.ConnectableAPI(), "rgb")
            if cutout:
                shader.CreateInput("opacity", Sdf.ValueTypeNames.Float).ConnectToSource(sampler.ConnectableAPI(), "a")
                shader.CreateInput("opacityThreshold", Sdf.ValueTypeNames.Float).Set(0.4)
        if roughness_texture:
            sampler = UsdShade.Shader.Define(self.stage, f"{self.looks_path}/{name}/RoughnessTexture")
            sampler.CreateIdAttr("UsdUVTexture")
            sampler.CreateInput("file", Sdf.ValueTypeNames.Asset).Set(Sdf.AssetPath(roughness_asset))
            sampler.CreateInput("sourceColorSpace", Sdf.ValueTypeNames.Token).Set("raw")
            sampler.CreateInput("wrapS", Sdf.ValueTypeNames.Token).Set(wrap)
            sampler.CreateInput("wrapT", Sdf.ValueTypeNames.Token).Set(wrap)
            sampler.CreateInput("fallback", Sdf.ValueTypeNames.Float4).Set(Gf.Vec4f(roughness))
            sampler.CreateInput("st", Sdf.ValueTypeNames.Float2).ConnectToSource(reader.ConnectableAPI(), "result")
            sampler.CreateOutput(roughness_channel, Sdf.ValueTypeNames.Float)
            shader.GetInput("roughness").ConnectToSource(sampler.ConnectableAPI(), roughness_channel)
            self._textured_preview_specs[name] = spec
        material.CreateSurfaceOutput().ConnectToSource(shader.ConnectableAPI(), "surface")
        self._cache[name] = material
        self.shaders[name] = shader
        return material

    def glass(
        self,
        name: str,
        color=(0.98, 0.99, 1.0),
        *,
        ior: float = 1.474,
        roughness: float = 0.0,
        thin_walled: bool = False,
        depth: float = 0.001,
    ) -> UsdShade.Material:
        """RTX OmniGlass with a translucent preview fallback for other delegates."""

        if name in self._cache:
            return self._cache[name]
        material = UsdShade.Material.Define(self.stage, f"{self.looks_path}/{name}")
        shader = UsdShade.Shader.Define(self.stage, f"{self.looks_path}/{name}/OmniGlass")
        shader.CreateImplementationSourceAttr(UsdShade.Tokens.sourceAsset)
        shader.SetSourceAsset(Sdf.AssetPath("OmniGlass.mdl"), "mdl")
        shader.SetSourceAssetSubIdentifier("OmniGlass", "mdl")
        shader.CreateInput("glass_color", Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(*color))
        shader.CreateInput("glass_ior", Sdf.ValueTypeNames.Float).Set(float(ior))
        shader.CreateInput("frosting_roughness", Sdf.ValueTypeNames.Float).Set(float(roughness))
        shader.CreateInput("thin_walled", Sdf.ValueTypeNames.Bool).Set(bool(thin_walled or self.quality == "realtime"))
        shader.CreateInput("depth", Sdf.ValueTypeNames.Float).Set(float(depth))
        for output in (
            material.CreateSurfaceOutput("mdl"),
            material.CreateVolumeOutput("mdl"),
            material.CreateDisplacementOutput("mdl"),
        ):
            output.ConnectToSource(shader.ConnectableAPI(), "out")
        fallback = UsdShade.Shader.Define(self.stage, f"{self.looks_path}/{name}/Preview")
        fallback.CreateIdAttr("UsdPreviewSurface")
        fallback.CreateInput("diffuseColor", Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(*color))
        fallback.CreateInput("opacity", Sdf.ValueTypeNames.Float).Set(0.18)
        fallback.CreateInput("roughness", Sdf.ValueTypeNames.Float).Set(0.02)
        fallback.CreateInput("ior", Sdf.ValueTypeNames.Float).Set(float(ior))
        material.CreateSurfaceOutput().ConnectToSource(fallback.ConnectableAPI(), "surface")
        self._cache[name] = material
        self.shaders[name] = shader
        self.shaders[f"{name}/preview"] = fallback
        return material

    def liquid(self, name: str, color, *, opacity: float = 0.22, ior: float = 1.334, depth: float = 0.02) -> UsdShade.Material:
        if self.quality == "pathtraced":
            return self.glass(name, color, ior=ior, depth=depth)
        return self.preview(name, color, roughness=0.08, opacity=opacity, clearcoat=0.6, fractional=True)

    def set_liquid_color(self, name: str, color, strength: float) -> None:
        if self.quality == "pathtraced":
            self.set_glass_color(name, color, depth=0.02 if strength < 0.05 else 0.012)
            return
        shader = self.shaders[name]
        shader.GetInput("diffuseColor").Set(Gf.Vec3f(*[float(value) for value in color]))
        shader.GetInput("opacity").Set(float(0.07 + 0.65 * np.clip(strength, 0.0, 1.0)))

    def set_preview_color(self, name: str, color, *, emissive=None) -> None:
        """Recolour a preview material that the scene drives at runtime."""

        shader = self.shaders[name]
        shader.GetInput("diffuseColor").Set(Gf.Vec3f(*[float(value) for value in color]))
        if emissive is not None:
            shader.GetInput("emissiveColor").Set(Gf.Vec3f(*[float(value) for value in emissive]))

    def set_glass_color(self, name: str, color, *, depth: float | None = None) -> None:
        shader = self.shaders[name]
        shader.GetInput("glass_color").Set(Gf.Vec3f(*[float(value) for value in color]))
        if depth is not None:
            shader.GetInput("depth").Set(float(depth))
        preview = self.shaders.get(f"{name}/preview")
        if preview is not None:
            preview.GetInput("diffuseColor").Set(Gf.Vec3f(*[float(value) for value in color]))


def place(data: geo.MeshData, x: float = 0.0, y: float = 0.0, z: float = 0.0, *, rotations=()) -> geo.MeshData:
    matrix = np.eye(4)
    for axis, degrees in rotations:
        matrix = geo.rotate(axis, degrees) @ matrix
    return data.transformed(geo.translate(x, y, z) @ matrix)


def knurl(data: geo.MeshData, *, count: int, amplitude: float, z_min: float, z_max: float) -> geo.MeshData:
    points = data.points.copy()
    theta = np.arctan2(points[:, 1], points[:, 0])
    band = (points[:, 2] >= z_min) & (points[:, 2] <= z_max)
    factor = 1.0 + amplitude * np.cos(count * theta)
    points[band, 0] *= factor[band]
    points[band, 1] *= factor[band]
    return geo.MeshData(points, data.counts, data.indices, geo._vertex_normals(points, data.counts, data.indices), data.uvs)



__all__ = ["MaterialLibrary", "author_mesh", "place", "knurl", "update_mesh"]
