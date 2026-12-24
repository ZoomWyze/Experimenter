"""Lab 2 — Optics & Spectroscopy shared laboratory (7 formal tasks)."""

from __future__ import annotations

from phybench_v2.labs.base import SharedLabStation


class OpticsLab(SharedLabStation):
    lab_id = "lab2_optics"
    title = "Optics, Diffraction & Spectroscopy Shared Lab"
    uses_material_ledger = False
    shared_instruments = (
        "multi_wavelength_source",
        "goniometer",
        "optical_bench",
        "waveplate_analyzer",
        "photon_counter",
        "xrd_scanner",
        "spectrophotometer",
    )
