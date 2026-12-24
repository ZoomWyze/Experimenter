"""USD bench for measuring a cell's EMF and internal resistance with analog meters.

Geometry is at real dimensions: a D cell in a holder, a knife switch, a
slide rheostat on a ceramic former, and two moving-coil meters whose needles
pivot exactly where their dial textures expect them (see ``textures.py``).
Live state -- needle angles, switch blade, slider position -- is driven from
the private lab state.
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

from phybench.labkit import geometry as geo
from phybench.labkit.usd import MaterialLibrary, author_mesh, place as _at

from .model import AMMETER_FULL_SCALE_A, VOLTMETER_FULL_SCALE_V
from .textures import DIAL_HEIGHT_M, DIAL_WIDTH_M, PIVOT_ABOVE_BOTTOM_M, ensure_textures, needle_angle_deg

BENCH_ORIGIN = (0.0, 0.0, 0.47)
BENCH_TOP = 0.04

METER_X = {"voltmeter": -0.17, "ammeter": 0.17}
METER_Y = 0.12
METER_RISE = .064
METER_SIZE = (0.17, 0.07, 0.14)
METER_FACE_Y = METER_Y - METER_SIZE[1] / 2.0
DIAL_CENTER_Z = BENCH_TOP + 0.085
PIVOT_Z = DIAL_CENTER_Z - DIAL_HEIGHT_M / 2.0 + PIVOT_ABOVE_BOTTOM_M
NEEDLE_LENGTH = 0.058
NEEDLE_WIDTH = 0.0015  # widened from 0.00045: 3.3x thicker for reliable visual reading under JPEG compression

CELL_CENTER = (0.03, -0.14)
CELL_RADIUS = 0.017
CELL_LENGTH = 0.061
SWITCH_CENTER = (0.24, -0.12)
SWITCH_OPEN_DEG = -62.0
RHEOSTAT_CENTER = (-0.22, -0.10)
RHEOSTAT_LENGTH = 0.24
RHEOSTAT_AXIS_Z = BENCH_TOP + 0.045
RHEOSTAT_RAIL_Z = BENCH_TOP + 0.088
RHEOSTAT_RAIL_TERMINAL = (RHEOSTAT_CENTER[0] + RHEOSTAT_LENGTH / 2.0 + 0.009, RHEOSTAT_CENTER[1], RHEOSTAT_RAIL_Z + 0.004)


def _bench_to_world(point) -> list[float]:
    return [point[0] + BENCH_ORIGIN[0], point[1] + BENCH_ORIGIN[1], point[2] + BENCH_ORIGIN[2]]


def _cylinder_x(radius: float, length: float, *, segments: int = 48) -> geo.MeshData:
    """A closed cylinder along +X centred at the origin."""

    profile = [(0.0, -length / 2.0), (radius, -length / 2.0), (radius, length / 2.0), (0.0, length / 2.0)]
    return _at(geo.lathe(profile, segments=segments), rotations=(("y", 90.0),))


@dataclass
class LiveHandles:
    needles: dict
    blade: object = None
    slider: object = None


class CircuitBench:
    """Build the circuit and expose the live-state setters used by the scene."""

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
        directory = Path(texture_dir) if texture_dir else Path(tempfile.gettempdir()) / "phybench_circuit_textures"
        self.texture_files = ensure_textures(directory)
        resolver = texture_resolver or (lambda path: str(path))
        self.materials = MaterialLibrary(
            stage, f"{root_path}/Looks", lambda name: resolver(self.texture_files[name]), quality=quality
        )
        self.quality = quality
        self.bench_path = f"{root_path}/Bench"
        bench = UsdGeom.Xform.Define(stage, self.bench_path)
        bench.AddTranslateOp().Set(Gf.Vec3d(*BENCH_ORIGIN))
        self.live = LiveHandles(needles={})

    # -- materials ---------------------------------------------------------
    def _materials(self) -> dict:
        m = self.materials
        return {
            "epoxy": m.preview("Bench", (0.035, 0.038, 0.042), roughness=0.62, clearcoat=0.0),
            "tile": m.preview("TileWall", (1, 1, 1), roughness=0.32, clearcoat=0.18, texture="tile_wall", wrap="repeat"),
            "meter_case": m.plastic_shell("MeterCase", (0.16, 0.18, 0.20), roughness=0.35, clearcoat=0.4),
            "bezel": m.preview("Bezel", (0.07, 0.08, 0.09), roughness=0.3, clearcoat=0.5),
            "voltmeter_dial": m.preview("VoltmeterDial", (1, 1, 1), roughness=0.55, texture="voltmeter_dial"),
            "ammeter_dial": m.preview("AmmeterDial", (1, 1, 1), roughness=0.55, texture="ammeter_dial"),
            "needle": m.preview("Needle", (0.04, 0.04, 0.05), roughness=0.4),
            "needle_tip": m.preview("NeedleTip", (0.75, 0.08, 0.06), roughness=0.4),
            "brass": m.preview("Brass", (0.72, 0.56, 0.22), roughness=0.3, metallic=1.0),
            "steel": m.brushed_metal("Steel", (0.72, 0.73, 0.74), roughness=0.22, metallic=1.0),
            "copper": m.preview("Copper", (0.78, 0.42, 0.24), roughness=0.3, metallic=1.0),
            "ceramic": m.preview("Ceramic", (0.93, 0.92, 0.88), roughness=0.3, clearcoat=0.4),
            "wood": m.preview("Wood", (0.42, 0.28, 0.16), roughness=0.55),
            "red": m.preview("RedPlastic", (0.70, 0.07, 0.06), roughness=0.35, clearcoat=0.3),
            "black": m.preview("BlackPlastic", (0.03, 0.03, 0.035), roughness=0.35, clearcoat=0.3),
            "cell_label": m.preview("CellLabel", (0.08, 0.22, 0.62), roughness=0.4, clearcoat=0.5),
            "cell_cap": m.preview("CellCap", (0.70, 0.71, 0.72), roughness=0.25, metallic=1.0),
        }

    def _mesh(self, relative: str, data: geo.MeshData, material, **kwargs):
        return author_apparatus_mesh(self, relative, data, material, **kwargs)

    # -- build -------------------------------------------------------------
    def build(self) -> "CircuitBench":
        self.m = self._materials()
        self.build_environment()
        # A raised instrument bridge clears the moving switch and resistor.
        bridge = UsdGeom.Xform.Define(self.stage,self.bench_path+"/Meters")
        bridge.AddTranslateOp().Set(Gf.Vec3d(0,0,METER_RISE))
        for name,x in METER_X.items():
            self.build_meter(name)
            self._mesh(f"Pedestals/{name}",_at(geo.rounded_box((.15,.067,METER_RISE),.004),
                       x,METER_Y,BENCH_TOP+METER_RISE/2),self.m["meter_case"])
        self._mesh("Pedestals/Join",_at(geo.rounded_box((.192,.032,.016),.003),
                   0,METER_Y,BENCH_TOP+METER_RISE-.008),self.m["meter_case"])
        self.build_cell()
        self.build_switch()
        self.build_rheostat()
        self.build_wires()
        self.build_lights()
        self.set_switch(False)
        self.set_rheostat(0.5)
        self.set_needles(0.0, 0.0)
        return self

    def build_environment(self) -> None:
        m = self.m
        # Same footprint as the titration bench: the glossy top must reflect wall, not the void past its ends.
        self._mesh("Environment/BenchTop", _at(geo.rounded_box((4.20, 0.95, BENCH_TOP), 0.006, corner_segments=4), 0.0, 0.0, BENCH_TOP / 2.0), m["epoxy"])
        wall = geo.quad(4.20, 1.60)
        wall.uvs = wall.uvs * np.array([12.0, 4.6])
        self._mesh("Environment/TileWall", _at(wall, 0.0, 0.470, BENCH_TOP + 0.80, rotations=(("x", 90.0),)), m["tile"])

    def build_meter(self, name: str) -> None:
        m = self.m
        x = METER_X[name]
        width, depth, height = METER_SIZE
        root = f"Meters/{name.title()}"
        self._mesh(f"{root}/Case", _at(geo.rounded_box((width, depth, height), 0.008), x, METER_Y, BENCH_TOP + height / 2.0), m["meter_case"])
        bezel = geo.rounded_box((DIAL_WIDTH_M + 0.014, 0.004, DIAL_HEIGHT_M + 0.014), 0.003)
        self._mesh(f"{root}/Bezel", _at(bezel, x, METER_FACE_Y - 0.0005, DIAL_CENTER_Z), m["bezel"])
        dial = geo.quad(DIAL_WIDTH_M, DIAL_HEIGHT_M)
        self._mesh(f"{root}/Dial", _at(dial, x, METER_FACE_Y - 0.0028, DIAL_CENTER_Z, rotations=(("x", 90.0),)), m[f"{name}_dial"])
        # The needle pivots in front of the dial; rotateY swings it left/right as seen from the front.
        pivot = UsdGeom.Xform.Define(self.stage, f"{self.bench_path}/{root}/Needle")
        pivot.AddTranslateOp().Set(Gf.Vec3d(x, METER_FACE_Y - 0.0040, PIVOT_Z))
        rotate = pivot.AddRotateYOp()
        self.live.needles[name] = rotate
        needle_width = getattr(self, "needle_width", NEEDLE_WIDTH)
        shaft = geo.rounded_box((needle_width, 0.0006, NEEDLE_LENGTH), min(.0002, needle_width / 3))
        self._mesh(f"{root}/Needle/Shaft", _at(shaft, 0.0, 0.0, NEEDLE_LENGTH / 2.0 - 0.006), m["needle"])
        tip = geo.rounded_box((needle_width * .65, 0.0006, 0.012), min(.0002, needle_width / 4))
        self._mesh(f"{root}/Needle/Tip", _at(tip, 0.0, -0.0001, NEEDLE_LENGTH - 0.012), m["needle_tip"])
        hub = geo.lathe([(0.0, 0.0), (0.0042, 0.0), (0.0042, 0.003), (0.0, 0.003)], segments=32)
        self._mesh(f"{root}/Needle/Hub", _at(hub, 0.0, 0.0005, 0.0, rotations=(("x", 90.0),)), m["bezel"])
        for side, material in ((-1.0, "red"), (1.0, "black")):
            post = geo.lathe([(0.0, 0.0), (0.008, 0.0), (0.008, 0.012), (0.005, 0.016), (0.005, 0.024), (0.0, 0.026)], segments=32)
            label = "Positive" if material == "red" else "Negative"
            self._mesh(f"{root}/Terminal{label}", _at(post, x + side * 0.045, METER_Y - 0.008, BENCH_TOP + height), m[material])

    def build_cell(self) -> None:
        m = self.m
        cx, cy = CELL_CENTER
        z = BENCH_TOP + 0.012 + CELL_RADIUS
        self._mesh("Cell/Holder", _at(geo.rounded_box((CELL_LENGTH + 0.030, 0.042, 0.012), 0.003), cx, cy, BENCH_TOP + 0.006), m["black"])
        for side in (-1.0, 1.0):
            plate = geo.rounded_box((0.003, 0.040, 0.040), 0.001)
            self._mesh(f"Cell/Contact{'Neg' if side < 0 else 'Pos'}", _at(plate, cx + side * (CELL_LENGTH / 2.0 + 0.006), cy, BENCH_TOP + 0.030), m["steel"])
        self._mesh("Cell/Body", _at(_cylinder_x(CELL_RADIUS, CELL_LENGTH - 0.004), cx, cy, z), m["cell_label"])
        self._mesh("Cell/BandPositive", _at(_cylinder_x(CELL_RADIUS + 0.0002, 0.012), cx + CELL_LENGTH / 2.0 - 0.008, cy, z), m["cell_cap"])
        self._mesh("Cell/Nub", _at(_cylinder_x(0.0045, 0.009), cx + CELL_LENGTH / 2.0 + 0.0005, cy, z), m["cell_cap"])
        self._mesh("Cell/BaseNegative", _at(_cylinder_x(CELL_RADIUS + 0.0002, 0.003), cx - CELL_LENGTH / 2.0 + 0.001, cy, z), m["cell_cap"])
        # A compressed contact spring bridges the holder's 4 mm negative-end gap.
        angles = np.linspace(0., 6 * math.pi, 73)
        spring = np.column_stack((.006 * np.cos(angles), .006 * np.sin(angles),
                                  np.linspace(0., .005, len(angles))))
        self._mesh("Cell/NegativeSpring", _at(geo.tube(spring, .0006, segments=8),
                   cx - CELL_LENGTH / 2.0 - .0045, cy, z, rotations=(("y", 90.),)), m["steel"])

    def build_switch(self) -> None:
        m = self.m
        sx, sy = SWITCH_CENTER
        self._mesh("Switch/Base", _at(geo.rounded_box((0.11, 0.05, 0.012), 0.003), sx, sy, BENCH_TOP + 0.006), m["wood"])
        self._mesh("Switch/Hinge", _at(geo.rounded_box((.008,.016,.024),.001), sx-.040,sy,BENCH_TOP+.024),m["brass"])
        # Split spring jaws: the blade fits between cheeks, on a lower contact.
        self._mesh("Switch/JawBase", _at(geo.rounded_box((.008,.016,.016),.001),sx+.040,sy,BENCH_TOP+.020),m["brass"])
        for side in (-1,1):
            self._mesh(f"Switch/Jaw{side+1}", _at(geo.rounded_box((.008,.003,.008),.0005),sx+.040,sy+side*.0065,BENCH_TOP+.032),m["brass"])
        # Front binding posts connect to the fixed contacts below the moving blade.
        for name, x in (("Input", sx-.040), ("Output", sx+.040)):
            post = geo.lathe([(0,0),(.005,0),(.005,.014),(.0035,.020),(0,.020)], segments=24)
            self._mesh(f"Switch/Terminal{name}", _at(post,x,sy-.027,BENCH_TOP+.012),m["brass"])
            self._mesh(f"Switch/TerminalLink{name}",
                       _at(geo.rounded_box((.006,.027,.002),.0005),x,sy-.0135,BENCH_TOP+.014),m["brass"])
        hinge = UsdGeom.Xform.Define(self.stage, f"{self.bench_path}/Switch/Blade")
        hinge.AddTranslateOp().Set(Gf.Vec3d(sx - 0.040, sy, BENCH_TOP + 0.030))
        self.live.blade = hinge.AddRotateYOp()
        self._mesh("Switch/Blade/Bar", _at(geo.rounded_box((0.084, 0.010, 0.003), 0.001), 0.042, 0.0, 0.0), m["brass"])
        handle = geo.lathe([(0.0, 0.0), (0.006, 0.0), (0.006, 0.026), (0.0, 0.030)], segments=24)
        self._mesh("Switch/Blade/Handle", _at(handle, 0.088, 0.0, 0.0), m["black"])

    def build_rheostat(self) -> None:
        m = self.m
        rx, ry = RHEOSTAT_CENTER
        half = RHEOSTAT_LENGTH / 2.0
        for side in (-1.0, 1.0):
            bracket = geo.rounded_box((0.010, 0.050, RHEOSTAT_RAIL_Z - BENCH_TOP + 0.010), 0.002)
            self._mesh(f"Rheostat/Bracket{'L' if side < 0 else 'R'}", _at(bracket, rx + side * (half + 0.012), ry, (RHEOSTAT_RAIL_Z + BENCH_TOP) / 2.0), m["steel"])
        self._mesh("Rheostat/Former", _at(_cylinder_x(0.018, RHEOSTAT_LENGTH + 0.010), rx, ry, RHEOSTAT_AXIS_Z), m["ceramic"])
        self._mesh("Rheostat/Winding", _at(_cylinder_x(0.0186, RHEOSTAT_LENGTH - 0.012, segments=64), rx, ry, RHEOSTAT_AXIS_Z), m["copper"])
        self._mesh("Rheostat/Rail", _at(geo.rounded_box((RHEOSTAT_LENGTH + 0.030, 0.008, 0.008), 0.001), rx, ry, RHEOSTAT_RAIL_Z), m["steel"])
        slider = UsdGeom.Xform.Define(self.stage, f"{self.bench_path}/Rheostat/Slider")
        self.live.slider = slider.AddTranslateOp()
        self._slider_base = (rx - half + 0.010, ry, RHEOSTAT_RAIL_Z)
        self._mesh("Rheostat/Slider/Block", _at(geo.rounded_box((0.022, 0.026, 0.020), 0.003), 0.0, 0.0, 0.004), m["black"])
        self._mesh("Rheostat/Slider/Finger", _at(geo.rounded_box((0.004, 0.006, 0.026), 0.001), 0.0, -0.008, -0.020), m["brass"])
        post = geo.lathe([(0.0, 0.0), (0.006, 0.0), (0.006, 0.014), (0.0, 0.016)], segments=24)
        for side in (-1.0, 1.0):
            self._mesh(f"Rheostat/Terminal{'L' if side < 0 else 'R'}", _at(post, rx + side * (half + 0.012), ry - 0.022, BENCH_TOP), m["brass"])
        # Slider-bar terminal: wired with the left coil end, the slider sets the resistance in the loop.
        self._mesh("Rheostat/RailTerminal", _at(post, *RHEOSTAT_RAIL_TERMINAL), m["brass"])

    def _wire(self, name: str, start, end, *, material: str = "red") -> None:
        # Short terminal tails descend to supported tabletop slack around casework.
        routes = {
            'CellToSwitch': ((.65,-1),.035,(0,-1),.04,[(.15,-.268),(.185,-.272)]),
            'SwitchToAmmeter': ((0,-1),.04,(-.5,1),.06,
                                [(.319,-.278),(.399,-.232),(.399,.233),(.34,.293),(.102,.293)]),
            'AmmeterToRheostat': ((1,0),.06,(0,1),.035,
                                   [(.362,.084),(.296,.035),(.078,.035),(-.064,.034)]),
            'RheostatToCell': ((-1,0),.03,(0,-1),.04,
                                [(-.458,-.170),(-.384,-.265),(-.064,-.284)]),
            'VoltmeterPositive': ((-1,0),.06,(0,-1),.04,
                                   [(-.488,.090),(-.514,-.225),(-.404,-.335),(.012,-.335)]),
            'VoltmeterNegative': ((1,0),.06,(-.6,.8),.035,
                                   [(.030,.087),(.025,.010),(-.034,-.016),(-.071,-.032)]),
        }
        sd, sl, ed, el, guides = routes[name]
        table_z = BENCH_TOP + .0018

        def tail(point, direction, distance):
            point = np.asarray(point, dtype=float)
            direction = np.r_[direction, 0.].astype(float)
            direction /= np.linalg.norm(direction)
            edge = point + direction * distance
            edge[2] = max(point[2] - .010, table_z + .012)
            foot = edge + direction * .065
            foot[2] = table_z
            tangent = direction * .018 - [0.,0., min(.035, (edge[2] - table_z) / 2)]
            top = geo.bezier(point, point + [0.,0.,.012], edge - tangent, edge, samples=30)
            fall = geo.bezier(edge, edge + tangent, foot - direction * .035, foot, samples=40)
            return np.vstack((top, fall[1:])), direction

        first, sd = tail(start, sd, sl)
        last, ed = tail(end, ed, el)
        points = np.array([first[-1], *[(x,y,table_z) for x,y in guides], last[-1]])
        tangents = [sd * .025]
        for previous, point, following in zip(points, points[1:], points[2:]):
            vector = following - previous
            tangents.append(vector / np.linalg.norm(vector) *
                            min(np.linalg.norm(point - previous), np.linalg.norm(following - point)) * .25)
        tangents.append(-ed * .025)
        pieces = [first]
        for index in range(len(points) - 1):
            pieces.append(geo.bezier(points[index], points[index] + tangents[index],
                          points[index+1] - tangents[index+1], points[index+1], samples=80)[1:])
        path = np.vstack([*pieces, last[-2::-1]])
        if name == "VoltmeterNegative":
            # Low crossing over the ammeter return. Both shoulders rest on the bench.
            distance = np.linalg.norm(path[:, :2] - (.028,.035),axis=1)
            path[:,2] += .005 * np.maximum(0.,1-(distance/.030)**2)**2
        self._mesh(f"Wires/{name}", geo.tube(path, 0.0017, segments=12), self.m[material])

    def build_wires(self) -> None:
        cx, cy = CELL_CENTER
        sx, sy = SWITCH_CENTER
        rx, ry = RHEOSTAT_CENTER
        half = RHEOSTAT_LENGTH / 2.0
        cell_pos = (cx + CELL_LENGTH / 2.0 + 0.006, cy, BENCH_TOP + 0.050)
        cell_neg = (cx - CELL_LENGTH / 2.0 - 0.006, cy, BENCH_TOP + 0.050)
        meter_top = BENCH_TOP + METER_SIZE[2] + 0.020 + METER_RISE
        v_pos = (METER_X["voltmeter"] - 0.045, METER_Y - 0.008, meter_top)
        v_neg = (METER_X["voltmeter"] + 0.045, METER_Y - 0.008, meter_top)
        a_pos = (METER_X["ammeter"] - 0.045, METER_Y - 0.008, meter_top)
        a_neg = (METER_X["ammeter"] + 0.045, METER_Y - 0.008, meter_top)
        self._wire("CellToSwitch", cell_pos, (sx - 0.040, sy-.027, BENCH_TOP + 0.032))
        self._wire("SwitchToAmmeter", (sx + 0.040, sy-.027, BENCH_TOP + 0.032), a_pos)
        rail_x, rail_y, rail_z = RHEOSTAT_RAIL_TERMINAL
        self._wire("AmmeterToRheostat", a_neg, (rail_x, rail_y, rail_z + 0.016), material="black")
        self._wire("RheostatToCell", (rx - half - 0.012, ry - 0.022, BENCH_TOP + 0.016), cell_neg, material="black")
        # Separate sense and load crimp positions on the same conducting plates.
        self._wire("VoltmeterPositive", v_pos, (cell_pos[0],cy-.009,cell_pos[2]))
        self._wire("VoltmeterNegative", v_neg, (cell_neg[0],cy+.009,cell_neg[2]), material="black")

    def build_lights(self) -> None:
        dome = UsdLux.DomeLight.Define(self.stage, f"{self.bench_path}/Lights/Dome")
        dome.CreateIntensityAttr(250.)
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

    # -- live state ----------------------------------------------------------
    def set_needles(self, voltage_v: float, current_a: float) -> None:
        self.live.needles["voltmeter"].Set(float(needle_angle_deg(voltage_v, VOLTMETER_FULL_SCALE_V)))
        self.live.needles["ammeter"].Set(float(needle_angle_deg(current_a, AMMETER_FULL_SCALE_A)))

    def set_switch(self, closed: bool) -> None:
        self.live.blade.Set(0.0 if closed else SWITCH_OPEN_DEG)

    def set_rheostat(self, fraction: float) -> None:
        x0, y0, z0 = self._slider_base
        travel = RHEOSTAT_LENGTH - 0.020
        self.live.slider.Set(Gf.Vec3d(x0 + travel * float(np.clip(fraction, 0.0, 1.0)), y0, z0))

    # -- cameras (world coordinates) ------------------------------------------
    def camera_view(self, view: str):
        if view == "overview":
            return _bench_to_world((0.30, -0.66, 0.42)), _bench_to_world((-0.01, 0.02, 0.09))
        if view in METER_X:
            x = METER_X[view]
            # Leave both extreme graduations visible on widescreen captures.
            return _bench_to_world((x, METER_FACE_Y - .17, DIAL_CENTER_Z+METER_RISE)), _bench_to_world((x, METER_FACE_Y, DIAL_CENTER_Z+METER_RISE))
        if view == "meters":
            # Look over the rheostat support while keeping both dials in frame.
            return _bench_to_world((0.0, METER_FACE_Y - 0.65, DIAL_CENTER_Z+METER_RISE+.18)), _bench_to_world((0.0, METER_FACE_Y, DIAL_CENTER_Z+METER_RISE))
        if view == "rheostat":
            rx, ry = RHEOSTAT_CENTER
            return _bench_to_world((rx + 0.02, ry - 0.30, RHEOSTAT_RAIL_Z + 0.10)), _bench_to_world((rx, ry, RHEOSTAT_AXIS_Z))
        raise ValueError(f"unknown circuit camera view: {view}")


__all__ = ["BENCH_ORIGIN", "CircuitBench"]
