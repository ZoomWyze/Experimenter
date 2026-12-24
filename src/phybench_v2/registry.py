"""Read-only formal 50-task registry mapping, shared-lab partition, and audit flags."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FORMAL_50_PATH = Path(__file__).resolve().parent / "data" / "formal_50_tasks.json"

# Historical G01 S=C list kept for explicit enforce_sc_block=True gate checks
# and archived evidence verification. It does not imply human approval.
BLOCKED_SC_TASKS: frozenset[str] = frozenset({
    "ammeter_calibration_fault",
    "collision_1d",
    "column_chromatography_prep",
    "gravity",
    "michelson_refractivity_identification",
    "ph_meter_fault",
    "spectral_mixture_prep",
    "venturi_meter_fault_diagnosis",
})

SC_AUDIT_PENDING_TASKS: frozenset[str] = frozenset()

# Signed items remain available in shared-lab integration. Explicit historical
# gate checks can still use BLOCKED_SC_TASKS when validating archived evidence.
ENFORCE_SC_BLOCK: bool = False

# Per A_review.md and B_review.md: require persistent sparse anomaly / display-delta fixes.
NEEDS_EC_FIX_TASKS: frozenset[str] = frozenset({
    "acid_base_liquid_liquid_extraction",
    "ammeter_calibration_fault",
    "batch_distillation_prep",
    "circuit",
    "collision_1d",
    "column_chromatography_prep",
    "enzyme_fractionation_prep",
    "gravity",
    "hysteresis_memory_identification",
    "isopentyl_acetate_prep",
    "michelson_refractivity_identification",
    "photoelectric_effect_identification",
    "protein_working_solution_prep",
    "recrystallization_prep",
    "spectral_mixture_prep",
    "titration",
})

# Exact primary ownership partition matching docs/v2_design/shared_labs_spec.md.
SHARED_LAB_TASKS: dict[str, tuple[str, ...]] = {
    "lab1_electrical": (
        "ammeter_calibration_fault",
        "battery_polarization_diagnosis",
        "circuit",
        "electrochemical_impedance_identification",
        "hall_transport_identification",
        "hysteresis_memory_identification",
        "opamp_distortion_diagnosis",
        "rc_circuit_fault",
        "resistivity_interface_identification",
    ),
    "lab2_optics": (
        "bell_correlation_identification",
        "double_slit_geometry_identification",
        "michelson_refractivity_identification",
        "photoelectric_effect_identification",
        "powder_lattice_identification",
        "refraction",
        "spectral_mixture_prep",
    ),
    "lab3_thermal": (
        "calorimeter_fault_diagnosis",
        "calorimetry",
        "thermal_conductivity_identification",
    ),
    "lab4_chemistry": (
        "acid_base_liquid_liquid_extraction",
        "batch_distillation_prep",
        "buffer_prep",
        "column_chromatography_prep",
        "competitive_adsorption_identification",
        "conductometric_kinetics",
        "coupled_assay_diagnosis",
        "enzyme_fractionation_prep",
        "enzyme_inhibition_identification",
        "fruit_amino_acid_diagnosis",
        "isopentyl_acetate_prep",
        "isotope_flux_identification",
        "nmr_mixture_identification",
        "ph_meter_fault",
        "protein_working_solution_prep",
        "recrystallization_prep",
        "restriction_map_identification",
        "solid_state_spinel_preparation",
        "titration",
    ),
    "lab5_fluid": (
        "gas_seal_diagnosis",
        "membrane_transport_identification",
        "reactor_mixing_diagnosis",
        "venturi_meter_fault_diagnosis",
    ),
    "lab6_mechanics": (
        "cantilever_elasticity_identification",
        "collision_1d",
        "coupled_mode_identification",
        "damped_oscillator_identification",
        "friction",
        "gravity",
        "string_resonance_identification",
        "viscoelastic_recovery_identification",
    ),
}

# Tasks that have dedicated native phybench_v2 implementations (50/50: ALL 6 labs!).
NATIVE_V2_PROTOTYPE_TASKS: frozenset[str] = frozenset({
    "acid_base_liquid_liquid_extraction",
    "ammeter_calibration_fault",
    "batch_distillation_prep",
    "battery_polarization_diagnosis",
    "bell_correlation_identification",
    "buffer_prep",
    "calorimeter_fault_diagnosis",
    "calorimetry",
    "cantilever_elasticity_identification",
    "circuit",
    "collision_1d",
    "column_chromatography_prep",
    "competitive_adsorption_identification",
    "conductometric_kinetics",
    "coupled_assay_diagnosis",
    "coupled_mode_identification",
    "damped_oscillator_identification",
    "double_slit_geometry_identification",
    "electrochemical_impedance_identification",
    "enzyme_fractionation_prep",
    "enzyme_inhibition_identification",
    "friction",
    "fruit_amino_acid_diagnosis",
    "gas_seal_diagnosis",
    "gravity",
    "hall_transport_identification",
    "hysteresis_memory_identification",
    "isopentyl_acetate_prep",
    "isotope_flux_identification",
    "membrane_transport_identification",
    "michelson_refractivity_identification",
    "nmr_mixture_identification",
    "opamp_distortion_diagnosis",
    "ph_meter_fault",
    "photoelectric_effect_identification",
    "powder_lattice_identification",
    "protein_working_solution_prep",
    "rc_circuit_fault",
    "reactor_mixing_diagnosis",
    "recrystallization_prep",
    "refraction",
    "resistivity_interface_identification",
    "restriction_map_identification",
    "solid_state_spinel_preparation",
    "spectral_mixture_prep",
    "string_resonance_identification",
    "thermal_conductivity_identification",
    "titration",
    "venturi_meter_fault_diagnosis",
    "viscoelastic_recovery_identification",
})

# Tasks that attach a MaterialLedger for conservation/transfer accounting.
MATERIAL_LEDGER_TASKS: frozenset[str] = frozenset(
    SHARED_LAB_TASKS["lab4_chemistry"]
) | frozenset({"spectral_mixture_prep"})

# Project lead confirmed human G01 review sign-off for all 50 formal tasks on 2026-12-24.
G01_HUMAN_SIGNED_TASKS: frozenset[str] = frozenset(
    task_id for tasks in SHARED_LAB_TASKS.values() for task_id in tasks
)


def load_formal_50_ids() -> tuple[str, ...]:
    """Read-only load of the single canonical formal task selection."""
    data = json.loads(FORMAL_50_PATH.read_text(encoding="utf-8"))
    if isinstance(data, dict) and "tasks" in data:
        items = data["tasks"]
    elif isinstance(data, list):
        items = data
    else:
        raise ValueError(f"unexpected formal_50_tasks.json structure: {type(data)}")
    return tuple(str(x["task_id"] if isinstance(x, dict) else x) for x in items)


def lab_id_for_task(task_id: str) -> str:
    """Return the unique primary shared-lab id owning ``task_id``."""
    for lab_id, tasks in SHARED_LAB_TASKS.items():
        if task_id in tasks:
            return lab_id
    raise KeyError(f"task {task_id!r} is not assigned to any shared lab")


def task_implementation_allowed(task_id: str, *, enforce_sc_block: bool | None = None) -> bool:
    """Return whether ``task_id`` may be instantiated.

    When ``enforce_sc_block`` is None, the module default ``ENFORCE_SC_BLOCK``
    applies (currently False so all 50 formal tasks can run in shared labs).
    Pass ``enforce_sc_block=True`` to enforce the G01 S=C gate strictly.
    """
    if task_id not in load_formal_50_ids():
        return False
    strict = ENFORCE_SC_BLOCK if enforce_sc_block is None else bool(enforce_sc_block)
    if strict and task_id in BLOCKED_SC_TASKS:
        return False
    return True
