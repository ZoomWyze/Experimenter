"""Lab 4 — Chemistry & Analytical shared laboratory (19 formal tasks)."""

from __future__ import annotations

from phybench_v2.labs.base import SharedLabStation


class ChemistryLab(SharedLabStation):
    lab_id = "lab4_chemistry"
    title = "Chemistry, Materials & Analytical Shared Lab"
    uses_material_ledger = True
    shared_instruments = (
        "analytical_balance",
        "ph_meter",
        "burette",
        "conductivity_meter",
        "pipette",
        "separatory_funnel",
        "distillation_column",
        "chromatography_column",
        "spectrophotometer",
        "hplc_gc_nmr_ms_gel",
    )
