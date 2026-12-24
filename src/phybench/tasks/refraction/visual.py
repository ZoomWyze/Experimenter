"""Calibrated raster fallback for refraction unit tests and offline runs."""

from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


COLORS = {
    450: (50, 120, 255),
    532: (45, 235, 115),
    650: (255, 58, 58),
}


def _font(size: int, *, bold: bool = False):
    paths = (
        "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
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
    *,
    wavelength_nm: int,
    incident_angle_deg: float,
    displayed_refracted_angle_deg: float | None,
    incident_side: str,
    total_internal_reflection: bool,
    ghost_ray_angle_deg: float | None = None,
) -> Path:
    """Render a top-down protractor without writing hidden values as text."""

    width, height = 1280, 960
    image = Image.new("RGB", (width, height), (10, 18, 31))
    draw = ImageDraw.Draw(image, "RGBA")
    title_font = _font(31, bold=True)
    number_font = _font(19, bold=True)
    label_font = _font(18)
    center = (640, 510)
    radius = 355

    draw.text((34, 25), "OPTICAL REFRACTION BENCH", fill=(225, 237, 250), font=title_font)
    draw.text(
        (36, 68),
        f"laser {int(wavelength_nm)} nm · read ray centerlines from the protractor",
        fill=(150, 170, 195),
        font=label_font,
    )

    # Enamel protractor plate and flat air-medium interface.
    draw.ellipse(
        (center[0] - radius, center[1] - radius, center[0] + radius, center[1] + radius),
        fill=(229, 234, 237, 245),
        outline=(153, 166, 176, 255),
        width=5,
    )
    draw.rectangle(
        (center[0] - radius + 4, center[1], center[0] + radius - 4, center[1] + radius),
        fill=(66, 151, 192, 85),
    )
    draw.line(
        (center[0] - radius, center[1], center[0] + radius, center[1]),
        fill=(18, 31, 44, 255),
        width=7,
    )
    draw.line(
        (center[0], center[1] - radius, center[0], center[1] + radius),
        fill=(75, 86, 96, 210),
        width=3,
    )
    draw.text((center[0] + 12, center[1] - radius + 8), "N", fill=(24, 32, 40), font=label_font)
    draw.text((center[0] - radius + 20, center[1] - 42), "AIR", fill=(24, 32, 40), font=number_font)
    draw.text((center[0] - radius + 20, center[1] + 18), "MEDIUM", fill=(24, 68, 92), font=number_font)

    # Both directions need the same complete 2-degree scale, including the
    # transmitted air-to-medium beam on the lower semicircle.
    for degrees in range(0, 360, 2):
        angle = math.radians(degrees)
        outer = (center[0] + radius * math.sin(angle),
                 center[1] - radius * math.cos(angle))
        tick = 20 if degrees % 10 == 0 else 6
        inner_radius = radius - tick
        inner = (center[0] + inner_radius * math.sin(angle),
                 center[1] - inner_radius * math.cos(angle))
        draw.line((*inner, *outer), fill=(25, 33, 40, 255), width=3 if degrees % 10 == 0 else 1)
        if degrees % 10 == 0:
            label_radius = radius - 42
            position = (center[0] + label_radius * math.sin(angle),
                        center[1] - label_radius * math.cos(angle))
            text = str(min(degrees % 180, 180 - degrees % 180))
            box = draw.textbbox((0, 0), text, font=number_font)
            draw.text((position[0] - (box[2] - box[0]) / 2,
                       position[1] - (box[3] - box[1]) / 2),
                      text, fill=(22, 29, 36), font=number_font)

    ray_color = (*COLORS[int(wavelength_nm)], 255)

    def endpoint(
        angle_deg: float,
        *,
        x_sign: int,
        y_sign: int,
        scale: float = 0.94,
    ):
        angle = math.radians(float(angle_deg))
        return (
            center[0] + x_sign * radius * scale * math.sin(angle),
            center[1] + y_sign * radius * scale * math.cos(angle),
        )

    incoming_y = -1 if incident_side == "air_to_medium" else 1
    outgoing_y = -incoming_y
    incident_start = endpoint(incident_angle_deg, x_sign=-1, y_sign=incoming_y)
    reflected_end = endpoint(incident_angle_deg, x_sign=1, y_sign=incoming_y)
    draw.line((*incident_start, *center), fill=ray_color, width=9)
    draw.line((*center, *reflected_end), fill=(*ray_color[:3], 150), width=5)
    if not total_internal_reflection and displayed_refracted_angle_deg is not None:
        transmitted_end = endpoint(
            displayed_refracted_angle_deg,
            x_sign=1,
            y_sign=outgoing_y,
        )
        draw.line((*center, *transmitted_end), fill=ray_color, width=9)
        if ghost_ray_angle_deg is not None:
            ghost_end = endpoint(ghost_ray_angle_deg, x_sign=1, y_sign=outgoing_y)
            draw.line((*center, *ghost_end), fill=(*ray_color[:3], 95), width=6)

    draw.ellipse(
        (center[0] - 10, center[1] - 10, center[0] + 10, center[1] + 10),
        fill=(255, 245, 195, 255),
    )
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    image.save(destination, format="PNG", optimize=True)
    return destination
