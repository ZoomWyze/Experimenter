"""Direct-intervention public labs for refraction and dispersion."""

from __future__ import annotations
from phybench.core.prospective import ProspectiveLab

import math
import copy
import secrets
import json
import os
from pathlib import Path
from typing import Any

import numpy as np

from phybench.agent.protocol import ToolResult
from phybench.core.outcomes import OutcomeLabMixin
from phybench.core.sparse_observation import sparse_fault
from phybench.robot_free.lab import SAFE_TAG, RobotFreeLab

from .contract import evidence_requirements
from .evaluator import evaluate_episode
from .model import (
    ANGLE_MAX_DEG,
    ANGLE_MIN_DEG,
    INCIDENT_SIDES,
    WAVELENGTHS_NM,
    RefractionModel,
)
from .visual import render_measurement_png


REFRACTION_DIFFICULTIES = ("L1", "L2", "L3", "L4")
MODEL_FAMILIES = ("constant_index", "cauchy_dispersion", "inconclusive")
PROTRACTOR_DIVISION_DEG = 2.0
INITIAL_SETTINGS = {"incident_angle_deg": 30.0, "wavelength_nm": 650, "incident_side": "air_to_medium"}
# Only delivered, transmitted rays occupy a slot in the sparse display schedule.
OUTLIER_OFFSET_RANGE_DEG = (2.6, 3.8)
MAX_DISPLAYED_DEG = 89.5
# Demo recording (tools/tasks/record_demo.py): the reference uses an explicit CPU display oracle, so
# the video shows the measurement camera after every emit_laser.
DEMO_SHOTS = {"emit_laser": ("measurement",)}


def _difficulty(value: str | None) -> str:
    normalized = str(value or "L1").strip().upper()
    if normalized not in REFRACTION_DIFFICULTIES:
        raise ValueError(f"unknown refraction difficulty: {normalized}")
    return normalized


class RefractionLab(ProspectiveLab, OutcomeLabMixin, RobotFreeLab):
    """Numerical coordinate track backed by the same hidden optics model.

    Every look at the ray shows one displayed refracted angle: the true angle plus a small
    deterministic angular quantization and sparse errors in L2/L4. Both tracks share it: ``read_ray_points``
    samples coordinates along it, ``observe(view="measurement")`` renders it.
    """
    def private_measurement_targets(self):
        from .measurement_targets import private_measurement_targets
        return private_measurement_targets(self)


    task_id = "refraction"
    visual_only = False

    def __init__(
        self,
        *,
        seed: int,
        output_dir: str | Path,
        difficulty: str | None = None,
    ):
        super().__init__(seed=seed, output_dir=output_dir)
        self._difficulty = _difficulty(
            difficulty or os.environ.get("PHYBENCH_REFRACTION_DIFFICULTY", "L1")
        )
        self._model = RefractionModel(seed=seed, difficulty=self._difficulty)
        self._point_rng = np.random.default_rng(seed + 40829)
        self._display_rng = np.random.default_rng(seed + 99257)
        self._disturbance_rng = np.random.default_rng(seed + 299257)
        self._outlier_display_index = None
        self._outlier_consumed = False
        self._display: dict[str, Any] | None = None
        self._incident_angle_deg = float(INITIAL_SETTINGS["incident_angle_deg"])
        self._wavelength_nm = int(INITIAL_SETTINGS["wavelength_nm"])
        self._incident_side = str(INITIAL_SETTINGS["incident_side"])
        self._laser_emitted = False
        self._episode = secrets.token_hex(12)
        self._emission_count = 0
        self._emission_id = self._episode + ':0'
        self._emission_sequence = 0
        self._coordinates = None
        self._queued_ray_receipts = []
        self._measurements: list[dict[str, Any]] = []
        self._render_replay: list[dict[str, Any]] = []

    def _configuration_changed(self) -> None:
        self._laser_emitted = False
        self._display = None

    def public_setup(self):
        from phybench.core.discovery_contract import help_observation
        return help_observation(self, {"tools":["help","state_hypothesis",*getattr(self,"operations",()),"observe" if self.visual_only else "read_instruments","submit"]})

    def help(self) -> dict[str, Any]:
        self._call("help", {})
        return self._result(
            "help",
            ToolResult(
                True,
                "available optical bench tools",
                {
                    "tools": [
                        "help", "record_prediction",
                        "state_hypothesis",
                        "set_incident_angle",
                        "set_wavelength",
                        "set_incident_side",
                        "emit_laser",
                        "read_ray_points",
                        "clear_ray",
                        "submit",
                    ],
                    **self.public_setup(),
                },
            ),
        )

    def set_incident_angle(self, angle_deg: float) -> dict[str, Any]:
        angle = float(angle_deg)
        self._call("set_incident_angle", {"angle_deg": angle})
        if not ANGLE_MIN_DEG <= angle <= ANGLE_MAX_DEG:
            return self._result(
                "set_incident_angle",
                ToolResult(False, f"angle must be {ANGLE_MIN_DEG:g}-{ANGLE_MAX_DEG:g} degrees"),
            )
        self._incident_angle_deg = angle
        self._configuration_changed()
        return self._result(
            "set_incident_angle",
            ToolResult(True, "incident angle configured", {"angle_deg": angle}),
        )

    def set_wavelength(self, wavelength_nm: int) -> dict[str, Any]:
        wavelength = int(wavelength_nm)
        self._call("set_wavelength", {"wavelength_nm": wavelength})
        if wavelength not in WAVELENGTHS_NM:
            return self._result("set_wavelength", ToolResult(False, "unsupported wavelength"))
        self._wavelength_nm = wavelength
        self._configuration_changed()
        return self._result(
            "set_wavelength",
            ToolResult(True, "laser wavelength configured", {"wavelength_nm": wavelength}),
        )

    def set_incident_side(self, side: str) -> dict[str, Any]:
        side = str(side)
        self._call("set_incident_side", {"side": side})
        if side not in INCIDENT_SIDES:
            return self._result("set_incident_side", ToolResult(False, "unsupported incident side"))
        self._incident_side = side
        self._configuration_changed()
        return self._result(
            "set_incident_side",
            ToolResult(True, "incident side configured", {"side": side}),
        )

    def _solve(self, displayed_refracted_angle_deg: float | None = None):
        return self._model.solve(
            incident_angle_deg=self._incident_angle_deg,
            wavelength_nm=self._wavelength_nm,
            incident_side=self._incident_side,
            displayed_refracted_angle_deg=displayed_refracted_angle_deg,
        )

    def emit_laser(self) -> dict[str, Any]:
        self._call("emit_laser", {})
        solution = self._solve()
        self._emission_count += 1
        self._emission_id = f'{self._episode}:{self._emission_count}'
        self._emission_sequence = self._sequence
        self._laser_emitted = True
        self._display = None
        self._coordinates = None
        display = self._prepare_display()
        self._outlier_consumed = self._outlier_consumed or display["is_outlier"]
        return self._result(
            "emit_laser",
            ToolResult(
                True,
                "laser emitted; look at the ray path",
                {
                    "incident_angle_deg": self._incident_angle_deg,
                    "wavelength_nm": self._wavelength_nm,
                    "incident_side": self._incident_side,
                    "emission_id": self._emission_id,
                },
            ),
        )

    def clear_ray(self) -> dict[str, Any]:
        self._call("clear_ray", {})
        self._laser_emitted = False
        self._display = None
        return self._result("clear_ray", ToolResult(True, "ray path cleared"))

    def _prepare_display(self) -> dict[str, Any]:
        """An immutable displayed ray for this emission, independent of delivery."""

        if self._display is None:
            solution = self._solve()
            displayed = solution.refracted_angle_deg
            ghost = None
            outlier = False
            if displayed is not None:
                # A beam at or past 90 degrees would not leave the interface.
                displayed = min(float(displayed), MAX_DISPLAYED_DEG)
                outlier = bool(
                    self._difficulty in ('L2', 'L4')
                    and sparse_fault(self.seed, self.task_id, sum(
                        row["displayed_refracted_angle_deg"] is not None
                        for row in self._measurements
                    ))
                )
                if outlier:
                    # A latent normal-angle ghost would leak a second reading only to RGB.
                    ghost = None
                    offset = float(self._disturbance_rng.uniform(*OUTLIER_OFFSET_RANGE_DEG))
                    sign = -1.0 if self.seed % 2 else 1.0
                    # Near grazing or near the normal the outlier goes the other way, so it
                    # stays a beam between the normal and the interface.
                    if not 0.0 < displayed + sign * offset < MAX_DISPLAYED_DEG:
                        sign = -sign
                    displayed += sign * offset
            # The calibrated 2-degree scale supports half-degree interpolation.
            # Both numeric ray coordinates and RTX geometry use this same display event.
            if displayed is not None:
                displayed = min(MAX_DISPLAYED_DEG, max(0., round(displayed / .5) * .5))
            self._display = {
                "wavelength_nm": self._wavelength_nm,
                "incident_angle_deg": self._incident_angle_deg,
                "incident_side": self._incident_side,
                "latent_refracted_angle_deg": solution.refracted_angle_deg,
                "displayed_refracted_angle_deg": displayed,
                "total_internal_reflection": solution.total_internal_reflection,
                "is_outlier": outlier,
                "ghost_ray_angle_deg": ghost,
            }
        return dict(self._display)

    def _record_display(self, source: str) -> dict[str, Any]:
        existing = next((r for r in self._measurements if r["emission_id"] == self._emission_id), None)
        if existing is not None:
            return dict(existing)
        row = {**self._prepare_display(), "index": len(self._measurements),
               "emission_id": self._emission_id, "emission_sequence": self._emission_sequence, "source": source, "sequence": self._sequence}
        self._measurements.append(row)
        self._render_replay.append(self.scene_state())
        self._outlier_consumed = self._outlier_consumed or row["is_outlier"]
        return dict(row)

    def _sample_segment(self, segment) -> list[list[float]]:
        if segment is None:
            return []
        start, end = (np.asarray(point, dtype=float) for point in segment)
        rows = []
        for fraction in np.linspace(0.08, 0.92, 12):
            point = (1.0 - fraction) * start + fraction * end
            point = np.round(point, 4)
            rows.append([float(point[0]), float(point[1])])
        return rows

    def read_ray_points(self) -> dict[str, Any]:
        self._call("read_ray_points", {})
        if not self._laser_emitted:
            return self._result("read_ray_points", ToolResult(False, "emit the laser first"))
        row = self._record_display("privileged_read" if self.visual_only else "numeric_ray_coordinates")
        solution = self._solve(row["displayed_refracted_angle_deg"])
        if self._coordinates is not None:
            return self._result("read_ray_points", ToolResult(True, "same emission coordinates replayed", copy.deepcopy(self._coordinates)))
        public = {
            "emission_id": self._emission_id,
            "wavelength_nm": self._wavelength_nm,
            "incident_angle_deg": self._incident_angle_deg,
            "incident_side": self._incident_side,
            "incident_points": self._sample_segment(solution.incident_segment),
            "reflected_points": self._sample_segment(solution.reflected_segment),
            "transmitted_points": self._sample_segment(solution.transmitted_segment),
            "total_internal_reflection": solution.total_internal_reflection,
        }
        self._coordinates = copy.deepcopy(public)
        return self._result(
            "read_ray_points",
            ToolResult(True, "calibrated ray coordinates sampled", public),
        )

    def submit(self, cauchy_a: float, cauchy_b_um2: float, measurements: list | None=None, reasoning: str=''):
        import copy
        args=dict(cauchy_a=cauchy_a,cauchy_b_um2=cauchy_b_um2,
                  measurements=measurements or [],reasoning=reasoning)
        self._call('submit',args)
        from phybench.core.outcomes import require_numbers
        if require_numbers(args, ('cauchy_a', 'cauchy_b_um2')):
            return self._result('submit',ToolResult(False,'A and B must be finite numbers'))
        self._submitted_answer=copy.deepcopy(args)
        return self._result('submit',ToolResult(True,'optical model frozen',{'submitted':True}))

    @property
    def difficulty(self) -> str:
        return self._difficulty

    @property
    def measurements(self) -> list[dict[str, Any]]:
        """Every ray the agent looked at, as displayed, in order (evaluator only)."""

        return [dict(row) for row in self._measurements]

    def truth(self) -> dict[str, Any]:
        truth = self._model.truth()
        return truth

    def export_episode(self) -> dict[str, Any]:
        # Offline renderer evidence stays in the private episode, never tool results.
        import copy
        return {**super().export_episode(), "render_replay": copy.deepcopy(self._render_replay)}

    def scene_state(self) -> dict[str, Any]:
        """Private render synchronization state; never returned to the model."""

        display = self._display
        solution = self._solve(None if display is None else display["displayed_refracted_angle_deg"])
        return {
            "laser_emitted": self._laser_emitted,
            "solution": solution.to_dict(),
            "ghost_ray_angle_deg": None if display is None else display["ghost_ray_angle_deg"],
        }


class RefractionVisualLab(RefractionLab):
    """RGB-only track; hidden ray angles are sent only to the renderer.

    ``read_ray_points`` rejects visual calls. The scripted CPU reference explicitly
    uses ``privileged_ray_points``; neither path claims pixel-reading verification.
    """

    visual_only = True

    def help(self) -> dict[str, Any]:
        self._call("help", {})
        return self._result(
            "help",
            ToolResult(
                True,
                "available optical bench tools",
                {
                    "tools": [
                        "help", "record_prediction",
                        "state_hypothesis",
                        "observe",
                        "set_incident_angle",
                        "set_wavelength",
                        "set_incident_side",
                        "emit_laser",
                        "clear_ray",
                        "submit",
                    ],
                    **self.public_setup(),
                    "measurement_source": "RGB top view of the protractor",
                    "numeric_angle_tool_available": False,
                },
            ),
        )

    def read_ray_points(self) -> dict[str, Any]:
        """Privileged read for the scripted reference (README: privileged interfaces)."""

        self._call("read_ray_points", {})
        return self._result("read_ray_points", ToolResult(False, "visual observations require delivered measurement images"))

    def privileged_ray_points(self):
        """Explicit CPU display oracle; never a candidate tool or RTX validation."""
        return RefractionLab.read_ray_points(self)

    def observe(self, view: str = "overview", tag: str = "optics") -> dict[str, Any]:
        args = {"view": str(view), "tag": str(tag)}
        self._call("observe", args)
        if args["view"] not in {"overview", "measurement"}:
            return self._result("observe", ToolResult(False, "view must be overview or measurement"))
        if args["view"] == "measurement" and not self._laser_emitted:
            return self._result("observe", ToolResult(False, "emit the laser before measuring"))
        if args["view"] == "measurement":
            self._prepare_display()
        return self._result(
            "observe",
            ToolResult(
                True,
                "Isaac optical bench image requested",
                {
                    "camera": args["view"],
                    "emission_id": self._emission_id,
                    "tag": args["tag"],
                    "wavelength_nm": self._wavelength_nm,
                    "incident_angle_deg": self._incident_angle_deg,
                    "incident_side": self._incident_side,
                    "visual_reading_only": True,
                },
            ),
        )

    def capture_request(self, name, arguments, result):
        if name != "observe" or not result.get("success"):
            return None
        view = str(arguments.get("view") or "overview")
        return {"view": view, "tag": str(arguments.get("tag") or view)}

    def on_capture_succeeded(self, name, arguments, observation):
        # Capture completion alone does not establish model receipt.
        return None

    def on_capture_prepared(self, name, arguments, observation):
        row = None
        if name == 'observe' and arguments.get('view', 'overview') == 'measurement' and self._laser_emitted:
            row = {**self._prepare_display(), 'emission_id': self._emission_id,
                   'emission_sequence': self._emission_sequence, 'sequence': self._sequence,
                   'source': 'delivered_measurement_image'}
        self._prepared_ray_capture = (name, copy.deepcopy(arguments), copy.deepcopy(observation), row, copy.deepcopy(self.scene_state()))

    def on_model_images_selected(self, name, arguments, selected_images):
        pending = getattr(self, '_prepared_ray_capture', None)
        self._prepared_ray_capture = None
        if pending is None or pending[0] != name or pending[1] != arguments or pending[3] is None:
            return
        observation = pending[2]
        selected = {str(Path(r['image_path']).resolve()) for r in selected_images if r.get('image_path')}
        frames = [observation] + observation.get('frames', [])
        if any(r.get('image_path') and (r.get('camera') or r.get('view')) == 'measurement'
               and str(Path(r['image_path']).resolve()) in selected for r in frames):
            self._queued_ray_receipts.append((pending[3], pending[4]))

    def on_model_inputs_delivered(self):
        queued, self._queued_ray_receipts = self._queued_ray_receipts, []
        for row, replay in queued:
            if not any(r['emission_id'] == row['emission_id'] for r in self._measurements):
                self._measurements.append({**row, 'index': len(self._measurements)})
                self._render_replay.append(replay)

    def render_measurement_capture(self, tag: str = "measurement") -> dict[str, Any]:
        if not SAFE_TAG.fullmatch(str(tag)):
            raise ValueError("tag must be a safe filename")
        display = self._prepare_display()
        path = self.frame_dir / f"{len(self._measurements):03d}_{tag}.png"
        render_measurement_png(
            path,
            wavelength_nm=self._wavelength_nm,
            incident_angle_deg=self._incident_angle_deg,
            displayed_refracted_angle_deg=display["displayed_refracted_angle_deg"],
            incident_side=self._incident_side,
            total_internal_reflection=display["total_internal_reflection"],
            ghost_ray_angle_deg=display["ghost_ray_angle_deg"],
        )
        return {
            "camera": "measurement",
            "image_path": str(path),
            "mime_type": "image/png",
            "source": "calibrated_optical_renderer",
            "visual_reading_only": True,
        }


def create_lab(*, seed: int, output_dir: str | Path, difficulty: str | None = None) -> RefractionLab:
    return RefractionLab(seed=seed, output_dir=output_dir, difficulty=difficulty)


def create_visual_lab(
    *, seed: int, output_dir: str | Path, difficulty: str | None = None
) -> RefractionVisualLab:
    return RefractionVisualLab(seed=seed, output_dir=output_dir, difficulty=difficulty)


# ---------------------------------------------------------------------------
# Reference agent. From air into the medium it reads three incident angles per
# colour, repeats the ray that fits its colour worst, and gets a rough index per
# colour. It then reverses the beam (medium to air) and aims each colour just
# below its critical angle, where the emerging angle is most sensitive to the
# index; a spread of these indices beyond the noise means dispersion. It reads
# what the bench shows: the numeric ray coordinates in the CLI track and the
# privileged read_ray_points in the visual track.


REFERENCE_ANGLES_DEG = (40, 55, 70)
REPEAT_RESIDUAL_DEG = 1.0
# Aim for an emerging ray at sin(r) = 0.93 (about 68 degrees), safely short of total reflection.
GRAZING_SINE = 0.93
GRAZING_READS = 2
DISPERSION_INDEX_SPAN_THRESHOLD = 0.015


def _angle_from_points(points: list[list[float]]) -> float:
    values = np.asarray(points, dtype=float)
    centered = values - values.mean(axis=0)
    _, _, vectors = np.linalg.svd(centered, full_matrices=False)
    direction = vectors[0]
    return math.degrees(math.atan2(abs(float(direction[0])), abs(float(direction[1]))))


def _row_index(row: dict[str, Any]) -> float:
    """n from one ray: sin(i)/sin(r) from air, sin(r)/sin(i) from the medium."""

    ratio = math.sin(math.radians(row["incident_angle_deg"])) / math.sin(math.radians(row["refracted_angle_deg"]))
    return ratio if row["incident_side"] == "air_to_medium" else 1.0 / ratio


def _residual_deg(row: dict[str, Any], index: float) -> float:
    predicted = math.degrees(math.asin(math.sin(math.radians(row["incident_angle_deg"])) / index))
    return abs(row["refracted_angle_deg"] - predicted)


def reference_solve(lab, alternative=False, submit=True):
    from .reference import solve
    return solve(lab, alternative=alternative, submit=submit)


__all__ = [
    "RefractionLab",
    "RefractionVisualLab",
    "create_lab",
    "create_visual_lab",
    "evaluate_episode",
    "reference_solve",
]


# Current developer reference: fitted displays, current public final submission.
from phybench.robot_free.current_reference import current_reference as _current_reference
reference_solve = _current_reference(reference_solve)
