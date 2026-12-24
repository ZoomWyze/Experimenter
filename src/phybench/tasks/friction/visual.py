"""Calibrated raster instruments for the inclined-plane visual track."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Iterable

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont


BACKGROUND = (10, 18, 29)
PANEL = (21, 32, 45)
TEXT = (232, 239, 246)
MUTED = (152, 169, 186)
RAMP = (184, 190, 194)
SURFACE = (73, 82, 89)
BLOCK = (30, 203, 211)
MARKER = (245, 78, 128)
AMBER = (245, 176, 65)
GREEN = (77, 216, 139)
DEFAULT_DISTANCE_MAX_M = 1.0


def _font(size: int, *, bold: bool = False):
    from phybench.labkit.textures import font
    return font(size, bold=bold)


def _save(image: Image.Image, destination: str | Path, blur_px: float = 0.0) -> Path:
    if blur_px > 0.0:
        image = image.filter(ImageFilter.GaussianBlur(radius=float(blur_px)))
    path = Path(destination)
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path, format="PNG", optimize=True)
    return path




def angle_position_px(angle_deg: float, radius: float = 490.0) -> tuple[float, float]:
    """0--45 degree calibrated scale enlarged over a 180 degree dial sweep.

    This is an instrument scale, not a drawing of the physical ramp angle.
    Ticks and needle use exactly the same linear calibration.
    """
    theta = math.radians(180.0 - 4.0 * float(angle_deg))
    return 640.0 + radius * math.cos(theta), 660.0 - radius * math.sin(theta)


def render_angle_png(
    destination: str | Path,
    *,
    angle_deg: float,
    capture_index: str | int,
    blur_px: float = 0.0,
) -> Path:
    """Render a close-up dial; the numeric reading exists only in the pixels."""
    # Match the monitor's 2.4 x 1.5 aspect ratio to avoid stretching the scale.
    width, height = 1280, 800
    image = Image.new("RGB", (width, height), BACKGROUND)
    draw = ImageDraw.Draw(image)
    title = _font(30, bold=True)
    label = _font(27, bold=True)
    small = _font(20)
    draw.text((34, 24), "OPTICAL INCLINATION DIAL", fill=TEXT, font=title)
    draw.text((36, 70), "Inclination (deg) | 0.5 deg/div | enlarged linear scale", fill=MUTED, font=small)
    center = np.array([640.0, 660.0])
    radius = 490.0
    draw.arc((150, 170, 1130, 1150), 180, 360, fill=RAMP, width=3)
    for half_degree in range(91):
        degree = half_degree / 2.0
        outer = angle_position_px(degree, radius)
        major = half_degree % 10 == 0
        whole = half_degree % 2 == 0
        tick_length = 34 if major else 23 if whole else 14
        inner = angle_position_px(degree, radius - tick_length)
        draw.line((*inner, *outer), fill=TEXT if major else MUTED, width=4 if major else 2)
        if major:
            # Labels outside the arc cannot be obscured by the needle.
            draw.text(angle_position_px(degree, radius + 49), str(int(degree)), fill=TEXT, font=label, anchor="mm")
    angle = max(0.0, min(float(angle_deg), 45.0))
    tip = np.array(angle_position_px(angle, radius - 3))
    direction = (tip - center) / np.linalg.norm(tip - center)
    normal = np.array([-direction[1], direction[0]])
    # Taper to a single tip at the scale, with no broad cap hiding adjacent ticks.
    draw.polygon([tuple(center + normal * 8), tuple(center - normal * 8), tuple(tip)], fill=MARKER)
    draw.ellipse((center[0] - 19, center[1] - 19, center[0] + 19, center[1] + 19), fill=AMBER, outline=TEXT, width=3)
    draw.text((400, 700), f"{angle_deg:.3f} deg", fill=TEXT, font=_font(40,bold=True))
    draw.text((36, 756), f"event {capture_index} | numbered every 5 deg", fill=MUTED, font=small)
    return _save(image, destination, blur_px)


def motion_position_px(position_m, maximum_m):
    """Calibrated ruler mapping shared by rendering and geometry tests; no clipping."""
    return 1450.0 - float(position_m) / float(maximum_m) * 1100.0

def render_motion_png(destination, *, times_s, positions_m, frame_count, capture_index,
                      blur_px=0., distance_max_m=1., moving=None, mass_g=None, commanded_angle_deg=None):
    times, positions = list(times_s), list(positions_m)
    if len(times) != 10 or len(positions) != 10:
        raise ValueError("The motion instrument requires ten paired samples")
    image=Image.new("RGB",(1600,1000),BACKGROUND); draw=ImageDraw.Draw(image)
    draw.text((45,20),f"MOTION STROBOSCOPE | reading {capture_index}",font=_font(36,bold=True),fill=TEXT)
    draw.text((45,78),"Position in metres | time in seconds | sample indices start at 0",font=_font(28),fill=TEXT)
    condition=f"mass {mass_g} g | command {commanded_angle_deg:g} deg" if mass_g is not None else ""
    if moving is not None: condition+=f" | moving {int(moving)}"
    draw.text((45,108),condition,font=_font(20),fill=TEXT)
    maximum=max(.25, math.ceil(max(positions)*4)/4)
    # Subdivide at 0.1 m or finer. Large windows use explicit per-row numerical scale labels.
    step=.1 if maximum>=1 else .01
    if maximum>12:step=1.
    for index,(timestamp,position) in enumerate(zip(times,positions)):
        y=160+index*80
        draw.text((35,y-24),f"{index:02d}  {timestamp:.6f} s",font=_font(26),fill=TEXT)
        draw.text((1350,y-24),f"{position:.4f} m",font=_font(22),fill=TEXT)
        draw.line((350,y,1300,y),fill=RAMP,width=3)
        for tick in range(int(maximum/step)+1):
            value=tick*step;x=350+(motion_position_px(value,maximum)-350)*950/1100
            major=tick%5==0
            draw.line((x,y-9,x,y+9),fill=MUTED,width=2)
            if major:draw.text((x-15,y+12),f"{value:g}",font=_font(17),fill=MUTED)
        x=350+(motion_position_px(position,maximum)-350)*950/1100
        draw.rectangle((x-9,y-23,x+9,y-4),fill=BLOCK)
        draw.line((x,y-28,x,y+10),fill=MARKER,width=4)
    return _save(image,destination,blur_px)
