"""Procedural print, label and surface textures for the titration bench.

Textures are generated with Pillow so the live Isaac runtime (which only
mounts ``src/``) and the asset exporter produce identical files.  Every image
is deterministic; ``TEXTURE_VERSION`` invalidates cached copies.
"""

from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw

TEXTURE_VERSION = "v10"

# Burette scale geometry shared with the mesh builder (metres along the tube).
BURETTE_SCALE_MARGIN_BOTTOM_M = 0.012
BURETTE_SCALE_MARGIN_TOP_M = 0.030


from phybench.labkit.textures import BURETTE_SCALE_ARC_M, centered as _centered, font as _font, tile_wall

def burette_scale(path: Path, *, graduated_length_m: float) -> None:
    """Class-A 50 mL burette enamel print on a transparent background.

    The texture spans from 12 mm below the 50 mL line to 30 mm above the 0 mL
    line.  ``u`` runs across the front arc (left to right as seen by the
    camera), ``v`` runs upward.  The print is drawn with square pixels at the
    physical aspect ratio and then stretched to the texture width, so glyphs
    keep their shape on the curved tube.
    """

    total = graduated_length_m + BURETTE_SCALE_MARGIN_BOTTOM_M + BURETTE_SCALE_MARGIN_TOP_M
    height = 8192
    px_per_m = height / total
    draw_width = max(64, int(round(BURETTE_SCALE_ARC_M * px_per_m)))
    image = Image.new("RGBA", (draw_width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    ink = (14, 18, 22, 255)
    number_font = _font(int(0.0034 * px_per_m), bold=True)
    small_font = _font(int(0.0016 * px_per_m), bold=True)

    def y_of(millilitres: float) -> float:
        above_bottom = BURETTE_SCALE_MARGIN_BOTTOM_M + (50.0 - millilitres) / 50.0 * graduated_length_m
        return height - above_bottom * px_per_m

    w = draw_width
    for tenth in range(0, 501):
        value = tenth / 10.0
        y = y_of(value)
        if tenth % 10 == 0:
            x0, x1, thickness = 0.44 * w, 0.96 * w, 3
        elif tenth % 5 == 0:
            x0, x1, thickness = 0.54 * w, 0.86 * w, 2
        else:
            x0, x1, thickness = 0.62 * w, 0.78 * w, 2
        draw.rectangle((x0, y - thickness / 2, x1, y + thickness / 2), fill=ink)
        if tenth % 10 == 0:
            text = f"{int(value)}"
            left, top, right, bottom = draw.textbbox((0, 0), text, font=number_font)
            draw.text((0.40 * w - (right - left) - left, y - (bottom - top) - top - 2), text, font=number_font, fill=ink)
    top_line = y_of(0.0)
    _centered(draw, (w / 2, top_line - 0.010 * px_per_m), "0-50 mL:0.1", small_font, ink)
    _centered(draw, (w / 2, top_line - 0.016 * px_per_m), "CLASS A 20C", small_font, ink)
    image = image.resize((1024, height), Image.LANCZOS)
    image.save(path)


def beaker_print(path: Path) -> None:
    """White enamel graduations for a 250 mL low-form beaker (u across arc)."""

    size = 1024
    image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    white = (35, 45, 55, 255)
    font = _font(46, bold=True)
    small = _font(34, bold=True)
    # v spans 0.004 m .. 0.090 m above the outside base; 250 mL at the brim.
    inner_area = math.pi * 0.0334 ** 2

    def y_of(millilitres: float) -> float:
        height_m = 0.0022 + millilitres * 1e-6 / inner_area
        return size - (height_m - 0.004) / 0.086 * size

    for millilitres in range(25, 225, 25):
        y = y_of(millilitres)
        major = millilitres % 50 == 0
        draw.rectangle((380 if major else 440, y - 4, 640, y + 4), fill=white)
        if major:
            draw.text((660, y - 26), str(millilitres), font=font, fill=white)
    draw.rounded_rectangle((330, 70, 700, 250), 18, outline=white, width=7)
    _centered(draw, (515, 125), "250 mL", font, white)
    _centered(draw, (515, 195), "BORO 3.3", small, white)
    _centered(draw, (515, 310), "APPROX. VOL", small, white)
    image.save(path)


def reagent_label(path: Path, title: str, lines: list[str], *, accent=(24, 86, 170), hazard: bool = False) -> None:
    width, height = 1024, 640
    image = Image.new("RGBA", (width, height), (249, 248, 243, 255))
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, width, 120), fill=accent + (255,))
    _centered(draw, (width / 2, 60), title, _font(64, bold=True), (255, 255, 255, 255))
    body = _font(46, bold=True)
    detail = _font(38)
    y = 170
    for index, line in enumerate(lines):
        draw.text((60, y), line, font=body if index == 0 else detail, fill=(24, 28, 32, 255))
        y += 72 if index == 0 else 60
    draw.line((60, height - 110, width - 60, height - 110), fill=accent + (255,), width=4)
    draw.text((60, height - 90), "AI4S-Experimenter Analytical Lab  |  Lot 2609-A", font=_font(28), fill=(90, 96, 104, 255))
    if hazard:
        cx, cy, r = width - 150, 330, 95
        draw.polygon([(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)], fill=(255, 255, 255, 255), outline=(200, 20, 30, 255))
        draw.polygon([(cx, cy - r + 14), (cx + r - 14, cy), (cx, cy + r - 14), (cx - r + 14, cy)], outline=(200, 20, 30, 255), width=12)
        draw.rounded_rectangle((cx - 11, cy - 52, cx + 11, cy + 18), 8, fill=(20, 20, 20, 255))
        draw.ellipse((cx - 12, cy + 30, cx + 12, cy + 54), fill=(20, 20, 20, 255))
    image.save(path)


def ph_meter_panel(path: Path) -> None:
    """Membrane keypad legend for the benchtop pH meter."""

    width, height = 1024, 512
    image = Image.new("RGBA", (width, height), (54, 60, 68, 255))
    draw = ImageDraw.Draw(image)
    font = _font(40, bold=True)
    small = _font(30)
    keys = [("CAL", (60, 150, 230)), ("READ", (70, 170, 110)), ("MODE", (200, 200, 205)), ("ON/OFF", (220, 70, 60))]
    for index, (label, colour) in enumerate(keys):
        x0 = 60 + index * 240
        draw.rounded_rectangle((x0, 250, x0 + 200, 430), 30, fill=(72, 80, 90, 255), outline=colour + (255,), width=6)
        _centered(draw, (x0 + 100, 340), label, font, (236, 240, 244, 255))
    _centered(draw, (width / 2, 90), "pH / mV / TEMP   BENCH METER  PB-7", font, (220, 226, 232, 255))
    _centered(draw, (width / 2, 170), "ATC  0.01 pH resolution", small, (170, 180, 190, 255))
    image.save(path)


def lcd_background(path: Path) -> None:
    """Backlit reflective LCD with the static legends of the pH meter."""

    width, height = 1024, 512
    image = Image.new("RGBA", (width, height), (178, 196, 170, 255))
    draw = ImageDraw.Draw(image)
    for y in range(height):
        shade = int(10 * (y / height))
        draw.line((0, y, width, y), fill=(178 - shade, 196 - shade, 170 - shade, 255))
    ink = (36, 44, 38, 255)
    draw.text((815, 300), "pH", font=_font(92, bold=True), fill=ink)
    # Static legends must never imply a temperature measurement or a stable sample.
    draw.text((40, 26), "pH METER", font=_font(40, bold=True), fill=ink)
    draw.text((40, 430), "0.01 pH", font=_font(35), fill=ink)
    image.save(path)


def stirrer_fascia(path: Path) -> None:
    width, height = 1024, 360
    image = Image.new("RGBA", (width, height), (40, 44, 50, 255))
    draw = ImageDraw.Draw(image)
    font = _font(40, bold=True)
    small = _font(28)
    for centre, label in ((260, "STIR  rpm"), (764, "HEAT  C")):
        for tick in range(11):
            angle = math.radians(225 - tick * 27)
            x0 = centre + 95 * math.cos(angle)
            y0 = 205 - 95 * math.sin(angle)
            x1 = centre + 112 * math.cos(angle)
            y1 = 205 - 112 * math.sin(angle)
            draw.line((x0, y0, x1, y1), fill=(210, 214, 220, 255), width=5)
        _centered(draw, (centre, 330), label, small, (210, 214, 220, 255))
    _centered(draw, (512, 36), "MAGNETIC STIRRER  MS-H280", _font(34, bold=True), (236, 238, 240, 255))
    image.save(path)


def lab_record(path: Path) -> None:
    width, height = 1024, 1400
    image = Image.new("RGB", (width, height), (246, 244, 236))
    draw = ImageDraw.Draw(image)
    title = _font(56, bold=True)
    font = _font(34)
    draw.text((70, 60), "Laboratory record", font=title, fill=(30, 36, 44))
    draw.text((70, 140), "Sample: _____________________", font=font, fill=(60, 66, 74))
    draw.text((70, 190), "Reagent: ____________________", font=font, fill=(60, 66, 74))
    top = 280
    columns = (70, 250, 520, 760, 950)
    for index, header in enumerate(("#", "Volume/mL", "Reading", "Notes")):
        draw.text((columns[index] + 12, top + 12), header, font=font, fill=(30, 36, 44))
    for row in range(22):
        y = top + row * 50
        draw.line((70, y, 950, y), fill=(160, 170, 185), width=2)
    for x in columns:
        draw.line((x, top, x, top + 21 * 50), fill=(160, 170, 185), width=2)
    image.save(path)


TEXTURES = {
    "burette_scale": lambda path, **kwargs: burette_scale(path, **kwargs),
    "beaker_print": lambda path, **kwargs: beaker_print(path),
    "label_naoh": lambda path, **kwargs: reagent_label(
        path, "NaOH  0.1000 mol/L", ["Sodium hydroxide solution", "Standardized vs. KHP", "Store tightly closed"], accent=(24, 86, 170), hazard=True
    ),
    "label_unknown": lambda path, **kwargs: reagent_label(
        path, "UNKNOWN ACID", ["Sample A", "25.00 mL aliquots", "Dilute with 50 mL water"], accent=(190, 92, 26), hazard=True
    ),
    "label_phenolphthalein": lambda path, **kwargs: reagent_label(
        path, "PHENOLPHTHALEIN", ["1 % in ethanol", "pH 8.2 - 10.0", "colourless -> pink"], accent=(190, 30, 120)
    ),
    "label_methyl_orange": lambda path, **kwargs: reagent_label(
        path, "METHYL ORANGE", ["0.1 % aqueous", "pH 3.1 - 4.4", "red -> yellow"], accent=(222, 110, 20)
    ),
    "label_bromothymol_blue": lambda path, **kwargs: reagent_label(
        path, "BROMOTHYMOL BLUE", ["0.04 % aqueous", "pH 6.0 - 7.6", "yellow -> blue"], accent=(30, 90, 190)
    ),
    "label_water": lambda path, **kwargs: reagent_label(path, "DEIONIZED WATER", ["18.2 MOhm cm", "Rinse only"], accent=(40, 140, 170)),
    "ph_meter_panel": lambda path, **kwargs: ph_meter_panel(path),
    "lcd_background": lambda path, **kwargs: lcd_background(path),
    "stirrer_fascia": lambda path, **kwargs: stirrer_fascia(path),
    "tile_wall": lambda path, **kwargs: tile_wall(path),
    "lab_record": lambda path, **kwargs: lab_record(path),
}


def ensure_textures(directory: Path, *, graduated_length_m: float) -> dict[str, Path]:
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    paths = {}
    for name, factory in TEXTURES.items():
        path = directory / f"{name}_{TEXTURE_VERSION}.png"
        if not path.is_file():
            factory(path, graduated_length_m=graduated_length_m)
        paths[name] = path
    return paths
