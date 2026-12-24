"""USD bench for coffee-cup calorimetry.

Two nested polystyrene cups with a lid and stirrer, two 100 mL beakers holding
the acid and the base, and a liquid-in-glass thermometer whose red column height
follows the private temperature exactly as its scale texture expects (see
``textures.scale_position_m``). Glass is the labkit OmniGlass (thin-walled in
real-time mode), the same material through which the titration meniscus reads.
"""

from __future__ import annotations

from phybench.labkit.asset_finish import author_apparatus_mesh
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import numpy as np
from pxr import Gf, UsdGeom, UsdLux

from phybench.labkit import geometry as geo
from phybench.labkit.usd import MaterialLibrary, author_mesh, place as _at, update_mesh

from .lid import perforated_lid
from .textures import SCALE_LENGTH_M, SCALE_WIDTH_M, ensure_textures, scale_position_m

BENCH_ORIGIN = (0.0, 0.0, 0.47)
BENCH_TOP = 0.04

CUP_CENTER = (0.12, 0.02)
CUP_HEIGHT = 0.085
CUP_TOP_RADIUS = 0.037
CUP_BOTTOM_RADIUS = 0.025
BEAKER_CENTERS = {"acid": (-0.20, -0.01), "base": (-0.08, -0.01)}
BEAKER_RADIUS = 0.026
BEAKER_HEIGHT = 0.072
BEAKER_FLOOR = 0.002
LIQUID_HEIGHT = 50.0e-6 / (3.141592653589793 * (BEAKER_RADIUS - 0.0012) ** 2)
THERMOMETER_BULB_ABOVE = {"acid": 0.004, "base": 0.004, "calorimeter": 0.004}
STEM_RADIUS = 0.0040
BULB_LENGTH = 0.016
SCALE_BOTTOM_ABOVE_BULB = 0.105
COLUMN_RADIUS = 0.0009
PARKED = Gf.Vec3d(0.0, 0.0, -5.0)


def _bench_to_world(point) -> list[float]:
    return [point[0] + BENCH_ORIGIN[0], point[1] + BENCH_ORIGIN[1], point[2] + BENCH_ORIGIN[2]]


def _cylinder(radius: float, height: float, *, segments: int = 48) -> geo.MeshData:
    return geo.lathe([(0.0, 0.0), (radius, 0.0), (radius, height), (0.0, height)], segments=segments)


def column_height(temperature_c: float) -> float:
    """Top of the liquid column above the bulb bottom (thermometer-local z)."""

    return BULB_LENGTH + SCALE_BOTTOM_ABOVE_BULB + scale_position_m(temperature_c)


@dataclass
class LiveHandles:
    thermometer: object = None
    column: object = None
    liquids: dict | None = None
    lid: object = None


class CalorimetryBench:
    """Build the bench and expose the live-state setters used by the scene."""

    def __init__(
        self,
        stage,
        root_path: str,
        *,
        texture_dir: str | Path | None = None,
        texture_resolver: Callable[[Path], str] | None = None,
        quality: str = "realtime",
    ):
        self.surface_texture_dir = texture_dir
        self.surface_texture_resolver = texture_resolver or str
        self.stage = stage
        self.root_path = root_path
        directory = Path(texture_dir) if texture_dir else Path(tempfile.gettempdir()) / "phybench_calorimetry_textures"
        self.texture_files = ensure_textures(directory)
        resolver = texture_resolver or (lambda path: str(path))
        self.materials = MaterialLibrary(
            stage, f"{root_path}/Looks", lambda name: resolver(self.texture_files[name]), quality=quality
        )
        self.quality = quality
        self.bench_path = f"{root_path}/Bench"
        bench = UsdGeom.Xform.Define(stage, self.bench_path)
        bench.AddTranslateOp().Set(Gf.Vec3d(*BENCH_ORIGIN))
        self.live = LiveHandles(liquids={})
        self._place = "calorimeter"
        self._temperature_c = 22.0

    def _materials(self) -> dict:
        m = self.materials
        return {
            "epoxy": m.preview("Bench", (0.035, 0.038, 0.042), roughness=0.62, clearcoat=0.0),
            "tile": m.preview("TileWall", (1, 1, 1), roughness=0.32, clearcoat=0.18, texture="tile_wall", wrap="repeat"),
            "foam": m.preview("Polystyrene", (0.96, 0.96, 0.94), roughness=0.85),
            "lid": m.preview("Lid", (0.90, 0.91, 0.92), roughness=0.5),
            "glass": m.glass("Borosilicate", (0.985, 0.995, 1.0), ior=1.474, depth=0.004),
            "liquid": m.liquid("Solution", (0.93, 0.96, 1.0), ior=1.334, depth=0.02),
            "scale": m.preview("ThermometerScale", (1, 1, 1), roughness=0.5, texture="thermometer_scale"),
            "column": m.preview("AlcoholColumn", (0.80, 0.06, 0.05), roughness=1.0),
            "steel": m.preview("Steel", (0.72, 0.73, 0.74), roughness=0.22, metallic=1.0),
            "cap": m.preview("Cap", (0.07, 0.08, 0.09), roughness=0.35),
            "label_hcl": m.preview("LabelHCl", (1, 1, 1), roughness=0.55, texture="label_hcl"),
            "label_naoh": m.preview("LabelNaOH", (1, 1, 1), roughness=0.55, texture="label_naoh"),
        }

    def _mesh(self, relative: str, data: geo.MeshData, material, **kwargs):
        return author_apparatus_mesh(self, relative, data, material, **kwargs)

    def build(self) -> "CalorimetryBench":
        self.m = self._materials()
        self.build_environment()
        self.build_calorimeter()
        self.build_beakers()
        self.build_thermometer()
        # Adjustable laboratory clamp supports the thermometer in every vessel.
        self._mesh("ProbeStand/Base",_at(_cylinder(.020,.006),.07,0,BENCH_TOP),self.m['cap'])
        post=self._mesh("ProbeStand/Post",_cylinder(.002,1.),self.m['steel'])
        self.probe_post=UsdGeom.Xformable(post).AddTranslateOp()
        self.probe_post_scale=UsdGeom.Xformable(post).AddScaleOp()
        arm=self._mesh("ProbeStand/Arm",_at(geo.rounded_box((.070,.004,.004),.001),.035,0,0),self.m['steel'])
        self.probe_arm=UsdGeom.Xformable(arm).AddTranslateOp()
        self.probe_base=UsdGeom.Xformable(self.stage.GetPrimAtPath(self.bench_path+'/ProbeStand/Base')).AddTranslateOp()
        clamp=self._mesh("ProbeStand/Clamp",geo.lathe([(.004,0),(.006,0),(.006,.008),(.004,.008)],closed_profile=True),self.m['cap'])
        self.probe_clamp=UsdGeom.Xformable(clamp).AddTranslateOp()
        self.build_lights()
        self.set_state("calorimeter", 22.0, mixed=False)
        return self

    def build_environment(self) -> None:
        m = self.m
        # Same footprint as the titration bench: the glossy top must reflect wall, not the void past its ends.
        self._mesh("Environment/BenchTop", _at(geo.rounded_box((4.20, 0.95, BENCH_TOP), 0.006, corner_segments=4), 0.0, 0.0, BENCH_TOP / 2.0), m["epoxy"])
        wall = geo.quad(4.20, 1.60)
        wall.uvs = wall.uvs * np.array([12.0, 4.6])
        self._mesh("Environment/TileWall", _at(wall, 0.0, 0.470, BENCH_TOP + 0.80, rotations=(("x", 90.0),)), m["tile"])

    def build_calorimeter(self) -> None:
        m = self.m
        cx, cy = CUP_CENTER
        outer = [(0.0, 0.0), (CUP_BOTTOM_RADIUS, 0.0), (CUP_TOP_RADIUS, CUP_HEIGHT), (CUP_TOP_RADIUS + 0.003, CUP_HEIGHT + 0.004)]
        profile = geo.glass_wall_profile(outer, 0.004, rim_segments=3)
        for index, (scale, lift) in enumerate(((1.0, 0.0), (0.80, 0.008))):
            cup = [(radius * scale, z + lift) for radius, z in profile]
            self._mesh(f"Calorimeter/Cup{index}", _at(geo.lathe(cup, segments=64), cx, cy, BENCH_TOP), m["foam"])
        # Three foam spacers seat the inner cup above the outer 4 mm floor.
        for index, angle in enumerate((0, 2*np.pi/3, 4*np.pi/3)):
            self._mesh(f"Calorimeter/Spacer{index}",
                       _at(_cylinder(.003,.008),cx+.012*np.cos(angle),cy+.012*np.sin(angle),BENCH_TOP+.004),m['foam'])
        # Integrate the inner tapered cup to place the actual 100 mL fill.
        r0=(CUP_BOTTOM_RADIUS-.004)*.80
        slope=(CUP_TOP_RADIUS-CUP_BOTTOM_RADIUS)*.80/CUP_HEIGHT
        lo,hi=0.,CUP_HEIGHT-.004
        for _ in range(48):
            h=(lo+hi)/2
            volume=np.pi*(r0*r0*h+r0*slope*h*h+slope*slope*h**3/3)
            if volume<100e-6: lo=h
            else: hi=h
        h=(lo+hi)/2
        liquid=geo.lathe([(0,0),(r0,0),(r0+slope*h,h),(0,h)],segments=64)
        self.mixed_liquid=self._mesh("Calorimeter/Solution",_at(liquid,cx,cy,BENCH_TOP+.012),m['liquid'])
        lid = UsdGeom.Xform.Define(self.stage, f"{self.bench_path}/Calorimeter/Lid")
        self.live.lid = lid.AddTranslateOp()
        disc = perforated_lid(CUP_TOP_RADIUS + .006,.006,[(-.012,0,.005),(.018,0,.0025)])
        self._mesh("Calorimeter/Lid/Disc", disc, m["lid"])
        stirrer = geo.tube([(0.018, 0.0, -.065), (0.018, 0.0, 0.060), (0.018, 0.0, 0.075)], 0.0018, segments=12)
        stir=self._mesh("Calorimeter/Stirrer", stirrer,m["steel"])
        self.stirrer_pose=UsdGeom.Xformable(stir).AddTranslateOp()
        # Park the detached lid flat; stirrer rests horizontally on the table.
        self.stirrer_rotate=UsdGeom.Xformable(stir).AddRotateYOp()
        sleeve=geo.lathe([(.0041,0),(.006,0),(.006,.018),(.0041,.018)],closed_profile=True)
        self._mesh("Calorimeter/Lid/ProbeSleeve",_at(sleeve,-.012,0,0),m["cap"])

    def build_beakers(self) -> None:
        m = self.m
        for name, (x, y) in BEAKER_CENTERS.items():
            root = f"Beakers/{name.title()}"
            outer = [(0.0, 0.0), (BEAKER_RADIUS - 0.002, 0.0), (BEAKER_RADIUS, 0.003), (BEAKER_RADIUS, BEAKER_HEIGHT)]
            wall = geo.glass_wall_profile(outer, 0.0012, rim_segments=4)
            self._mesh(f"{root}/Glass", _at(geo.lathe(wall, segments=64), x, y, BENCH_TOP), m["glass"])
            liquid = UsdGeom.Xform.Define(self.stage, f"{self.bench_path}/{root}/Liquid")
            self.live.liquids[name] = liquid.AddTranslateOp()
            self._mesh(f"{root}/Liquid/Body", _cylinder(BEAKER_RADIUS - 0.0014, LIQUID_HEIGHT), m["liquid"])
            band = geo.lathe([(BEAKER_RADIUS + 0.0004, 0.030), (BEAKER_RADIUS + 0.0004, 0.058)], segments=40, theta_start=np.radians(-145.0), theta_end=np.radians(-35.0), uv=True)
            self._mesh(f"{root}/Label", _at(band, x, y, BENCH_TOP), m[f"label_{'hcl' if name == 'acid' else 'naoh'}"], double_sided=True)

    def build_thermometer(self) -> None:
        m = self.m
        thermometer = UsdGeom.Xform.Define(self.stage, f"{self.bench_path}/Thermometer")
        self.live.thermometer = thermometer.AddTranslateOp()
        total = BULB_LENGTH + SCALE_BOTTOM_ABOVE_BULB + SCALE_LENGTH_M + 0.03
        stem = [(0.0, 0.0), (0.0030, 0.0), (0.0045, 0.006), (0.0045, BULB_LENGTH - 0.002), (STEM_RADIUS, BULB_LENGTH), (STEM_RADIUS, total), (0.0, total + 0.003)]
        # Rear glass shell leaves the front reading window unobstructed. An
        # enclosing cylindrical lens produced two apparent column boundaries.
        self._mesh("Thermometer/Glass", geo.lathe(stem[:-1], segments=40,
                   theta_start=0.0, theta_end=np.pi), m["glass"])
        bulb = geo.lathe([(0.0, 0.0), (0.0026, 0.0), (0.0038, 0.006), (0.0038, BULB_LENGTH - 0.003), (0.0, BULB_LENGTH)], segments=32)
        self._mesh("Thermometer/Bulb", bulb, m["column"])
        plate = geo.quad(SCALE_WIDTH_M, SCALE_LENGTH_M)
        plate_z = BULB_LENGTH + SCALE_BOTTOM_ABOVE_BULB + SCALE_LENGTH_M / 2.0
        # The scale board sits behind and to the left of the capillary, facing the viewer (-Y); its ticks end at the column.
        self._mesh("Thermometer/Scale", _at(plate, -SCALE_WIDTH_M / 2.0 - 0.0005, 0.0046, plate_z, rotations=(("x", 90.0),)), m["scale"])
        self.live.column = self._mesh("Thermometer/Column", self._column_mesh(22.0), m["column"])
        self._mesh("Thermometer/Cap", _at(_cylinder(0.0048, 0.012), 0.0, 0.0, total - 0.006), m["cap"])

    def _column_mesh(self, temperature_c: float) -> geo.MeshData:
        top = column_height(temperature_c)
        # A flat matte front produces one horizontal top at the calibrated
        # height, without the highlight/refraction of a rounded capillary.
        bottom = BULB_LENGTH - .001
        height = top - bottom
        return _at(geo.quad(2 * COLUMN_RADIUS, height), 0.0, -.0042,
                   bottom + height / 2, rotations=(("x", 90.0),))

    def build_lights(self) -> None:
        softbox = UsdLux.RectLight.Define(self.stage, f"{self.bench_path}/Lights/Softbox")
        softbox.CreateIntensityAttr(8200.0)
        softbox.CreateWidthAttr(1.1)
        softbox.CreateHeightAttr(0.6)
        softbox.CreateColorAttr(Gf.Vec3f(1.0, 0.975, 0.94))
        UsdGeom.Xformable(softbox.GetPrim()).AddTranslateOp().Set(Gf.Vec3d(0.0, 0.0, 1.15))
        fill = UsdLux.RectLight.Define(self.stage, f"{self.bench_path}/Lights/FrontFill")
        fill.CreateIntensityAttr(2400.0)
        fill.CreateWidthAttr(0.8)
        fill.CreateHeightAttr(0.5)
        fill.CreateColorAttr(Gf.Vec3f(0.92, 0.96, 1.0))
        xform = UsdGeom.Xformable(fill.GetPrim())
        xform.AddTranslateOp().Set(Gf.Vec3d(0.05, -0.85, 0.52))
        xform.AddRotateXOp().Set(78.0)

    # -- live state ------------------------------------------------------------
    def _thermometer_origin(self, place: str) -> tuple[float, float, float]:
        if place == "calorimeter":
            x, y = CUP_CENTER
            x -= 0.012
            floor = BENCH_TOP + 0.012
        else:
            x, y = BEAKER_CENTERS[place]
            floor = BENCH_TOP + BEAKER_FLOOR
        return x, y, floor + THERMOMETER_BULB_ABOVE[place]

    def set_state(self, place: str, temperature_c: float, *, mixed: bool) -> None:
        self._place = place if place in THERMOMETER_BULB_ABOVE else "calorimeter"
        self._temperature_c = float(temperature_c)
        self.live.thermometer.Set(Gf.Vec3d(*self._thermometer_origin(self._place)))
        update_mesh(self.live.column, self._column_mesh(self._temperature_c))
        x,y,z=self._thermometer_origin(self._place)
        clamp_z=z+.115
        self.probe_post.Set(Gf.Vec3d(x+.07,y,BENCH_TOP+.006))
        self.probe_post_scale.Set(Gf.Vec3f(1,1,clamp_z-BENCH_TOP-.006))
        self.probe_arm.Set(Gf.Vec3d(x,y,clamp_z))
        self.probe_base.Set(Gf.Vec3d(x,y,0))
        self.probe_clamp.Set(Gf.Vec3d(x,y,clamp_z-.004))
        UsdGeom.Imageable(self.mixed_liquid).GetVisibilityAttr().Set('inherited' if mixed else 'invisible')
        for name, (x, y) in BEAKER_CENTERS.items():
            # Poured liquids are parked out of sight rather than hidden: visibility edits ghost in real-time RTX.
            self.live.liquids[name].Set(PARKED if mixed else Gf.Vec3d(x, y, BENCH_TOP + BEAKER_FLOOR))
        cx, cy = CUP_CENTER
        self.live.lid.Set(Gf.Vec3d(cx, cy, BENCH_TOP + CUP_HEIGHT + .008 + .004 + .002*np.sin(np.pi/3)) if mixed else Gf.Vec3d(cx + 0.11, cy + 0.10, BENCH_TOP))
        self.stirrer_rotate.Set(0 if mixed else 90)
        self.stirrer_pose.Set(Gf.Vec3d(cx,cy,BENCH_TOP+CUP_HEIGHT+.008+.004+.002*np.sin(np.pi/3)) if mixed else Gf.Vec3d(cx+.11,cy-.08,BENCH_TOP+.0198))

    # -- cameras (world coordinates) --------------------------------------------
    def camera_view(self, view: str):
        if view == "overview":
            return _bench_to_world((0.26, -0.84, 0.52)), _bench_to_world((-0.04, 0.0, 0.20))
        if view == "calorimeter":
            cx, cy = CUP_CENTER
            return _bench_to_world((cx + 0.04, cy - 0.32, BENCH_TOP + 0.24)), _bench_to_world((cx, cy, BENCH_TOP + 0.09))
        if view == "thermometer":
            x, y, z = self._thermometer_origin(self._place)
            top = z + column_height(self._temperature_c)
            return _bench_to_world((x - 0.006, y - 0.070, top)), _bench_to_world((x - 0.006, y, top))
        raise ValueError(f"unknown calorimetry camera view: {view}")


__all__ = ["BENCH_ORIGIN", "CalorimetryBench", "column_height"]
