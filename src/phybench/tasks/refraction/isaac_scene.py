"""Task-owned Isaac scene plugin for the optical refraction bench."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
from phybench.labkit.scaled_context import ScaledContext


RAY_COLORS = {450: "blue", 532: "green", 650: "red"}


class RefractionIsaacScene:
    """A measurement-first optical bench built from stable USD primitives.

    RTX shading is deliberately cosmetic: the hidden analytical model owns the
    scored ray geometry.  The scene therefore remains reproducible while still
    presenting the agent with a believable protractor, optical block, laser,
    and luminous ray path.
    """

    task_id = "refraction"
    overview_camera = ([0.0, 0.15, 9.0], [0.0, 0.15, 0.73])
    measurement_camera = ([0.0, 0.15, 4.90], [0.0, 0.15, 0.70])

    def __init__(self, context):
        context=ScaledContext(context,.12,offset=(0,0,.0114))
        self.context = context
        self.overview_camera=tuple(context.point(p).tolist() for p in self.overview_camera)
        self.measurement_camera=tuple(context.point(p).tolist() for p in self.measurement_camera)
        self.root_path = context.root(self.task_id)
        self.center = np.array([0.0, 0.15, 0.71])
        self.ray_scale = 1.08
        self.ray_z = 0.7805
        self._build_apparatus()
        self._build_laser()
        self._build_rays()
        self._configure_readout_contrast()
        self.reset()

    def _configure_readout_contrast(self) -> None:
        """Keep markings dark and rays saturated under the shared room lights."""
        from pxr import Usd, UsdShade
        from phybench.labkit.usd import MaterialLibrary
        mats = MaterialLibrary(self.context.stage,self.root_path+'/ReadoutLooks',lambda _: '')
        ink = mats.preview('ScaleInk',(0.,0.,0.),roughness=1.)
        face = mats.preview('MatteScale',(0.,0.,0.),roughness=1.,emissive=(.72,.75,.70))
        colors = {450:(.015,.035,.70),532:(.005,.50,.015),650:(.65,.005,.008)}
        rays = {w:mats.preview(f'Ray{w}',(0.,0.,0.),roughness=1.,emissive=rgb)
                for w,rgb in colors.items()}
        for prim in Usd.PrimRange(self.context.stage.GetPrimAtPath(self.root_path)):
            if not prim.IsA(UsdShade.Material) and prim.GetTypeName() in ('Mesh','Cube','Cylinder'):
                path = str(prim.GetPath())
                material = None
                if path.endswith('/Protractor/Dial'):
                    material = face
                elif any(part in path for part in ('/Protractor/Ticks/','/Protractor/Labels/',
                                                   '/Protractor/OuterRing/','/Markers/')):
                    material = ink
                elif '/Rays/W' in path:
                    wavelength = int(path.split('/Rays/W')[1].split('/')[0])
                    material = rays[wavelength]
                if material is not None:
                    UsdShade.MaterialBindingAPI.Apply(prim).Bind(material)

    def _segment(
        self,
        path: str,
        start: np.ndarray,
        end: np.ndarray,
        radius: float,
        color: str,
        *,
        metallic: float = 0.0,
        roughness: float = 0.45,
        opacity: float = 1.0,
        emissive: float = 0.0,
    ):
        vector = np.asarray(end, dtype=float) - np.asarray(start, dtype=float)
        length = float(np.linalg.norm(vector))
        return self.context.cylinder(
            path,
            (np.asarray(start, dtype=float) + np.asarray(end, dtype=float)) / 2.0,
            radius,
            length,
            color,
            self.context.quat_from_z(vector),
            metallic=metallic,
            roughness=roughness,
            opacity=opacity,
            emissive=emissive,
        )

    def _build_apparatus(self) -> None:
        c = self.context
        root = self.root_path

        # Layered optical breadboard, rubber feet, and fasteners give the
        # apparatus a real laboratory scale instead of a single floating box.
        c.box(
            f"{root}/Breadboard/LowerFrame",
            (0.0, 0.15, 0.53625),
            (3.7, 3.7, 0.1225),
            "anodized",
            metallic=.78,
            roughness=.21,
        )
        from phybench.labkit import geometry as geo
        from phybench.labkit.usd import MaterialLibrary, author_mesh, place
        materials = MaterialLibrary(c.stage, root+"/Breadboard/Looks", str)
        steel = materials.preview("BrushedSteel", (.46,.53,.61), metallic=.83, roughness=.28)
        plate = geo.optical_breadboard((3.7*c.scale,3.7*c.scale,.055*c.scale))
        author_mesh(c.stage, root+"/Breadboard/TopPlate",
                    place(plate,*c.point((0.,.15,.625))), steel)
        for index, (x, y) in enumerate(((-1.38, -0.94), (1.38, -0.94), (-1.38, 1.24), (1.38, 1.24))):
            c.cylinder(
                f"{root}/Breadboard/Fastener{index}",
                (x, y, .663),
                .038,
                .016,
                "brass",
                metallic=.92,
                roughness=.14,
            )
            c.cylinder(
                f"{root}/Breadboard/Foot{index}",
                (x, y, .425),
                .105,
                .10,
                "rubber",
                roughness=.82,
            )

        # A metal bezel protects an ivory engraved measuring disk.
        c.cylinder(
            f"{root}/Protractor/Bezel",
            self.center + np.array([0.0, 0.0, -.0375]),
            1.205,
            .040,
            "anodized",
            metallic=.80,
            roughness=.20,
        )
        c.cylinder(
            f"{root}/Protractor/Dial",
            self.center,
            1.145,
            .035,
            "ivory",
            metallic=.04,
            roughness=.66,
        )
        self._build_ring("OuterRing", 1.075, .729, .0015, "black")
        self._build_ring("InnerRing", .885, .729, .0015, "steel")
        self._build_ticks()
        self._build_labels()
        self._build_medium()

        # Flat interface, normal, and a machined center pin remain above the
        # acrylic so both overview and measurement views have crisp landmarks.
        c.box(
            f"{root}/Markers/Interface",
            (0.0, self.center[1], .729),
            (1.48, .018, .003),
            "black",
            metallic=.20,
            roughness=.48,
        )
        c.box(
            f"{root}/Markers/Normal",
            (0.0, self.center[1], .729),
            # End before the two zero labels. The ticks mark the axis beyond them.
            (.018, 1.48, .003),
            "black",
            metallic=.20,
            roughness=.48,
        )
    def _build_ring(
        self,
        name: str,
        radius: float,
        z: float,
        thickness: float,
        color: str,
        segments: int = 96,
    ) -> None:
        for index in range(segments):
            first = 2.0 * math.pi * index / segments
            second = 2.0 * math.pi * (index + 1) / segments
            start = self.center + np.array([radius * math.sin(first), radius * math.cos(first), z - self.center[2]])
            end = self.center + np.array([radius * math.sin(second), radius * math.cos(second), z - self.center[2]])
            self._segment(
                f"{self.root_path}/Protractor/{name}/Segment{index:03d}",
                start,
                end,
                thickness,
                color,
                metallic=.42 if color != "black" else .08,
                roughness=.40,
            )

    def _build_ticks(self) -> None:
        for degrees in range(0, 360, 2):
            radians = math.radians(degrees)
            is_ten = degrees % 10 == 0
            is_five = degrees % 5 == 0
            length = .105 if is_ten else (.075 if is_five else .048)
            outer = 1.055
            direction = np.array([math.sin(radians), math.cos(radians), 0.0])
            start = self.center + direction * (outer - length) + np.array([0.0, 0.0, .019])
            end = self.center + direction * outer + np.array([0.0, 0.0, .019])
            self._segment(
                f"{self.root_path}/Protractor/Ticks/Tick{degrees:03d}",
                start,
                end,
                .003,
                "black",
                roughness=1.,
            )

    def _build_digit(self, path: str, digit: str, x: float, y: float, scale: float = .032) -> None:
        horizontal = (scale * .72, scale * .20, .003)
        vertical = (scale * .20, scale * .72, .003)
        segments = {
            "a": (0.0, scale, horizontal),
            "b": (scale * .62, scale * .50, vertical),
            "c": (scale * .62, -scale * .50, vertical),
            "d": (0.0, -scale, horizontal),
            "e": (-scale * .62, -scale * .50, vertical),
            "f": (-scale * .62, scale * .50, vertical),
            "g": (0.0, 0.0, horizontal),
        }
        patterns = {
            "0": "abcdef",
            "1": "bc",
            "2": "abged",
            "3": "abgcd",
            "4": "fgbc",
            "5": "afgcd",
            "6": "afgecd",
            "7": "abc",
            "8": "abcdefg",
            "9": "abfgcd",
        }
        for name in patterns[digit]:
            dx, dy, dimensions = segments[name]
            self.context.box(
                f"{path}/{name}",
                (x + dx, y + dy, .729),
                dimensions,
                "black",
                roughness=.76,
            )

    def _build_number(self, path: str, value: int, x: float, y: float) -> None:
        text = str(value)
        spacing = .050
        start = x - spacing * (len(text) - 1) / 2.0
        for index, digit in enumerate(text):
            self._build_digit(f"{path}/D{index}", digit, start + index * spacing, y)

    def _build_labels(self) -> None:
        radius = .81
        # The two normal-axis zeros and two interface-axis nineties are drawn
        # once; the earlier prototype drew coincident copies and produced dark,
        # unreadable blobs.
        self._build_number(f"{self.root_path}/Protractor/Labels/North0", 0, 0.0, self.center[1] + radius)
        self._build_number(f"{self.root_path}/Protractor/Labels/South0", 0, 0.0, self.center[1] - radius)
        self._build_number(f"{self.root_path}/Protractor/Labels/West90", 90, -radius, self.center[1])
        self._build_number(f"{self.root_path}/Protractor/Labels/East90", 90, radius, self.center[1])
        for value in range(10, 90, 10):
            radians = math.radians(value)
            x_offset = radius * math.sin(radians)
            y_offset = radius * math.cos(radians)
            for x_name, x_sign in (("W", -1), ("E", 1)):
                for y_name, y_sign in (("S", -1), ("N", 1)):
                    self._build_number(
                        f"{self.root_path}/Protractor/Labels/{x_name}{y_name}{value}",
                        value,
                        self.center[0] + x_sign * x_offset,
                        self.center[1] + y_sign * y_offset,
                    )

    def _build_medium(self) -> None:
        # One watertight semicircular prism. RTX shading illustrates the block;
        # the analytical Snell-law solution remains the scored ray geometry.
        from phybench.labkit.geometry import MeshData, _vertex_normals
        from phybench.labkit.usd import MaterialLibrary, author_mesh
        c=self.context
        radius=.745
        angles=np.linspace(0,math.pi,97)
        ring=np.array([(radius*math.cos(a),radius*math.sin(a)+self.center[1]) for a in angles])
        points=np.array([c.point((x,y,z)) for z in (.728,.833) for x,y in ring])
        n=len(ring)
        faces=[tuple(range(n-1,-1,-1)),tuple(range(n,2*n))]
        faces += [(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
        counts=np.array([len(f) for f in faces]);indices=np.array([v for f in faces for v in f])
        data=MeshData(points,counts,indices,_vertex_normals(points,counts,indices))
        mats=MaterialLibrary(c.stage,self.root_path+'/Medium/Looks',lambda _: '',quality='realtime')
        # Cosmetic shading must not name a known material or reveal the hidden index.
        glass=mats.preview('OpticalMedium', (.76,.90,.96), opacity=.18,
                           roughness=.12, fractional=True)
        author_mesh(c.stage,self.root_path+'/Medium/Block',data,glass)

    def _build_laser(self) -> None:
        c = self.context
        root = self.root_path
        hidden = (0.0, 0.0, -2.0)
        self.laser_carriage = c.box(
            f"{root}/Laser/Carriage",
            hidden,
            (.24, .24, .075),
            "anodized",
            metallic=.84,
            roughness=.18,
        )
        self.laser_turntable = c.cylinder(
            f"{root}/Laser/Turntable",
            hidden,
            .10,
            .040,
            "aluminum",
            metallic=.88,
            roughness=.15,
        )
        self.laser_post = c.cylinder(
            f"{root}/Laser/Post",
            hidden,
            .035,
            .060,
            "steel",
            metallic=.90,
            roughness=.12,
        )
        self.laser_barrel = c.cylinder(
            f"{root}/Laser/Barrel",
            hidden,
            .040,
            1.0,
            "anodized",
            metallic=.76,
            roughness=.16,
        )
        self.laser_focus = c.cylinder(
            f"{root}/Laser/FocusRing",
            hidden,
            .045,
            1.0,
            "brass",
            metallic=.91,
            roughness=.12,
        )
        self.laser_nozzle = c.cylinder(
            f"{root}/Laser/Nozzle",
            hidden,
            .038,
            1.0,
            "steel",
            metallic=.92,
            roughness=.10,
        )
        self.laser_leds = {
            wavelength: c.sphere(
                f"{root}/Laser/Indicator/W{wavelength}",
                hidden,
                .027,
                color,
                roughness=.10,
                emissive=4.0,
            )
            for wavelength, color in RAY_COLORS.items()
        }

    def _build_rays(self) -> None:
        self.rays: dict[int, dict[str, tuple[Any, ...]]] = {}
        for wavelength, color in RAY_COLORS.items():
            groups: dict[str, tuple[Any, ...]] = {}
            for name in ("incident", "reflected", "transmitted", "ghost"):
                base = f"{self.root_path}/Rays/W{wavelength}/{name}"
                # One opaque emissive core avoids nested transparent ray shells.
                groups[name] = (
                    self.context.cylinder(
                        f"{base}/Core",
                        (0.0, 0.0, -2.0),
                        .007 if name != "ghost" else .004,
                        1.0,
                        color,
                        metallic=.0,
                        roughness=.06,
                        opacity=1.,
                        emissive=3.0,
                    ),
                )
            self.rays[wavelength] = groups

    @staticmethod
    def _hide_object(obj) -> None:
        obj.set_world_pose(np.array([0.0, 0.0, -2.0]))

    def _hide_ray(self, ray_pair) -> None:
        for ray in ray_pair:
            self._hide_object(ray)

    def _set_segment(self, ray_pair, segment) -> None:
        if not segment:
            self._hide_ray(ray_pair)
            return
        start = np.array([segment[0][0], segment[0][1], 0.0], dtype=float) * self.ray_scale + self.center
        end = np.array([segment[1][0], segment[1][1], 0.0], dtype=float) * self.ray_scale + self.center
        start[2] = self.ray_z
        end[2] = self.ray_z
        vector = end - start
        orientation = self.context.quat_from_z(vector)
        length = float(np.linalg.norm(vector))
        for ray in ray_pair:
            ray.set_world_pose((start + end) / 2.0, orientation)
            ray.set_local_scale(np.array([1.0, 1.0, length]))

    def _position_laser(self, solution: dict[str, Any], wavelength: int) -> None:
        segment = solution.get("incident_segment") or ((-.5, -.866), (0.0, 0.0))
        source = self.center.copy()
        source[:2] += np.asarray(segment[0], dtype=float)[:2] * self.ray_scale
        source[2] = self.ray_z
        target = self.center.copy()
        target[2] = self.ray_z
        direction = target - source
        direction /= max(float(np.linalg.norm(direction)), 1e-9)
        orientation = self.context.quat_from_z(direction)

        mount_xy = source[:2] - direction[:2] * .28
        self.laser_carriage.set_world_pose(np.array([mount_xy[0], mount_xy[1], .690]))
        self.laser_turntable.set_world_pose(np.array([mount_xy[0], mount_xy[1], .7475]))
        self.laser_post.set_world_pose(np.array([mount_xy[0], mount_xy[1], .7775]))

        barrel_length = .42
        barrel_center = source - direction * (barrel_length / 2.0 - .018)
        self.laser_barrel.set_world_pose(barrel_center, orientation)
        self.laser_barrel.set_local_scale(np.array([1.0, 1.0, barrel_length]))

        focus_center = source - direction * .075
        self.laser_focus.set_world_pose(focus_center, orientation)
        self.laser_focus.set_local_scale(np.array([1.0, 1.0, .055]))
        nozzle_center = source - direction * .018
        self.laser_nozzle.set_world_pose(nozzle_center, orientation)
        self.laser_nozzle.set_local_scale(np.array([1.0, 1.0, .070]))

        indicator_position = source - direction * .16 + np.array([0.0, 0.0, .072])
        for candidate, led in self.laser_leds.items():
            if candidate == wavelength:
                led.set_world_pose(indicator_position)
            else:
                self._hide_object(led)

    def reset(self) -> None:
        default_solution = {
            "incident_segment": ((-math.sin(math.radians(30)), -math.cos(math.radians(30))), (0.0, 0.0))
        }
        self._position_laser(default_solution, 650)
        for group in self.rays.values():
            for ray_pair in group.values():
                self._hide_ray(ray_pair)

    def sync(self, scene_state: dict[str, Any]) -> None:
        solution = scene_state.get("solution") or {}
        wavelength = int(solution.get("wavelength_nm", 650))
        self._position_laser(solution, wavelength)
        for group in self.rays.values():
            for ray_pair in group.values():
                self._hide_ray(ray_pair)
        if not scene_state.get("laser_emitted"):
            return
        group = self.rays.get(wavelength)
        if group is None:
            return
        self._set_segment(group["incident"], solution.get("incident_segment"))
        self._set_segment(group["reflected"], solution.get("reflected_segment"))
        self._set_segment(group["transmitted"], solution.get("transmitted_segment"))
        ghost_angle = scene_state.get("ghost_ray_angle_deg")
        if ghost_angle is None:
            return
        side = str(solution.get("incident_side") or "air_to_medium")
        outgoing_sign = 1.0 if side == "air_to_medium" else -1.0
        radians = math.radians(float(ghost_angle))
        end = (math.sin(radians), outgoing_sign * math.cos(radians))
        self._set_segment(group["ghost"], ((0.0, 0.0), end))

    def apply_tool(self, name, arguments, result, scene_state) -> None:
        if result.get("success"):
            self.sync(scene_state)

    def camera_view(self, view: str):
        if view == "overview":
            return self.overview_camera
        if view == "measurement":
            return self.measurement_camera
        raise ValueError(f"unknown refraction camera view: {view}")

    def update_animation(self) -> None:
        return None


def create_scene(context):
    return RefractionIsaacScene(context)
