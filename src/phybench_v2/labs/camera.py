"""Bounded shared-lab camera controller (inspect_station & inspect_view).

Enforces F02 visual invariants:
- Camera moves never advance the simulation clock or create acquisition events.
- Target coordinates, distance, elevation, azimuth, and focal length are clamped
  strictly inside public laboratory room bounds to prevent wall/chassis clipping
  or inspection of hidden internals.
- Camera poses never depend on hidden difficulty or private truth parameters.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from phybench_v2.labs.shared_scene import get_shared_scene

MIN_ELEVATION_DEG = 5.0
MAX_ELEVATION_DEG = 85.0
MIN_AZIMUTH_DEG = -180.0
MAX_AZIMUTH_DEG = 180.0
MIN_FOCAL_MM = 18.0
MAX_FOCAL_MM = 50.0
MIN_CLEARANCE_M = 0.28
MAX_ROOM_DIST_M = 6.50


@dataclass(frozen=True)
class CameraPose:
    """Resolved world-space camera pose inside a shared laboratory."""

    lab_id: str
    action: str
    target_m: tuple[float, float, float]
    eye_m: tuple[float, float, float]
    azimuth_deg: float
    elevation_deg: float
    distance_m: float
    focal_length_mm: float
    station_id: str | None = None
    clamped: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "lab_id": self.lab_id,
            "action": self.action,
            "station_id": self.station_id,
            "target_m": [round(v, 4) for v in self.target_m],
            "eye_m": [round(v, 4) for v in self.eye_m],
            "azimuth_deg": round(self.azimuth_deg, 2),
            "elevation_deg": round(self.elevation_deg, 2),
            "distance_m": round(self.distance_m, 4),
            "focal_length_mm": round(self.focal_length_mm, 2),
            "clamped": self.clamped,
            "clock_advanced": False,
            "shared_event": True,
        }


def _clamp(value: float, lo: float, hi: float) -> tuple[float, bool]:
    v = float(value)
    if not math.isfinite(v):
        raise ValueError("camera parameter must be finite")
    if v < lo:
        return lo, True
    if v > hi:
        return hi, True
    return v, False


def compute_orbit_eye(
    target_m: tuple[float, float, float],
    *,
    azimuth_deg: float,
    elevation_deg: float,
    distance_m: float,
) -> tuple[float, float, float]:
    """Compute world-space eye position from spherical coordinates around target.

    azimuth_deg=0 looks from the front (-Y) toward +Y.
    """
    az = math.radians(azimuth_deg)
    el = math.radians(elevation_deg)
    horiz = distance_m * math.cos(el)
    ex = target_m[0] + horiz * math.sin(az)
    ey = target_m[1] - horiz * math.cos(az)
    ez = target_m[2] + distance_m * math.sin(el)
    return (ex, ey, ez)


def inspect_view(
    lab_id: str,
    target: str | tuple[float, float, float] | list[float],
    *,
    azimuth_deg: float = 0.0,
    elevation_deg: float = 25.0,
    distance_m: float = 1.2,
    focal_length_mm: float = 24.0,
) -> CameraPose:
    """Resolve a bounded free-orbit camera pose inside one shared laboratory."""
    scene = get_shared_scene(lab_id)
    clamped = False
    station_id: str | None = None

    hw = 0.5 * scene.bench_width_m
    hd = 0.5 * scene.bench_depth_m

    if isinstance(target, str):
        matches = [st for st in scene.stations if st.instrument_id == target or st.camera_view == target]
        if not matches:
            raise KeyError(f"unknown station or camera_view {target!r} in {lab_id!r}")
        st = matches[0]
        station_id = st.instrument_id
        tx, ty, tz = st.x_m, st.y_m, max(0.08, 0.5 * st.height_m)
    else:
        if len(target) != 3:
            raise ValueError("target coordinate must have 3 elements [x, y, z]")
        tx, c0 = _clamp(float(target[0]), -hw, hw)
        ty, c1 = _clamp(float(target[1]), -hd, hd)
        tz, c2 = _clamp(float(target[2]), 0.04, 1.80)
        clamped = clamped or c0 or c1 or c2

    az, c_az = _clamp(azimuth_deg, MIN_AZIMUTH_DEG, MAX_AZIMUTH_DEG)
    el, c_el = _clamp(elevation_deg, MIN_ELEVATION_DEG, MAX_ELEVATION_DEG)
    dist, c_dist = _clamp(distance_m, MIN_CLEARANCE_M, MAX_ROOM_DIST_M)
    focal, c_f = _clamp(focal_length_mm, MIN_FOCAL_MM, MAX_FOCAL_MM)
    clamped = clamped or c_az or c_el or c_dist or c_f

    eye = compute_orbit_eye((tx, ty, tz), azimuth_deg=az, elevation_deg=el, distance_m=dist)
    return CameraPose(
        lab_id=lab_id,
        action="inspect_view",
        station_id=station_id,
        target_m=(tx, ty, tz),
        eye_m=eye,
        azimuth_deg=az,
        elevation_deg=el,
        distance_m=dist,
        focal_length_mm=focal,
        clamped=clamped,
    )


def face_center(st):
    # Keep the display clear of the service lever throughout its sweep.
    width = min(.28, st.width_m * .88)
    return (st.x_m, st.y_m - st.depth_m / 2, max(.215, st.height_m) + width*.28)


def inspect_station(
    lab_id: str,
    station_or_view: str,
    *,
    azimuth_deg: float = 0.0,
    elevation_deg: float = 20.0,
    distance_scale: float = 1.0,
    focal_length_mm: float = 28.0,
) -> CameraPose:
    """Jump directly to a station's calibrated close-up pose on the shared bench."""
    scene = get_shared_scene(lab_id)
    matches = [st for st in scene.stations if st.instrument_id == station_or_view or st.camera_view == station_or_view]
    if not matches:
        raise KeyError(f"unknown station or camera_view {station_or_view!r} in {lab_id!r}")
    st = matches[0]
    base_dist = .32
    scale, c_sc = _clamp(distance_scale, 0.5, 4.0)
    pose = inspect_view(
        lab_id,
        face_center(st),
        azimuth_deg=azimuth_deg,
        elevation_deg=elevation_deg,
        distance_m=base_dist * scale,
        focal_length_mm=focal_length_mm,
    )
    return CameraPose(
        lab_id=pose.lab_id,
        action="inspect_station",
        station_id=st.instrument_id,
        target_m=pose.target_m,
        eye_m=pose.eye_m,
        azimuth_deg=pose.azimuth_deg,
        elevation_deg=pose.elevation_deg,
        distance_m=pose.distance_m,
        focal_length_mm=pose.focal_length_mm,
        clamped=pose.clamped or c_sc,
    )
