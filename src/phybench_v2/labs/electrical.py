"""Lab 1 — Electrical shared laboratory (9 formal tasks)."""

from __future__ import annotations

from phybench_v2.labs.base import SharedLabStation


class ElectricalLab(SharedLabStation):
    lab_id = "lab1_electrical"
    title = "Electrical & Transport Shared Lab"
    uses_material_ledger = False
    shared_instruments = (
        "dc_power_supply",
        "switch",
        "rheostat_load_box",
        "standard_resistor",
        "voltmeter",
        "ammeter",
        "millivoltmeter",
        "frequency_response_analyzer",
        "electronic_load",
        "electromagnet",
    )
