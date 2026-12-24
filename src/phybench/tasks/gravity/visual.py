"""Offline calibrated RGB renderer for the gravity visual track."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont


def _font(size: int, bold: bool = False):
    paths = (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
        if bold
        else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
        if bold
        else "/System/Library/Fonts/Supplemental/Arial.ttf",
    )
    for path in paths:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default()


def render_measurement_png(
    destination: str | Path,
    trajectory: dict[str, Any],
    *,
    frame_count: int = 24,
    window_start_s: float = 0.0,
    window_duration_s: float | None = None,
) -> Path:
    """Render a stroboscopic fall plate with a readable ruler and timestamps."""

    t_values = list(map(float, trajectory["t_s"]))
    heights = list(map(float, trajectory["height_m"]))
    if len(t_values) < 2 or len(t_values) != len(heights):
        raise ValueError("trajectory must contain matching t_s and height_m arrays")
    start = max(0.0, float(window_start_s))
    end = min(float(t_values[-1]), start + (window_duration_s or float(t_values[-1])))
    if end <= start:
        raise ValueError("observation window is outside the drop")
    count = int(frame_count)
    if count not in {12, 24, 36}:
        raise ValueError("frame_count must be 12, 24, or 36")

    width, height = 1440, 920
    image = Image.new("RGB", (width, height), (17, 24, 31))
    draw = ImageDraw.Draw(image, "RGBA")
    title = _font(32, bold=True)
    label = _font(20, bold=True)
    small = _font(17)
    draw.text((34, 24), "FREE-FALL GRAVITY BENCH", fill=(231, 239, 244), font=title)
    draw.text((36, 66), "read apple center against the calibrated ruler; timestamps are in seconds", fill=(157, 181, 195), font=small)
    draw.rectangle((170, 120, 1040, 830), fill=(34, 55, 68, 255), outline=(93, 119, 128, 255), width=4)
    draw.rectangle((250, 785, 950, 845), fill=(59, 68, 74, 255), outline=(145, 157, 159, 255), width=3)
    draw.rectangle((265, 770, 935, 805), fill=(190, 200, 196, 255))

    ruler_x = 1030
    z_bottom, z_top = 770.0, 155.0
    scale_px_per_m = (z_bottom - z_top) / 2.4
    draw.rectangle((ruler_x - 24, z_top, ruler_x + 24, z_bottom), fill=(219, 226, 226, 255), outline=(92, 102, 106, 255), width=3)
    for centimetre in range(0, 241, 2):
        z = z_bottom - centimetre * scale_px_per_m / 100.0
        major = centimetre % 50 == 0
        medium = centimetre % 10 == 0
        length = 56 if major else 38 if medium else 20
        draw.line((ruler_x - 24, z, ruler_x - 24 - length, z), fill=(31, 39, 43, 255), width=3 if major else 2 if medium else 1)
        if medium:
            draw.text((ruler_x - 108, z - 13), str(centimetre), fill=(26, 34, 38), font=label)
    draw.text((ruler_x - 16, z_top - 42), "cm", fill=(220, 230, 232), font=small)

    import numpy as np

    ts = np.linspace(start, end, count)
    interpolated = np.interp(ts, t_values, heights)
    frame_x = 615
    for index, (time_s, height_m) in enumerate(zip(ts, interpolated)):
        z = z_bottom - float(height_m) * scale_px_per_m
        alpha = int(225 - 125 * index / max(1, count - 1))
        radius = 20
        draw.ellipse((frame_x - radius, z - radius, frame_x + radius, z + radius), fill=(185, 40, 33, alpha), outline=(91, 15, 14, alpha), width=3)
        draw.ellipse((frame_x - 8, z - 12, frame_x - 1, z - 5), fill=(255, 219, 201, alpha))
        draw.line((frame_x, z - radius, frame_x + 2, z - radius - 13), fill=(77, 47, 27, alpha), width=5)
        draw.ellipse((frame_x + 3, z - radius - 14, frame_x + 19, z - radius - 5), fill=(54, 123, 53, alpha))
        if index % max(1, count // 8) == 0 or index == count - 1:
            draw.text((frame_x + 34, z - 11), f"t={time_s:.3f}s", fill=(214, 235, 238, alpha), font=small)

    draw.text((240, 130), "drop column", fill=(213, 228, 229), font=label)
    draw.text((276, 812), "soft catch pad", fill=(235, 241, 239), font=small)
    draw.text((1110, 165), "calibrated", fill=(163, 224, 204), font=small)
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    image.save(destination, format="PNG", optimize=True)
    return destination
