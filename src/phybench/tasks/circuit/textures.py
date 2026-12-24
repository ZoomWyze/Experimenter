"""Procedural dial faces for the analog voltmeter and ammeter.

The dial geometry is shared with the 3D needle in ``assets.py``: the face is a
``DIAL_WIDTH_M`` x ``DIAL_HEIGHT_M`` quad rendered at ``PX_PER_M``; the needle
pivots ``PIVOT_ABOVE_BOTTOM_M`` above its bottom edge and sweeps from
-``SWEEP_DEG``/2 (zero) to +``SWEEP_DEG``/2 (full scale) about the vertical.
Textures are deterministic; ``TEXTURE_VERSION`` invalidates cached copies.
"""

from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw

from phybench.labkit.textures import centered as _centered, font as _font, tile_wall

TEXTURE_VERSION = "v2"  # v2: widened sweep 90->120 deg for better visual readability

DIAL_WIDTH_M = 0.130
DIAL_HEIGHT_M = 0.090
PX_PER_M = 8000.0
PIVOT_ABOVE_BOTTOM_M = 0.015
SCALE_RADIUS_M = 0.050
SWEEP_DEG = 120.0  # widened from 90: more arc per division => easier needle reading under compression

METERS = {
    "voltmeter": {"unit": "V", "full_scale": 3.0, "minor": 0.1, "major": 0.5, "decimals": 1},
    "ammeter": {"unit": "A", "full_scale": 0.6, "minor": 0.02, "major": 0.1, "decimals": 1},
}


def needle_angle_deg(value: float, full_scale: float) -> float:
    """Needle angle from vertical, positive towards full scale (to the right)."""

    fraction = min(1.02, max(-0.02, float(value) / float(full_scale)))
    return -SWEEP_DEG / 2.0 + SWEEP_DEG * fraction


def _pivot_px(width: int, height: int) -> tuple[float, float]:
    return width / 2.0, height - PIVOT_ABOVE_BOTTOM_M * PX_PER_M


def _polar(cx: float, cy: float, radius: float, angle_deg: float) -> tuple[float, float]:
    angle = math.radians(angle_deg)
    return cx + radius * math.sin(angle), cy - radius * math.cos(angle)


def meter_dial(path: Path, *, unit: str, full_scale: float, minor: float, major: float, decimals: int) -> None:
    width, height = int(round(DIAL_WIDTH_M * PX_PER_M)), int(round(DIAL_HEIGHT_M * PX_PER_M))
    image = Image.new("RGBA", (width, height), (246, 243, 232, 255))
    draw = ImageDraw.Draw(image)
    cx, cy = _pivot_px(width, height)
    radius = SCALE_RADIUS_M * PX_PER_M
    ink = (24, 26, 30, 255)
    # Anti-parallax mirror band just inside the scale arc.
    mirror_outer, mirror_inner = radius - 18, radius - 40
    start, end = -SWEEP_DEG / 2.0, SWEEP_DEG / 2.0
    for r in range(int(mirror_inner), int(mirror_outer)):
        draw.arc((cx - r, cy - r, cx + r, cy + r), 270 + start, 270 + end, fill=(176, 186, 196, 255), width=1)
    # Scale arc and ticks.
    draw.arc((cx - radius, cy - radius, cx + radius, cy + radius), 270 + start, 270 + end, fill=ink, width=3)
    steps = int(round(full_scale / minor))
    per_major = int(round(major / minor))
    for index in range(steps + 1):
        value = index * minor
        angle = needle_angle_deg(value, full_scale)
        is_major = index % per_major == 0
        is_half = not is_major and per_major % 2 == 0 and index % (per_major // 2) == 0
        length = 46 if is_major else (32 if is_half else 26)  # minor ticks 20->26 px for visibility under compression
        width_px = 4 if is_major else (3 if is_half else 2)  # half ticks slightly thicker
        draw.line([_polar(cx, cy, radius, angle), _polar(cx, cy, radius + length, angle)], fill=ink, width=width_px)
        if is_major:
            label = f"{value:.{decimals}f}" if value else "0"
            _centered(draw, _polar(cx, cy, radius + 90, angle), label, _font(40, bold=True), ink)  # 84->90 px offset for wider arc
    _centered(draw, (cx, cy - 0.45 * radius), unit, _font(88, bold=True), ink)
    _centered(draw, (cx - 0.62 * radius, cy - 0.06 * radius), "DC", _font(30), (90, 96, 104, 255))
    _centered(draw, (cx + 0.62 * radius, cy - 0.06 * radius), "1.5", _font(30), (90, 96, 104, 255))
    draw.rectangle((0, 0, width - 1, height - 1), outline=(60, 64, 70, 255), width=6)
    image.save(path)


TEXTURES = {
    "voltmeter_dial": lambda path: meter_dial(path, **METERS["voltmeter"]),
    "ammeter_dial": lambda path: meter_dial(path, **METERS["ammeter"]),
    "tile_wall": lambda path: tile_wall(path),
}


def ensure_textures(directory: Path) -> dict[str, Path]:
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    paths = {}
    for name, factory in TEXTURES.items():
        path = directory / f"{name}_{TEXTURE_VERSION}.png"
        if not path.is_file():
            factory(path)
        paths[name] = path
    return paths


__all__ = [
    "DIAL_HEIGHT_M",
    "DIAL_WIDTH_M",
    "METERS",
    "PIVOT_ABOVE_BOTTOM_M",
    "SCALE_RADIUS_M",
    "SWEEP_DEG",
    "TEXTURE_VERSION",
    "ensure_textures",
    "meter_dial",
    "needle_angle_deg",
]
