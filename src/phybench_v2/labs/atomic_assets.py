"""Mapping from the 49 atomic shared-lab stations (shared_scene.py) to real v1
`assets.py` source tasks and sub-prim extraction selectors.

Allows assembling shared laboratory benches strictly from atomic reusable
instruments extracted out of original v1 USD scenes (no whole-task duplication).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from phybench_v2.labs.shared_scene import SHARED_LAB_SCENES, get_shared_scene


@dataclass(frozen=True)
class AtomicAssetSpec:
    """Describes how to extract one atomic instrument from a real v1 rig."""

    lab_id: str
    instrument_id: str
    source_task_id: str
    include_substrings: tuple[str, ...]
    exclude_substrings: tuple[str, ...] = ("Environment", "Lights", "TileWall", "BenchTop", "LabRecord")

    def to_dict(self) -> dict[str, Any]:
        return {
            "lab_id": self.lab_id,
            "instrument_id": self.instrument_id,
            "source_task_id": self.source_task_id,
            "include_substrings": list(self.include_substrings),
            "exclude_substrings": list(self.exclude_substrings),
        }


ATOMIC_STATION_ASSETS: dict[tuple[str, str], AtomicAssetSpec] = {
    # --- Lab 1: Electrical & Transport (12 atomic stations) ---
    ("lab1_electrical", "dc_supply"): AtomicAssetSpec("lab1_electrical", "dc_supply", "circuit", ("Cell/",)),
    ("lab1_electrical", "knife_switch"): AtomicAssetSpec("lab1_electrical", "knife_switch", "circuit", ("Switch/",)),
    ("lab1_electrical", "rheostat_box"): AtomicAssetSpec("lab1_electrical", "rheostat_box", "circuit", ("Rheostat/",)),
    ("lab1_electrical", "std_resistors"): AtomicAssetSpec("lab1_electrical", "std_resistors", "ammeter_calibration_fault", ("Standard", "Shunt", "Resistor")),
    ("lab1_electrical", "analog_voltmeter"): AtomicAssetSpec("lab1_electrical", "analog_voltmeter", "circuit", ("Meters/Voltmeter", "Pedestals/voltmeter")),
    ("lab1_electrical", "analog_ammeter"): AtomicAssetSpec("lab1_electrical", "analog_ammeter", "circuit", ("Meters/Ammeter", "Pedestals/ammeter")),
    ("lab1_electrical", "millivoltmeter"): AtomicAssetSpec("lab1_electrical", "millivoltmeter", "hysteresis_memory_identification", ("Meter", "Screen", "Display", "Stand", "Post", "Base", "Pedestal", "Mount", "Leg")),
    ("lab1_electrical", "oscilloscope"): AtomicAssetSpec("lab1_electrical", "oscilloscope", "opamp_distortion_diagnosis", ("Scope", "Screen", "Display", "Waveform", "Stand", "Post", "Base")),
    ("lab1_electrical", "fra_eis"): AtomicAssetSpec("lab1_electrical", "fra_eis", "electrochemical_impedance_identification", ("Screen", "Display", "Analyzer", "Case", "Stand", "Post", "Base", "Pedestal", "Mount", "Leg")),
    ("lab1_electrical", "electronic_load"): AtomicAssetSpec("lab1_electrical", "electronic_load", "battery_polarization_diagnosis", ("Cell", "Load", "Holder", "Fixture", "Base", "Stand")),
    ("lab1_electrical", "electromagnet"): AtomicAssetSpec("lab1_electrical", "electromagnet", "hall_transport_identification", ("Coil", "Magnet", "Yoke", "Core", "Sample", "Stage")),
    ("lab1_electrical", "probe_array"): AtomicAssetSpec("lab1_electrical", "probe_array", "resistivity_interface_identification", ("instruments/", "sounding_plot/", "ArrayFrame/", "Connections/Block"), ("Environment", "Lights", "Field", "Electrodes", "Lead", "SurveyDaylight")),
    # --- Lab 2: Optics (8 atomic stations) ---
    ("lab2_optics", "light_source"): AtomicAssetSpec("lab2_optics", "light_source", "double_slit_geometry_identification", ("Laser", "Source", "Head")),
    ("lab2_optics", "double_slit"): AtomicAssetSpec("lab2_optics", "double_slit", "double_slit_geometry_identification", ("Slit", "Screen", "Rail")),
    ("lab2_optics", "goniometer"): AtomicAssetSpec("lab2_optics", "goniometer", "refraction", ("Protractor/", "Prism", "Goniometer", "Stage/")),
    ("lab2_optics", "michelson"): AtomicAssetSpec("lab2_optics", "michelson", "michelson_refractivity_identification", ("Cell", "Mirror", "Splitter", "Rail", "Laser")),
    ("lab2_optics", "bell_bench"): AtomicAssetSpec("lab2_optics", "bell_bench", "bell_correlation_identification", ("Waveplate", "Detector", "Counter", "Source", "Stage")),
    ("lab2_optics", "photoelectric"): AtomicAssetSpec("lab2_optics", "photoelectric", "photoelectric_effect_identification", ("Tube", "Lamp", "Filter", "Meter", "Rail")),
    ("lab2_optics", "xrd_scanner"): AtomicAssetSpec("lab2_optics", "xrd_scanner", "powder_lattice_identification", ("Goniometer", "Sample", "Detector", "Screen")),
    ("lab2_optics", "spectrophotometer"): AtomicAssetSpec("lab2_optics", "spectrophotometer", "spectral_mixture_prep", ("Cuvette", "Detector", "Meter", "Rack", "Shelf")),
    # --- Lab 3: Thermal (5 atomic stations) ---
    ("lab3_thermal", "water_bath"): AtomicAssetSpec("lab3_thermal", "water_bath", "calorimeter_fault_diagnosis", ("Bath", "Vessel", "Heater")),
    ("lab3_thermal", "calorimeter"): AtomicAssetSpec("lab3_thermal", "calorimeter", "calorimetry", ("Cup", "Calorimeter", "Sample", "Lid")),
    ("lab3_thermal", "heater_ctrl"): AtomicAssetSpec("lab3_thermal", "heater_ctrl", "calorimeter_fault_diagnosis", ("Power", "Controller", "Meter", "Screen")),
    ("lab3_thermal", "conduction_bar"): AtomicAssetSpec("lab3_thermal", "conduction_bar", "thermal_conductivity_identification", ("Rod", "Bar", "Fin", "Block", "Sample")),
    ("lab3_thermal", "thermometer"): AtomicAssetSpec("lab3_thermal", "thermometer", "calorimetry", ("Thermometer", "Probe", "Display")),
    # --- Lab 4: Chemistry (12 atomic stations) ---
    ("lab4_chemistry", "balance"): AtomicAssetSpec("lab4_chemistry", "balance", "recrystallization_prep", ("Balance", "Scale", "Pan")),
    ("lab4_chemistry", "ph_station"): AtomicAssetSpec("lab4_chemistry", "ph_station", "ph_meter_fault", ("Meter", "Probe", "Shelf", "Bottle")),
    ("lab4_chemistry", "burette"): AtomicAssetSpec("lab4_chemistry", "burette", "titration", ("Stand", "Burette", "Beaker", "Plate", "Stir")),
    ("lab4_chemistry", "conductivity"): AtomicAssetSpec("lab4_chemistry", "conductivity", "conductometric_kinetics", ("Meter", "Probe", "Beaker", "Stand")),
    ("lab4_chemistry", "stock_rack"): AtomicAssetSpec("lab4_chemistry", "stock_rack", "buffer_prep", ("Shelf", "Bottle", "Flask", "Pipette")),
    ("lab4_chemistry", "funnel"): AtomicAssetSpec("lab4_chemistry", "funnel", "acid_base_liquid_liquid_extraction", ("Funnel", "Stand", "Flask", "Beaker")),
    ("lab4_chemistry", "distillation"): AtomicAssetSpec("lab4_chemistry", "distillation", "batch_distillation_prep", ("Still", "Condenser", "Flask", "Receiver", "Heater")),
    ("lab4_chemistry", "chrom_tlc"): AtomicAssetSpec("lab4_chemistry", "chrom_tlc", "column_chromatography_prep", ("Column", "Rack", "Tube", "Plate", "TLC")),
    ("lab4_chemistry", "spec_plate"): AtomicAssetSpec("lab4_chemistry", "spec_plate", "enzyme_inhibition_identification", ("Reader", "Plate", "Cuvette", "Meter", "Display")),
    ("lab4_chemistry", "hplc_gc_nmr"): AtomicAssetSpec("lab4_chemistry", "hplc_gc_nmr", "nmr_mixture_identification", ("Magnet", "Console", "Screen", "Display", "Vial")),
    ("lab4_chemistry", "furnace_xrd"): AtomicAssetSpec("lab4_chemistry", "furnace_xrd", "solid_state_spinel_preparation", ("Furnace", "Sample", "Crucible", "Screen", "Display")),
    ("lab4_chemistry", "gel_bay"): AtomicAssetSpec("lab4_chemistry", "gel_bay", "restriction_map_identification", ("Gel", "Tray", "Tank", "Screen", "Display")),
    # --- Lab 5: Fluid (5 atomic stations) ---
    ("lab5_fluid", "gas_chamber"): AtomicAssetSpec("lab5_fluid", "gas_chamber", "gas_seal_diagnosis", ("Chamber", "Vessel", "Gauge", "Tank", "Pipe")),
    ("lab5_fluid", "venturi"): AtomicAssetSpec("lab5_fluid", "venturi", "venturi_meter_fault_diagnosis", ("Tube", "Venturi", "Manometer", "Pipe", "Pump")),
    ("lab5_fluid", "membrane_cell"): AtomicAssetSpec("lab5_fluid", "membrane_cell", "membrane_transport_identification", ("Cell", "Membrane", "Tank", "Pump", "Display")),
    ("lab5_fluid", "reactor_3cell"): AtomicAssetSpec("lab5_fluid", "reactor_3cell", "reactor_mixing_diagnosis", ("Reactor", "Tank", "Cell", "Mixer", "Display")),
    ("lab5_fluid", "flow_manifold"): AtomicAssetSpec("lab5_fluid", "flow_manifold", "venturi_meter_fault_diagnosis", ("Base", "Valve", "Support", "Stand")),
    # --- Lab 6: Mechanics (7 atomic stations) ---
    ("lab6_mechanics", "drop_frame"): AtomicAssetSpec("lab6_mechanics", "drop_frame", "gravity", ("Frame", "Ruler", "Timer", "Apple", "Camera", "Release")),
    ("lab6_mechanics", "air_track"): AtomicAssetSpec("lab6_mechanics", "air_track", "collision_1d", ("GuideRail", "Cart", "Gate", "Tabletop")),
    ("lab6_mechanics", "cantilever"): AtomicAssetSpec("lab6_mechanics", "cantilever", "cantilever_elasticity_identification", ("Beam", "Clamp", "Weight", "Gauge", "Base")),
    ("lab6_mechanics", "shaker_coupled"): AtomicAssetSpec("lab6_mechanics", "shaker_coupled", "damped_oscillator_identification", ("Frame", "Spring", "Mass", "Display")),
    ("lab6_mechanics", "inclined_plane"): AtomicAssetSpec("lab6_mechanics", "inclined_plane", "friction", ("Incline", "Block", "MassRack", "InstrumentPanel", "Base")),
    ("lab6_mechanics", "string_rig"): AtomicAssetSpec("lab6_mechanics", "string_rig", "string_resonance_identification", ("Frame", "String", "Bridge", "Driver", "Display")),
    ("lab6_mechanics", "rheometer"): AtomicAssetSpec("lab6_mechanics", "rheometer", "viscoelastic_recovery_identification", ("Stage", "Probe", "Specimen", "Frame", "Display")),
}


def get_atomic_asset_spec(lab_id: str, instrument_id: str) -> AtomicAssetSpec:
    return ATOMIC_STATION_ASSETS[(lab_id, instrument_id)]


def build_atomic_lab_manifest(lab_id: str) -> dict[str, Any]:
    scene = get_shared_scene(lab_id)
    stations_out = []
    for st in scene.stations:
        spec = get_atomic_asset_spec(lab_id, st.instrument_id)
        d = st.to_dict()
        d["atomic_asset"] = spec.to_dict()
        stations_out.append(d)
    return {
        "schema": "benchtop-atomic-shared-lab-v1",
        "lab_id": scene.lab_id,
        "title": scene.title,
        "bench_size_m": [scene.bench_width_m, scene.bench_depth_m],
        "overview_camera": {
            "position_m": list(scene.overview_camera_pos_m),
            "target_m": list(scene.overview_camera_target_m),
        },
        "station_count": len(stations_out),
        "stations": stations_out,
    }


def validate_atomic_coverage() -> list[str]:
    issues: list[str] = []
    for lab_id, scene in SHARED_LAB_SCENES.items():
        for st in scene.stations:
            if (lab_id, st.instrument_id) not in ATOMIC_STATION_ASSETS:
                issues.append(f"missing atomic asset spec: {(lab_id, st.instrument_id)}")
    return issues
