"""Offline dispatch checks, no model, rendering, candidate or numerical benchmark."""
from __future__ import annotations

import json

from phybench_v2.labs import open_task_lab
from phybench_v2.labs.station_links import PRIMARY
from phybench_v2.labs.tool_naming import dealias_tool_name
from phybench_v2.registry import load_formal_50_ids
from phybench_v2.core.public_precision import require_private_precision

# A physical operation per registered task, independent of the old J probe set.
PROBES = {
    "ammeter_calibration_fault": ("measure", dict(range_name="low", current_a=0.05)),
    "battery_polarization_diagnosis": ("measure_pulse", dict(current_a=0.5, time_s=1)),
    "circuit": ("close_switch", {}),
    "electrochemical_impedance_identification": ("connect_standard", {}),
    "hall_transport_identification": ("measure", dict(field_t=1, current_ma=0.5)),
    "hysteresis_memory_identification": ("hold_field", dict(duration_s=1.0)),
    "opamp_distortion_diagnosis": ("measure_sweep", dict(frequency_hz=100, amplitude_v=0.2)),
    "rc_circuit_fault": ("wait_and_measure", dict(seconds=1)),
    "resistivity_interface_identification": ("measure", dict(center_m=0, spacing_m=4, current_ma=5)),
    "bell_correlation_identification": ("acquire", dict(alpha_deg=20, beta_deg=30)),
    "double_slit_geometry_identification": ("measure_intensity", dict(wavelength_nm=650, distance_m=1, y_mm=2)),
    "michelson_refractivity_identification": ("measure_fringes", dict(pressure_kpa=40)),
    "photoelectric_effect_identification": ("measure_current", dict(frequency_hz=6.5e14, voltage_v=0)),
    "powder_lattice_identification": ("scan", dict()),
    "refraction": ("measure_ray", dict(incident_angle_deg=30)),
    "spectral_mixture_prep": ("take_sample", dict(source="standard_A")),
    "calorimeter_fault_diagnosis": ("heat_and_wait", dict(power_w=10, seconds=5)),
    # The visual harness checks one operation without requiring an intermediate
    # frame acknowledgement. Temperature reading is covered by task regressions.
    "calorimetry": ("mix", dict()),
    "thermal_conductivity_identification": ("measure_profile", dict(power_w=10)),
    "acid_base_liquid_liquid_extraction": ("assay_contact", dict(ph=5, volume_ml=10)),
    "batch_distillation_prep": ("sample_vapor", dict(x_a=0.5)),
    "buffer_prep": ("prepare_beaker", {}),
    "column_chromatography_prep": ("run_tlc", dict(strength=0.5)),
    "competitive_adsorption_identification": ("run_breakthrough", dict()),
    "conductometric_kinetics": ("measure_standard", dict()),
    "coupled_assay_diagnosis": ("run_assay", dict()),
    "enzyme_fractionation_prep": ("assay_soluble", dict(saturation=0.5)),
    "enzyme_inhibition_identification": ("measure_absorbance", dict(substrate_mm=1)),
    "fruit_amino_acid_diagnosis": ("measure_peak", dict()),
    "isopentyl_acetate_prep": ("sample_gc", dict()),
    "isotope_flux_identification": ("inject", dict()),
    "nmr_mixture_identification": ("acquire", dict()),
    "ph_meter_fault": ("measure_ph", dict(solution=7)),
    "protein_working_solution_prep": ("measure_bradford", dict(concentration=0.5)),
    "recrystallization_prep": ("measure_solubility", dict()),
    "restriction_map_identification": ("run_digest", dict()),
    "solid_state_spinel_preparation": ("calcine_and_measure", dict()),
    "titration": ("measure_ph", dict(titrant_ml=5)),
    "gas_seal_diagnosis": ("measure_pressure", dict()),
    "membrane_transport_identification": ("collect_permeate", dict(pressure_bar=1)),
    "reactor_mixing_diagnosis": ("run_stage", dict()),
    "venturi_meter_fault_diagnosis": ("measure_pressure", dict(flow_l_min=3)),
    "cantilever_elasticity_identification": ("measure_deflection", dict(load_n=1, length_mm=180)),
    "collision_1d": ("run_collision", dict(mass_a_kg=0.3, mass_b_kg=0.4, velocity_a=1, velocity_b=0)),
    "coupled_mode_identification": ("measure_response", dict(frequency_hz=1.2)),
    "damped_oscillator_identification": ("measure_driven", dict(frequency_hz=3, drive_mm=0.2)),
    "friction": ("run_incline", dict(angle_deg=20)),
    "gravity": ("release_drop", dict(height_m=2)),
    "string_resonance_identification": ("measure_mode", dict()),
    "viscoelastic_recovery_identification": ("creep_step", dict(stress_mpa=0.1, seconds=10)),
}


def require(ok, issue):
    if not ok:
        raise ValueError(issue)


def probe(task, level):
    action, params = PROBES[task]
    with open_task_lab(task, difficulty=level) as session, open_task_lab(
        task, difficulty=level, visual_only=True
    ) as visual:
        op = next((public for public, raw in session.aliases.items() if raw == action), dealias_tool_name(action))
        prerequisites = []
        for ep in (session, visual):
            require(set(ep.full_lab_tool_catalog()["tools"]) == set(ep.public_setup()["tools"]), "catalog")
            help_result = ep.dispatch("lab_op_help")
            require(help_result["success"], f"{task}.help")
            require_private_precision([help_result, ep.public_setup(), ep.full_lab_tool_catalog()])
            if ep.visual_only:
                require(not help_result["result"].get("numeric_readings_available"), "visual help")
            result = ep.dispatch("lab_op_calculate", kwargs={"program": {"outputs": {"v": "1+2"}}})
            require(result["success"] and result["result"]["outputs"]["v"] == 3, "calculate")
            for payload in ({}, {"observation_review": {"status": "questioned", "readings": []}}):
                require(not ep.dispatch("submit", args=[payload])["success"], "review")
                require(not ep.kernel.submitted, "premature freeze")
            station = ep.ports[op]
            before = ep.kernel.state_digest()
            req = dict(station="unknown", operation=op, parameters=params)
            require(not ep.dispatch("lab_station_use", kwargs=req)["success"], "unknown station")
            require(before == ep.kernel.state_digest(), "partial write")
            for prerequisite, parameters in prerequisites:
                require(ep.dispatch(prerequisite, kwargs=parameters)["success"], f"{task}.{prerequisite}")
            req["station"] = station
            response = ep.dispatch("lab_station_use", kwargs=req)
            require(response["success"], f"{task}.{action}: {response}")
            require(ep.kernel.tool_step == 6 + len(prerequisites) and ep.kernel.verify_event_chain(), "budget or event chain")
            require(ep.active_station == station, "station")
        require(session.ports == visual.ports, "route mismatch")
        require(set(response["result"]) == {"capture"} and visual.pending, "visual receipt")
        require(not visual.tracker.delivered_reading_ids, "delivery before acknowledgement")
        require(session.kernel.acquisition_index == visual.kernel.acquisition_index, "acquisition count")
        require(session.kernel.clock_s == visual.kernel.clock_s, "clock")
        # A syntactically complete review alone can never solve the task.
        receipt = session.dispatch("submit", kwargs={"observation_review": {"status": "consistent", "readings": []}})
        require(not receipt["success"] and not session.kernel.submitted, "review-only result")
        return {"station": station, "action": op, "acquisitions": session.kernel.acquisition_index,
                "review_only": "invalid"}


def report():
    tasks = load_formal_50_ids()
    require(len(tasks) == 50 and set(tasks) == set(PROBES) == set(PRIMARY), "formal selection mismatch")
    rows = {}
    for task in tasks:
        rows[task] = {}
        for level in ("L1", "L2", "L3", "L4"):
            try:
                rows[task][level] = probe(task, level)
            except Exception as exc:
                rows[task][level] = {"error": str(exc), "type": type(exc).__name__}
    return rows


if __name__ == "__main__":
    rows = report()
    print(json.dumps(rows, indent=2))
    raise SystemExit(int(any("error" in row for task in rows.values() for row in task.values())))
