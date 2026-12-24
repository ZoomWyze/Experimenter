"""Offline calibrated RGB fallback for the titration visual track.

Agent Studio uses Isaac Sim captures.  This renderer draws the same three
instrument views (burette meniscus, pH-meter LCD, beaker colour) so tests and
review tooling can exercise the visual contract without a GPU.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

SEGMENTS = {
    "0": "abcdef", "1": "bc", "2": "abged", "3": "abgcd", "4": "fgbc",
    "5": "afgcd", "6": "afgecd", "7": "abc", "8": "abcdefg", "9": "abfgcd", "-": "g",
}


def _font(size: int, bold: bool = False):
    paths = (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf" if bold else "/System/Library/Fonts/Supplemental/Arial.ttf",
    )
    for path in paths:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _seven_segment(draw: ImageDraw.ImageDraw, text: str, x: int, y: int, height: int, color, off_color) -> None:
    width = int(height * 0.52)
    thick = max(3, height // 9)
    cursor = x
    for char in text:
        if char == ".":
            draw.rectangle((cursor - thick - 4, y + height - thick, cursor - 4, y + height), fill=color)
            continue
        lit = SEGMENTS.get(char, "")
        half = height // 2
        boxes = {
            "a": (cursor + thick, y, cursor + width - thick, y + thick),
            "b": (cursor + width - thick, y + thick, cursor + width, y + half),
            "c": (cursor + width - thick, y + half, cursor + width, y + height - thick),
            "d": (cursor + thick, y + height - thick, cursor + width - thick, y + height),
            "e": (cursor, y + half, cursor + thick, y + height - thick),
            "f": (cursor, y + thick, cursor + thick, y + half),
            "g": (cursor + thick, y + half - thick // 2, cursor + width - thick, y + half + thick // 2),
        }
        for name, box in boxes.items():
            draw.rectangle(box, fill=color if name in lit else off_color)
        cursor += width + thick * 3


def render_readout_png(destination: str | Path, state: dict[str, Any]) -> Path:
    """Render burette, pH meter and beaker panels from private scene state."""

    width, height = 1500, 760
    image = Image.new("RGB", (width, height), (238, 240, 236))
    draw = ImageDraw.Draw(image, "RGBA")
    title = _font(26, bold=True)
    label = _font(20, bold=True)
    small = _font(16)

    # Burette close-up: 8.0 mL window centred on the meniscus.
    level = float(state.get("burette_level_ml") or 0.0)
    panel = (30, 30, 520, 730)
    draw.rounded_rectangle(panel, 18, fill=(250, 250, 247), outline=(190, 194, 190), width=2)
    draw.text((52, 44), "BURETTE  mL", fill=(40, 48, 56), font=title)
    tube_left, tube_right = 250, 330
    top, bottom = 110, 700
    px_per_ml = (bottom - top) / 8.0
    start = level - 4.0
    draw.rectangle((tube_left, top, tube_right, bottom), fill=(236, 243, 246), outline=(160, 178, 186), width=3)
    draw.rectangle((286, top, 294, bottom), fill=(35, 90, 190))
    meniscus_y = top + (level - start) * px_per_ml
    draw.rectangle((tube_left + 3, meniscus_y, tube_right - 3, bottom - 3), fill=(214, 232, 240))
    draw.arc((tube_left + 3, meniscus_y - 18, tube_right - 3, meniscus_y + 4), 0, 180, fill=(40, 60, 80), width=4)
    tick = int(start * 10) - 1
    while tick <= int((start + 8.0) * 10) + 1:
        value = tick / 10.0
        y = top + (value - start) * px_per_ml
        if top <= y <= bottom and 0 <= value <= 50:
            major = tick % 10 == 0
            medium = tick % 5 == 0
            length = 70 if major else 48 if medium else 30
            draw.line((tube_left - length, y, tube_left, y), fill=(22, 26, 30), width=3 if major else 2)
            if major:
                draw.text((tube_left - 125, y - 13), f"{int(round(value))}", fill=(22, 26, 30), font=label)
        tick += 1
    draw.text((52, 700), "read the bottom of the meniscus", fill=(95, 104, 110), font=small)

    # pH meter LCD.
    panel = (550, 30, 1110, 380)
    draw.rounded_rectangle(panel, 22, fill=(46, 52, 58), outline=(20, 22, 24), width=3)
    draw.text((580, 48), "pH METER", fill=(210, 216, 220), font=title)
    draw.rounded_rectangle((585, 110, 1075, 330), 10, fill=(160, 186, 150), outline=(30, 36, 32), width=4)
    ph = state.get("ph_display")
    text = "--.--" if ph is None else f"{float(ph):5.2f}".replace(" ", "")
    _seven_segment(draw, text, 640, 140, 150, (28, 36, 30), (150, 175, 140))
    draw.text((1020, 290), "pH", fill=(28, 36, 30), font=label)

    # Beaker colour panel.
    panel = (550, 400, 1470, 730)
    draw.rounded_rectangle(panel, 18, fill=(252, 252, 250), outline=(190, 194, 190), width=2)
    draw.text((575, 415), "BEAKER ON WHITE CERAMIC", fill=(40, 48, 56), font=title)
    rgb = state.get("solution_rgb") or [0.93, 0.96, 0.98]
    strength = float(state.get("solution_strength") or 0.0)
    base = (236, 241, 244)
    colour = tuple(int(255 * (c * min(1.0, 0.25 + strength)) + b * (1.0 - min(1.0, 0.25 + strength))) for c, b in zip(rgb, base))
    volume = float(state.get("beaker_volume_ml") or 0.0)
    fill_top = 700 - int(min(200.0, volume) * 1.2)
    draw.rectangle((820, 470, 1200, 705), outline=(150, 165, 170), width=5)
    if volume > 0:
        draw.rectangle((826, fill_top, 1194, 699), fill=colour)
    for millilitre in (50, 100, 150):
        y = 700 - int(millilitre * 1.2)
        draw.line((1150, y, 1195, y), fill=(255, 255, 255), width=3)
        draw.text((1095, y - 10), str(millilitre), fill=(255, 255, 255), font=small)

    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    image.save(destination, format="PNG", optimize=True)
    return destination
