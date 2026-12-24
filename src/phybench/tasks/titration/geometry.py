"""Titration geometry helpers.

The generators are shared with other benches; they live in
:mod:`phybench.labkit.geometry` and are re-exported here so the titration
plugin keeps its own import surface.
"""

from phybench.labkit.geometry import (  # noqa: F401
    MeshData,
    bezier,
    capsule_profile,
    glass_wall_profile,
    lathe,
    merge,
    quad,
    rotate,
    rounded_box,
    translate,
    tube,
    _vertex_normals,
)

__all__ = [
    "MeshData",
    "bezier",
    "capsule_profile",
    "glass_wall_profile",
    "lathe",
    "merge",
    "quad",
    "rotate",
    "rounded_box",
    "translate",
    "tube",
]
