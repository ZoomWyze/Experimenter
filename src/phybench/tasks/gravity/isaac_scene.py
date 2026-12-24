"""Task-owned Isaac scene for the apple free-fall gravity experiment."""

from __future__ import annotations

import os
import time
from typing import Any

import numpy as np
from .display import clock_reading_s


class GravityIsaacScene:
    """Measurement-first free-fall apparatus built from stable USD primitives."""

    task_id = "gravity"
    overview_camera = ([3.75, -5.35, 3.05], [0.0, 0.0, 1.40])
    # A level camera looking along +Y: its view direction and image rows have no X component,
    # so a ruler tick and the apple centre at the same height and depth land on the same image
    # row although the ruler stands beside the apple (no parallax).
    measurement_camera = ([-0.25, -4.86, 1.83], [-0.25, 0.0, 1.83])
    # The apparatus stands on the shared room table (isaac_runtime /World/Room/Table, top at 0.47 m).
    table_top_z = 0.47
    top_rail_z = 3.30
    ruler_zero_z = 0.63
    ruler_top_cm = 240
    ruler_minor_cm = 2
    ruler_left_x = 0.075
    closeup_cameras = {
        # Leave room for the timer in front of the ruler on a 16:9 sensor.
        "measurement_upper": ([-.15, -3.24, 2.21], [-.15, 0., 2.21]),
        "measurement_lower": ([-.15, -2.98, 1.29], [-.15, 0., 1.29]),
    }
    closeup_height_ranges = {"measurement_upper": (.95, 2.25), "measurement_lower": (0., 1.30)}
    # Tick faces and the apple centre share y=0, including the landing zero.
    ruler_tick_face_y = 0.0

    def __init__(self, context):
        self.context = context
        self.root_path = context.root(self.task_id)
        self.ruler_scale_m = 0.01
        self.ruler_label_y = .004  # 12 mm raised digits seat against the face at y=.010.
        # The benchmark trajectory is the apple centre height above the ruler zero, and a fall
        # ends at height 0.  The catch pad sits so that the resting apple centre is level with
        # the ruler zero: the apple visibly lands when the trajectory and the stopwatch end.
        self.apple_radius = 0.040
        # The fruit is slightly elongated in Z for a more natural silhouette.
        # Use that rendered half-extent for contact, rather than the unscaled
        # sphere radius, so the scaled mesh never clips into the foam.
        self.apple_half_extent_z = self.apple_radius * 1.05
        self.catch_surface_z = self.ruler_zero_z - self.apple_half_extent_z
        self.apple_rest_height_m = 0.0
        self.release_head = None
        self.release_rod = None
        self._released_height_m = 1.25
        # Motion trails are useful for debugging a replay, but read as a row
        # of duplicate/"ghost" apples in the live experiment.  Keep them
        # opt-in and disabled for normal visual observations.
        self.show_trajectory = os.environ.get(
            "PHYBENCH_GRAVITY_SHOW_TRAIL", "0"
        ).strip().lower() in {"1", "true", "yes", "on"}
        self.apple = None
        self.centre_index = None
        self.stem = None
        self.leaf = None
        self._markers = []
        self._pending_height_m = None
        self._trajectory_t = None
        self._trajectory_z = None
        self._timer_error_offsets_s = []
        self._drop_id = None
        self._drop_started_at = None
        self._timer_running = False
        self._timer_s = 0.0
        self._capture_replay_active = False
        self._capture_saved_drop_started_at = None
        self._capture_saved_timer_running = False
        self._timer_digit_slots: list[dict[str, Any]] = []
        self._timer_decimal = None
        self._timer_decimal_target = np.array([0.0, 0.0, -2.0], dtype=float)
        self._build_apparatus()
        self.reset()

    def _segment(self, path, start, end, radius, color, **kwargs):
        start = np.asarray(start, dtype=float)
        end = np.asarray(end, dtype=float)
        vector = end - start
        length = float(np.linalg.norm(vector))
        return self.context.cylinder(
            path,
            (start + end) / 2.0,
            radius,
            length,
            color,
            self.context.quat_from_z(vector),
            **kwargs,
        )

    def _build_digit(
        self,
        path: str,
        digit: str,
        x: float,
        z: float,
        *,
        y: float | None = None,
        color: str = "black",
        emissive: float = 0.0,
        size: float = 1.0,
        stroke: float = 0.022,
    ) -> dict[str, Any]:
        """A seven-segment digit ``size`` times 0.13 m wide and 0.17 m tall, strokes ``stroke`` thick."""
        patterns = {
            "0": "abcedf", "1": "bc", "2": "abged", "3": "abgcd",
            "4": "fgbc", "5": "afgcd", "6": "afgecd", "7": "abc",
            "8": "abcdefg", "9": "abfgcd",
        }
        w, h, t = .13 * size, .085 * size, stroke
        segments = {
            "a": (0.0, h, (w, 0.012, t)),
            "b": (w / 2, h / 2, (t, 0.012, h)),
            "c": (w / 2, -h / 2, (t, 0.012, h)),
            "d": (0.0, -h, (w, 0.012, t)),
            "e": (-w / 2, -h / 2, (t, 0.012, h)),
            "f": (-w / 2, h / 2, (t, 0.012, h)),
            "g": (0.0, 0.0, (w, 0.012, t)),
        }
        segments_out: dict[str, Any] = {}
        y_position = self.ruler_label_y if y is None else float(y)
        for name in patterns[digit]:
            dx, dz, dimensions = segments[name]
            segments_out[name] = self.context.box(
                f"{path}/{name}",
                (x + dx, y_position, z + dz),
                dimensions,
                color,
                roughness=.34 if emissive > 0.0 else .72,
                emissive=emissive,
            )
        return segments_out

    def _build_number(self, path: str, value: int, x: float, z: float, *, size: float = 1.0, stroke: float = 0.022) -> None:
        """Digits of ``value`` centred on (x, z)."""
        text = str(value)
        spacing = .18 * size + stroke
        start = x - spacing * (len(text) - 1) / 2.0
        for index, digit in enumerate(text):
            self._build_digit(f"{path}/D{index}", digit, start + index * spacing, z, size=size, stroke=stroke)

    def _add_fastener(self, path: str, position: tuple[float, float, float]) -> None:
        """Add a small countersunk fastener to make the apparatus read as assembled."""
        c = self.context
        c.cylinder(
            f"{path}/Head",
            position,
            .028,
            .012,
            "black",
            orientation=c.quat_from_z(np.array([0., -1., 0.])),
            metallic=.72,
            roughness=.24,
        )
        c.box(
            f"{path}/Slot",
            (position[0], position[1] - .008, position[2]),
            (.030, .006, .004),
            "aluminum",
            metallic=.75,
            roughness=.25,
        )

    def _build_digital_timer(self, root: str) -> None:
        """Build a camera-readable stopwatch driven by the simulated drop clock.

        The timer is intentionally a scene asset rather than a model-visible
        numeric result.  The visual track reads the seven-segment display from
        the same RGB frames as the ruler and apple.  Each slot owns seven
        pale segments over a matte black display face; inactive foreground
        segments are moved below the floor so the display can be updated
        without recreating USD prims every frame.
        """
        c = self.context
        # The stopwatch stands on its own post left of the fall, in front of the frame, so the
        # measurement camera frames only the height of the fall.  ``s`` scales the original
        # 1.42 m housing; its digits stay about 0.13 m tall.
        s = .60
        center_x, front_y, center_z = -0.64, -0.36, 1.75
        c.box(
            f"{root}/Timing/DigitalTimer/Body",
            (center_x, front_y, center_z),
            (1.42 * s, .34 * s, .66 * s),
            "anodized",
            metallic=.68,
            roughness=.24,
        )
        c.box(
            f"{root}/Timing/DigitalTimer/Bezel",
            (center_x, front_y - .177 * s, center_z),
            (1.24 * s, .032 * s, .50 * s),
            "black",
            metallic=.18,
            roughness=.30,
        )
        c.box(
            f"{root}/Timing/DigitalTimer/DisplayGlass",
            (center_x, front_y - .198 * s, center_z),
            (1.10 * s, .016 * s, .42 * s),
            "black",
            roughness=1.0,
            opacity=1.0,
            emissive=0.0,
        )
        c.box(
            f"{root}/Timing/DigitalTimer/StatusStrip",
            (center_x, front_y - .194 * s, center_z + .235 * s),
            (.76 * s, .012 * s, .018 * s),
            "yellow",
            roughness=.25,
            emissive=1.2,
        )
        bottom = center_z - .33 * s
        bench_top = self.table_top_z
        c.box(
            f"{root}/Timing/DigitalTimer/StandPost",
            (center_x, front_y + .04, (bottom + bench_top) / 2.0),
            (.06, .06, bottom - bench_top),
            "steel",
            metallic=.70,
            roughness=.28,
        )
        c.box(
            f"{root}/Timing/DigitalTimer/StandFoot",
            (center_x, front_y + .04, bench_top + .012),
            (.34, .26, .024),
            "steel",
            metallic=.70,
            roughness=.28,
        )
        # Small hardware details make the instrument read as an assembled
        # benchtop timer instead of a floating digital overlay.
        for index, x in enumerate((center_x - .53 * s, center_x + .53 * s)):
            c.cylinder(
                f"{root}/Timing/DigitalTimer/Fastener{index}",
                (x, front_y - .198 * s, center_z + .235 * s),
                .012 * s,
                .010,
                "aluminum",
                orientation=self.context.quat_from_z(np.array([0.0, -1.0, 0.0])),
                metallic=.75,
                roughness=.24,
            )
        c.cylinder(
            f"{root}/Timing/DigitalTimer/ResetButton",
            (center_x - .45 * s, front_y - .17 * s - .005, center_z - .285 * s),
            .035 * s,
            .018,
            "red",
            orientation=self.context.quat_from_z(np.array([0.0, -1.0, 0.0])),
            metallic=.12,
            roughness=.25,
        )
        c.cylinder(
            f"{root}/Timing/DigitalTimer/ModeButton",
            (center_x + .45 * s, front_y - .17 * s - .005, center_z - .285 * s),
            .035 * s,
            .018,
            "amber",
            orientation=self.context.quat_from_z(np.array([0.0, -1.0, 0.0])),
            metallic=.12,
            roughness=.25,
        )

        segment_layout = {
            "a": (0.0, 0.105, (0.16, 0.018, 0.022)),
            "b": (0.080, 0.050, (0.022, 0.018, 0.096)),
            "c": (0.080, -0.050, (0.022, 0.018, 0.096)),
            "d": (0.0, -0.105, (0.16, 0.018, 0.022)),
            "e": (-0.080, -0.050, (0.022, 0.018, 0.096)),
            "f": (-0.080, 0.050, (0.022, 0.018, 0.096)),
            "g": (0.0, 0.0, (0.16, 0.018, 0.022)),
        }
        # Display format is 00.000 seconds.  The decimal point is a physical
        # indicator, not an HTML/text overlay, so it remains visible in RGB captures.
        digit_x = [center_x + offset * s for offset in (-.43, -.23, .03, .23, .43)]
        display_y = front_y - .206 * s - .0005
        for slot_index, x in enumerate(digit_x):
            slot: dict[str, Any] = {}
            for name, (dx, dz, (sx, sy, sz)) in segment_layout.items():
                dimensions = (sx * s, .001, sz * s)
                # Unlit segments are not drawn: faint outlines made 0, 6, 7 and 8 look alike.
                obj = c.box(
                    f"{root}/Timing/DigitalTimer/Display/Slot{slot_index}/Segment{name}",
                    (x + dx * s, display_y, -2.0),
                    dimensions,
                    "ivory",
                    roughness=1.0,
                    emissive=.25,
                )
                slot[name] = (obj, np.array([x + dx * s, display_y, center_z + dz * s], dtype=float))
            self._timer_digit_slots.append(slot)
        decimal_x, decimal_z = center_x - .10 * s, center_z - .105 * s
        self._timer_decimal = c.box(
            f"{root}/Timing/DigitalTimer/Display/Decimal",
            (decimal_x, display_y, -2.0),
            (.046 * s, .001, .046 * s),
            "ivory",
            roughness=1.0,
            emissive=.25,
        )
        self._timer_decimal_target = np.array([decimal_x, display_y, decimal_z], dtype=float)

    def _set_timer_display(self, elapsed_s: float) -> None:
        """Update the physical seven-segment display without exposing a value."""
        if not self._timer_digit_slots:
            return
        milliseconds = int(np.clip(round(max(0.0, float(elapsed_s)) * 1000.0), 0, 99999))
        whole, fraction = divmod(milliseconds, 1000)
        digits = [whole // 10, whole % 10, fraction // 100, (fraction // 10) % 10, fraction % 10]
        patterns = {
            0: "abcdef", 1: "bc", 2: "abged", 3: "abgcd", 4: "fgbc",
            5: "afgcd", 6: "afgecd", 7: "abc", 8: "abcdefg", 9: "abfgcd",
        }
        hidden = np.array([0.0, 0.0, -2.0], dtype=float)
        for slot, digit in zip(self._timer_digit_slots, digits):
            active = set(patterns[digit])
            for name, (obj, target) in slot.items():
                obj.set_world_pose(target if name in active else hidden)
        if self._timer_decimal is not None:
            self._timer_decimal.set_world_pose(self._timer_decimal_target)
        self._timer_s = milliseconds / 1000.0

    def _build_camera(self, root: str) -> None:
        """An industrial camera beside the frame; decoration, never a reading."""
        c = self.context
        c.box(f"{root}/Imaging/Camera/StandFoot", (1.42, .34, self.table_top_z + .012),
              (.24, .24, .024), "steel", metallic=.7)
        c.cylinder(f"{root}/Imaging/Camera/StandPost", (1.42, .34, (self.table_top_z + 1.655) / 2),
                   .025, 1.655 - self.table_top_z, "steel", metallic=.7)
        c.box(
            f"{root}/Imaging/Camera/Body",
            (1.42, .34, 1.78),
            (.34, .26, .25),
            "anodized",
            metallic=.62,
            roughness=.25,
        )
        c.cylinder(
            f"{root}/Imaging/Camera/Lens",
            (1.42, .11, 1.78),
            .095,
            .22,
            "black",
            orientation=self.context.quat_from_z(np.array([0.0, -1.0, 0.0])),
            metallic=.18,
            roughness=.22,
        )
        c.cylinder(
            f"{root}/Imaging/Camera/LensGlass",
            (1.42, -.005, 1.78),
            .062,
            .012,
            "blue",
            orientation=self.context.quat_from_z(np.array([0.0, -1.0, 0.0])),
            roughness=.12,
            opacity=.82,
            emissive=0.0,
        )
        c.sphere(
            f"{root}/Imaging/Camera/Status",
            (1.57, .21, 1.88),
            .018,
            "red",
            emissive=2.0,
        )
        self._segment(
            f"{root}/Imaging/Camera/Cable",
            (1.55, .42, 1.67),
            (1.58, .92, self.table_top_z + .012),
            .012,
            "rubber",
            roughness=.82,
        )

    def _build_calibration_and_safety(self, root: str) -> None:
        """Add level/plumb references and transparent guards without blocking the camera."""
        c = self.context
        c.cylinder(
            f"{root}/Calibration/BubbleLevelBody",
            (-.74, .26, .522),
            .052,
            .34,
            "acrylic",
            orientation=self.context.quat_from_z(np.array([0.0, 1.0, 0.0])),
            opacity=.20,
            metallic=0.,
            roughness=.24,
        )
        c.sphere(
            f"{root}/Calibration/Bubble",
            (-.74, .26, .522),
            .025,
            "green",
            opacity=1.,
            emissive=.8,
        )
        c.box(
            f"{root}/Calibration/PlumbBracket",
            (-.97, -.165, self.top_rail_z - .20),
            (.18, .17, .03),
            "aluminum",
            metallic=.7,
            roughness=.25,
        )
        self._segment(
            f"{root}/Calibration/PlumbLine",
            (-.90, -.23, self.top_rail_z - .215),
            (-.90, -.23, .665),
            .008,
            "black",
            roughness=.65,
        )
        c.sphere(
            f"{root}/Calibration/PlumbBob",
            (-.90, -.23, .61),
            .055,
            "brass",
            metallic=.78,
            roughness=.20,
        )
        c.box(
            f"{root}/Safety/LeftPanel",
            (-1.22, .34, (self.table_top_z + 3.38) / 2.0),
            (.025, .82, 3.38 - self.table_top_z),
            "acrylic",
            roughness=.14,
            opacity=.10,
        )
        c.box(
            f"{root}/Safety/RightPanel",
            (1.22, .34, (self.table_top_z + 3.38) / 2.0),
            (.025, .82, 3.38 - self.table_top_z),
            "acrylic",
            roughness=.14,
            opacity=.10,
        )
        c.box(
            f"{root}/Safety/TopPanel",
            (0.0, .34, 3.38),
            (2.44, .82, .025),
            "acrylic",
            roughness=.14,
            opacity=.08,
        )

    def _build_catch_details(self, root: str) -> None:
        c = self.context
        # A low tray on the bench: the foam top is the catch surface, where the resting apple
        # centre is level with the ruler zero.
        pad_top = self.table_top_z + .027
        c.box(
            f"{root}/CatchTray/FoamInsert",
            (0.0, -.03, (pad_top + self.catch_surface_z) / 2.0),
            (.78, .60, self.catch_surface_z - pad_top),
            "rubber",
            roughness=.94,
        )
        for name, y in (("FrontLip", -.48), ("RearLip", .44)):
            c.box(
                f"{root}/CatchTray/{name}",
                (0.0, y, self.table_top_z + .04),
                (.90, .055, .08),
                "steel",
                metallic=.65,
                roughness=.29,
            )

    def _build_ruler(self, root: str) -> None:
        """A ruler whose ticks stand in the plane of the falling apple centre, next to the apple.

        Ticks every ``ruler_minor_cm``, longer ticks every 10 cm and 50 cm, and a number every 20 cm.
        """
        c = self.context
        left, right = self.ruler_left_x, self.ruler_left_x + .50
        bottom = max(self.ruler_zero_z - .04, self.catch_surface_z + .017)
        top = self.ruler_zero_z + self.ruler_top_cm * self.ruler_scale_m + .04
        for index, z in enumerate((.88, 2.85)):
            c.box(f"{root}/Ruler/Clamp{index}", (.72, .09, z), (.64, .04, .05),
                  "steel", metallic=.7)
        # Recess the board behind the aligned ticks so they remain visible.
        c.box(f"{root}/Ruler/Face", ((left + right) / 2.0, .02, (bottom + top) / 2.0), (right - left, .02, top - bottom), "ivory", roughness=.42)
        c.box(f"{root}/Ruler/Body", ((left + right) / 2.0, .055, (bottom + top) / 2.0), (right - left + .03, .05, top - bottom + .03), "aluminum", metallic=.6, roughness=.3)
        depth = .012
        tick_y = self.ruler_tick_face_y + depth / 2.0
        for centimetre in range(0, self.ruler_top_cm + 1, self.ruler_minor_cm):
            z = self.ruler_zero_z + centimetre * self.ruler_scale_m
            major = centimetre % 50 == 0
            medium = centimetre % 10 == 0
            length = .13 if major else .09 if medium else .05
            c.box(
                f"{root}/Ruler/Tick{centimetre:03d}",
                (left + .005 + length / 2.0, tick_y, z),
                (length, depth, .006 if major else .004 if medium else .003),
                "black",
                roughness=.74,
            )
        for centimetre in range(0, self.ruler_top_cm + 1, 20):
            self._build_number(
                f"{root}/Ruler/Label{centimetre:03d}",
                centimetre,
                left + .27,
                self.ruler_zero_z + centimetre * self.ruler_scale_m,
                size=.50,
                stroke=.009,
            )

    def _build_apparatus(self) -> None:
        c = self.context
        root = self.root_path
        table, rail = self.table_top_z, self.top_rail_z
        c.box(f"{root}/Backboard", (0.0, 1.18, (table + 3.50) / 2.0), (4.4, .10, 3.50 - table), "navy", roughness=.70)
        for index, (x, z) in enumerate(((-1.02, .85), (1.02, .85), (-1.02, 2.9), (1.02, 2.9))):
            c.box(f"{root}/BackboardMounts/Tie{index}", (x, .605, z), (.06, 1.05, .06),
                  "steel", metallic=.7)
        post_height = rail + .05 - table
        for name, x in (("LeftPost", -1.02), ("RightPost", 1.02)):
            c.box(f"{root}/Frame/{name}", (x, 0.0, table + post_height / 2.0), (.12, .16, post_height), "aluminum", metallic=.75, roughness=.25)
        c.box(f"{root}/Frame/TopRail", (0.0, 0.0, rail), (2.16, .16, .13), "aluminum", metallic=.75, roughness=.25)
        for index, position in enumerate(
            ((-1.02, -.086, rail - .10), (1.02, -.086, rail - .10), (-1.02, -.086, table + .29), (1.02, -.086, table + .29))
        ):
            self._add_fastener(f"{root}/Frame/Fastener{index}", position)

        self._build_ruler(root)
        # Electromagnet release head on a rod from the top rail; it moves to each set height.
        self.release_rod = c.cylinder(f"{root}/Release/Rod", (0.0, 0.0, 2.5), .012, 1.0, "steel", metallic=.7, roughness=.25)
        self.release_head = c.cylinder(f"{root}/Release/Magnet", (0.0, 0.0, 2.0), .05, .05, "black", metallic=.5, roughness=.3)
        self._build_digital_timer(root)
        self._build_camera(root)

        c.box(f"{root}/CatchTray/Base", (0.0, -.02, table + .0075), (.90, .88, .015), "steel", metallic=.68, roughness=.27)
        c.box(f"{root}/CatchTray/Pad", (0.0, -.02, table + .021), (.80, .65, .012), "rubber", roughness=.9)
        self._build_catch_details(root)
        self._build_calibration_and_safety(root)

        self.apple = c.sphere(
            f"{root}/Apple/Fruit",
            (0.0, 0.0, 1.55),
            self.apple_radius,
            "red",
            metallic=.03,
            roughness=.28,
        )
        self.apple.set_local_scale(np.array([1.0, .93, 1.05]))
        # A short physical centre index, in the apple-centre plane, ends beside
        # the ruler. It gives a stable height reference without printing a value
        # or adding a full-width guide line to the image.
        self.centre_index = c.box(f"{root}/Apple/CentreIndex", (.052, 0., 1.55),
                                  (.040, .006, .004), "ivory", roughness=1., emissive=.15)
        self.stem = c.cylinder(f"{root}/Apple/Stem", (0.0, 0.0, 1.69), .003, .020, "steel", metallic=.55, roughness=.24)
        self.leaf = c.sphere(f"{root}/Apple/Leaf", (.055, 0.0, 1.73), .014, "green", metallic=.0, roughness=.38)
        self.leaf.set_local_scale(np.array([1.8, .65, .18]))
        if self.show_trajectory:
            for index in range(14):
                marker = c.sphere(
                    f"{root}/Apple/Trail{index:02d}",
                    (0.0, 0.0, -2.0),
                    .020,
                    "red",
                    metallic=.0,
                    roughness=.35,
                    opacity=.24,
                )
                self._markers.append(marker)

    def _set_release_head(self, height_m: float) -> None:
        """Hang the release magnet just above the stem of an apple released from ``height_m``."""

        if self.release_head is None or self.release_rod is None:
            return
        head_z = self.ruler_zero_z + float(height_m) + .087
        rail_bottom = self.top_rail_z - .065
        self.release_head.set_world_pose(np.array([0.0, 0.0, head_z]))
        length = max(.01, rail_bottom - (head_z + .025))
        self.release_rod.set_world_pose(np.array([0.0, 0.0, rail_bottom - length / 2.0]))
        self.release_rod.set_local_scale(np.array([1.0, 1.0, length]))

    def _move_apple(self, height_m: float) -> None:
        # Height 0 is the resting apple on the catch surface; the clamp keeps a replay from
        # tunnelling into the tray.
        height = max(float(height_m), self.apple_rest_height_m)
        z = self.ruler_zero_z + height
        for obj, offset in ((self.apple, 0.0), (self.stem, .052), (self.leaf, .052)):
            if obj is not None:
                obj.set_world_pose(np.array([0.0, 0.0, z + offset]))
        if self.centre_index is not None:
            self.centre_index.set_world_pose(np.array([.052, 0., z]))

    @staticmethod
    def _hide(obj) -> None:
        obj.set_world_pose(np.array([0.0, 0.0, -2.0]))

    def _update_markers(self) -> None:
        for marker in self._markers:
            self._hide(marker)
        if (
            not self.show_trajectory
            or self._trajectory_z is None
            or self._trajectory_t is None
            or not self._trajectory_t.size
        ):
            return
        times = np.linspace(float(self._trajectory_t[0]), float(self._trajectory_t[-1]), len(self._markers))
        heights = np.interp(times, self._trajectory_t, self._trajectory_z)
        for marker, height_m in zip(self._markers, heights):
            marker.set_world_pose(np.array([0.0, .02, self.ruler_zero_z + float(height_m)]))

    def reset(self) -> None:
        self._pending_height_m = None
        self._trajectory_t = None
        self._trajectory_z = None
        self._timer_error_offsets_s = []
        self._drop_id = None
        self._drop_started_at = None
        self._timer_running = False
        self._capture_replay_active = False
        self._capture_saved_drop_started_at = None
        self._capture_saved_timer_running = False
        self._set_timer_display(0.0)
        self._move_apple(1.25)
        self._set_release_head(1.25)
        for marker in self._markers:
            self._hide(marker)

    def _place_release_head(self) -> None:
        """The magnet stays where the shown drop started until that drop is over, then moves to a new set height."""

        falling = self._drop_started_at is not None or self._capture_replay_active
        if falling and self._trajectory_z is not None and self._trajectory_z.size:
            self._set_release_head(float(self._trajectory_z[0]))
        elif self._pending_height_m is not None:
            self._set_release_head(self._pending_height_m)
        else:
            self._set_release_head(self._released_height_m)

    def _rest_pose(self) -> None:
        """Idle pose after a drop: raised to a newly set release height, else landed."""

        self._place_release_head()
        if self._pending_height_m is not None:
            self._set_timer_display(0.0)
            self._move_apple(self._pending_height_m)
        elif self._trajectory_z is not None and self._trajectory_z.size:
            self._set_timer_display(clock_reading_s(float(self._trajectory_t[-1]), getattr(self, "_timer_error_offsets_s", ())))
            self._move_apple(float(self._trajectory_z[-1]))

    def sync(self, scene_state: dict[str, Any]) -> None:
        self._timer_scale = float(scene_state.get("timer_scale", 1.0))
        self._timer_error_offsets_s = list(scene_state.get("timer_error_offsets_s") or [])
        pending = scene_state.get("pending_height_m")
        self._pending_height_m = None if pending is None else float(pending)
        released = scene_state.get("apple_height_m")
        self._released_height_m = 1.25 if released is None else float(released)
        drop_id = scene_state.get("drop_id")
        new_drop = drop_id != self._drop_id
        if new_drop:
            self._drop_id = drop_id
            self._drop_started_at = time.monotonic() if scene_state.get("dropped") else None
            self._timer_running = bool(scene_state.get("dropped"))
            self._set_timer_display(0.0)
        self._trajectory_t = np.asarray(scene_state.get("trajectory_t_s") or [], dtype=float)
        self._trajectory_z = np.asarray(scene_state.get("trajectory_height_m") or [], dtype=float)
        self._place_release_head()
        if not self._trajectory_t.size or not self._trajectory_z.size:
            raw_height = scene_state.get("apple_height_m")
            self._move_apple(1.25 if raw_height is None else float(raw_height))
            return
        self._update_markers()
        # Do not teleport an active drop back to its release height every time
        # a tool result arrives.  Tool calls can be frequent while the stream
        # is playing; only a newly released drop should reset the pose.
        if new_drop:
            raw_height = scene_state.get("apple_height_m")
            self._move_apple(1.25 if raw_height is None else float(raw_height))
        elif self._drop_started_at is None and not self._capture_replay_active:
            self._rest_pose()

    def apply_tool(self, name, arguments, result, scene_state) -> None:
        if result.get("success"):
            self.sync(scene_state)

    def camera_view(self, view: str):
        if view == "overview":
            return self.overview_camera
        if view == "measurement":
            return self.measurement_camera
        if view in self.closeup_cameras:
            # Fixed, level cameras preserve ruler/apple alignment. Both include
            # the physical stopwatch; replaying a view never creates a new drop.
            return self.closeup_cameras[view]
        raise ValueError(f"unknown gravity camera view: {view}")

    def begin_capture_replay(self) -> None:
        """Pause live animation while a visual sequence is sampled.

        The numerical trajectory remains private to Isaac.  ``capture_at`` is
        only called by the local runtime to place the rendered apparatus at a
        timestamp; the model receives RGB frames and the physical timer, never
        these hidden coordinates.
        """

        if self._capture_replay_active:
            return
        self._capture_saved_drop_started_at = self._drop_started_at
        self._capture_saved_timer_running = self._timer_running
        self._capture_replay_active = True

    def capture_at(self, time_s: float) -> None:
        """Render one deterministic trajectory timestamp for a frame."""

        if self._trajectory_t is None or self._trajectory_z is None:
            return
        if not self._trajectory_t.size or not self._trajectory_z.size:
            return
        elapsed = float(np.clip(float(time_s), self._trajectory_t[0], self._trajectory_t[-1]))
        height = float(np.interp(elapsed, self._trajectory_t, self._trajectory_z))
        self._set_timer_display(clock_reading_s(elapsed, getattr(self, "_timer_error_offsets_s", ())))
        self._move_apple(height)
        self._place_release_head()

    def end_capture_replay(self) -> None:
        """Restore the live animation state after a sequence capture."""

        if not self._capture_replay_active:
            return
        saved_started_at = self._capture_saved_drop_started_at
        saved_timer_running = self._capture_saved_timer_running
        self._capture_replay_active = False
        self._capture_saved_drop_started_at = None
        self._capture_saved_timer_running = False
        if saved_started_at is None:
            # A completed drop returns to its idle pose (landed, or raised to a
            # newly set release height) rather than the last replay timestamp.
            self._drop_started_at = None
            self._timer_running = False
            self._rest_pose()
        else:
            self._drop_started_at = saved_started_at
            self._timer_running = saved_timer_running
            self._place_release_head()

    def update_animation(self) -> None:
        if self._capture_replay_active:
            return
        if self._drop_started_at is None or self._trajectory_t is None or not self._trajectory_t.size:
            return
        duration = float(self._trajectory_t[-1])
        elapsed = min(duration, time.monotonic() - self._drop_started_at)
        if self._timer_running:
            self._set_timer_display(clock_reading_s(elapsed, getattr(self, "_timer_error_offsets_s", ())))
        height = float(np.interp(elapsed, self._trajectory_t, self._trajectory_z))
        self._move_apple(height)
        if elapsed >= duration:
            # Freeze the landed pose.  This also avoids repeatedly writing the
            # same transform after contact, which can look like a temporal
            # ghost in streamed frames on slower clients.
            self._drop_started_at = None
            self._timer_running = False
            if self._pending_height_m is not None:
                self._rest_pose()
            else:
                self._place_release_head()


def create_scene(context):
    return GravityIsaacScene(context)
