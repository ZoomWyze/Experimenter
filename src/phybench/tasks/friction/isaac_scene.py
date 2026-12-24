"""Original apparatus moved out of central Studio routing into its task plugin."""
from __future__ import annotations
import math
import numpy as np
from .model import TRAVEL_LENGTH_M
from phybench.labkit.scaled_context import ScaledContext
def quat_y(angle: float) -> np.ndarray:
    return np.array([math.cos(angle / 2), 0.0, math.sin(angle / 2), 0.0])

def quat_x(angle: float) -> np.ndarray:
    return np.array([math.cos(angle / 2), math.sin(angle / 2), 0.0, 0.0])

class FrictionIsaacScene:
    task_id="friction"
    def __init__(self,context):
        context=ScaledContext(context,TRAVEL_LENGTH_M/2.38)
        self.context=context
        self.root_path=context.root(self.task_id)
        # View from the downhill side so the seated mass stays visible even at 45掳.
        self.overview_camera=tuple(context.point(p).tolist() for p in ([-3.55,-4.85,3.45],[0,.10,1.25]))
        from pxr import UsdGeom
        stage=context.stage
        root,box,sphere,cylinder=context.root,context.box,context.sphere,context.cylinder
        SEVEN_SEGMENTS = {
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
        def seven_segment_number(path: str, value: int, position, height: float = .030) -> None:
            """Build a small, camera-readable two-digit ruler label from cuboids."""
            text = str(int(value))
            digit_width = height * .56
            spacing = height * .72
            start_x = float(position[0]) - spacing * (len(text) - 1) / 2
            y, center_z = float(position[1]), float(position[2])
            horizontal = (digit_width, .018, height * .11)
            vertical = (height * .11, .018, height * .43)
            offsets = {
                "a": (0.0, height * .50, horizontal),
                "b": (digit_width * .50, height * .25, vertical),
                "c": (digit_width * .50, -height * .25, vertical),
                "d": (0.0, -height * .50, horizontal),
                "e": (-digit_width * .50, -height * .25, vertical),
                "f": (-digit_width * .50, height * .25, vertical),
                "g": (0.0, 0.0, horizontal),
            }
            for digit_index, digit in enumerate(text):
                center_x = start_x + digit_index * spacing
                for segment in SEVEN_SEGMENTS[digit]:
                    dx, dz, scale = offsets[segment]
                    box(
                        f"{path}/Digit{digit_index}/{segment}",
                        (center_x + dx, y, center_z + dz),
                        scale,
                        "black",
                        roughness=.78,
                    )
        fp = root("friction")
        box(f"{fp}/Base", (0, .25, .55), (3.25, 1.18, .16), "steel", metallic=.78, roughness=.20)
        box(f"{fp}/InstrumentPanel", (0, .79, .82), (3.02, .06, .48), "white", metallic=.30, roughness=.34)
        box(f"{fp}/MassRack", (0, .68, .62), (2.18, .34, .07), "steel", metallic=.76, roughness=.22)
        friction_pivot = np.array([-1.35, .20, .72])
        friction_ramp_length = 2.72
        friction_block_length = .34
        friction_travel_margin = friction_block_length / 2
        friction_travel_length = friction_ramp_length - 2 * friction_travel_margin
        friction_ramp = box(
            f"{fp}/Incline/Frame", friction_pivot, (friction_ramp_length, .78, .10),
            "steel", metallic=.78, roughness=.24,
        )
        friction_surface = box(
            f"{fp}/Incline/FrictionSample", friction_pivot, (friction_ramp_length, .70, .025),
            "white", roughness=.55,
        )
        # A narrow coloured strip identifies the replaceable friction sample without
        # adding a guide rail that would create an unintended lateral contact.
        friction_sample_strip = box(
            f"{fp}/Incline/SampleIdStrip", friction_pivot, (friction_ramp_length, .035, .032),
            "yellow", metallic=.70, roughness=.30,
        )
        friction_block = box(
            f"{fp}/Block/Body", friction_pivot, (.34, .42, .25),
            "cyan", metallic=.30, roughness=.22,
        )
        friction_marker = box(
            f"{fp}/Block/PositionMarker", friction_pivot, (.035, .44, .27),
            "red", roughness=.34,
        )
        friction_mass_tray = cylinder(
            f"{fp}/Block/MassTray", friction_pivot, .14, .025, "brass",
            metallic=.86, roughness=.19,
        )
        # A visible central clamp fixes the interchangeable cartridge to its tray.
        friction_mass_clamp = cylinder(
            f"{fp}/Block/MassClamp", friction_pivot, .035, .025, "steel",
            metallic=.78, roughness=.25,
        )
        friction_pivot_pin = cylinder(
            f"{fp}/Pivot/Pin", friction_pivot, .050, .96, "amber",
            quat_x(math.pi / 2), metallic=.82, roughness=.18,
        )
        for side, y in (("Front", -.30), ("Rear", .70)):
            box(
                f"{fp}/Pivot/{side}Bracket", (-1.35, y, .66), (.22, .10, .30),
                "steel", metallic=.82, roughness=.18,
            )

        # A telescoping support makes the commanded inclination mechanically legible.
        # It follows the high end of the ramp and never contacts the sliding block.
        friction_lift_column = cylinder(
            f"{fp}/Lift/Column", (1.20, -.27, 1.0), .055, 1.0, "steel",
            metallic=.82, roughness=.18,
        )
        friction_lift_pad = cylinder(
            f"{fp}/Lift/Pad", (1.20, -.27, 1.0), .10, .012, "amber",
            metallic=.82, roughness=.18,
        )

        friction_lift_joint = sphere(f"{fp}/Lift/Joint", (1.20,-.10,1.), .012, "steel")

        # Four distinct mass cartridges remain visible on their dock. Each marked
        # value is the calibrated total moving mass (carrier tare included); the
        # selected cartridge moves onto the carrier as one physical object.
        friction_mass_specs = {
            grams: (.018/context.scale, ((grams-30)/1000/8500/(math.pi*.018**2))/context.scale)
            for grams in (50,100,200,400)
        }
        friction_mass_docks = {
            50: np.array([-.82, .66, .6775]),
            100: np.array([-.28, .66, .6825]),
            200: np.array([.32, .66, .6900]),
            400: np.array([.94, .66, .70]),
        }
        friction_mass_docks={g:np.array([p[0],p[1],.655+friction_mass_specs[g][1]/2]) for g,p in friction_mass_docks.items()}
        friction_weights = {
            grams: cylinder(
                f"{fp}/CalibrationMasses/Mass{grams}g", friction_mass_docks[grams],
                radius, height, "amber", metallic=.82, roughness=.18,
            )
            for grams, (radius, height) in friction_mass_specs.items()
        }
        for grams, dock in friction_mass_docks.items():
            seven_segment_number(
                f"{fp}/MassLabels/Mass{grams}g", grams,
                (dock[0], .755, .91), height=.075,
            )

        # The scale is calibrated from 0 m at the release end to 1 m at the hinge.
        # Ticks are 0.1 m apart; every 0.2 m tick is longer.
        friction_ticks = [
            box(
                f"{fp}/DistanceScale/Tick{index:02d}", friction_pivot,
                (.026 if index % 2 == 0 else .014, .10 if index % 2 == 0 else .06, .002),
                "black", roughness=.74,
            )
            for index in range(11)
        ]
        friction_scale_origin = box(
            f"{fp}/DistanceScale/ReleaseOrigin", friction_pivot, (.035, .10, .002),
            "red", roughness=.30,
        )

        # A visible electromagnetic release head distinguishes a constrained threshold
        # observation from a free dynamic trial. It stays outside the calibrated span.
        friction_release_post = box(
            f"{fp}/ReleaseMechanism/Post", friction_pivot, (.08, .08, .24),
            "steel", metallic=.82, roughness=.25,
        )
        friction_release_head = box(
            f"{fp}/ReleaseMechanism/Electromagnet", friction_pivot, (.075, .16, .08),
            "red", metallic=.42, roughness=.25,
        )

        # The dial sits on the camera-facing side. Its fixed 5-degree graduations and
        # moving pointer expose the same commanded angle shown by the calibrated PNG.
        friction_dial_center = friction_pivot + np.array([0.0, -.65, 0.0])
        cylinder(
            f"{fp}/AngleDial/Axle", friction_pivot + np.array([0., -.55, 0.]),
            .025, .20, "steel", quat_x(math.pi / 2), metallic=.82,
        )
        friction_dial = cylinder(
            f"{fp}/AngleDial/Face", friction_dial_center, .20, .035, "white",
            quat_x(math.pi / 2), roughness=.72,
        )
        friction_dial_ticks = []
        for angle in range(0, 46, 5):
            theta = math.radians(angle)
            radial = np.array([math.cos(theta), 0.0, math.sin(theta)])
            tick = box(
                f"{fp}/AngleDial/Tick{angle:02d}", friction_dial_center + radial * .17,
                (.035 if angle % 15 == 0 else .025, .045, .008),
                "black", roughness=.76,
            )
            tick.set_world_pose(friction_dial_center + radial * .17, quat_y(-theta))
            friction_dial_ticks.append(tick)
        friction_pointer = box(
            f"{fp}/AngleDial/Pointer", friction_dial_center, (.18, .045, .012),
            "red", roughness=.28,
        )
        cylinder(
            f"{fp}/AngleDial/Hub", friction_dial_center, .025, .055, "brass",
            quat_x(math.pi / 2), metallic=.86, roughness=.18,
        )


        def update_friction(
            angle_deg: float = 20.0,
            mass_g: int = 50,
            position_m: float = 0.0,
            apparatus_state: str = "configured",
            dial_angle_deg: float | None = None,
        ) -> None:
            theta = math.radians(max(0.0, min(float(angle_deg), 45.0)))
            direction = np.array([math.cos(theta), 0.0, math.sin(theta)])
            normal = np.array([-math.sin(theta), 0.0, math.cos(theta)])
            orientation = quat_y(-theta)
            ramp_center = friction_pivot + direction * (friction_ramp_length / 2)
            friction_ramp.set_world_pose(ramp_center, orientation)
            friction_surface.set_world_pose(ramp_center + normal * .063, orientation)
            friction_sample_strip.set_world_pose(
                ramp_center + np.array([0.0, -.355, 0.0]) + normal * .074,
                orientation,
            )
            distance = max(0.0, min(float(position_m), TRAVEL_LENGTH_M))
            along_ramp = friction_travel_margin + friction_travel_length * (1.0 - distance / TRAVEL_LENGTH_M)
            block_center = (
                friction_pivot
                + direction * along_ramp
                + normal * .2005
            )
            friction_block.set_world_pose(block_center, orientation)
            friction_marker.set_world_pose(block_center + normal * .01, orientation)
            friction_mass_tray.set_world_pose(block_center + normal * .1375, orientation)
            selected_mass = int(mass_g)
            friction_mass_clamp.set_world_pose(
                block_center + normal * (.150 + friction_mass_specs[selected_mass][1] + .0125),
                orientation,
            )
            for grams, weight in friction_weights.items():
                if grams == selected_mass:
                    height = friction_mass_specs[grams][1]
                    weight.set_world_pose(block_center + normal * (.150 + height / 2), orientation)
                else:
                    weight.set_world_pose(friction_mass_docks[grams], np.array([1.0, 0.0, 0.0, 0.0]))
            for index, tick in enumerate(friction_ticks):
                # position_m increases downhill, so Tick00 belongs at the high release
                # end and Tick10 (1 m) at the hinge.
                point = friction_pivot + direction * (
                    friction_travel_margin + friction_travel_length * (1.0 - index / 10)
                )
                tick.set_world_pose(point + np.array([0.0, -.285, 0.0]) + normal * .0765, orientation)
            scale_start = friction_pivot + direction * (friction_ramp_length - friction_travel_margin)
            friction_scale_origin.set_world_pose(
                scale_start + np.array([0.0, -.285, 0.0]) + normal * .0765,
                orientation,
            )
            # Side-mounted latch: post bottom rests on the sample top (.0755).
            # The head meets the block's rear side, then withdraws laterally.
            release_anchor = (friction_pivot + direction *
                              (friction_ramp_length - friction_travel_margin))
            friction_release_post.set_world_pose(
                release_anchor + np.array([0., .31, 0.]) + normal * .1955, orientation)
            head_y = .29 if apparatus_state in {"configured", "held"} else .39
            friction_release_head.set_world_pose(
                release_anchor + np.array([0., head_y, 0.]) + normal * .2755, orientation)
            dial_theta = theta if dial_angle_deg is None else math.radians(dial_angle_deg)
            dial_direction = np.array([math.cos(dial_theta), 0., math.sin(dial_theta)])
            friction_pointer.set_world_pose(friction_dial_center + dial_direction * .085, quat_y(-dial_theta))

            high_end = friction_pivot + direction * (friction_ramp_length - .10)
            base_top = .63
            # Tilted pad is flush with the frame underside. A ball joint
            # connects it to the vertical column without penetrating the frame.
            pad_center = high_end - normal * (.05 + .006)
            pad_center[1] = -.10
            joint_center = pad_center - normal * (.006 + .012)
            support_height = joint_center[2] - .006 - base_top
            friction_lift_column.set_world_pose(
                np.array([joint_center[0], -.10, base_top + support_height / 2]))
            friction_lift_column.set_local_scale(np.array([1.0, 1.0, support_height]))
            friction_lift_pad.set_world_pose(pad_center, orientation)
            friction_lift_joint.set_world_pose(joint_center)
        self._update=lambda state: update_friction(
            float(state["angle_deg"] if state.get("angle_deg") is not None else 20),
            int(state.get("mass_g") or 50), float(state.get("position_m") or 0),
            str(state.get("apparatus_state") or "configured"),
            (state.get("instruments", {}).get("inclination_dial") or {}).get("angle_deg"))

        self._scene_state = {}
        self._panel = None
        self._stage = context.stage
        self._panel_root = context.root(self.task_id)
        self.reset()
    def reset(self):
        self._update({})
    def sync(self,scene_state):
        self._scene_state = scene_state or {}
        self._update(self._scene_state)
    def apply_tool(self,name,arguments,result,scene_state):
        if result.get("success"): self.sync(scene_state)
    def camera_view(self,view):
        if view == "overview":
            if self._panel is not None:
                self._panel.show(view, self._scene_state)
            return self.overview_camera
        from .visual_lab import FrictionVisualLab
        if view not in FrictionVisualLab.views:
            raise ValueError("Unknown instrument view")
        if self._panel is None:
            from .instrument_panel import InstrumentPanel
            self._panel = InstrumentPanel(self._stage, self._panel_root)
        self._panel.show(view, self._scene_state)
        return self._panel.camera
    def update_animation(self):
        return None

    def begin_capture_replay(self):
        self._replay_state = dict(self._scene_state)

    def capture_at(self, time_s):
        state = dict(self._replay_state)
        state["position_m"] = float(np.interp(
            time_s, state["trajectory_t_s"], state["trajectory_position_m"]))
        state["apparatus_state"] = "observed"
        self._update(state)

    def end_capture_replay(self):
        self._update(self._scene_state)

def create_scene(context):
    return FrictionIsaacScene(context)
