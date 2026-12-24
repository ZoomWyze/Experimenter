"""Lab 5 — Fluid & Membrane shared laboratory (4 formal tasks)."""

from __future__ import annotations

from phybench_v2.labs.base import SharedLabStation


class FluidLab(SharedLabStation):
    lab_id = "lab5_fluid"
    title = "Fluid, Seal & Membrane Transport Shared Lab"
    uses_material_ledger = False
    shared_instruments = (
        "pressure_gauge_chamber",
        "venturi_flowmeter",
        "membrane_crossflow_cell",
        "tracer_injector_reactor",
    )
