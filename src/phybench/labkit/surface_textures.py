"""Versioned, clean instrument surface maps; no labels or baked lighting."""
from pathlib import Path

import numpy as np
from PIL import Image


SHELL_TEXTURE_VERSION = "v1"
SHELL_TILE_METRES = 0.05


def ensure_shell_textures(directory: Path) -> dict[str, Path]:
    """A 50 mm repeating plastic grain tile, with absolute linear roughness.

    Integer-frequency low-amplitude variation is periodic; fine grain is
    stationary. Keep the shell clean and avoid obscuring calibrated readouts.
    The map is raw scalar data, never sRGB colour or an opacity mask.
    """
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"instrument_shell_roughness_{SHELL_TEXTURE_VERSION}.png"
    if not path.exists():
        size = 512
        y, x = np.mgrid[:size, :size] / size
        rng = np.random.default_rng(211981)
        values = (0.46 + 0.012 * np.sin(2*np.pi*(3*x+2*y))
                  + 0.008 * np.cos(2*np.pi*(7*x-5*y))
                  + rng.normal(0, 0.012, (size, size)))
        Image.fromarray(np.rint(np.clip(values, 0.39, 0.53)*255).astype(np.uint8)).save(path)
    return {"instrument_shell_roughness": path}
