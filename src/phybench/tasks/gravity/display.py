"""One deterministic clock mapping for numerical samples and rendered frames."""
import math

SAMPLE_FPS = 30
HEIGHT_GRID_M = .005


def clock_reading_s(elapsed_s, offsets=()):
    index = int(math.floor(max(0., float(elapsed_s)) * SAMPLE_FPS + .5))
    offset = offsets[index] if 0 <= index < len(offsets) else 0.
    return round(max(0., float(elapsed_s) + float(offset)), 3)
