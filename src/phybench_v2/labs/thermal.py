"""Lab 3 — Thermal shared laboratory (3 formal tasks)."""

from __future__ import annotations

from phybench_v2.labs.base import SharedLabStation


class ThermalLab(SharedLabStation):
    lab_id = "lab3_thermal"
    title = "Thermal & Calorimetry Shared Lab"
    uses_material_ledger = False
    shared_instruments = (
        "constant_temperature_bath",
        "electric_heater",
        "thermometer",
        "thermocouple_array",
        "insulated_conduction_bar",
    )
