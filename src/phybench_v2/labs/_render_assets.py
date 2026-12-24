"""Self-contained geometry, dial texture, and USD panel helpers for phybench_v2.

Migrated from the minimal surface needed by ``phybench_v2.labs.render`` so
``phybench_v2`` has zero imports from the legacy ``phybench`` package.
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import math
from pathlib import Path
import tempfile
from typing import Callable

import numpy as np
from PIL import Image, ImageDraw, ImageFont

# ---------------------------------------------------------------------------
# Minimal mesh geometry & placement helpers
# ---------------------------------------------------------------------------


@dataclass
class MeshData:
    points: np.ndarray
    counts: np.ndarray
    indices: np.ndarray
    normals: np.ndarray
    uvs: np.ndarray | None = None


def merge(*meshes: MeshData) -> MeshData:
    points, counts, indices, normals = [], [], [], []
    uvs_present = any(m.uvs is not None for m in meshes)
    uvs = []
    offset = 0
    for mesh in meshes:
        points.append(mesh.points)
        counts.append(mesh.counts)
        indices.append(mesh.indices + offset)
        normals.append(mesh.normals)
        if uvs_present:
            uvs.append(mesh.uvs if mesh.uvs is not None else np.zeros((len(mesh.points), 2)))
        offset += len(mesh.points)
    return MeshData(
        np.concatenate(points, axis=0),
        np.concatenate(counts, axis=0),
        np.concatenate(indices, axis=0),
        np.concatenate(normals, axis=0),
        np.concatenate(uvs, axis=0) if uvs_present else None,
    )


def rotate(axis: str, degrees: float) -> np.ndarray:
    a = math.radians(degrees)
    c, s = math.cos(a), math.sin(a)
    if axis == "x":
        return np.array([[1.0, 0.0, 0.0], [0.0, c, -s], [0.0, s, c]])
    if axis == "y":
        return np.array([[c, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, c]])
    if axis == "z":
        return np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]])
    raise ValueError(f"unknown rotation axis: {axis!r}")


def place(data: MeshData, x: float = 0.0, y: float = 0.0, z: float = 0.0, *, rotations=()) -> MeshData:
    points = np.asarray(data.points, dtype=float)
    normals = np.asarray(data.normals, dtype=float)
    for axis, deg in rotations:
        mat = rotate(axis, deg)
        points = points @ mat.T
        normals = normals @ mat.T
    points = points + np.array([float(x), float(y), float(z)])
    return MeshData(points, data.counts, data.indices, normals, data.uvs)


def rounded_box(
    size,
    radius: float,
    *,
    corner_segments: int = 5,
    flat_segments: int = 1,
    uv: bool = False,
    uv_tile_size: float = 0.05,
) -> MeshData:
    if uv and (not np.isfinite(uv_tile_size) or uv_tile_size <= 0):
        raise ValueError("uv_tile_size must be a positive finite length")

    half = np.asarray(size, dtype=float) / 2.0
    radius = float(min(radius, *(half * 0.999)))
    core = half - radius

    def axis_values(h: float) -> np.ndarray:
        c = h - radius
        arc = [-(c + radius * math.cos(math.pi / 2.0 * t / corner_segments)) for t in range(corner_segments + 1)]
        middle = list(np.linspace(-c, c, flat_segments + 1))[1:-1]
        return np.asarray(arc + middle + [-value for value in reversed(arc)])

    meshes = []
    for axis in range(3):
        for sign in (-1.0, 1.0):
            others = [index for index in range(3) if index != axis]
            a_values = axis_values(half[others[0]])
            b_values = axis_values(half[others[1]])
            points, normals = [], []
            for b in b_values:
                for a in a_values:
                    position = np.zeros(3)
                    position[axis] = sign * half[axis]
                    position[others[0]] = a
                    position[others[1]] = b
                    inner = np.clip(position, -core, core)
                    direction = position - inner
                    length = np.linalg.norm(direction)
                    if length < 1e-12:
                        direction = np.zeros(3)
                        direction[axis] = sign
                    else:
                        direction /= length
                    points.append(inner + radius * direction)
                    normals.append(direction)
            columns = len(a_values)
            faces = []
            for row in range(len(b_values) - 1):
                for column in range(columns - 1):
                    q = [
                        row * columns + column,
                        row * columns + column + 1,
                        (row + 1) * columns + column + 1,
                        (row + 1) * columns + column,
                    ]
                    handed = np.cross(np.eye(3)[others[0]], np.eye(3)[others[1]])[axis] * sign
                    faces.append(q if handed > 0 else q[::-1])
            faces_array = np.asarray(faces, dtype=np.int64)
            meshes.append(
                MeshData(
                    np.asarray(points),
                    np.full(len(faces_array), 4, dtype=np.int32),
                    faces_array.reshape(-1),
                    np.asarray(normals),
                    np.asarray(points)[:, others] / uv_tile_size if uv else None,
                )
            )
    return merge(*meshes)


def quad(width: float, height: float) -> MeshData:
    """A +Z-facing rectangle in the XY plane with UVs."""
    w, h = width / 2.0, height / 2.0
    points = np.array([(-w, -h, 0.0), (w, -h, 0.0), (w, h, 0.0), (-w, h, 0.0)])
    return MeshData(
        points,
        np.array([4], dtype=np.int32),
        np.array([0, 1, 2, 3], dtype=np.int64),
        np.tile((0.0, 0.0, 1.0), (4, 1)),
        np.array([(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]),
    )


# ---------------------------------------------------------------------------
# Procedural font & analog meter dial textures
# ---------------------------------------------------------------------------


def font(size: int, *, bold: bool = False):
    candidates = [
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        Path("/System/Library/Fonts/Supplemental/Arial Bold.ttf" if bold else "/System/Library/Fonts/Supplemental/Arial.ttf"),
        Path("C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf"),
    ]
    for path in candidates:
        try:
            return ImageFont.truetype(str(path), size)
        except OSError:
            continue
    return ImageFont.load_default()


def centered(draw: ImageDraw.ImageDraw, xy, text: str, face, fill) -> None:
    left, top, right, bottom = draw.textbbox((0, 0), text, font=face)
    draw.text((xy[0] - (right - left) / 2 - left, xy[1] - (bottom - top) / 2 - top), text, font=face, fill=fill)


TEXTURE_VERSION = "v2"
DIAL_WIDTH_M = 0.182
DIAL_HEIGHT_M = 0.126
PX_PER_M = 10000.0
PIVOT_ABOVE_BOTTOM_M = 0.015
SCALE_RADIUS_M = 0.050
SWEEP_DEG = 120.0

METERS = {
    "voltmeter": {"unit": "V", "full_scale": 3.0, "minor": 0.1, "major": 0.5, "decimals": 1},
    "ammeter": {"unit": "A", "full_scale": 0.6, "minor": 0.02, "major": 0.1, "decimals": 1},
}


def needle_angle_deg(value: float, full_scale: float) -> float:
    fraction = min(1.02, max(-0.02, float(value) / float(full_scale)))
    return -SWEEP_DEG / 2.0 + SWEEP_DEG * fraction


def _polar(cx: float, cy: float, radius: float, angle_deg: float) -> tuple[float, float]:
    angle = math.radians(angle_deg)
    return cx + radius * math.sin(angle), cy - radius * math.cos(angle)


def meter_dial(path: Path, *, unit: str, full_scale: float, minor: float, major: float, decimals: int) -> None:
    width, height = int(round(DIAL_WIDTH_M * PX_PER_M)), int(round(DIAL_HEIGHT_M * PX_PER_M))
    image = Image.new("RGBA", (width, height), (250, 249, 241, 255))
    draw = ImageDraw.Draw(image)
    cx, cy = width / 2.0, height - PIVOT_ABOVE_BOTTOM_M * PX_PER_M
    radius = min(SCALE_RADIUS_M * PX_PER_M, width * 0.43, (height - PIVOT_ABOVE_BOTTOM_M * PX_PER_M) * 0.88)
    ink = (24, 26, 30, 255)
    start, end = -SWEEP_DEG / 2.0, SWEEP_DEG / 2.0
    for r in range(int(radius - 40), int(radius - 18)):
        draw.arc((cx - r, cy - r, cx + r, cy + r), 270 + start, 270 + end, fill=(176, 186, 196, 255), width=1)
    draw.arc((cx - radius, cy - radius, cx + radius, cy + radius), 270 + start, 270 + end, fill=ink, width=3)
    steps = int(round(full_scale / minor))
    per_major = int(round(major / minor))
    for index in range(steps + 1):
        value = index * minor
        angle = needle_angle_deg(value, full_scale)
        is_major = index % per_major == 0
        is_half = not is_major and per_major % 2 == 0 and index % (per_major // 2) == 0
        length = 46 if is_major else (32 if is_half else 26)
        width_px = 4 if is_major else (3 if is_half else 2)
        draw.line([_polar(cx, cy, radius, angle), _polar(cx, cy, radius + length, angle)], fill=ink, width=width_px)
        if is_major:
            label = f"{value:.{decimals}f}" if value else "0"
            centered(draw, _polar(cx, cy, radius + 90, angle), label, font(40, bold=True), ink)
    centered(draw, (cx, cy - 0.45 * radius), unit, font(88, bold=True), ink)
    centered(draw, (cx - 0.62 * radius, cy - 0.06 * radius), "DC", font(30), (90, 96, 104, 255))
    centered(draw, (cx + 0.62 * radius, cy - 0.06 * radius), "1.5", font(30), (90, 96, 104, 255))
    draw.rectangle((0, 0, width - 1, height - 1), outline=(60, 64, 70, 255), width=6)
    image.save(path)


def ensure_dial_textures(directory: Path) -> dict[str, Path]:
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    paths = {}
    for name, spec in METERS.items():
        key = f"{name}_dial"
        path = directory / f"{key}_{TEXTURE_VERSION}.png"
        if not path.is_file():
            meter_dial(path, **spec)
        paths[key] = path
    return paths


# ---------------------------------------------------------------------------
# Minimal USD authoring, material library, console host & instrument face
# ---------------------------------------------------------------------------


def _vec3_array(values: np.ndarray):
    from pxr import Vt

    return Vt.Vec3fArray.FromNumpy(np.ascontiguousarray(values, dtype=np.float32))


def update_mesh(mesh, data: MeshData) -> None:
    from pxr import Gf, Sdf, UsdGeom, Vt

    if data.uvs is not None:
        if np.shape(data.uvs) != (len(data.points), 2) or not np.isfinite(data.uvs).all():
            raise ValueError("vertex UVs must contain one finite pair per point")
        primvar = UsdGeom.PrimvarsAPI(mesh).CreatePrimvar(
            "st", Sdf.ValueTypeNames.TexCoord2fArray, UsdGeom.Tokens.vertex
        )
        primvar.BlockIndices()
        primvar.Set(Vt.Vec2fArray.FromNumpy(np.ascontiguousarray(data.uvs, dtype=np.float32)))
    else:
        UsdGeom.PrimvarsAPI(mesh).RemovePrimvar("st")
    if mesh.GetPointsAttr():
        mesh.GetPointsAttr().Set(_vec3_array(data.points))
    else:
        mesh.CreatePointsAttr(_vec3_array(data.points))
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


def author_mesh(stage, path: str, data: MeshData, material=None, *, double_sided: bool = False):
    from pxr import UsdGeom, UsdShade, Vt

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


class MaterialLibrary:
    def __init__(self, stage, looks_path: str, texture_path: Callable[[str], str], *, quality: str = "realtime"):
        from pxr import UsdGeom

        if quality not in {"realtime", "pathtraced"}:
            raise ValueError(f"unknown render quality: {quality}")
        self.quality = quality
        self.stage = stage
        self.looks_path = looks_path
        self.texture_path = texture_path
        self._cache: dict = {}
        self.shaders: dict = {}
        UsdGeom.Scope.Define(stage, looks_path)

    @property
    def screen_emission_gain(self) -> float:
        return 1.5 if self.quality == "realtime" else 2.0

    def rubber_foot(self, name: str, color=(0.025, 0.025, 0.03), **overrides):
        return self.preview(name, color, **{"roughness": 0.82, "metallic": 0.0, **overrides})

    def screen(self, name: str, color=(0.02, 0.05, 0.04), **overrides):
        emission = tuple(v * self.screen_emission_gain for v in color)
        return self.preview(name, color, **{"roughness": 0.65, "emissive": emission, **overrides})

    def preview(
        self,
        name: str,
        color=(0.8, 0.8, 0.8),
        *,
        roughness: float = 0.5,
        metallic: float = 0.0,
        clearcoat: float = 0.0,
        emissive=(0.0, 0.0, 0.0),
        texture: str | None = None,
        wrap: str = "clamp",
    ):
        from pxr import Gf, Sdf, UsdShade

        if name in self._cache:
            return self._cache[name]
        material = UsdShade.Material.Define(self.stage, f"{self.looks_path}/{name}")
        shader = UsdShade.Shader.Define(self.stage, f"{self.looks_path}/{name}/Surface")
        shader.CreateIdAttr("UsdPreviewSurface")
        shader.CreateInput("diffuseColor", Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(*color))
        shader.CreateInput("roughness", Sdf.ValueTypeNames.Float).Set(float(roughness))
        shader.CreateInput("metallic", Sdf.ValueTypeNames.Float).Set(float(metallic))
        shader.CreateInput("clearcoat", Sdf.ValueTypeNames.Float).Set(float(clearcoat))
        shader.CreateInput("clearcoatRoughness", Sdf.ValueTypeNames.Float).Set(0.04)
        shader.CreateInput("emissiveColor", Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(*emissive))
        if texture:
            reader = UsdShade.Shader.Define(self.stage, f"{self.looks_path}/{name}/StReader")
            reader.CreateIdAttr("UsdPrimvarReader_float2")
            reader.CreateInput("varname", Sdf.ValueTypeNames.Token).Set("st")
            sampler = UsdShade.Shader.Define(self.stage, f"{self.looks_path}/{name}/Texture")
            sampler.CreateIdAttr("UsdUVTexture")
            sampler.CreateInput("file", Sdf.ValueTypeNames.Asset).Set(Sdf.AssetPath(self.texture_path(texture)))
            sampler.CreateInput("sourceColorSpace", Sdf.ValueTypeNames.Token).Set("sRGB")
            sampler.CreateInput("wrapS", Sdf.ValueTypeNames.Token).Set(wrap)
            sampler.CreateInput("wrapT", Sdf.ValueTypeNames.Token).Set(wrap)
            sampler.CreateInput("st", Sdf.ValueTypeNames.Float2).ConnectToSource(reader.ConnectableAPI(), "result")
            sampler.CreateOutput("rgb", Sdf.ValueTypeNames.Float3)
            shader.GetInput("diffuseColor").ConnectToSource(sampler.ConnectableAPI(), "rgb")
        material.CreateSurfaceOutput().ConnectToSource(shader.ConnectableAPI(), "surface")
        self._cache[name] = material
        self.shaders[name] = shader
        return material


class ConsoleHost:
    """Minimal USD console host compatible with SharedRenderer and InstrumentFace."""

    def __init__(self, stage, bench_path: str = "/World/Console", *, texture_dir: Path | str | None = None, quality: str = "realtime") -> None:
        from pxr import UsdGeom

        self.stage = stage
        self.bench_path = bench_path
        self.texture_dir = Path(texture_dir) if texture_dir is not None else Path(tempfile.gettempdir()) / "phybench_v2_console"
        self.texture_dir.mkdir(parents=True, exist_ok=True)
        self.instrument_texture_dir = self.texture_dir
        self._textures = ensure_dial_textures(self.texture_dir)
        UsdGeom.Xform.Define(stage, bench_path)
        self.materials = MaterialLibrary(
            stage,
            f"{bench_path}/Looks",
            lambda name: str(self._textures[name].resolve()),
            quality=quality,
        )

    def _mesh(self, rel_path: str, data: MeshData, material=None, *, double_sided: bool = False):
        return author_mesh(self.stage, f"{self.bench_path}/{rel_path}", data, material, double_sided=double_sided)


PAPER = (247, 251, 252)
INK = (13, 34, 52)
TEAL = (0, 84, 98)


def panel_font(draw: ImageDraw.ImageDraw, text: str, maximum: int, width: float, height: float):
    size = int(maximum)
    while size >= 10:
        face = font(size, bold=True)
        x0, y0, x1, y1 = draw.textbbox((0, 0), text, font=face)
        factor = min(width / max(1, x1 - x0), height / max(1, y1 - y0))
        if factor >= 1:
            return face
        size = min(size - 1, int(size * factor))
    raise ValueError("Instrument text does not fit the panel")


def readout_plate(title: str, lines, *, precision: bool = False):
    name = title.upper()
    if any(word in name for word in ("PRESSURE", "DIFFERENTIAL", "VOLT", "CURRENT", "TRANSPORT", "RESISTANCE", "POWER", "TENSION")):
        field, accent = (224, 239, 219), (31, 71, 52)
    elif any(word in name for word in ("TEMP", "THERM", "BALANCE", "MASS", "VOLUME", "FLOW", "CALOR", "CAPACITY", "COLLECTION")):
        field, accent = (244, 240, 220), (92, 53, 23)
    else:
        field, accent = PAPER, TEAL
    image = Image.new("RGB", (1024, 512), (215, 223, 224))
    draw = ImageDraw.Draw(image)
    top = 124 if precision else 142
    draw.rectangle((0, 0, 1023, top), fill=(227, 233, 233))
    draw.rectangle((21, 27, 27, top - 27), fill=accent)
    draw.rounded_rectangle((21, top, 1002, 511), radius=19, fill=field, outline=(62, 76, 78), width=7)
    draw.line((36, top + 8, 988, top + 8), fill=(149, 168, 163), width=3)
    if len(lines) in (2, 3):
        for j in range(1, len(lines)):
            y = int(top + j * (512 - top) / len(lines))
            draw.line((36, y, 988, y), fill=(182, 195, 193), width=2)
    return image, draw, accent


def display_image(title: str, lines):
    image, draw, accent = readout_plate(title, lines)
    centered(draw, (512, 72), title, panel_font(draw, title, 74, 944, 96), accent)
    step = 338 / max(1, len(lines))
    for i, line in enumerate(lines):
        text = str(line)
        max_size = 68 if text.startswith(("NO ", "AWAIT ", "NOT ", "EMPTY")) else (130 if i == 0 else 86)
        face = panel_font(draw, text, max_size, 944, step * 0.76)
        centered(draw, (512, 158 + (i + 0.5) * step), text, face, INK)
    return image


def face_trim(bench, name: str, center, width: float) -> None:
    x, y, z = center
    if width < 0.1 or "label" in name.lower():
        depth = 0.005 if width < 0.18 else 0.008
        shape = rounded_box((width + 0.003, depth, width / 2 + 0.003), 0.001)
        mat = bench.materials.preview("LabelHolder", (0.16, 0.24, 0.26), roughness=0.47)
        bench._mesh(name + "/Backing", place(shape, x, y + 0.00025 + depth / 2, z), mat)
        return
    rim = min(0.005, width * 0.022)
    m = bench.materials
    for part, extra, front, depth, mat in (
        ("Seal", rim * 0.52, 0.00025, 0.001, m.rubber_foot("LCDSeal")),
        ("Chassis", rim, 0.00125, min(0.024, width * 0.082), m.preview("LCDFrame", (0.075, 0.112, 0.134), metallic=0.48, roughness=0.32)),
    ):
        size = (width + 2 * extra, depth, width / 2 + 2 * extra)
        shape = rounded_box(size, min(depth * 0.45, extra), corner_segments=3)
        bench._mesh(name + "/" + part, place(shape, x, y + front + depth / 2, z), mat)


class InstrumentFace:
    def __init__(self, bench, name: str, center, width: float, title: str, lines=(), *, emissive: bool = False, image_theme: str = "light"):
        from pxr import Gf, Sdf, UsdShade

        if image_theme not in {"light", "dark"}:
            raise ValueError("unknown instrument image theme")
        self.bench, self.name, self.title = bench, name, title
        self.center, self.width = tuple(center), width
        self.emissive, self.image_theme = bool(emissive), image_theme
        self.signature = None
        factory = bench.materials.screen if emissive else bench.materials.preview
        self.material = factory(name + "Display", (1, 1, 1), roughness=0.65)
        surface = bench.materials.shaders[name + "Display"]
        base = str(self.material.GetPath())
        reader = UsdShade.Shader.Define(bench.stage, base + "/ST")
        reader.CreateIdAttr("UsdPrimvarReader_float2")
        reader.CreateInput("varname", Sdf.ValueTypeNames.Token).Set("st")
        sampler = UsdShade.Shader.Define(bench.stage, base + "/Texture")
        sampler.CreateIdAttr("UsdUVTexture")
        sampler.CreateInput("sourceColorSpace", Sdf.ValueTypeNames.Token).Set("sRGB")
        sampler.CreateInput("st", Sdf.ValueTypeNames.Float2).ConnectToSource(reader.ConnectableAPI(), "result")
        sampler.CreateOutput("rgb", Sdf.ValueTypeNames.Float3)
        self.file_input = sampler.CreateInput("file", Sdf.ValueTypeNames.Asset)
        surface.GetInput("diffuseColor").ConnectToSource(sampler.ConnectableAPI(), "rgb")
        if emissive:
            emission = UsdShade.Shader.Define(bench.stage, base + "/EmissionTexture")
            emission.CreateIdAttr("UsdUVTexture")
            emission.CreateInput("sourceColorSpace", Sdf.ValueTypeNames.Token).Set("sRGB")
            emission.CreateInput("st", Sdf.ValueTypeNames.Float2).ConnectToSource(reader.ConnectableAPI(), "result")
            gain = bench.materials.screen_emission_gain if image_theme == "dark" else (
                0.16 if bench.materials.quality == "realtime" else 0.22
            )
            emission.CreateInput("scale", Sdf.ValueTypeNames.Float4).Set(Gf.Vec4f(gain, gain, gain, 1))
            emission.CreateOutput("rgb", Sdf.ValueTypeNames.Float3)
            self.emission_file_input = emission.CreateInput("file", Sdf.ValueTypeNames.Asset)
            surface.CreateInput("emissiveColor", Sdf.ValueTypeNames.Color3f).ConnectToSource(
                emission.ConnectableAPI(), "rgb"
            )
        bench._mesh(name + "/Display", place(quad(width, width / 2), *center, rotations=(("x", 90),)), self.material)
        face_trim(bench, name, center, width)
        self.set(lines)

    def set(self, lines) -> None:
        lines = tuple(str(s) for s in lines)
        if lines == self.signature:
            return
        self.signature = lines
        self._bind_image(display_image(self.title, lines), (self.title, lines))

    def _bind_image(self, image: Image.Image, signature) -> None:
        from pxr import Sdf

        digest = hashlib.sha256(image.tobytes() + repr((image.mode, image.size)).encode()).hexdigest()
        directory = Path(
            getattr(self.bench, "instrument_texture_dir", None)
            or getattr(self.bench, "surface_texture_dir", None)
            or Path(tempfile.gettempdir()) / "phybench_v2_instrument_faces_v1"
        )
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / (digest + ".png")
        if not path.exists():
            image.save(path)
        resolver = (
            getattr(self.bench, "instrument_texture_resolver", None)
            or getattr(self.bench, "surface_texture_resolver", None)
            or str
        )
        self.file_input.Set(Sdf.AssetPath(resolver(path)))
        if self.emissive:
            self.emission_file_input.Set(Sdf.AssetPath(resolver(path)))
