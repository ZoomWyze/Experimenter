"""Public instrument ports for the active apparatus. A link never creates another solver."""
from __future__ import annotations

from .shared_scene import get_shared_scene
from .tool_naming import dealias_tool_name

# Default station for each apparatus. Additional transducers and controls below.
PRIMARY = {
    "ammeter_calibration_fault": "analog_ammeter",
    "battery_polarization_diagnosis": "electronic_load",
    "circuit": "knife_switch",
    "electrochemical_impedance_identification": "fra_eis",
    "hall_transport_identification": "probe_array",
    "hysteresis_memory_identification": "electromagnet",
    "opamp_distortion_diagnosis": "oscilloscope",
    "rc_circuit_fault": "oscilloscope",
    "resistivity_interface_identification": "probe_array",
    "bell_correlation_identification": "bell_bench",
    "double_slit_geometry_identification": "double_slit",
    "michelson_refractivity_identification": "michelson",
    "photoelectric_effect_identification": "photoelectric",
    "powder_lattice_identification": "xrd_scanner",
    "refraction": "goniometer",
    "spectral_mixture_prep": "spectrophotometer",
    "calorimeter_fault_diagnosis": "calorimeter",
    "calorimetry": "calorimeter",
    "thermal_conductivity_identification": "conduction_bar",
    "acid_base_liquid_liquid_extraction": "funnel",
    "batch_distillation_prep": "distillation",
    "buffer_prep": "ph_station",
    "column_chromatography_prep": "chrom_tlc",
    "competitive_adsorption_identification": "chrom_tlc",
    "conductometric_kinetics": "conductivity",
    "coupled_assay_diagnosis": "spec_plate",
    "enzyme_fractionation_prep": "stock_rack",
    "enzyme_inhibition_identification": "spec_plate",
    "fruit_amino_acid_diagnosis": "chrom_tlc",
    "isopentyl_acetate_prep": "distillation",
    "isotope_flux_identification": "hplc_gc_nmr",
    "nmr_mixture_identification": "hplc_gc_nmr",
    "ph_meter_fault": "ph_station",
    "protein_working_solution_prep": "spec_plate",
    "recrystallization_prep": "stock_rack",
    "restriction_map_identification": "gel_bay",
    "solid_state_spinel_preparation": "furnace_xrd",
    "titration": "burette",
    "gas_seal_diagnosis": "gas_chamber",
    "membrane_transport_identification": "membrane_cell",
    "reactor_mixing_diagnosis": "reactor_3cell",
    "venturi_meter_fault_diagnosis": "venturi",
    "cantilever_elasticity_identification": "cantilever",
    "collision_1d": "air_track",
    "coupled_mode_identification": "shaker_coupled",
    "damped_oscillator_identification": "shaker_coupled",
    "friction": "inclined_plane",
    "gravity": "drop_frame",
    "string_resonance_identification": "string_rig",
    "viscoelastic_recovery_identification": "rheometer",
}

PORTS = {
    "lab1_electrical": {
        "set_rheostat": "rheostat_box", "set_source": "dc_supply",
        "replace_shunt": "std_resistors", "read_isolated_ohmmeter": "std_resistors",
        "set_field": "electromagnet", "set_current": "dc_supply",
        "disconnect_source": "knife_switch", "measure_rails": "analog_voltmeter",
    },
    "lab2_optics": {"set_wavelength": "light_source", "emit_laser": "light_source",
                    "set_intensity": "light_source", "measure_intensity": "double_slit",
                    "measure_current": "light_source"},
    "lab3_thermal": {"set_heater": "heater_ctrl", "set_power": "heater_ctrl",
                     "measure_profile": "conduction_bar", "heat_and_wait": "heater_ctrl",
                     "mix": "water_bath",
                     "read_thermometer": "thermometer", "place_thermometer": "thermometer",
                     "reference_bath": "water_bath"},
    "lab4_chemistry": {
        "add_titrant": "burette", "add_water": "stock_rack", "set_ph": "ph_station",
        "weigh": "balance", "weigh_sample": "balance", "weigh_product": "balance",
        "measure_solubility": "balance",
        "measure_color": "spec_plate", "assay_native_activity": "spec_plate",
        "measure_peak": "hplc_gc_nmr", "dispense_stock": "stock_rack",
        "add_salt": "balance", "add_solvent": "stock_rack", "hot_filter": "funnel",
        "mix_batch": "balance", "transfer_standard": "stock_rack",
    },
    "lab5_fluid": {"set_flow": "flow_manifold", "set_crossflow": "flow_manifold"},
    "lab6_mechanics": {},
}

NON_PHYSICAL = {"calculate", "submit", "help", "state_hypothesis", "public_setup",
                "commit_prediction", "commit_plan", "calculate_liquid_split",
                "record_acquisition", "correct_readings"}


def connections(lab_id, task, tools):
    stations = {s.instrument_id for s in get_shared_scene(lab_id).stations}
    routes = {}
    for name in tools:
        if name in NON_PHYSICAL:
            continue
        station = PORTS[lab_id].get(name, PRIMARY[task])
        if task == "hall_transport_identification" and name == "acquire":
            station = "millivoltmeter"
        if task == "powder_lattice_identification":
            station = "xrd_scanner"
        if station not in stations:
            raise ValueError("station outside active laboratory")
        routes[dealias_tool_name(name)] = station
    return routes
