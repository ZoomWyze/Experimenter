"""Instrument textures are generated from displays in the Isaac runtime."""
from pathlib import Path
TEXTURE_VERSION=1
def ensure_textures(directory):
    Path(directory).mkdir(parents=True,exist_ok=True)
    return {}
