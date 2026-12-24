"""Shared laboratory asset toolkit: mesh generators and USD authoring helpers.

Task plugins own their apparatus, but glassware, rounded hardware, printed
labels and MDL glass are the same problem in every chemistry bench, so the
generic parts live here.
"""

from .geometry import MeshData

__all__ = ["MeshData"]
