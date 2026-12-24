"""Direct-intervention and RGB-only free-fall laboratories."""

from __future__ import annotations
from phybench.core.prospective import ProspectiveLab

import math
import json
import os
from pathlib import Path
from typing import Any
from uuid import uuid4

import numpy as np

from phybench.agent.protocol import ToolResult
from phybench.core.outcomes import OutcomeLabMixin
from phybench.robot_free.lab import SAFE_TAG, RobotFreeLab

from .display import clock_reading_s
from .evaluator import evaluate_episode
from .isaac_scene import GravityIsaacScene
from .model import HEIGHT_MAX_M, HEIGHT_MIN_M, GravityModel, normalize_difficulty
from .visual import render_measurement_png
from .contract import INSTRUMENT_READINGS, TASK_PROMPT, evidence_requirements


GRAVITY_DIFFICULTIES = ("L1", "L2", "L3", "L4")
REFERENCE_HEIGHTS_M = (0.75, 1.25, 1.75, 2.25)
SAMPLE_HZ_RANGE = (30.0, 30.0)
MAX_OBSERVATION_POINTS = 36
VISUAL_VIEWS = ("overview", "measurement", "measurement_upper", "measurement_lower")


class _DropIdSet(set):
    """Set of public string IDs with read-only integer compatibility lookup."""
    def __init__(self, values, drops):
        super().__init__(values)
        self._legacy = {index: row.get("drop_id", index)
                        for index, row in enumerate(drops)}

    def __contains__(self, value):
        if type(value) is int:
            value = self._legacy.get(value, value)
        return super().__contains__(value)


# Demo recording (tools/tasks/record_demo.py): the reference agent reads privileged values, so the
# video replays each drop on the measurement camera after release_apple.
DEMO_SHOTS = {"release_apple": {"view": "measurement", "fps": 60, "play_fps": 15, "seconds": "trajectory"}}

# What the Isaac measurement close-up shows (isaac_scene.py).  The apple centre falls along
# x = y = 0 and rests on the catch pad at the ruler zero, so a fall ends at height 0 on both
# tracks.  The ruler ticks stand beside the apple, their front face 1 cm in front of the plane of
# the apple centre, and the level measurement camera looks straight along +Y: a tick and the
# apple centre at the same height share an image row to within a few millimetres.
# ruler_reading_m keeps that small offset exact.
RULER_ZERO_Z = GravityIsaacScene.ruler_zero_z
RULER_TICKS_XY = (GravityIsaacScene.ruler_left_x, GravityIsaacScene.ruler_tick_face_y)
RULER_MINOR_CM = GravityIsaacScene.ruler_minor_cm
APPLE_REST_HEIGHT_M = 0.0
MEASUREMENT_CAMERA = GravityIsaacScene.measurement_camera


def stopwatch_reading_s(time_s: float) -> float:
    """The stopwatch shows whole milliseconds (isaac_scene._set_timer_display)."""

    return int(np.clip(round(max(0.0, float(time_s)) * 1000.0), 0, 99999)) / 1000.0


def ruler_reading_m(height_m: float) -> float:
    """The ruler mark on the same close-up image row as an apple centre ``height_m`` above the ruler zero."""

    eye, target = (np.asarray(point, dtype=float) for point in MEASUREMENT_CAMERA)
    forward = (target - eye) / np.linalg.norm(target - eye)
    if RULER_TICKS_XY[1] == 0.0 and forward[2] == 0.0:
        # In the same depth plane with a level camera the projective mapping
        # is the identity, including exact zero at landing.
        return float(height_m)
    right = np.cross(forward, (0.0, 0.0, 1.0))
    up = np.cross(right / np.linalg.norm(right), forward)
    apple = np.array([0.0, 0.0, RULER_ZERO_Z + float(height_m)]) - eye
    row = float(apple @ up) / float(apple @ forward)
    # A tick dz above the camera lies on that row when (tick.up + up_z dz) / (tick.forward + forward_z dz) = row.
    tick = np.array([*RULER_TICKS_XY, eye[2]]) - eye
    dz = (row * float(tick @ forward) - float(tick @ up)) / (up[2] - row * forward[2])
    return float(eye[2] + dz - RULER_ZERO_Z)


class GravityLab(ProspectiveLab, OutcomeLabMixin, RobotFreeLab):
    """Apple-drop lab with a hidden deterministic gravity field."""

    task_id = "gravity"
    visual_only = False

    def __init__(
        self,
        *,
        seed: int,
        output_dir: str | Path,
        difficulty: str | None = None,
    ):
        super().__init__(seed=seed, output_dir=output_dir)
        self._difficulty = normalize_difficulty(
            difficulty or os.environ.get("PHYBENCH_GRAVITY_DIFFICULTY", "L1")
        )
        self._model = GravityModel(seed=seed, difficulty=self._difficulty)
        # Independent display-event RNG; scientific trajectories remain paired.
        self._observation_realistic = self._difficulty in ('L2', 'L4')
        self._drop_height_m: float | None = None
        self._height_pending = False
        self._pending_observation: str | None = None
        self._capture_binding = None
        self._release_prefix = uuid4().hex
        self._drops: list[dict[str, Any]] = []
        self._displayed: list[dict[str, Any]] = []
        self._sampled: set[str] = set()
        self._observed: set[str] = set()
        # ProspectiveLab normally creates these lazily.  Gravity keeps them
        # explicit so an empty episode has the same protocol surface as one
        # that has already recorded a commitment.
        self._predictions = []
        self._evidence_receipts = set()
        self._queued_visual_receipts = []

    @property
    def difficulty(self) -> str:
        return self._difficulty

    @property
    def drops(self) -> list[dict[str, Any]]:
        return [
            {
                "drop_id": row["drop_id"],
                "height_m": float(row["height_m"]),
                "trajectory": dict(row["trajectory"]),
                "sampled": bool(row["sampled"]),
                "observed": bool(row["observed"]),
            }
            for row in self._drops
        ]

    @property
    def displayed(self) -> list[dict[str, Any]]:
        """Privileged: every (stopwatch, ruler) pair an instrument showed, for the evaluator and the reference."""

        return [dict(row) for row in self._displayed]

    def _public_help(self) -> dict[str, Any]:
        return {
            "tools": ["help", "state_hypothesis", "set_drop_height", "release_apple", "read_trajectory", "submit"],
            "goal": (
                TASK_PROMPT
            ),
            "height_range_m": [HEIGHT_MIN_M, HEIGHT_MAX_M],
            "acceptance": evidence_requirements(),
            "release_height": "height of the apple centre above the ruler zero",
            "measurement_reporting": INSTRUMENT_READINGS,
            "ruler_zero": "level with the centre of the apple resting on the catch pad",
            "apple_mass_g": 150,
            "sample_hz_range": list(SAMPLE_HZ_RANGE),
            "observation_points_per_drop": MAX_OBSERVATION_POINTS,
            "observation_policy": "Both tracks share 36 instants at 30 Hz, held at landing; repeated reads add no new instants.",
            "units": {"time": "s", "height": "m"},
            "robot_present": False,
        }

    def public_setup(self) -> dict[str, Any]:
        setup = self._public_help()
        setup.pop("tools")
        return setup

    def help(self) -> dict[str, Any]:
        self._call("help", {})
        return self._result("help", ToolResult(True, "available free-fall tools", self._public_help()))

    def set_drop_height(self, height_m: float) -> dict[str, Any]:
        args = {"height_m": float(height_m)}
        self._call("set_drop_height", args)
        if not HEIGHT_MIN_M <= args["height_m"] <= HEIGHT_MAX_M:
            return self._result(
                "set_drop_height",
                ToolResult(False, f"height must be between {HEIGHT_MIN_M:g} and {HEIGHT_MAX_M:g} m"),
            )
        self._drop_height_m = args["height_m"]
        self._height_pending = True
        return self._result(
            "set_drop_height",
            ToolResult(True, "apple release height configured", args),
        )

    def _release_message(self) -> str:
        return "apple released; read_trajectory returns its time-height samples"

    def _next_drop_id(self) -> str:
        index = len(self._drops)
        return f"{self._release_prefix}:{index}"

    def release_apple(self) -> dict[str, Any]:
        self._call("release_apple", {})
        if self._drop_height_m is None:
            return self._result("release_apple", ToolResult(False, "set the release height first"))
        trajectory = self._model.simulate_drop(self._drop_height_m)
        drop = {
            "release_sequence": self._sequence,
            "drop_id": self._next_drop_id(),
            "height_m": float(self._drop_height_m),
            "trajectory": trajectory,
            "timer_scale": 1.0,
            "timer_error_offsets_s": self._timer_offsets(trajectory, len(self._drops)),
            "sampled": False,
            "observed": False,
        }
        self._drops.append(drop)
        self._height_pending = False
        self._pending_observation = None
        return self._result(
            "release_apple",
            ToolResult(
                True,
                self._release_message(),
                {
                    "drop_id": drop["drop_id"],
                    "next_drop_id": self._next_drop_id(),
                    "height_m": float(drop["height_m"]),
                    "observation_ready": True,
                    "numeric_trajectory_available": not self.visual_only,
                },
            ),
        )

    def _get_drop(self, drop_id: str | int) -> dict[str, Any]:
        if type(drop_id) is int and -1 <= drop_id < len(self._drops) and self._drops:
            return self._drops[drop_id]
        if isinstance(drop_id, str):
            for drop in self._drops:
                if drop["drop_id"] == drop_id:
                    return drop
        raise IndexError("unknown drop id")

    def _timer_offsets(self, trajectory, release_index):
        offsets = [0.] * MAX_OBSERVATION_POINTS
        if self._observation_realistic:
            rng = np.random.default_rng(np.random.SeedSequence([self.seed, 93017, release_index]))
            # The first acquisition exposes the condition; later independent
            # acquisitions can recover. Replays never resample this event.
            if release_index and rng.random() < .5:
                return offsets
            duration = trajectory['duration_s']
            landing_index = int(np.floor(duration * 30 + .5))
            width = 3 if landing_index >= 12 else 2
            start = int(rng.integers(3, max(4, landing_index - width)))
            shift = float(rng.choice([-1., 1.]) * rng.uniform(.060, .090))
            for index in range(start, min(start + width, landing_index)):
                offsets[index] = shift
            # A stopped clock retains the faulty terminal reading. This closes
            # the former always-clean endpoint shortcut on the affected release.
            offsets[landing_index] = float(rng.choice([-1., 1.]) * rng.uniform(.060, .090))
        return offsets

    def read_trajectory(self, drop_id: str | int = -1, sample_hz: float = 30.0) -> dict[str, Any]:
        args = {"drop_id": drop_id, "sample_hz": float(sample_hz)}
        self._call("read_trajectory", args)
        low, high = SAMPLE_HZ_RANGE
        if not low <= args["sample_hz"] <= high:
            return self._result("read_trajectory", ToolResult(False, f"sample_hz must be between {low:g} and {high:g}"))
        try:
            drop = self._get_drop(args["drop_id"])
        except IndexError as exc:
            return self._result("read_trajectory", ToolResult(False, str(exc)))
        rows = GravityVisualLab._frames(self, drop, "sequence", MAX_OBSERVATION_POINTS, 30)
        trajectory = {"t_s": [row["time_s"] for row in rows],
                      "height_m": [row["height_m"] for row in rows]}
        drop["sampled"] = True
        self._sampled.add(drop["drop_id"])
        self._displayed.extend(
            {
                "drop_id": drop["drop_id"],
                "time_s": float(time_s),
                "height_m": float(height_m),
                "landed": rows[index]["landed"],
                "source": "read_trajectory",
                "sequence": self._sequence,
            }
            for index, (time_s, height_m) in enumerate(zip(trajectory["t_s"], trajectory["height_m"]))
        )
        return self._result(
            "read_trajectory",
            ToolResult(
                True,
                "numeric time-height trajectory",
                {
                    "drop_id": drop["drop_id"],
                    "t_s": trajectory["t_s"],
                    "height_m": trajectory["height_m"],
                    "sample_hz": float(args["sample_hz"]),
                    "units": {"time": "s", "height": "m"},
                },
            ),
        )

    def submit(self, gravity_constant: bool, g_unit: str, g_estimate_m_s2: float | None = None,
               conclusion: str = "", reasoning: str = "", anomalous_readings: list | None = None,
               comparison_drop_ids: list | None = None, fit_coefficients: list | None = None,
               fit_time_range_s: list | None = None, measurements: list | None = None,
               reading_corrections: list | None = None,
               estimation_drop_ids: list | None = None, validation_drop_ids: list | None = None,
               measurement_assessment: dict | None = None):
        import copy
        args = dict(gravity_constant=gravity_constant, conclusion=conclusion,
                    g_estimate_m_s2=g_estimate_m_s2, g_unit=g_unit, reasoning=reasoning,
                    anomalous_readings=[] if anomalous_readings is None else anomalous_readings,
                    comparison_drop_ids=[] if comparison_drop_ids is None else comparison_drop_ids,
                    fit_coefficients=fit_coefficients, fit_time_range_s=fit_time_range_s,
                    measurements=measurements, reading_corrections=reading_corrections,
                    estimation_drop_ids=estimation_drop_ids, validation_drop_ids=validation_drop_ids,
                    measurement_assessment=measurement_assessment)
        self._call('submit', args)
        from .evaluator import submission_problem
        problem = submission_problem(args)
        if problem:
            return self._result('submit', ToolResult(False, problem))
        self._submitted_answer = copy.deepcopy(args)
        return self._result('submit', ToolResult(True, 'scientific conclusion frozen', {'submitted': True}))

    def scene_state(self) -> dict[str, Any]:
        if not self._drops:
            return {"apple_height_m": self._drop_height_m or 1.25, "drop_id": None, "dropped": False}
        drop = self._drops[-1]
        trajectory = drop["trajectory"]
        state = {
            "drop_id": len(self._drops) - 1,
            "apple_height_m": float(drop["height_m"]),
            "dropped": True,
            "trajectory_t_s": trajectory["t_s"],
            "trajectory_height_m": trajectory["height_m"],
            "timer_scale": drop["timer_scale"],
            "timer_error_offsets_s": list(drop["timer_error_offsets_s"]),
        }
        if self._height_pending and self._pending_observation is None:
            # The last drop stays replayable; the idle apple waits at the next release height.
            # While a measurement capture is outstanding the bench keeps the landed apple and
            # the final stopwatch reading, which is the evidence that capture is meant to show.
            state["pending_height_m"] = float(self._drop_height_m)
        return state

    @staticmethod
    def instrument_trajectory(drop):
        # Privileged renderer input, also used by the ideal-reader reference.
        return {**drop["trajectory"], "t_s": [clock_reading_s(t, drop.get("timer_error_offsets_s", ())) for t in drop["trajectory"]["t_s"]]}

    def truth(self) -> dict[str, Any]:
        return {**self._model.truth(), "clock_error_offsets_s": [d["timer_error_offsets_s"] for d in self._drops]}

    def private_measurement_targets(self) -> list[dict[str, Any]]:
        acquired = set()
        for row in self._displayed:
            drop_id = row.get("drop_id")
            if drop_id is None:
                continue
            index = row.get("frame_index")
            if index is None and row.get("source") == "read_trajectory":
                acquired.update((drop_id, i) for i in range(MAX_OBSERVATION_POINTS))
            elif index is not None:
                acquired.add((drop_id, int(index)))
        targets = []
        for drop_id, index in sorted(acquired):
            drop = self._get_drop(drop_id)
            elapsed = min(index / 30., drop["trajectory"]["duration_s"])
            error = clock_reading_s(elapsed, drop["timer_error_offsets_s"]) - round(elapsed, 3)
            if abs(error) >= .04:
                targets.append({"observation": {"drop_id": drop_id, "frame_index": index}, "quantity": "time_s"})
        return targets


class GravityVisualLab(GravityLab):
    """RGB-only track: numerical trajectories never enter model-visible results."""

    visual_only = True

    def help(self) -> dict[str, Any]:
        self._call("help", {})
        public = self._public_help()
        public["tools"] = ["help", "state_hypothesis", "set_drop_height", "release_apple", "observe", "submit"]
        public.pop("sample_hz_range")
        public["measurement_source"] = "Isaac RGB images of the ruler, the apple and the stopwatch"
        public["numeric_trajectory_available"] = False
        return self._result("help", ToolResult(True, "available visual free-fall tools", public))

    def _release_message(self) -> str:
        return "apple released; observe shows the drop"

    def read_trajectory(self, drop_id: str | int = -1, sample_hz: float = 30.0) -> dict[str, Any]:
        self._call("read_trajectory", {"drop_id": drop_id, "sample_hz": float(sample_hz)})
        return self._result("read_trajectory", ToolResult(False, "numeric trajectories are unavailable in the visual track; use observe"))

    def observe(
        self,
        view: str = "measurement",
        drop_id: str | int = -1,
        frame_count: int = 36,
        capture_mode: str = "single",
        fps: int = 30,
        tag: str = "drop",
    ) -> dict[str, Any]:
        args = {
            "view": str(view),
            "drop_id": drop_id,
            "frame_count": int(frame_count),
            "capture_mode": str(capture_mode),
            "fps": int(fps),
            "tag": str(tag),
        }
        self._call("observe", args)
        self._capture_binding = None
        self._pending_observation = None
        if args["view"] not in VISUAL_VIEWS:
            return self._result("observe", ToolResult(False, "view must name an overview or measurement camera"))
        if args["capture_mode"] not in {"single", "sequence"}:
            return self._result("observe", ToolResult(False, "capture_mode must be single or sequence"))
        if args["capture_mode"] == "sequence" and (args["frame_count"] != 36 or args["fps"] != 30):
            return self._result("observe", ToolResult(False, "sequence observations require frame_count=36 and fps=30"))
        if args["capture_mode"] == "single" and args["frame_count"] not in {12, 24, 36}:
            return self._result("observe", ToolResult(False, "frame_count must be 12, 24, or 36"))
        if args["fps"] not in {30}:
            return self._result("observe", ToolResult(False, "fps must be 30 for the shared observation budget"))
        if not SAFE_TAG.fullmatch(args["tag"]):
            return self._result("observe", ToolResult(False, "tag must be a safe filename"))
        if args["view"].startswith("measurement") or self._drops:
            try:
                drop = self._get_drop(args["drop_id"])
            except IndexError as exc:
                return self._result("observe", ToolResult(False, str(exc)))
            # The bench replays only its latest drop.
            if drop is not self._drops[-1]:
                return self._result(
                    "observe",
                    ToolResult(False, "only the latest drop can be observed; observe each drop before the next release"),
                )
            if args["view"].startswith("measurement"):
                self._pending_observation = drop["drop_id"]
                self._capture_binding = (args, drop, self._sequence)
        return self._result(
            "observe",
            ToolResult(
                True,
                "Isaac gravity-bench RGB observation requested",
                {
                    "camera": args["view"],
                    "drop_id": self._drops[-1]["drop_id"] if self._drops else None,
                    "frame_count": args["frame_count"],
                    "capture_mode": args["capture_mode"],
                    "fps": args["fps"],
                    "visual_measurement_only": True,
                    "timestamps_visible": args["view"].startswith("measurement"),
                    "numeric_trajectory_available": False,
                },
            ),
        )

    @staticmethod
    def _capture_spec(arguments: dict[str, Any]) -> dict[str, Any]:
        """The capture an observe call asks for, with the same defaults as observe()."""

        return {
            "view": str(arguments.get("view") or "measurement"),
            "tag": str(arguments.get("tag") or "drop"),
            "capture_mode": str(arguments.get("capture_mode") or "single"),
            "frame_count": int(arguments.get("frame_count") or 36),
            "fps": int(arguments.get("fps") or 30),
        }

    def capture_request(self, name, arguments, result):
        if name != "observe" or not result.get("success"):
            return None
        spec = self._capture_spec(arguments)
        spec["tag"] = f"g{self._sequence}-{spec['tag']}"[:63]
        return spec

    def _frames(self, drop: dict[str, Any], capture_mode: str, frame_count: int, fps: int,
                view: str = "measurement") -> list[dict[str, Any]]:
        """The stopwatch and ruler readings in each measurement frame Isaac renders for the latest drop."""

        t_values = np.asarray(drop["trajectory"]["t_s"], dtype=float)
        heights = np.asarray(drop["trajectory"]["height_m"], dtype=float)
        duration = float(t_values[-1])
        if capture_mode == "sequence":
            # isaac_scene.capture_at replays frame k at k / fps, held at the landing time.
            times = [min(index / float(fps), duration) for index in range(frame_count)]
        else:
            # A still shows the landed apple and the final stopwatch reading.
            times = [duration]
        frames = [
            {
                "drop_id": drop["drop_id"],
                "time_s": clock_reading_s(time_s, drop.get("timer_error_offsets_s", ())),
                "height_m": round(round(ruler_reading_m(max(float(np.interp(time_s, t_values, heights)), APPLE_REST_HEIGHT_M)) / .005) * .005, 3),
                "landed": time_s >= duration,
                "source": "observe:measurement",
                "frame_index": index,
            }
            for index, time_s in enumerate(times)
        ]
        # Close-ups may not show the whole trajectory. Never credit coordinates
        # outside their conservative visible interval as observed evidence.
        if view in GravityIsaacScene.closeup_height_ranges:
            low, high = GravityIsaacScene.closeup_height_ranges[view]
            frames = [r for r in frames if low <= r["height_m"] <= high]
        return frames

    def _bind_capture(self, name, arguments, observation):
        binding = self._capture_binding
        if name != "observe":
            return None
        spec = self._capture_spec(arguments)
        if binding is None:
            # Unit and adapter callers may deliver the prepared capture
            # directly, without first calling observe().  Bind it only to the
            # current latest release and only to a measurement camera; this
            # keeps the compatibility path episode-local and stale-safe.
            if not self._drops or not spec["view"].startswith("measurement"):
                return None
            drop = self._drops[-1]
            requested = arguments.get("drop_id", drop["drop_id"])
            try:
                if self._get_drop(requested) is not drop:
                    return None
            except IndexError:
                return None
            sequence = self._sequence
        else:
            expected, drop, sequence = binding
            if (any(spec[key] != expected[key] for key in spec)
                    or arguments.get("drop_id", expected["drop_id"]) != expected["drop_id"]
                    or drop is not self._drops[-1]):
                return None
        if any(observation.get(key, value) != value for key, value in {
                "camera": spec["view"], "capture_mode": spec["capture_mode"],
                "frame_count": spec["frame_count"], "fps": spec["fps"]}.items()):
            return None
        self._capture_binding = None
        self._pending_observation = None
        frames = self._frames(drop, spec["capture_mode"], spec["frame_count"], spec["fps"], spec["view"])
        return [dict(row, sequence=sequence) for row in frames]

    def on_capture_prepared(self, name, arguments, observation):
        frames = self._bind_capture(name, arguments, observation)
        super().on_capture_prepared(name, arguments, dict(observation, _gravity_frames=frames or []))

    def on_capture_succeeded(self, name, arguments, observation):
        """A selected capture, or the ideal display oracle used by local references."""
        if self._submitted_answer is not None:
            return
        frames = observation.get("_gravity_frames")
        if frames is None:
            frames = self._bind_capture(name, arguments, observation) or []
        delivered = observation.get('_delivered_frame_indices')
        if delivered is not None:
            frames = [r for r in frames if r['frame_index'] in delivered]
        self._displayed.extend(frames)
        if frames:
            drop = self._get_drop(frames[0]["drop_id"])
            drop["observed"] = True
            self._observed.add(drop["drop_id"])

    def render_measurement_capture(
        self,
        drop_id: str | int = -1,
        tag: str = "drop",
        frame_count: int = 36,
    ) -> dict[str, Any]:
        if not SAFE_TAG.fullmatch(str(tag)):
            raise ValueError("tag must be a safe filename")
        drop = self._get_drop(drop_id)
        path = self.frame_dir / f"{len(list(self.frame_dir.glob('*.png'))):03d}_{tag}.png"
        render_measurement_png(path, self.instrument_trajectory(drop), frame_count=frame_count)
        return {"camera": "measurement", "image_path": str(path), "mime_type": "image/png", "visual_measurement_only": True}

    @property
    def observed_drops(self) -> set[str]:
        return _DropIdSet(self._observed, self._drops)

    @property
    def sampled_drops(self) -> set[str]:
        return _DropIdSet(self._sampled, self._drops)


# The generic runners discover these factories from the task package.
def create_lab(*, seed: int, output_dir: str | Path, difficulty: str | None = None) -> GravityLab:
    return GravityLab(seed=seed, output_dir=output_dir, difficulty=difficulty)


def create_visual_lab(*, seed: int, output_dir: str | Path, difficulty: str | None = None) -> GravityVisualLab:
    return GravityVisualLab(seed=seed, output_dir=output_dir, difficulty=difficulty)


# Reference oracle fits only the acquired display samples.


def _measure_drop(lab: GravityLab, height: float, tag: str) -> str:
    lab.set_drop_height(height)
    drop_id = lab.release_apple()["observation"]["drop_id"]
    if lab.visual_only:
        arguments = {"view": "measurement", "drop_id": drop_id, "capture_mode": "sequence", "frame_count": 36, "fps": 30, "tag": tag}
        observed = lab.observe(**arguments)
        # Agent Studio reports every successful Isaac capture back to the lab.
        lab.on_capture_succeeded("observe", arguments, observed["observation"])
    else:
        lab.read_trajectory(drop_id=drop_id, sample_hz=30)
    return drop_id



def reference_solve(lab: GravityLab, *, alternative=False):
    """Generic robust polynomial fit to acquired display data; visual uses an oracle.

    No hidden field parameters, difficulty flag, or true trajectories are read.
    This strategy demonstrates reachability, not a required agent workflow.
    """
    from scipy.optimize import least_squares
    times, distances, affected = [], [], []
    heights = (2.25, 1.95, 2.25, 2.05, 2.25, 2.15) if alternative else (2.25,)*6
    drop_rows = []
    for i,height in enumerate(heights):
        identifier = _measure_drop(lab,height,f'motion_{i}')
        rows = [r for r in lab.displayed if r['drop_id']==identifier]
        drop_rows.append((identifier, height, rows))
        for index, row in enumerate(rows):
            if row['landed']:
                continue
            # The documented acquisition cadence is an independent time reference.
            # Only acquired display values and public frame order are used here.
            residual = row['time_s'] - index / 30.
            if abs(residual) > .03:
                affected.append(dict(observation=dict(drop_id=identifier, frame_index=index), quantity='time_s'))
            elif row['time_s'] >= .08:
                times.append(row['time_s'])
                distances.append(height-row['height_m'])
    t,d = np.array(times),np.array(distances)
    g = float(np.median(2*d/t**2))
    g = float(least_squares(lambda x: .5*x[0]*t*t-d,[g],loss='huber',f_scale=.004).x[0])
    constant = float(np.median(np.abs(.5*g*t*t-d))) < .01
    answer = dict(gravity_constant=constant,g_unit='m/s^2')
    if constant:
        answer['g_estimate_m_s2'] = g
    else:
        basis = t[:,None]**np.arange(2,5)
        initial = np.linalg.lstsq(basis,d,rcond=None)[0]
        coefficients = least_squares(lambda x: basis@x-d,initial,loss='huber',f_scale=.003).x
        answer['fit_coefficients'] = [float(coefficients[i]*(i+1)*(i+2)) for i in range(3)]
    for identifier, height, rows in drop_rows:
        landed = [(index, row) for index, row in enumerate(rows) if row['landed']]
        if not landed:
            continue
        fall_d = height - landed[0][1]['height_m']
        if constant:
            t_est = float(np.sqrt(2 * fall_d / g))
        else:
            c = answer['fit_coefficients']
            grid = np.linspace(0., 1.0, 2001)
            s_grid = .5 * c[0] * grid**2 + (c[1] / 6.) * grid**3 + (c[2] / 12.) * grid**4
            t_est = float(np.interp(fall_d, s_grid, grid))
        for index, row in landed:
            if abs(row['time_s'] - t_est) > .03:
                affected.append(dict(observation=dict(drop_id=identifier, frame_index=index), quantity='time_s'))
    # Correct reports are required for L2/L4 and harmlessly consistent with ideal levels.
    if lab.difficulty not in ('L2','L4'):
        affected=[]
    answer['measurement_assessment'] = dict(anomaly_detected=bool(affected), affected_readings=affected)
    return lab.submit(**answer)


__all__ = ['GravityLab', 'GravityVisualLab', 'create_lab', 'create_visual_lab',
           'evaluate_episode', 'reference_solve', 'ruler_reading_m', 'stopwatch_reading_s']


# Current developer reference: fitted displays, current public final submission.
from phybench.robot_free.current_reference import current_reference as _current_reference
reference_solve = _current_reference(reference_solve)
