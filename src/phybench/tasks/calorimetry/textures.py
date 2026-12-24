"""Procedural thermometer scale and reagent tags for the calorimetry bench.

The scale plate is ``SCALE_WIDTH_M`` x ``SCALE_LENGTH_M``; ``THERMOMETER_RANGE_C`` maps
linearly onto its length starting ``SCALE_MARGIN_M`` above the bottom edge, exactly as
``assets.column_height`` does for the liquid column. Textures are deterministic;
``TEXTURE_VERSION`` invalidates cached copies.
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

from phybench.labkit.textures import font as _font, tile_wall
from phybench.tasks.titration.textures import reagent_label

from .model import ACID_ML, BASE_ML, CONCENTRATION_M, THERMOMETER_RANGE_C

TEXTURE_VERSION = "v4"

SCALE_WIDTH_M = 0.016
SCALE_LENGTH_M = 0.320
SCALE_MARGIN_M = 0.010
PX_PER_M = 8000.0
MINOR_C = 0.1


def scale_position_m(temperature_c: float) -> float:
    """Height of ``temperature_c`` above the bottom edge of the scale plate."""

    low, high = THERMOMETER_RANGE_C
    usable = SCALE_LENGTH_M - 2.0 * SCALE_MARGIN_M
    return SCALE_MARGIN_M + usable * (float(temperature_c) - low) / (high - low)


def thermometer_scale(path: Path) -> None:
    width, height = int(round(SCALE_WIDTH_M * PX_PER_M)), int(round(SCALE_LENGTH_M * PX_PER_M))
    image = Image.new("RGBA", (width, height), (250, 250, 246, 255))
    draw = ImageDraw.Draw(image)
    ink = (20, 22, 26, 255)
    low, high = THERMOMETER_RANGE_C
    steps = int(round((high - low) / MINOR_C))
    label_font = _font(30, bold=True)
    for index in range(steps + 1):
        value = low + index * MINOR_C
        y = height - scale_position_m(value) * PX_PER_M
        whole = abs(value - round(value)) < 1e-6
        half = not whole and abs(value * 2 - round(value * 2)) < 1e-6
        length = 46 if whole else (34 if half else 22)
        draw.line([(width - 6 - length, y), (width - 6, y)], fill=ink, width=3 if whole else 2)
        if whole and int(round(value)) % 2 == 0:
            draw.text((6, y - 17), f"{int(round(value))}", font=label_font, fill=ink)
    draw.text((6, height - 70), "C", font=_font(26, bold=True), fill=(90, 96, 104, 255))
    image.save(path)


TEXTURES = {
    "thermometer_scale": thermometer_scale,
    "label_hcl": lambda path: reagent_label(path, "Reactant A", [f"{CONCENTRATION_M:.2f} mol/L equiv.", f"{ACID_ML:.1f} mL measured", "Calibrated stock"], accent=(190, 40, 30)),
    "label_naoh": lambda path: reagent_label(path, "Reactant B", [f"{CONCENTRATION_M:.2f} mol/L equiv.", f"{BASE_ML:.1f} mL measured", "Calibrated stock"], accent=(30, 80, 190)),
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


__all__ = ["MINOR_C", "SCALE_LENGTH_M", "SCALE_MARGIN_M", "SCALE_WIDTH_M", "TEXTURE_VERSION", "ensure_textures", "scale_position_m"]
