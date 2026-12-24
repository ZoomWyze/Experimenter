"""Shared 3D bench scene layouts for all six BenchTop laboratories.

Each layout places a full suite of reusable instruments on one shared bench
so a model must visually inspect, choose, wire, and cross-check tools rather
than seeing only the minimal apparatus for a single isolated task.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class StationPlacement:
    """One physical instrument station on a shared laboratory bench."""

    instrument_id: str
    label: str
    x_m: float
    y_m: float
    width_m: float
    depth_m: float
    height_m: float
    camera_view: str
    category: str
    description: str
    shared_tools: tuple[str, ...] = ()

    def bounds_xy(self) -> tuple[float, float, float, float]:
        hx, hy = 0.5 * self.width_m, 0.5 * self.depth_m
        return (self.x_m - hx, self.x_m + hx, self.y_m - hy, self.y_m + hy)

    def to_dict(self) -> dict[str, Any]:
        return {
            "instrument_id": self.instrument_id,
            "label": self.label,
            "position_m": [self.x_m, self.y_m, 0.5 * self.height_m],
            "size_m": [self.width_m, self.depth_m, self.height_m],
            "camera_view": self.camera_view,
            "category": self.category,
            "description": self.description,
            "shared_tools": list(self.shared_tools),
        }


@dataclass(frozen=True)
class SharedLabSceneLayout:
    """Complete physical bench layout for one shared laboratory."""

    lab_id: str
    title: str
    bench_width_m: float
    bench_depth_m: float
    overview_camera_pos_m: tuple[float, float, float]
    overview_camera_target_m: tuple[float, float, float]
    stations: tuple[StationPlacement, ...]

    def validate_geometry(self, *, margin_m: float = 0.02) -> list[str]:
        issues: list[str] = []
        hw, hd = 0.5 * self.bench_width_m, 0.5 * self.bench_depth_m
        seen_ids: set[str] = set()
        for st in self.stations:
            if st.instrument_id in seen_ids:
                issues.append(f"duplicate instrument_id: {st.instrument_id}")
            seen_ids.add(st.instrument_id)
            x0, x1, y0, y1 = st.bounds_xy()
            if x0 < -hw + margin_m or x1 > hw - margin_m or y0 < -hd + margin_m or y1 > hd - margin_m:
                issues.append(f"{st.instrument_id} exceeds bench footprint")
        for i in range(len(self.stations)):
            ax0, ax1, ay0, ay1 = self.stations[i].bounds_xy()
            for j in range(i + 1, len(self.stations)):
                bx0, bx1, by0, by1 = self.stations[j].bounds_xy()
                overlap_x = min(ax1, bx1) - max(ax0, bx0)
                overlap_y = min(ay1, by1) - max(ay0, by0)
                if overlap_x > 1e-6 and overlap_y > 1e-6:
                    issues.append(f"overlap: {self.stations[i].instrument_id} <-> {self.stations[j].instrument_id}")
        return issues

    def to_scene_manifest(self) -> dict[str, Any]:
        return {
            "schema": "benchtop-shared-lab-scene-v1",
            "lab_id": self.lab_id,
            "title": self.title,
            "bench_size_m": [self.bench_width_m, self.bench_depth_m],
            "overview_camera": {
                "position_m": list(self.overview_camera_pos_m),
                "target_m": list(self.overview_camera_target_m),
            },
            "station_count": len(self.stations),
            "stations": [s.to_dict() for s in self.stations],
        }


SHARED_LAB_SCENES: dict[str, SharedLabSceneLayout] = {
    "lab1_electrical": SharedLabSceneLayout(
        lab_id="lab1_electrical",
        title="Electrical & Transport Shared Laboratory Bench",
        bench_width_m=3.6,
        bench_depth_m=1.4,
        overview_camera_pos_m=(0.0, -2.6, 1.7),
        overview_camera_target_m=(0.0, 0.0, 0.2),
        stations=(
            StationPlacement("dc_supply", "Programmable DC Supply", -1.40, 0.35, 0.42, 0.30, 0.24, "dc_supply_view", "source", "0-12 V regulated DC supply", ("lab_dc_set_source", "lab_dc_status")),
            StationPlacement("knife_switch", "Knife Switch & Interlock", -1.40, -0.25, 0.30, 0.22, 0.12, "switch_view", "control", "De-energized service switch", ("lab_dc_open_switch", "lab_dc_close_switch", "lab_dc_service")),
            StationPlacement("rheostat_box", "Rheostat & Decade Load Box", -0.82, 0.35, 0.50, 0.36, 0.22, "rheostat_view", "load", "Variable load 2-20 ohm", ("lab_dc_set_load",)),
            StationPlacement("std_resistors", "Precision Standard Resistors", -0.82, -0.25, 0.38, 0.22, 0.14, "std_res_view", "reference", "10 ohm and 100 ohm standards", ()),
            StationPlacement("analog_voltmeter", "Analog Voltmeter (0-3 V)", -0.25, 0.35, 0.32, 0.26, 0.26, "voltmeter_view", "meter", "High-Z panel voltmeter", ("lab_meter_events", "lab_meter_replay")),
            StationPlacement("analog_ammeter", "Dual-Range Ammeter", -0.25, -0.25, 0.32, 0.26, 0.26, "ammeter_view", "meter", "Moving-coil 0.1/0.3 A meter", ("lab_meter_events", "lab_meter_replay")),
            StationPlacement("millivoltmeter", "Dual-Channel Millivoltmeter", 0.28, 0.35, 0.36, 0.26, 0.22, "mv_meter_view", "meter", "Longitudinal & Hall mV readout", ("lab_meter_events",)),
            StationPlacement("oscilloscope", "Oscilloscope / Distortion Unit", 0.28, -0.25, 0.44, 0.28, 0.28, "scope_view", "analyzer", "Transient, phase & THD scope", ()),
            StationPlacement("fra_eis", "Impedance / FRA Analyzer", 0.85, 0.35, 0.44, 0.30, 0.24, "eis_view", "analyzer", "0.01-10000 Hz impedance bridge", ()),
            StationPlacement("electronic_load", "Electronic Load & Spare Cells", 0.85, -0.25, 0.42, 0.28, 0.22, "battery_view", "load", "Pulse load + replaceable cell rack", ()),
            StationPlacement("electromagnet", "Electromagnet & Hall Stage", 1.42, 0.35, 0.42, 0.32, 0.34, "hall_view", "apparatus", "+/-2 T bipolar Hall magnet", ()),
            StationPlacement("probe_array", "4-Probe Resistivity Array", 1.42, -0.25, 0.42, 0.28, 0.16, "resistivity_view", "apparatus", "Linear multi-probe electrode rail", ()),
        ),
    ),
    "lab2_optics": SharedLabSceneLayout(
        lab_id="lab2_optics",
        title="Optics, Diffraction & Spectroscopy Shared Bench",
        bench_width_m=3.2,
        bench_depth_m=1.3,
        overview_camera_pos_m=(0.0, -2.4, 1.6),
        overview_camera_target_m=(0.0, 0.0, 0.2),
        stations=(
            StationPlacement("light_source", "Multi-Wavelength Source", -1.25, 0.30, 0.38, 0.26, 0.22, "source_view", "source", "450/532/632.8/650 nm bench source", ()),
            StationPlacement("double_slit", "Double-Slit Optical Rail", -0.60, 0.30, 0.62, 0.24, 0.18, "slit_view", "apparatus", "Adjustable slit + screen rail", ()),
            StationPlacement("goniometer", "Goniometer & Prism Stage", 0.18, 0.30, 0.46, 0.34, 0.24, "goniometer_view", "apparatus", "Dual-side refraction stage", ()),
            StationPlacement("michelson", "Michelson Interferometer", 0.96, 0.30, 0.56, 0.38, 0.26, "michelson_view", "apparatus", "Gas cell + fringe counter", ()),
            StationPlacement("bell_bench", "Waveplate & Photon Counter", -1.10, -0.28, 0.54, 0.30, 0.22, "bell_view", "detector", "4-channel coincidence counter", ()),
            StationPlacement("photoelectric", "Photoelectric Tube & Microammeter", -0.35, -0.28, 0.46, 0.28, 0.24, "photo_view", "apparatus", "Stopping-potential bench", ()),
            StationPlacement("xrd_scanner", "Powder XRD Diffractometer", 0.38, -0.28, 0.52, 0.34, 0.38, "xrd_view", "analyzer", "Survey & fine 2-theta scan", ()),
            StationPlacement("spectrophotometer", "Spectrophotometer & Cuvette Rack", 1.12, -0.28, 0.48, 0.30, 0.24, "spec_view", "detector", "450/550/650 nm absorbance", ("lab_spectral_blank", "lab_spectral_measure")),
        ),
    ),
    "lab3_thermal": SharedLabSceneLayout(
        lab_id="lab3_thermal",
        title="Thermal & Calorimetry Shared Bench",
        bench_width_m=2.6,
        bench_depth_m=1.2,
        overview_camera_pos_m=(0.0, -2.0, 1.4),
        overview_camera_target_m=(0.0, 0.0, 0.2),
        stations=(
            StationPlacement("water_bath", "Constant-Temp Water Bath", -0.92, 0.22, 0.44, 0.36, 0.28, "bath_view", "reference", "40 C reference bath", ()),
            StationPlacement("calorimeter", "Calorimeter Cup & Solid Rack", -0.32, 0.22, 0.40, 0.32, 0.26, "calorimeter_view", "apparatus", "Insulated vessel + heater", ()),
            StationPlacement("heater_ctrl", "Electric Heater Controller", 0.28, 0.22, 0.36, 0.28, 0.20, "heater_view", "source", "5-60 W power controller", ()),
            StationPlacement("conduction_bar", "Insulated Conduction Bar", 0.88, 0.22, 0.52, 0.24, 0.18, "rod_view", "apparatus", "200 mm rod + 5 thermocouples", ()),
            StationPlacement("thermometer", "Digital Thermometer Hub", 0.0, -0.30, 0.44, 0.26, 0.20, "thermo_view", "meter", "Multi-channel 0.02 C readout", ("lab_meter_events", "lab_meter_replay")),
        ),
    ),
    "lab4_chemistry": SharedLabSceneLayout(
        lab_id="lab4_chemistry",
        title="Chemistry, Materials & Analytical Shared Laboratory",
        bench_width_m=4.0,
        bench_depth_m=1.4,
        overview_camera_pos_m=(0.0, -2.9, 1.9),
        overview_camera_target_m=(0.0, 0.0, 0.2),
        stations=(
            StationPlacement("balance", "Analytical Balance", -1.62, 0.35, 0.36, 0.32, 0.30, "balance_view", "meter", "Mass verification station", ()),
            StationPlacement("ph_station", "pH Meter & 7-Buffer Rack", -1.08, 0.35, 0.42, 0.32, 0.26, "ph_view", "meter", "pH 4-10 standards + probe", ("lab_meter_events", "lab_meter_replay")),
            StationPlacement("burette", "Burette & Titration Stand", -0.50, 0.35, 0.38, 0.30, 0.46, "burette_view", "apparatus", "50 mL graduated burette", ("lab_material_transfer",)),
            StationPlacement("conductivity", "Conductivity Meter & 1.41 Std", 0.05, 0.35, 0.38, 0.30, 0.24, "cond_view", "meter", "Certified 1.41 mS/cm std", ()),
            StationPlacement("stock_rack", "Pipette & Stock Reagent Rack", 0.62, 0.35, 0.48, 0.30, 0.24, "stock_view", "materials", "Conserved stock pool bay", ("lab_material_balance", "lab_material_create_stock", "lab_material_transfer")),
            StationPlacement("funnel", "Separatory Funnel Stand", 1.20, 0.35, 0.36, 0.28, 0.42, "funnel_view", "apparatus", "Liquid-liquid extraction", ()),
            StationPlacement("distillation", "Batch Distillation Still", 1.68, 0.35, 0.40, 0.34, 0.48, "still_view", "apparatus", "Condenser & 8 receivers", ()),
            StationPlacement("chrom_tlc", "Chromatography Column & TLC", -1.48, -0.28, 0.48, 0.32, 0.44, "chrom_view", "apparatus", "Fraction rack + TLC plates", ("lab_slot_status", "lab_slot_consume")),
            StationPlacement("spec_plate", "Spectrophotometer / Plate Reader", -0.82, -0.28, 0.48, 0.32, 0.28, "spec_view", "detector", "Absorbance & enzyme kinetics", ("lab_spectral_blank", "lab_spectral_measure")),
            StationPlacement("hplc_gc_nmr", "HPLC / GC / NMR / MS Bay", -0.10, -0.28, 0.64, 0.34, 0.36, "analytical_view", "analyzer", "Multi-modal analytical hub", ()),
            StationPlacement("furnace_xrd", "Calcination Furnace & XRD/BET", 0.72, -0.28, 0.56, 0.34, 0.40, "furnace_view", "apparatus", "High-T synthesis & characterization", ()),
            StationPlacement("gel_bay", "Gel Electrophoresis Bay", 1.48, -0.28, 0.48, 0.30, 0.22, "gel_view", "analyzer", "DNA restriction lanes + ladder", ()),
        ),
    ),
    "lab5_fluid": SharedLabSceneLayout(
        lab_id="lab5_fluid",
        title="Fluid, Seal & Membrane Transport Shared Bench",
        bench_width_m=3.0,
        bench_depth_m=1.2,
        overview_camera_pos_m=(0.0, -2.2, 1.5),
        overview_camera_target_m=(0.0, 0.0, 0.2),
        stations=(
            StationPlacement("gas_chamber", "Gas Seal Chamber & Gauge", -1.10, 0.15, 0.46, 0.38, 0.34, "seal_view", "apparatus", "Isothermal pressure vessel", ()),
            StationPlacement("venturi", "Venturi Flowmeter & Manometer", -0.45, 0.15, 0.52, 0.34, 0.30, "venturi_view", "apparatus", "Differential-pressure line", ()),
            StationPlacement("membrane_cell", "Membrane Crossflow Cell", 0.25, 0.15, 0.52, 0.38, 0.30, "membrane_view", "apparatus", "14-coupon separation rig", ("lab_slot_status", "lab_slot_consume")),
            StationPlacement("reactor_3cell", "3-Cell Reactor & Tracer Rig", 0.98, 0.15, 0.54, 0.38, 0.34, "reactor_view", "apparatus", "Conservative mixing cells", ()),
            StationPlacement("flow_manifold", "Pump & Valve Manifold", 0.0, -0.35, 0.68, 0.24, 0.18, "manifold_view", "control", "Shared supply & drain bus", ("lab_meter_events", "lab_meter_replay")),
        ),
    ),
    "lab6_mechanics": SharedLabSceneLayout(
        lab_id="lab6_mechanics",
        title="Mechanics, Vibration & Rheology Shared Bench",
        bench_width_m=3.6,
        bench_depth_m=1.3,
        overview_camera_pos_m=(0.0, -2.5, 1.65),
        overview_camera_target_m=(0.0, 0.0, 0.25),
        stations=(
            StationPlacement("drop_frame", "Free-Fall Drop Frame", -1.42, 0.28, 0.38, 0.36, 0.65, "gravity_view", "apparatus", "0.55-2.25 m release + stopwatch", ()),
            StationPlacement("air_track", "Air Track & Photogates", -0.72, 0.28, 0.72, 0.26, 0.22, "collision_view", "apparatus", "Dual-gate 1-D collision rail", ()),
            StationPlacement("cantilever", "Cantilever Beam & Weights", 0.12, 0.28, 0.52, 0.30, 0.26, "beam_view", "apparatus", "Adjustable clamp & dial gauge", ()),
            StationPlacement("shaker_coupled", "Vibration Shaker & Probes", 0.92, 0.28, 0.60, 0.32, 0.28, "shaker_view", "apparatus", "Coupled & damped oscillators", ()),
            StationPlacement("inclined_plane", "Inclined Plane & Sliders", -1.05, -0.28, 0.64, 0.30, 0.30, "friction_view", "apparatus", "Variable angle tribology ramp", ()),
            StationPlacement("string_rig", "Taut String Resonance Rig", -0.10, -0.28, 0.72, 0.28, 0.24, "string_view", "apparatus", "Tension/length modal profiler", ()),
            StationPlacement("rheometer", "Viscoelastic Creep Rheometer", 0.92, -0.28, 0.56, 0.34, 0.32, "creep_view", "apparatus", "5-specimen creep/recovery rig", ("lab_slot_status", "lab_slot_consume")),
        ),
    ),
}


def get_shared_scene(lab_id: str) -> SharedLabSceneLayout:
    return SHARED_LAB_SCENES[lab_id]


def build_lab_scene_manifest(lab_id: str) -> dict[str, Any]:
    return get_shared_scene(lab_id).to_scene_manifest()
