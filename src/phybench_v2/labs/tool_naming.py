"""Task-agnostic functional naming layer for shared-lab public tool catalogs.

Removes task-specific wording (e.g. ``run_collision``, ``run_assay``,
``measure_bradford``) from public tool catalogs and maps every task tool to a
physical/operational functional name while preserving transparent dispatch.
"""

from __future__ import annotations

# Canonical public functional name <- legacy task tool name.
# Every public name describes a physical instrument action, never a task ID.
TASK_TOOL_TO_FUNCTIONAL: dict[str, str] = {
    "acquire": "lab_op_acquire",
    "add_titrant": "lab_op_dispense_reagent",
    "add_water": "lab_op_dispense_diluent",
    "assay_contact": "lab_op_surface_readout",
    "assay_soluble": "lab_op_supernatant_readout",
    "calcine_and_measure": "lab_op_thermal_treat_and_read",
    "close_switch": "lab_op_switch_close",
    "collect_permeate": "lab_op_collect_filtrate",
    "connect_cell": "lab_op_connect_source_cell",
    "connect_standard": "lab_op_connect_reference",
    "creep_step": "lab_op_apply_load_step",
    "heat_and_wait": "lab_op_heat_equilibrate",
    "hold_field": "lab_op_hold_magnetic_field",
    "inject": "lab_op_inject_sample",
    "measure": "lab_op_measure",
    "measure_absorbance": "lab_op_read_absorbance",
    "measure_bradford": "lab_op_read_colorimetric_assay",
    "measure_capacity": "lab_op_read_storage_capacity",
    "measure_current": "lab_op_read_current",
    "measure_deflection": "lab_op_read_deflection",
    "measure_driven": "lab_op_read_driven_response",
    "measure_fringes": "lab_op_read_interference_shift",
    "measure_intensity": "lab_op_read_optical_intensity",
    "measure_mode": "lab_op_read_modal_response",
    "measure_peak": "lab_op_read_spectral_peak",
    "measure_ph": "lab_op_read_ph",
    "measure_pressure": "lab_op_read_pressure",
    "measure_profile": "lab_op_read_spatial_profile",
    "measure_pulse": "lab_op_read_pulse_response",
    "measure_ray": "lab_op_read_beam_angle",
    "measure_reaction": "lab_op_read_kinetics",
    "measure_response": "lab_op_read_frequency_response",
    "measure_solubility": "lab_op_read_dissolved_fraction",
    "measure_standard": "lab_op_read_reference_standard",
    "measure_sweep": "lab_op_read_sweep",
    "mix": "lab_op_mix_vessels",
    "open_switch": "lab_op_switch_open",
    "prepare_beaker": "lab_op_prepare_vessel",
    "public_setup": "lab_op_public_setup",
    "ramp_field": "lab_op_sweep_magnetic_field",
    "read_temperature": "lab_op_read_temperature",
    "release_drop": "lab_op_release_specimen",
    "replace_component": "lab_op_replace_element",
    "replace_module": "lab_op_replace_unit",
    "reset_capacitor": "lab_op_discharge_storage",
    "run_assay": "lab_op_run_kinetic_readout",
    "run_breakthrough": "lab_op_run_flow_capture",
    "run_collision": "lab_op_run_track_event",
    "run_digest": "lab_op_run_cleavage_step",
    "run_incline": "lab_op_run_ramp_trial",
    "run_stage": "lab_op_run_process_stage",
    "run_tlc": "lab_op_run_plate_separation",
    "sample_gc": "lab_op_sample_vapor_chromatograph",
    "sample_vapor": "lab_op_sample_headspace",
    "scan": "lab_op_scan",
    "set_range": "lab_op_set_meter_range",
    "set_rheostat": "lab_op_set_variable_load",
    "settle": "lab_op_equilibrate",
    "step_response": "lab_op_step_excitation",
    "submit": "submit",
    "wait_and_measure": "lab_op_wait_and_read",
}

FUNCTIONAL_TO_TASK_TOOL: dict[str, str] = {
    pub: raw for raw, pub in TASK_TOOL_TO_FUNCTIONAL.items()
}


def dealias_tool_name(raw_name: str) -> str:
    """Map a legacy task tool name to its task-agnostic functional name."""
    name = str(raw_name)
    if name in TASK_TOOL_TO_FUNCTIONAL:
        return TASK_TOOL_TO_FUNCTIONAL[name]
    if name.startswith("lab_") or name == "submit":
        return name
    return f"lab_op_{name}"


def resolve_tool_name(requested_name: str, task_tools: set[str] | frozenset[str] | list[str]) -> str:
    """Resolve a public functional name back to an underlying task callable."""
    name = str(requested_name)
    allowed = set(task_tools)
    if name in allowed:
        return name
    mapped = FUNCTIONAL_TO_TASK_TOOL.get(name)
    if mapped is not None and mapped in allowed:
        return mapped
    return name
