"""Live kit / Studio WebRTC bridge for the 6 atomic shared BenchTop laboratories.

Encapsulates:
- Atomic shared-lab USD assembly metadata (`build_atomic_lab_manifest`)
- Single bare `UsdGeom.Camera` pose switching (`inspect_station` / `inspect_view` / `overview`)
- Strict `F02` visual-event binding (`clock_advanced=False` on camera moves)
- Safe cutover config generation (never stops or modifies active v1 workers directly)
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from phybench_v2.labs.atomic_assets import build_atomic_lab_manifest
from phybench_v2.labs.camera import CameraPose, inspect_station, inspect_view
from phybench_v2.labs.shared_scene import get_shared_scene


def look_at_row_matrix(
    eye: tuple[float, float, float],
    target: tuple[float, float, float],
    up: tuple[float, float, float] = (0.0, 0.0, 1.0),
) -> tuple[float, ...]:
    """Return a 16-float row-vector cam->world matrix for a bare UsdGeom.Camera."""
    fx, fy, fz = target[0] - eye[0], target[1] - eye[1], target[2] - eye[2]
    fl = math.sqrt(fx * fx + fy * fy + fz * fz)
    if fl < 1e-9:
        raise ValueError("eye and target must be distinct")
    fx, fy, fz = fx / fl, fy / fl, fz / fl
    # right = normalize(forward x up)
    rx = fy * up[2] - fz * up[1]
    ry = fz * up[0] - fx * up[2]
    rz = fx * up[1] - fy * up[0]
    rl = math.sqrt(rx * rx + ry * ry + rz * rz)
    if rl < 1e-9:
        # Degenerate vertical look: fall back to +Y as up reference
        up = (0.0, 1.0, 0.0)
        rx = fy * up[2] - fz * up[1]
        ry = fz * up[0] - fx * up[2]
        rz = fx * up[1] - fy * up[0]
        rl = math.sqrt(rx * rx + ry * ry + rz * rz)
    rx, ry, rz = rx / rl, ry / rl, rz / rl
    # true_up = right x forward
    ux = ry * fz - rz * fy
    uy = rz * fx - rx * fz
    uz = rx * fy - ry * fx
    # back = -forward
    return (
        rx, ry, rz, 0.0,
        ux, uy, uz, 0.0,
        -fx, -fy, -fz, 0.0,
        eye[0], eye[1], eye[2], 1.0,
    )


@dataclass(frozen=True)
class LiveCameraCommand:
    """Wire payload sent to the live kit/Studio bare UsdGeom.Camera handler."""

    lab_id: str
    camera_prim: str
    action: str
    eye_m: tuple[float, float, float]
    target_m: tuple[float, float, float]
    focal_length_mm: float
    row_matrix_16: tuple[float, ...]
    clock_advanced: bool = False
    shared_event: bool = True

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema": "benchtop-live-camera-cmd-v1",
            "lab_id": self.lab_id,
            "camera_prim": self.camera_prim,
            "action": self.action,
            "eye_m": [round(v, 4) for v in self.eye_m],
            "target_m": [round(v, 4) for v in self.target_m],
            "focal_length_mm": round(self.focal_length_mm, 2),
            "row_matrix_16": [round(v, 6) for v in self.row_matrix_16],
            "clock_advanced": self.clock_advanced,
            "shared_event": self.shared_event,
        }


class SharedLabStudioBridge:
    """Stateful command bridge binding one atomic shared lab to a live bare camera."""

    def __init__(self, lab_id: str, *, camera_prim: str = "/World/SharedLabCam") -> None:
        self.lab_id = lab_id
        self.camera_prim = camera_prim
        self.scene = get_shared_scene(lab_id)
        self.manifest = build_atomic_lab_manifest(lab_id)
        self.current_event_id: str | None = None
        self.history: list[dict[str, Any]] = []

    def bind_event(self, event_id: str) -> None:
        if not event_id or not isinstance(event_id, str):
            raise ValueError("event_id must be a non-empty string")
        self.current_event_id = event_id

    def overview_command(self, *, focal_length_mm: float = 20.0) -> LiveCameraCommand:
        eye = self.scene.overview_camera_pos_m
        tgt = self.scene.overview_camera_target_m
        cmd = LiveCameraCommand(
            lab_id=self.lab_id,
            camera_prim=self.camera_prim,
            action="overview",
            eye_m=eye,
            target_m=tgt,
            focal_length_mm=focal_length_mm,
            row_matrix_16=look_at_row_matrix(eye, tgt),
        )
        self.history.append({**cmd.to_dict(), "event_id": self.current_event_id})
        return cmd

    def station_command(
        self,
        station_or_view: str,
        *,
        azimuth_deg: float = 0.0,
        elevation_deg: float = 20.0,
        distance_scale: float = 1.0,
        focal_length_mm: float = 28.0,
    ) -> LiveCameraCommand:
        pose = inspect_station(
            self.lab_id,
            station_or_view,
            azimuth_deg=azimuth_deg,
            elevation_deg=elevation_deg,
            distance_scale=distance_scale,
            focal_length_mm=focal_length_mm,
        )
        return self._from_pose(pose)

    def view_command(
        self,
        target: str | tuple[float, float, float] | list[float],
        *,
        azimuth_deg: float = 0.0,
        elevation_deg: float = 25.0,
        distance_m: float = 1.2,
        focal_length_mm: float = 24.0,
    ) -> LiveCameraCommand:
        pose = inspect_view(
            self.lab_id,
            target,
            azimuth_deg=azimuth_deg,
            elevation_deg=elevation_deg,
            distance_m=distance_m,
            focal_length_mm=focal_length_mm,
        )
        return self._from_pose(pose)

    def _from_pose(self, pose: CameraPose) -> LiveCameraCommand:
        cmd = LiveCameraCommand(
            lab_id=self.lab_id,
            camera_prim=self.camera_prim,
            action=pose.action,
            eye_m=pose.eye_m,
            target_m=pose.target_m,
            focal_length_mm=pose.focal_length_mm,
            row_matrix_16=look_at_row_matrix(pose.eye_m, pose.target_m),
        )
        self.history.append({**cmd.to_dict(), "event_id": self.current_event_id, "station_id": pose.station_id})
        return cmd
