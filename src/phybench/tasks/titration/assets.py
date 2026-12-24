"""USD titration bench: authored meshes, MDL glass and live instrument state.

All geometry is generated from real laboratory dimensions (metres):

* 50 mL Class-A burette, 10.8 mm bore, PTFE stopcock, Schellbach stripe and a
  0.1 mL enamel scale; the titrant column carries a concave meniscus.
* 250 mL low-form borosilicate beaker with pour spout and white graduations.
* Magnetic stirrer with ceramic top plate, knurled knobs and PTFE stir bar.
* Bench pH meter with tilted LCD (live seven-segment digits), keypad, BNC
  cable and a combination glass electrode on a swing-arm holder.
* Cast-iron retort stand with a vinyl-jawed burette clamp, reagent bottles,
  indicator dropper bottles, wash bottle, volumetric pipette and a tiled wall.

Only :mod:`pxr` is required, so the same builder serves the Agent Studio
runtime, the offline showcase renderer and the asset exporter.
"""

from __future__ import annotations

from phybench.labkit.asset_finish import author_apparatus_mesh
import math
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import numpy as np
from pxr import Gf, UsdGeom, UsdLux

from phybench.labkit.usd import MaterialLibrary, author_mesh, knurl as _knurl, place as _at, update_mesh

from . import geometry as geo
from .textures import BURETTE_SCALE_ARC_M, BURETTE_SCALE_MARGIN_BOTTOM_M, BURETTE_SCALE_MARGIN_TOP_M, ensure_textures

# ---------------------------------------------------------------------------
# Layout (bench-local metres; the bench group is lifted onto the lab table).

BENCH_ORIGIN = (0.0, 0.0, 0.47)
BENCH_TOP = 0.04

STIRRER_CENTER = (0.0, 0.03)
STIRRER_BODY = (0.150, 0.200, 0.062)
PLATE_TOP = BENCH_TOP + 0.068

BEAKER_CENTER = (0.0, 0.055)
BEAKER_OUTER_R = 0.0350
BEAKER_WALL = 0.0016
BEAKER_BASE = 0.0022
BEAKER_HEIGHT = 0.095
BEAKER_INNER_R = BEAKER_OUTER_R - BEAKER_WALL
LIQUID_BOTTOM = PLATE_TOP + BEAKER_BASE

BURETTE_AXIS = (-0.013, 0.048)
BURETTE_OUTER_R = 0.0066
BURETTE_INNER_R = 0.0054
BURETTE_TIP_Z = PLATE_TOP + 0.077
STOPCOCK_Z = BURETTE_TIP_Z + 0.077
MAIN_TUBE_START_Z = STOPCOCK_Z + 0.043
BURETTE_50_Z = MAIN_TUBE_START_Z + 0.030
BURETTE_GRADUATED_M = 50e-6 / (math.pi * BURETTE_INNER_R ** 2)
BURETTE_0_Z = BURETTE_50_Z + BURETTE_GRADUATED_M
BURETTE_TOP_Z = BURETTE_0_Z + 0.055

ROD_XY = (0.0, 0.262)
SHELF_Z = BURETTE_TOP_Z + 0.12
MENISCUS_RISE_M = 0.0018
CLAMP_Z = BURETTE_0_Z + .030

PH_METER_CENTER = (0.255, 0.035)
PH_DISPLAY_TILT_DEG = 38.0
ELECTRODE_XY = (0.019, 0.073)
ELECTRODE_BULB_Z = LIQUID_BOTTOM + 0.0065

ROOT_SCOPE = "Bench"
LIT = Gf.Vec3d(0.0, 0.0, 0.0)
PARKED = Gf.Vec3d(0.0, 0.0, -2.0)


def burette_z(reading_ml: float) -> float:
    """World-local height of a burette reading (0 mL at the top)."""

    reading = float(np.clip(reading_ml, 0.0, 50.0))
    return BURETTE_0_Z - reading / 50.0 * BURETTE_GRADUATED_M


def beaker_liquid_height(volume_ml: float) -> float:
    return max(0.0, float(volume_ml)) * 1e-6 / (math.pi * BEAKER_INNER_R ** 2)


def _bench_to_world(point) -> tuple[float, float, float]:
    return (point[0] + BENCH_ORIGIN[0], point[1] + BENCH_ORIGIN[1], point[2] + BENCH_ORIGIN[2])


def _front_arc(center_deg: float, half_width_deg: float) -> tuple[float, float]:
    return math.radians(center_deg - half_width_deg), math.radians(center_deg + half_width_deg)


SEGMENT_PATTERNS = {
    "0": "abcdef", "1": "bc", "2": "abged", "3": "abgcd", "4": "fgbc", "5": "afgcd",
    "6": "afgecd", "7": "abc", "8": "abcdefg", "9": "abfgcd", "-": "g", " ": "",
}


@dataclass
class LiveHandles:
    burette_liquid: object = None
    solution: object = None
    stir_bar_xform: object = None
    drop_xform: object = None
    drop_prim: object = None
    digits: list = None
    decimal_point: object = None
    meniscus: object = None


class TitrationBench:
    """Build the apparatus under ``root_path`` and expose live-state setters."""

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
        directory = Path(texture_dir) if texture_dir else Path(tempfile.gettempdir()) / "phybench_titration_textures"
        self.texture_files = ensure_textures(directory, graduated_length_m=BURETTE_GRADUATED_M)
        resolver = texture_resolver or (lambda path: str(path))
        self.materials = MaterialLibrary(stage, f"{root_path}/Looks", lambda name: resolver(self.texture_files[name]), quality=quality)
        self.quality = quality
        self.bench_path = f"{root_path}/{ROOT_SCOPE}"
        bench = UsdGeom.Xform.Define(stage, self.bench_path)
        bench.AddTranslateOp().Set(Gf.Vec3d(*BENCH_ORIGIN))
        self.live = LiveHandles(digits=[])
        self._burette_level = 0.0
        self._stir_angle = 0.0

    # -- materials -----------------------------------------------------
    def _m(self):
        m = self.materials
        return {
            "glass": m.glass("Borosilicate", (0.985, 0.995, 1.0), ior=1.474, depth=0.004),
            "titrant": m.liquid("TitrantNaOH", (0.80, 0.88, 0.95), opacity=0.30, ior=1.335, depth=0.01),
            "solution": m.liquid("Solution", (0.97, 0.985, 1.0), ior=1.334, depth=0.02),
            "meniscus": m.preview("MeniscusShadow", (0.05, 0.07, 0.09), roughness=0.25, clearcoat=0.5),
            "amber": m.glass("AmberGlass", (0.55, 0.26, 0.05), ior=1.52, depth=0.003),
            "ptfe": m.preview("PTFE", (0.93, 0.93, 0.91), roughness=0.38),
            "ptfe_blue": m.preview("PTFEBlue", (0.10, 0.32, 0.72), roughness=0.35, clearcoat=0.2),
            "enamel_white": m.preview("EnamelWhite", (0.95, 0.95, 0.93), roughness=0.45),
            "schellbach_blue": m.preview("SchellbachBlue", (0.03, 0.20, 0.72), roughness=0.4),
            "stainless": m.preview("BrushedStainless", (0.72, 0.73, 0.74), roughness=0.22, metallic=1.0),
            "cast_iron": m.preview("HammerTone", (0.10, 0.12, 0.13), roughness=0.55, metallic=0.35, clearcoat=0.3),
            "vinyl": m.preview("VinylJaw", (0.08, 0.36, 0.30), roughness=0.55),
            "epoxy": m.preview("EpoxyBench", (0.035, 0.038, 0.042), roughness=0.62, clearcoat=0.0),
            "powder_grey": m.preview("PowderCoatGrey", (0.80, 0.81, 0.82), roughness=0.42, clearcoat=0.2),
            "ceramic": m.preview("CeramicTop", (0.95, 0.95, 0.94), roughness=0.18, clearcoat=0.8),
            "dark_plastic": m.preview("DarkPlastic", (0.07, 0.08, 0.09), roughness=0.35, clearcoat=0.3),
            "meter_plastic": m.preview("MeterShell", (0.90, 0.91, 0.92), roughness=0.33, clearcoat=0.4),
            "rubber": m.preview("Rubber", (0.02, 0.02, 0.022), roughness=0.8),
            "cap_blue": m.preview("CapBlue", (0.05, 0.22, 0.60), roughness=0.4),
            "cap_red": m.preview("CapRed", (0.62, 0.06, 0.05), roughness=0.4),
            "hdpe": m.preview("WashBottle", (0.92, 0.93, 0.90), roughness=0.5, opacity=0.9),
            "lcd_segment": m.preview("LcdSegment", (0.03, 0.04, 0.035), roughness=0.4),
            "gold": m.preview("BncGold", (0.85, 0.66, 0.30), roughness=0.25, metallic=1.0),
            "led_green": m.preview("LedGreen", (0.1, 0.9, 0.3), emissive=(0.1, 3.0, 0.8)),
            "kcl": m.liquid("KClFill", (0.95, 0.93, 0.80), opacity=0.35, ior=1.34, depth=0.01),
            "epoxy_electrode": m.preview("ElectrodeCap", (0.03, 0.03, 0.035), roughness=0.3, clearcoat=0.5),
            "burette_scale": m.preview("BuretteScale", (1, 1, 1), roughness=0.5, texture="burette_scale", cutout=True),
            "beaker_print": m.preview("BeakerPrint", (1, 1, 1), roughness=0.5, texture="beaker_print", cutout=True),
            "tile": m.preview("TileWall", (1, 1, 1), roughness=0.32, clearcoat=0.18, texture="tile_wall", wrap="repeat"),
            "lcd": m.preview("LcdBackground", (1, 1, 1), roughness=0.35, texture="lcd_background", emissive=(0.05, 0.06, 0.05)),
            "keypad": m.preview("Keypad", (1, 1, 1), roughness=0.4, texture="ph_meter_panel"),
            "fascia": m.preview("StirrerFascia", (1, 1, 1), roughness=0.35, texture="stirrer_fascia"),
            "record": m.preview("LabRecord", (1, 1, 1), roughness=0.8, texture="lab_record"),
        }

    def _label(self, name: str):
        return self.materials.preview(f"Label_{name}", (1, 1, 1), roughness=0.55, texture=f"label_{name}")

    def _mesh(self, relative: str, data: geo.MeshData, material, **kwargs):
        return author_apparatus_mesh(self, relative, data, material, **kwargs)

    # -- build ---------------------------------------------------------
    def build(self) -> "TitrationBench":
        self.m = self._m()
        self.build_environment()
        self.build_stand()
        self.build_stirrer()
        self.build_beaker()
        self.build_burette()
        self.build_ph_meter()
        self.build_electrode()
        self.build_reagents()
        self.build_lights()
        self.set_burette_level(0.0)
        self.set_solution(0.0, (0.97, 0.985, 1.0), 0.0)
        self.set_ph_display(None)
        return self

    def build_environment(self) -> None:
        m = self.m
        self._mesh("Environment/BenchTop", _at(geo.rounded_box((4.20, 0.95, BENCH_TOP), 0.006, corner_segments=4), 0.0, 0.0, BENCH_TOP / 2.0), m["epoxy"])
        wall = geo.quad(4.20, 1.60)
        wall.uvs = wall.uvs * np.array([12.0, 4.6])
        self._mesh("Environment/TileWall", _at(wall, 0.0, 0.470, BENCH_TOP + 0.80, rotations=(("x", 90.0),)), m["tile"])
        self._mesh("Environment/Shelf", _at(geo.rounded_box((1.30, 0.13, 0.012), 0.003), -0.05, 0.39, SHELF_Z - 0.006), m["stainless"])
        for x in (-0.65, 0.55):
            self._mesh(f"Environment/ShelfBracket{'L' if x < 0 else 'R'}", _at(geo.rounded_box((0.010, 0.125, 0.08), 0.002), x, 0.4075, SHELF_Z - 0.052), m["stainless"])
        record = geo.quad(0.21, 0.297)
        self._mesh("Environment/LabRecord", _at(record, -0.36, -0.20, BENCH_TOP + 0.00025, rotations=(("z", 8.0),)), m["record"])

    def build_stand(self) -> None:
        m = self.m
        rx, ry = ROD_XY
        self._mesh("Stand/Base", _at(geo.rounded_box((0.20, 0.155, 0.013), 0.005), 0.0, 0.222, BENCH_TOP + 0.0065), m["cast_iron"])
        for x in (-0.085, 0.085):
            self._mesh(f"Stand/Foot{'L' if x < 0 else 'R'}", _at(geo.lathe([(0, 0), (0.008, 0), (0.008, 0.003), (0, 0.003)], segments=24), x, 0.165, BENCH_TOP - 0.0025), m["rubber"])
        self._mesh("Stand/RodBoss", _at(geo.lathe([(0, 0), (0.014, 0), (0.014, 0.016), (0.009, 0.020), (0, 0.020)], segments=48), rx, ry, BENCH_TOP + 0.013), m["cast_iron"])
        rod_top = BURETTE_TOP_Z + 0.05
        rod = geo.lathe([(0, 0), (0.0063, 0), (0.0063, rod_top - BENCH_TOP - 0.035), (0.0055, rod_top - BENCH_TOP - 0.031), (0, rod_top - BENCH_TOP - 0.031)], segments=48)
        self._mesh("Stand/Rod", _at(rod, rx, ry, BENCH_TOP + 0.03), m["stainless"])
        # Burette clamp: boss collar, thumb screw, arm and vinyl-coated jaws.
        self._mesh("Stand/Clamp/Collar", _at(geo.rounded_box((0.030, 0.028, 0.030), 0.004), rx, ry, CLAMP_Z), m["cast_iron"])
        screw = geo.lathe([(0, 0), (0.0035, 0), (0.0035, 0.018), (0, 0.018)], segments=20)
        self._mesh("Stand/Clamp/ThumbScrew", _at(screw, rx + 0.015, ry, CLAMP_Z, rotations=(("y", 90.0),)), m["stainless"])
        wing = geo.rounded_box((0.006, 0.030, 0.012), 0.002)
        self._mesh("Stand/Clamp/ThumbWing", _at(wing, rx + 0.035, ry, CLAMP_Z), m["cast_iron"])
        bx, by = BURETTE_AXIS
        start = np.array([rx, ry - 0.012, CLAMP_Z])
        end = np.array([bx, by + 0.016, CLAMP_Z])
        length = float(np.linalg.norm(end - start))
        yaw = math.degrees(math.atan2(end[1] - start[1], end[0] - start[0]))
        arm = geo.rounded_box((length, 0.011, 0.009), 0.003)
        mid = (start + end) / 2.0
        self._mesh("Stand/Clamp/Arm", _at(arm, mid[0], mid[1], mid[2], rotations=(("z", yaw),)), m["stainless"])
        self._mesh("Stand/Clamp/JawBlock", _at(geo.rounded_box((0.030, 0.012, 0.018), 0.003), bx, by + 0.018, CLAMP_Z), m["cast_iron"])
        radius = BURETTE_OUTER_R + 0.0026
        for side, sign in (("L", -1.0), ("R", 1.0)):
            for dz in (-0.006, 0.006):
                angles = np.linspace(math.radians(90.0), math.radians(90.0 + sign * 150.0), 18)
                path = [(bx + radius * math.cos(a), by + radius * math.sin(a), CLAMP_Z + dz) for a in angles]
                path.insert(0, (bx + sign * 0.009, by + 0.018, CLAMP_Z + dz))
                self._mesh(f"Stand/Clamp/Jaw{side}{'Lo' if dz < 0 else 'Hi'}", geo.tube(path, 0.0026, segments=14), m["vinyl"])

    def build_stirrer(self) -> None:
        m = self.m
        cx, cy = STIRRER_CENTER
        w, d, h = STIRRER_BODY
        self._mesh("Stirrer/Body", _at(geo.rounded_box((w, d, h), 0.010, corner_segments=6), cx, cy, BENCH_TOP + h / 2.0), m["powder_grey"])
        self._mesh("Stirrer/PlateBezel", _at(geo.rounded_box((0.140, 0.140, 0.004), 0.004), BEAKER_CENTER[0], BEAKER_CENTER[1], BENCH_TOP + h + 0.001), m["dark_plastic"])
        self._mesh("Stirrer/CeramicPlate", _at(geo.rounded_box((0.132, 0.132, 0.006), 0.003), BEAKER_CENTER[0], BEAKER_CENTER[1], PLATE_TOP - 0.003), m["ceramic"])
        front_y = cy - d / 2.0
        fascia = geo.quad(0.132, 0.046)
        self._mesh("Stirrer/Fascia", _at(fascia, cx, front_y - 0.0004, BENCH_TOP + 0.030, rotations=(("x", 90.0),)), m["fascia"])
        for name, x in (("StirKnob", cx - 0.033), ("HeatKnob", cx + 0.033)):
            knob = geo.lathe([(0, 0), (0.0125, 0), (0.0130, 0.002), (0.0130, 0.013), (0.0110, 0.016), (0, 0.016)], segments=96)
            knob = _knurl(knob, count=30, amplitude=0.035, z_min=0.0025, z_max=0.0125)
            self._mesh(f"Stirrer/{name}", _at(knob, x, front_y, BENCH_TOP + 0.030, rotations=(("x", 90.0),)), m["dark_plastic"])
            pointer = geo.rounded_box((0.0016, 0.0012, 0.009), 0.0005)
            self._mesh(f"Stirrer/{name}Pointer", _at(pointer, x + 0.004, front_y - 0.0162, BENCH_TOP + 0.034, rotations=(("y", -40.0),)), m["enamel_white"])
        self._mesh("Stirrer/PowerLed", _at(geo.lathe([(0, 0), (0.0022, 0), (0.0022, 0.0015), (0, 0.0022)], segments=16), cx, front_y, BENCH_TOP + 0.050, rotations=(("x", 90.0),)), m["led_green"])
        for x in (-0.06, 0.06):
            for y in (cy - 0.085, cy + 0.085):
                self._mesh(f"Stirrer/Foot{int((x + 1) * 100)}_{int((y + 1) * 100)}", _at(geo.lathe([(0, 0), (0.007, 0), (0.007, 0.004), (0, 0.004)], segments=20), x, y, BENCH_TOP), m["rubber"])

    def build_beaker(self) -> None:
        m = self.m
        bx, by = BEAKER_CENTER
        r, h = BEAKER_OUTER_R, BEAKER_HEIGHT
        outer = [(0.0, 0.0), (r - 0.006, 0.0)]
        for step in range(1, 7):
            angle = -math.pi / 2.0 + (math.pi / 2.0) * step / 6
            outer.append((r - 0.004 + 0.004 * math.cos(angle), 0.004 + 0.004 * math.sin(angle)))
        outer += [(r, 0.02), (r, h - 0.004), (r + 0.0006, h - 0.0015)]
        profile = geo.glass_wall_profile(outer, BEAKER_WALL, rim_segments=8)
        profile[-1] = (0.0, BEAKER_BASE)
        beaker = geo.lathe(profile, segments=128)
        # Pour spout: pull the upper rim outward and upward around one angle.
        points = beaker.points.copy()
        theta = np.arctan2(points[:, 1], points[:, 0])
        spout_angle = math.radians(215.0)
        delta = np.angle(np.exp(1j * (theta - spout_angle)))
        weight = np.exp(-(delta / 0.22) ** 2) * np.clip((points[:, 2] - (h - 0.022)) / 0.022, 0.0, 1.0) ** 2
        radial = np.sqrt(points[:, 0] ** 2 + points[:, 1] ** 2)
        scale = (radial + 0.0065 * weight) / np.maximum(radial, 1e-9)
        points[:, 0] *= scale
        points[:, 1] *= scale
        points[:, 2] += 0.0018 * weight
        beaker = geo.MeshData(points, beaker.counts, beaker.indices, geo._vertex_normals(points, beaker.counts, beaker.indices))
        self._mesh("Beaker/Glass", _at(beaker, bx, by, PLATE_TOP), m["glass"])
        decal = geo.lathe([(r + 0.00025, 0.004), (r + 0.00025, 0.090)], segments=48, theta_start=math.radians(-90 - 38), theta_end=math.radians(-90 + 38), uv=True)
        self._mesh("Beaker/Graduations", _at(decal, bx, by, PLATE_TOP), m["beaker_print"], double_sided=True)
        self.live.solution = self._mesh("Beaker/Solution", self._solution_mesh(75.0), m["solution"])
        stir = UsdGeom.Xform.Define(self.stage, f"{self.bench_path}/Beaker/StirBar")
        stir.AddTranslateOp().Set(Gf.Vec3d(bx, by, LIQUID_BOTTOM + 0.0042))
        self.live.stir_bar_xform = stir.AddRotateZOp()
        self.live.stir_bar_xform.Set(0.0)
        bar = geo.lathe(geo.capsule_profile(0.025, 0.0040), segments=32)
        author_mesh(self.stage, f"{self.bench_path}/Beaker/StirBar/Body", _at(bar, rotations=(("y", 90.0),)), m["ptfe"])
        author_mesh(self.stage, f"{self.bench_path}/Beaker/StirBar/PivotRing", _at(geo.lathe([(0.0042, -0.0012), (0.0046, -0.0012), (0.0046, 0.0012), (0.0042, 0.0012)], segments=32, closed_profile=True), rotations=(("y", 90.0),)), m["ptfe"])

    def _solution_mesh(self, volume_ml: float) -> geo.MeshData:
        bx, by = BEAKER_CENTER
        height = max(beaker_liquid_height(volume_ml), 0.002)
        radius = BEAKER_INNER_R - 0.00015
        top = LIQUID_BOTTOM + height
        profile = [
            (0.0, LIQUID_BOTTOM + 0.0002),
            (radius - 0.003, LIQUID_BOTTOM + 0.0002),
            (radius, LIQUID_BOTTOM + 0.003),
            (radius, top - 0.0004),
            (radius - 0.0008, top + 0.0006),
            (radius - 0.003, top + 0.0002),
            (radius * 0.6, top - 0.0006),
            (radius * 0.25, top - 0.0022),
            (0.0, top - 0.0030),
        ]
        return _at(geo.lathe(profile, segments=96), bx, by, 0.0)

    def build_burette(self) -> None:
        m = self.m
        bx, by = BURETTE_AXIS
        ro, ri = BURETTE_OUTER_R, BURETTE_INNER_R
        z_tip, z_cock = BURETTE_TIP_Z, STOPCOCK_Z
        # Main graduated tube with fire-polished rim and a tapered shoulder.
        outer = [
            (0.0046, MAIN_TUBE_START_Z - 0.018),
            (0.0048, MAIN_TUBE_START_Z - 0.006),
            (ro, MAIN_TUBE_START_Z + 0.004),
            (ro, BURETTE_TOP_Z - 0.004),
            (ro + 0.0007, BURETTE_TOP_Z - 0.0015),
        ]
        inner_bore = [(0.0022, MAIN_TUBE_START_Z - 0.018), (0.0024, MAIN_TUBE_START_Z - 0.006), (ri, MAIN_TUBE_START_Z + 0.006), (ri, BURETTE_TOP_Z - 0.004), (ri, BURETTE_TOP_Z - 0.0015)]
        profile = list(outer)
        for step in range(1, 7):
            angle = math.pi * step / 7
            mid_r = (ro + 0.0007 + ri) / 2.0
            half = (ro + 0.0007 - ri) / 2.0
            profile.append((mid_r + half * math.cos(angle), BURETTE_TOP_Z - 0.0015 + 0.0012 * math.sin(angle)))
        profile += list(reversed(inner_bore))
        if self.quality == "realtime":
            # Single thin-walled surface keeps the scale, stripe and meniscus
            # legible through the real-time translucency pass.
            profile = outer[:-1] + [(ro, BURETTE_TOP_Z)]
            self._mesh("Burette/Tube", _at(geo.lathe(profile, segments=96), bx, by, 0.0), m["glass"], double_sided=True)
        else:
            self._mesh("Burette/Tube", _at(geo.lathe(profile, segments=96, closed_profile=True), bx, by, 0.0), m["glass"])
        # Stopcock barrel (horizontal), PTFE key, handle and retaining nut.
        barrel = geo.lathe([(0.0, -0.021), (0.0060, -0.021), (0.0086, -0.012), (0.0092, 0.0), (0.0086, 0.012), (0.0060, 0.021), (0.0, 0.021)], segments=64)
        self._mesh("Burette/Stopcock/Barrel", _at(barrel, bx, by, z_cock, rotations=(("y", 90.0),)), m["glass"])
        self._mesh("Burette/Stopcock/Key", _at(geo.lathe([(0, -0.027), (0.0058, -0.027), (0.0070, 0.0), (0.0058, 0.026), (0, 0.026)], segments=48), bx, by, z_cock, rotations=(("y", 90.0),)), m["ptfe"])
        self._mesh("Burette/Stopcock/Handle", _at(geo.rounded_box((0.010, 0.006, 0.030), 0.0025), bx - 0.031, by, z_cock), m["ptfe_blue"])
        nut = _knurl(geo.lathe([(0.0035, 0), (0.0082, 0), (0.0082, 0.008), (0.0035, 0.008)], segments=72, closed_profile=True), count=18, amplitude=0.05, z_min=0.001, z_max=0.007)
        self._mesh("Burette/Stopcock/Nut", _at(nut, bx + 0.021, by, z_cock, rotations=(("y", 90.0),)), m["ptfe_blue"])
        stem_top = geo.lathe([(0.0, MAIN_TUBE_START_Z - 0.018), (0.0045, MAIN_TUBE_START_Z - 0.018), (0.0045, z_cock + 0.007), (0.0, z_cock + 0.007)], segments=40)
        self._mesh("Burette/StemUpper", _at(stem_top, bx, by, 0.0), m["glass"])
        tip_profile = [(0.0, z_tip), (0.0011, z_tip), (0.0013, z_tip + 0.002), (0.0033, z_tip + 0.045), (0.0034, z_cock - 0.007), (0.0, z_cock - 0.007)]
        self._mesh("Burette/Tip", _at(geo.lathe(tip_profile, segments=40), bx, by, 0.0), m["glass"])
        # Enamel scale on the front arc and Schellbach stripe on the back.
        scale_bottom = BURETTE_50_Z - BURETTE_SCALE_MARGIN_BOTTOM_M
        scale_top = BURETTE_0_Z + BURETTE_SCALE_MARGIN_TOP_M
        start, end = _front_arc(-90.0, math.degrees(BURETTE_SCALE_ARC_M / ro) / 2.0)
        decal = geo.lathe([(ro + 0.00012, scale_bottom), (ro + 0.00012, scale_top)], segments=48, theta_start=start, theta_end=end, uv=True)
        self._mesh("Burette/Scale", _at(decal, bx, by, 0.0), m["burette_scale"], double_sided=True)
        start, end = _front_arc(90.0, 78.0)
        backing = geo.lathe([(ro + 0.00010, scale_bottom), (ro + 0.00010, scale_top)], segments=32, theta_start=start, theta_end=end, uv=True)
        self._mesh("Burette/SchellbachWhite", _at(backing, bx, by, 0.0), m["enamel_white"], double_sided=True)
        start, end = _front_arc(90.0, 7.0)
        stripe = geo.lathe([(ro + 0.00018, scale_bottom), (ro + 0.00018, scale_top)], segments=8, theta_start=start, theta_end=end, uv=True)
        self._mesh("Burette/SchellbachStripe", _at(stripe, bx, by, 0.0), m["schellbach_blue"], double_sided=True)
        self.live.burette_liquid = self._mesh("Burette/Titrant", self._titrant_mesh(0.0), m["titrant"])
        self.live.meniscus = None
        if self.quality == "realtime":
            self.live.meniscus = self._mesh("Burette/Meniscus", self._meniscus_mesh(0.0), m["meniscus"], double_sided=True)
        tip_liquid = [(0.0, z_tip + 0.0008), (0.0007, z_tip + 0.0008), (0.0024, z_tip + 0.045), (0.0024, MAIN_TUBE_START_Z - 0.006), (0.0, MAIN_TUBE_START_Z - 0.006)]
        self._mesh("Burette/TipLiquid", _at(geo.lathe(tip_liquid, segments=24), bx, by, 0.0), m["titrant"])
        drop = UsdGeom.Xform.Define(self.stage, f"{self.bench_path}/Burette/Drop")
        self.live.drop_xform = drop.AddTranslateOp()
        self.live.drop_xform.Set(Gf.Vec3d(bx, by, z_tip - 0.0022))
        drop_profile = [(0.0, -0.0022), (0.0014, -0.0016), (0.0019, -0.0004), (0.0015, 0.0010), (0.0006, 0.0021), (0.0, 0.0024)]
        author_mesh(self.stage, f"{self.bench_path}/Burette/Drop/Body", geo.lathe(drop_profile, segments=24), m["titrant"])
        self.live.drop_prim = drop.GetPrim()

    def _meniscus_mesh(self, reading_ml: float) -> geo.MeshData:
        """Liquid above the meniscus bottom: a bowl whose lowest point is the reading.

        Seen at eye level it projects to the familiar dark crescent; its lower
        edge at the tube axis is exactly the burette reading.
        """

        bx, by = BURETTE_AXIS
        radius = (BURETTE_OUTER_R if self.quality == "realtime" else BURETTE_INNER_R) - 0.00004
        bottom = burette_z(reading_ml)
        rise = MENISCUS_RISE_M
        bowl = [(radius * t, bottom + rise * t ** 2) for t in np.linspace(0.0, 1.0, 14)]
        rim = [(radius, bottom + rise + 0.00012), (0.0, bottom + rise + 0.00012)]
        return _at(geo.lathe(bowl + rim, segments=64, closed_profile=True), bx, by, 0.0)

    def _titrant_mesh(self, reading_ml: float) -> geo.MeshData:
        bx, by = BURETTE_AXIS
        radius = (BURETTE_OUTER_R if self.quality == "realtime" else BURETTE_INNER_R) - 0.00006
        bottom = burette_z(reading_ml)
        if self.quality == "realtime":
            top = [(radius, bottom), (0.0, bottom)]
        else:
            top = [
                (radius, bottom + MENISCUS_RISE_M),
                (radius * 0.92, bottom + 0.0009),
                (radius * 0.70, bottom + 0.00035),
                (radius * 0.40, bottom + 0.00008),
                (0.0, bottom),
            ]
        profile = [
            (0.0, MAIN_TUBE_START_Z - 0.006),
            (0.0023, MAIN_TUBE_START_Z - 0.006),
            (radius, MAIN_TUBE_START_Z + 0.007),
            *top,
        ]
        return _at(geo.lathe(profile, segments=64), bx, by, 0.0)

    def build_ph_meter(self) -> None:
        m = self.m
        cx, cy = PH_METER_CENTER
        self._mesh("PhMeter/Body", _at(geo.rounded_box((0.185, 0.205, 0.040), 0.012, corner_segments=6), cx, cy, BENCH_TOP + 0.020), m["meter_plastic"])
        keypad = geo.quad(0.150, 0.075)
        self._mesh("PhMeter/Keypad", _at(keypad, cx, cy - 0.055, BENCH_TOP + 0.0402), m["keypad"])
        for index in range(4):
            key = geo.rounded_box((0.028, 0.017, 0.0024), 0.0011)
            self._mesh(f"PhMeter/Key{index}", _at(key, cx - 0.0558 + index * 0.0352, cy - 0.0615, BENCH_TOP + 0.0410), m["dark_plastic"])
        # Tilted display pod.
        pod_center = np.array([cx, cy + 0.045, BENCH_TOP + 0.062])
        tilt = PH_DISPLAY_TILT_DEG
        pod = geo.rounded_box((0.165, 0.100, 0.034), 0.010, corner_segments=6)
        self._mesh("PhMeter/DisplayPod", _at(pod, *pod_center, rotations=(("x", tilt),)), m["meter_plastic"])
        normal = np.array([0.0, -math.sin(math.radians(tilt)), math.cos(math.radians(tilt))])
        up = np.array([0.0, math.cos(math.radians(tilt)), math.sin(math.radians(tilt))])
        face = pod_center + normal * 0.0172
        self.display_center = face + normal * 0.0012
        self.display_normal = normal
        bezel = geo.rounded_box((0.140, 0.074, 0.002), 0.004)
        self._mesh("PhMeter/Bezel", _at(bezel, *(face + normal * 0.0002), rotations=(("x", tilt),)), m["dark_plastic"])
        lcd = geo.quad(0.124, 0.062)
        self._mesh("PhMeter/Lcd", _at(lcd, *(face + normal * 0.0013), rotations=(("x", tilt),)), m["lcd"])
        # Seven-segment digits drawn on the LCD plane.
        digit_h, digit_w, thick = 0.030, 0.016, 0.0032
        slots = [-0.048, -0.026, 0.002, 0.024]
        plane = face + normal * 0.0017
        segment_boxes = {
            "a": ((0.0, digit_h / 2.0 - thick / 2.0), (digit_w - thick, thick)),
            "b": ((digit_w / 2.0 - thick / 2.0, digit_h / 4.0), (thick, digit_h / 2.0 - thick)),
            "c": ((digit_w / 2.0 - thick / 2.0, -digit_h / 4.0), (thick, digit_h / 2.0 - thick)),
            "d": ((0.0, -digit_h / 2.0 + thick / 2.0), (digit_w - thick, thick)),
            "e": ((-digit_w / 2.0 + thick / 2.0, -digit_h / 4.0), (thick, digit_h / 2.0 - thick)),
            "f": ((-digit_w / 2.0 + thick / 2.0, digit_h / 4.0), (thick, digit_h / 2.0 - thick)),
            "g": ((0.0, 0.0), (digit_w - thick, thick)),
        }
        self.live.digits = []
        for slot_index, slot_x in enumerate(slots):
            prims = {}
            for name, ((dx, dy), (sw, sh)) in segment_boxes.items():
                # Slight italic slant like a real LCD face.
                offset = np.array([slot_x + dx + dy * getattr(self, 'ph_digit_slant', .12), 0.0, 0.0]) + up * (dy + 0.002)
                box = geo.rounded_box((sw, sh, 0.0008), 0.0003, corner_segments=2)
                mesh = self._mesh(f"PhMeter/Digits/Slot{slot_index}/{name}", _at(box, *(plane + offset), rotations=(("z", 0.0), ("x", tilt))), m["lcd_segment"])
                prims[name] = UsdGeom.Xformable(mesh).AddTranslateOp()
            self.live.digits.append(prims)
        dot = geo.rounded_box((thick, thick, 0.0008), 0.0003, corner_segments=2)
        decimal = self._mesh("PhMeter/Digits/Decimal", _at(dot, *(plane + np.array([-0.0115, 0.0, 0.0]) + up * (-digit_h / 2.0 + thick / 2.0 + 0.002)), rotations=(("x", tilt),)), m["lcd_segment"])
        self.live.decimal_point = UsdGeom.Xformable(decimal).AddTranslateOp()
        bnc = geo.lathe([(0, 0), (0.0055, 0), (0.0055, 0.012), (0.0040, 0.014), (0.0040, 0.020), (0, 0.020)], segments=32)
        self._mesh("PhMeter/BncSocket", _at(bnc, cx - 0.060, cy + 0.1025, BENCH_TOP + 0.022, rotations=(("x", -90.0),)), m["gold"])

    def build_electrode(self) -> None:
        m = self.m
        ex, ey = ELECTRODE_XY
        bulb_z = ELECTRODE_BULB_Z
        shaft_top = bulb_z + 0.130
        shell = [
            (0.0, bulb_z - 0.0055),
            (0.0030, bulb_z - 0.0047),
            (0.0052, bulb_z - 0.0020),
            (0.0056, bulb_z + 0.0010),
            (0.0048, bulb_z + 0.0050),
            (0.0060, bulb_z + 0.0085),
            (0.0060, shaft_top),
            (0.0, shaft_top),
        ]
        self._mesh("Electrode/GlassBody", _at(geo.lathe(shell[:-1] if self.quality == "realtime" else geo.glass_wall_profile(shell[:-1],.0007), segments=64), ex, ey, 0.0), m["glass"])
        reference = geo.lathe([(0.0, bulb_z + 0.012), (0.0028, bulb_z + 0.012), (0.0028, shaft_top - 0.02), (0.0, shaft_top - 0.02)], segments=32)
        self._mesh("Electrode/KClReference", _at(reference, ex, ey, 0.0), m["kcl"])
        self._mesh("Electrode/Diaphragm", _at(geo.lathe([(0.0, 0), (0.0012, 0), (0.0012, 0.003), (0, 0.003)], segments=16), ex, ey - 0.0058, bulb_z + 0.004, rotations=(("x", 90.0),)), m["ptfe"])
        cap = geo.lathe([(0.0, 0.0), (0.0068, 0.0), (0.0068, 0.030), (0.0055, 0.036), (0.0030, 0.050), (0.0, 0.050)], segments=48)
        self._mesh("Electrode/Cap", _at(cap, ex, ey, shaft_top), m["epoxy_electrode"])
        fill_port = geo.lathe([(0.0, 0.0), (0.0018, 0.0), (0.0018, 0.004), (0.0, 0.004)], segments=16)
        self._mesh("Electrode/FillPort", _at(fill_port, ex, ey - 0.0058, shaft_top - 0.012, rotations=(("x", 90.0),)), m["rubber"])
        cable_start = np.array([ex, ey, shaft_top + 0.050])
        cx, cy = PH_METER_CENTER
        cable_end = np.array([cx - 0.060, cy + 0.123, BENCH_TOP + 0.022])
        path = geo.bezier(cable_start, cable_start + (0.0, 0.03, 0.09), cable_end + (-0.02, 0.16, 0.12), cable_end + (0.0, 0.03, 0.0), samples=48)
        self._mesh("Electrode/Cable", geo.tube(path, 0.0022, segments=12), m["rubber"])
        # Swing-arm holder anchored beside the meter.
        pole_x, pole_y = cx - 0.125, cy + 0.075
        self._mesh("Electrode/Holder/Base", _at(geo.lathe([(0, 0), (0.030, 0), (0.030, 0.008), (0.024, 0.012), (0, 0.012)], segments=64), pole_x, pole_y, BENCH_TOP), m["cast_iron"])
        pole_top = shaft_top + 0.03
        self._mesh("Electrode/Holder/Pole", _at(geo.lathe([(0, 0), (0.0045, 0), (0.0045, pole_top - BENCH_TOP), (0, pole_top - BENCH_TOP)], segments=32), pole_x, pole_y, BENCH_TOP), m["stainless"])
        arm_z = shaft_top - 0.035
        start = np.array([pole_x, pole_y, arm_z])
        end = np.array([ex, ey, arm_z])
        length = float(np.linalg.norm(end - start))
        yaw = math.degrees(math.atan2(end[1] - start[1], end[0] - start[0]))
        mid = (start + end) / 2.0
        self._mesh("Electrode/Holder/Arm", _at(geo.rounded_box((length, 0.010, 0.008), 0.003), *mid, rotations=(("z", yaw),)), m["meter_plastic"])
        self._mesh("Electrode/Holder/Collar", _at(geo.lathe([(0.0062, 0), (0.0100, 0), (0.0100, 0.012), (0.0062, 0.012)], segments=48, closed_profile=True), ex, ey, arm_z - 0.006), m["dark_plastic"])
        self._mesh("Electrode/Holder/Knob", _at(_knurl(geo.lathe([(0, 0), (0.007, 0), (0.007, 0.010), (0, 0.010)], segments=48), count=16, amplitude=0.06, z_min=0.001, z_max=0.009), pole_x, pole_y, arm_z - 0.005), m["dark_plastic"])

    def _bottle(self, name: str, x: float, y: float, *, body_r: float, body_h: float, neck_r: float, material, cap_material, label: str | None, liquid_color=None, label_height: float = 0.55):
        z0 = BENCH_TOP
        shoulder = body_h + body_r * 0.55
        outer = [(0.0, 0.0), (body_r - 0.004, 0.0), (body_r, 0.004), (body_r, body_h), (body_r * 0.72, body_h + body_r * 0.35), (neck_r + 0.001, shoulder), (neck_r, shoulder + 0.018)]
        profile = geo.glass_wall_profile(outer, 0.0022, rim_segments=5)
        profile[-1] = (0.0, 0.0028)
        self._mesh(f"Reagents/{name}/Bottle", _at(geo.lathe(profile, segments=72), x, y, z0), material)
        cap_h = 0.022
        cap = _knurl(geo.lathe([(0, 0), (neck_r + 0.0035, 0), (neck_r + 0.0035, cap_h - 0.002), (neck_r + 0.002, cap_h), (0, cap_h)], segments=96), count=48, amplitude=0.03, z_min=0.001, z_max=cap_h - 0.003)
        self._mesh(f"Reagents/{name}/Cap", _at(cap, x, y, z0 + shoulder + 0.010), cap_material)
        if liquid_color is not None:
            liquid = geo.lathe([(0, 0.003), (body_r - 0.0026, 0.003), (body_r - 0.0026, body_h * 0.78), (0, body_h * 0.78)], segments=48)
            material_name = f"Liquid{name}"
            self._mesh(f"Reagents/{name}/Liquid", _at(liquid, x, y, z0), self.materials.liquid(material_name, liquid_color, opacity=0.18, ior=1.335, depth=0.02))
        if label:
            start, end = _front_arc(-90.0, 55.0)
            band = geo.lathe([(body_r + 0.0004, body_h * (0.5 - label_height / 2.0) + 0.004), (body_r + 0.0004, body_h * (0.5 + label_height / 2.0))], segments=40, theta_start=start, theta_end=end, uv=True)
            self._mesh(f"Reagents/{name}/Label", _at(band, x, y, z0), self._label(label), double_sided=True)

    def _dropper_bottle(self, name: str, x: float, y: float, label: str):
        m = self.m
        self._bottle(name, x, y, body_r=0.016, body_h=0.048, neck_r=0.0075, material=m["amber"], cap_material=m["rubber"], label=label, label_height=0.72)
        z_top = BENCH_TOP + 0.048 + 0.016 * 0.55 + 0.010 + 0.022
        teat = geo.lathe([(0, 0), (0.006, 0), (0.0068, 0.008), (0.006, 0.020), (0.003, 0.026), (0, 0.027)], segments=40)
        self._mesh(f"Reagents/{name}/Teat", _at(teat, x, y, z_top), m["rubber"])

    def build_reagents(self) -> None:
        m = self.m
        self._bottle("NaOH", -0.36, 0.31, body_r=0.043, body_h=0.135, neck_r=0.015, material=m["glass"], cap_material=m["cap_blue"], label="naoh", liquid_color=(0.99, 0.995, 1.0))
        self._bottle("Unknown", -0.225, 0.325, body_r=0.033, body_h=0.105, neck_r=0.012, material=m["glass"], cap_material=m["cap_red"], label="unknown", liquid_color=(0.995, 0.99, 0.965))
        for index, (name, label) in enumerate((("Phenolphthalein", "phenolphthalein"), ("MethylOrange", "methyl_orange"), ("BromothymolBlue", "bromothymol_blue"))):
            self._dropper_bottle(name, -0.25 + index * 0.05, 0.137, label)
        # Wash bottle with swan-neck delivery tube.
        wx, wy = -0.480, 0.31
        body = geo.lathe([(0, 0), (0.034, 0), (0.037, 0.006), (0.037, 0.13), (0.028, 0.152), (0.014, 0.162), (0.014, 0.175), (0, 0.175)], segments=72)
        self._mesh("Reagents/WashBottle/Body", _at(body, wx, wy, BENCH_TOP), m["hdpe"])
        self._mesh("Reagents/WashBottle/Cap", _at(geo.lathe([(0, 0), (0.017, 0), (0.017, 0.020), (0, 0.024)], segments=48), wx, wy, BENCH_TOP + 0.170), m["cap_blue"])
        spout = geo.bezier((wx, wy, BENCH_TOP + 0.19), (wx, wy, BENCH_TOP + 0.26), (wx - 0.03, wy - 0.02, BENCH_TOP + 0.27), (wx - 0.075, wy - 0.045, BENCH_TOP + 0.235), samples=32)
        self._mesh("Reagents/WashBottle/Spout", geo.tube(spout, 0.0028, segments=12), m["hdpe"])
        start, end = _front_arc(-90.0, 50.0)
        band = geo.lathe([(0.0374, 0.045), (0.0374, 0.105)], segments=40, theta_start=start, theta_end=end, uv=True)
        self._mesh("Reagents/WashBottle/Label", _at(band, wx, wy, BENCH_TOP), self._label("water"), double_sided=True)
        # 25 mL volumetric pipette resting on a stainless rack.
        px, py, pz = -0.30, 0.02, BENCH_TOP + 0.031
        pipette = [(0.0, -0.215), (0.0009, -0.215), (0.0030, -0.19), (0.0030, -0.045), (0.0110, -0.030), (0.0115, 0.0), (0.0110, 0.030), (0.0030, 0.045), (0.0030, 0.215), (0.0, 0.215)]
        self._mesh("Reagents/Pipette/Glass", _at(geo.lathe(pipette, segments=48), px, py, pz, rotations=(("y", 90.0), ("z", 12.0))), m["glass"])
        for offset in (-0.13, 0.13):
            ox = px + offset * math.cos(math.radians(12.0))
            oy = py + offset * math.sin(math.radians(12.0))
            self._mesh(f"Reagents/Pipette/Rest{'A' if offset < 0 else 'B'}", _at(geo.rounded_box((0.012, 0.030, 0.028), 0.003), ox, oy, BENCH_TOP + 0.014, rotations=(("z", 12.0),)), m["stainless"])
        # Shelf stock for depth.
        shelf_z = SHELF_Z
        for index, (x, radius, height, material, cap) in enumerate(
            ((-0.48, 0.04, 0.13, m["amber"], m["cap_blue"]), (-0.37, 0.03, 0.11, m["amber"], m["rubber"]), (0.18, 0.035, 0.12, m["hdpe"], m["cap_red"]), (0.30, 0.045, 0.15, m["amber"], m["cap_blue"]))
        ):
            outer = [(0.0, 0.0), (radius - 0.004, 0.0), (radius, 0.004), (radius, height), (radius * 0.4, height + radius * 0.5), (radius * 0.35, height + radius * 0.5 + 0.015)]
            profile = geo.glass_wall_profile(outer, 0.002, rim_segments=4)
            profile[-1] = (0.0, 0.0025)
            self._mesh(f"Shelf/Bottle{index}/Body", _at(geo.lathe(profile, segments=48), x, 0.39, shelf_z), material)
            self._mesh(f"Shelf/Bottle{index}/Cap", _at(geo.lathe([(0, 0), (radius * 0.45, 0), (radius * 0.45, 0.018), (0, 0.02)], segments=40), x, 0.39, shelf_z + height + radius * 0.5 + 0.012), cap)

    def build_lights(self) -> None:
        softbox = UsdLux.RectLight.Define(self.stage, f"{self.bench_path}/Lights/Softbox")
        softbox.CreateIntensityAttr(9000.0)
        softbox.CreateWidthAttr(1.1)
        softbox.CreateHeightAttr(0.55)
        softbox.CreateColorAttr(Gf.Vec3f(1.0, 0.975, 0.94))
        xform = UsdGeom.Xformable(softbox.GetPrim())
        xform.AddTranslateOp().Set(Gf.Vec3d(0.0, -0.05, 1.25))
        fill = UsdLux.RectLight.Define(self.stage, f"{self.bench_path}/Lights/FrontFill")
        fill.CreateIntensityAttr(2200.0)
        fill.CreateWidthAttr(0.8)
        fill.CreateHeightAttr(0.5)
        fill.CreateColorAttr(Gf.Vec3f(0.92, 0.96, 1.0))
        xform = UsdGeom.Xformable(fill.GetPrim())
        xform.AddTranslateOp().Set(Gf.Vec3d(0.10, -0.95, 0.55))
        xform.AddRotateXOp().Set(80.0)

    # -- live state ----------------------------------------------------
    def set_burette_level(self, reading_ml: float) -> None:
        self._burette_level = float(np.clip(reading_ml, 0.0, 50.0))
        update_mesh(self.live.burette_liquid, self._titrant_mesh(self._burette_level))
        if self.live.meniscus is not None:
            update_mesh(self.live.meniscus, self._meniscus_mesh(self._burette_level))

    def set_solution(self, volume_ml: float, rgb, strength: float) -> None:
        prim = self.live.solution.GetPrim()
        if volume_ml <= 0.0:
            UsdGeom.Imageable(prim).MakeInvisible()
            return
        UsdGeom.Imageable(prim).MakeVisible()
        update_mesh(self.live.solution, self._solution_mesh(volume_ml))
        strength = float(np.clip(strength, 0.0, 1.0))
        clear = np.array([0.975, 0.99, 1.0])
        color = clear + (np.asarray(rgb, dtype=float) - clear) * min(1.0, strength * 1.05)
        self.materials.set_liquid_color("Solution", color, strength)

    def set_ph_display(self, value: float | None) -> None:
        if value is None:
            text = "----"
            decimal = False
        else:
            formatted = f"{float(np.clip(value, 0.0, 14.0)):5.2f}"
            text = formatted.replace(".", "")
            decimal = True
        text = text.rjust(4)[-4:]
        # Unlit segments are parked below the bench instead of toggling
        # visibility: transform edits refresh immediately in RTX real-time,
        # visibility edits can leave temporal ghosts in the next captures.
        for slot, char in zip(self.live.digits, text):
            lit = SEGMENT_PATTERNS.get(char, "")
            for name, translate in slot.items():
                translate.Set(LIT if name in lit else PARKED)
        self.live.decimal_point.Set(LIT if decimal else PARKED)

    def set_stir_angle(self, degrees: float) -> None:
        self._stir_angle = float(degrees) % 360.0
        self.live.stir_bar_xform.Set(self._stir_angle)

    def set_drop(self, fraction: float | None, surface_volume_ml: float = 75.0) -> None:
        """Place the falling drop; ``None`` parks it hanging at the tip."""

        bx, by = BURETTE_AXIS
        start = BURETTE_TIP_Z - 0.0022
        if fraction is None:
            self.live.drop_xform.Set(Gf.Vec3d(bx, by, start))
            return
        end = LIQUID_BOTTOM + beaker_liquid_height(surface_volume_ml)
        z = start + (end - start) * float(np.clip(fraction, 0.0, 1.0)) ** 2
        self.live.drop_xform.Set(Gf.Vec3d(bx, by, z))

    # -- cameras (world coordinates) -------------------------------------
    def camera_view(self, view: str):
        bx, by = BURETTE_AXIS
        if view == "overview":
            return [0.46, -0.80, 1.00], [0.03, 0.12, 0.76]
        if view == "burette":
            z = burette_z(self._burette_level)
            return list(_bench_to_world((bx, by - 0.125, z))), list(_bench_to_world((bx, by, z)))
        if view == "ph_meter":
            center = self.display_center
            eye = center + self.display_normal * 0.135
            return list(_bench_to_world(eye)), list(_bench_to_world(center))
        if view == "beaker":
            cx, cy = BEAKER_CENTER
            return list(_bench_to_world((cx + 0.02, cy - 0.235, PLATE_TOP + 0.075))), list(_bench_to_world((cx, cy, PLATE_TOP + 0.040)))
        raise ValueError(f"unknown titration camera view: {view}")


__all__ = [
    "BENCH_ORIGIN",
    "BURETTE_GRADUATED_M",
    "TitrationBench",
    "author_mesh",
    "beaker_liquid_height",
    "burette_z",
]
