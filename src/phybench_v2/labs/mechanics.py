"""Lab 6 — Mechanics & Dynamics shared laboratory (8 formal tasks)."""

from __future__ import annotations

from phybench_v2.labs.base import SharedLabStation


class MechanicsLab(SharedLabStation):
    lab_id = "lab6_mechanics"
    title = "Mechanics, Vibration & Rheology Shared Lab"
    uses_material_ledger = False
    shared_instruments = (
        "drop_frame_stopwatch",
        "air_track_photogates",
        "cantilever_fixture_weights",
        "vibration_shaker",
        "inclined_plane_slider",
        "creep_rheometer",
    )
