"""Procedural texture helpers shared by the laboratory benches."""

from __future__ import annotations

import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont


def font(size: int, *, bold: bool = False, serif: bool = False):
    package_fonts = Path(__file__).resolve().parents[1] / "studio" / "static" / "vendor" / "fonts"
    names = []
    if serif:
        names.append(package_fonts / ("KaTeX_Main-Bold.ttf" if bold else "KaTeX_Main-Regular.ttf"))
    names.extend(
        [
            package_fonts / ("KaTeX_SansSerif-Bold.ttf" if bold else "KaTeX_SansSerif-Regular.ttf"),
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
            Path("/System/Library/Fonts/Supplemental/Arial Bold.ttf" if bold else "/System/Library/Fonts/Supplemental/Arial.ttf"),
        ]
    )
    for path in names:
        try:
            return ImageFont.truetype(str(path), size)
        except OSError:
            continue
    return ImageFont.load_default()


def centered(draw: ImageDraw.ImageDraw, xy, text: str, font, fill) -> None:
    left, top, right, bottom = draw.textbbox((0, 0), text, font=font)
    draw.text((xy[0] - (right - left) / 2 - left, xy[1] - (bottom - top) / 2 - top), text, font=font, fill=fill)


BURETTE_SCALE_ARC_M = 0.0110  # printed arc width on the tube (about +/-48 degrees)


def tile_wall(path: Path) -> None:
    """Glossy white subway tile with soft grout lines."""

    width, height = 1024, 1024
    image = Image.new("RGB", (width, height), (206, 208, 206))
    draw = ImageDraw.Draw(image)
    rng = random.Random(7)
    tile_w, tile_h, grout = 256, 128, 8
    for row in range(height // tile_h + 1):
        offset = 0 if row % 2 == 0 else tile_w // 2
        for column in range(-1, width // tile_w + 2):
            x0 = column * tile_w + offset + grout // 2
            y0 = row * tile_h + grout // 2
            tone = 238 + rng.randint(-4, 4)
            draw.rectangle((x0, y0, x0 + tile_w - grout, y0 + tile_h - grout), fill=(tone, tone + 1, tone))
    image = image.filter(ImageFilter.GaussianBlur(1.2))
    image.save(path)



__all__ = ["centered", "font", "tile_wall"]
