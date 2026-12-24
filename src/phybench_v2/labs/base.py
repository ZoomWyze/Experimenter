"""Shared lab base classes hosting all 50 formal tasks under phybench_v2."""

from __future__ import annotations

import copy
import tempfile
from pathlib import Path
from typing import Any
from uuid import uuid4

from phybench_v2.core.observation import DeliveryTracker
from phybench_v2.core.state import LabKernel
from phybench_v2.core.streams import ExperimentStreams
from phybench_v2.labs.instruments import (
    DCBenchSupply,
    FiniteSlotCounter,
    MaterialPoolTool,
    MeterDisplay,
    SpectralDetector,
)
from phybench_v2.materials.transactions import MaterialLedger
from phybench_v2.registry import (
    G01_HUMAN_SIGNED_TASKS,
    MATERIAL_LEDGER_TASKS,
    SC_AUDIT_PENDING_TASKS,
    SHARED_LAB_TASKS,
    task_implementation_allowed,
)

# Privileged host/oracle names that may never be called through dispatch().
_FORBIDDEN_TOOL_NAMES: frozenset[str] = frozenset({
    "truth",
    "physics_truth",
    "true_pair",
    "true_ph_of_beaker",
    "evaluate_submission",
    "submit_and_grade",
    "voltage",
    "refractive_index",
    "source_gain",
    "is_healthy_terminal",
    "evaluation_truth",
    "reference_readings",
    "private_measurement_targets",
    "_model",
    "__init__",
    "__dict__",
    "__class__",
})

_READ_ONLY_TASK_TOOLS: frozenset[str] = frozenset({
    "help",
    "read_instruments",
    "observe",
    "public_setup",
    "state_hypothesis",
})


def _load_native_prototype(task_id: str, *, seed: int, difficulty: str, episode_id: str) -> Any:
    if task_id == "circuit":
        from phybench_v2.tasks.circuit import CircuitV2Lab

        return CircuitV2Lab(seed=seed, difficulty=difficulty, episode_id=episode_id)
    if task_id == "buffer_prep":
        from phybench_v2.tasks.buffer_prep import BufferPrepV2Lab

        return BufferPrepV2Lab(seed=seed, difficulty=difficulty, episode_id=episode_id)
    if task_id == "rc_circuit_fault":
        from phybench_v2.tasks.rc_circuit_fault import RCCircuitFaultV2Lab

        return RCCircuitFaultV2Lab(seed=seed, difficulty=difficulty, episode_id=episode_id)
    if task_id == "hysteresis_memory_identification":
        from phybench_v2.tasks.hysteresis_memory_identification import HysteresisV2Lab

        return HysteresisV2Lab(seed=seed, difficulty=difficulty, episode_id=episode_id)
    if task_id == "electrochemical_impedance_identification":
        from phybench_v2.tasks.electrochemical_impedance_identification import ElectrochemicalImpedanceV2Lab

        return ElectrochemicalImpedanceV2Lab(seed=seed, difficulty=difficulty, episode_id=episode_id)
    if task_id == "opamp_distortion_diagnosis":
        from phybench_v2.tasks.opamp_distortion_diagnosis import OpampDistortionV2Lab

        return OpampDistortionV2Lab(seed=seed, difficulty=difficulty, episode_id=episode_id)
    if task_id == "battery_polarization_diagnosis":
        from phybench_v2.tasks.battery_polarization_diagnosis import BatteryPolarizationV2Lab

        return BatteryPolarizationV2Lab(seed=seed, difficulty=difficulty, episode_id=episode_id)
    if task_id == "hall_transport_identification":
        from phybench_v2.tasks.hall_transport_identification import HallTransportV2Lab

        return HallTransportV2Lab(seed=seed, difficulty=difficulty, episode_id=episode_id)
    if task_id == "resistivity_interface_identification":
        from phybench_v2.tasks.resistivity_interface_identification import ResistivityInterfaceV2Lab

        return ResistivityInterfaceV2Lab(seed=seed, difficulty=difficulty, episode_id=episode_id)
    if task_id == "bell_correlation_identification":
        from phybench_v2.tasks.bell_correlation_identification import BellCorrelationV2Lab

        return BellCorrelationV2Lab(seed=seed, difficulty=difficulty, episode_id=episode_id)
    if task_id == "double_slit_geometry_identification":
        from phybench_v2.tasks.double_slit_geometry_identification import DoubleSlitGeometryV2Lab

        return DoubleSlitGeometryV2Lab(seed=seed, difficulty=difficulty, episode_id=episode_id)
    if task_id == "photoelectric_effect_identification":
        from phybench_v2.tasks.photoelectric_effect_identification import PhotoelectricEffectV2Lab

        return PhotoelectricEffectV2Lab(seed=seed, difficulty=difficulty, episode_id=episode_id)
    if task_id == "powder_lattice_identification":
        from phybench_v2.tasks.powder_lattice_identification import PowderLatticeV2Lab

        return PowderLatticeV2Lab(seed=seed, difficulty=difficulty, episode_id=episode_id)
    if task_id == "refraction":
        from phybench_v2.tasks.refraction import RefractionV2Lab

        return RefractionV2Lab(seed=seed, difficulty=difficulty, episode_id=episode_id)
    if task_id == "calorimeter_fault_diagnosis":
        from phybench_v2.tasks.calorimeter_fault_diagnosis import CalorimeterFaultV2Lab

        return CalorimeterFaultV2Lab(seed=seed, difficulty=difficulty, episode_id=episode_id)
    if task_id == "calorimetry":
        from phybench_v2.tasks.calorimetry import CalorimetryV2Lab

        return CalorimetryV2Lab(seed=seed, difficulty=difficulty, episode_id=episode_id)
    if task_id == "thermal_conductivity_identification":
        from phybench_v2.tasks.thermal_conductivity_identification import ThermalConductivityV2Lab

        return ThermalConductivityV2Lab(seed=seed, difficulty=difficulty, episode_id=episode_id)
    if task_id == "gas_seal_diagnosis":
        from phybench_v2.tasks.gas_seal_diagnosis import GasSealDiagnosisV2Lab

        return GasSealDiagnosisV2Lab(seed=seed, difficulty=difficulty, episode_id=episode_id)
    if task_id == "membrane_transport_identification":
        from phybench_v2.tasks.membrane_transport_identification import MembraneTransportV2Lab

        return MembraneTransportV2Lab(seed=seed, difficulty=difficulty, episode_id=episode_id)
    if task_id == "reactor_mixing_diagnosis":
        from phybench_v2.tasks.reactor_mixing_diagnosis import ReactorMixingV2Lab

        return ReactorMixingV2Lab(seed=seed, difficulty=difficulty, episode_id=episode_id)
    if task_id == "cantilever_elasticity_identification":
        from phybench_v2.tasks.cantilever_elasticity_identification import CantileverElasticityV2Lab

        return CantileverElasticityV2Lab(seed=seed, difficulty=difficulty, episode_id=episode_id)
    if task_id == "coupled_mode_identification":
        from phybench_v2.tasks.coupled_mode_identification import CoupledModeV2Lab

        return CoupledModeV2Lab(seed=seed, difficulty=difficulty, episode_id=episode_id)
    if task_id == "damped_oscillator_identification":
        from phybench_v2.tasks.damped_oscillator_identification import DampedOscillatorV2Lab

        return DampedOscillatorV2Lab(seed=seed, difficulty=difficulty, episode_id=episode_id)
    if task_id == "friction":
        from phybench_v2.tasks.friction import FrictionV2Lab

        return FrictionV2Lab(seed=seed, difficulty=difficulty, episode_id=episode_id)
    if task_id == "string_resonance_identification":
        from phybench_v2.tasks.string_resonance_identification import StringResonanceV2Lab

        return StringResonanceV2Lab(seed=seed, difficulty=difficulty, episode_id=episode_id)
    if task_id == "viscoelastic_recovery_identification":
        from phybench_v2.tasks.viscoelastic_recovery_identification import ViscoelasticRecoveryV2Lab

        return ViscoelasticRecoveryV2Lab(seed=seed, difficulty=difficulty, episode_id=episode_id)
    if task_id == "acid_base_liquid_liquid_extraction":
        from phybench_v2.tasks.acid_base_liquid_liquid_extraction import AcidBaseExtractionV2Lab

        return AcidBaseExtractionV2Lab(seed=seed, difficulty=difficulty, episode_id=episode_id)
    if task_id == "batch_distillation_prep":
        from phybench_v2.tasks.batch_distillation_prep import BatchDistillationV2Lab

        return BatchDistillationV2Lab(seed=seed, difficulty=difficulty, episode_id=episode_id)
    if task_id == "competitive_adsorption_identification":
        from phybench_v2.tasks.competitive_adsorption_identification import CompetitiveAdsorptionV2Lab

        return CompetitiveAdsorptionV2Lab(seed=seed, difficulty=difficulty, episode_id=episode_id)
    if task_id == "conductometric_kinetics":
        from phybench_v2.tasks.conductometric_kinetics import ConductometricKineticsV2Lab

        return ConductometricKineticsV2Lab(seed=seed, difficulty=difficulty, episode_id=episode_id)
    if task_id == "coupled_assay_diagnosis":
        from phybench_v2.tasks.coupled_assay_diagnosis import CoupledAssayV2Lab

        return CoupledAssayV2Lab(seed=seed, difficulty=difficulty, episode_id=episode_id)
    if task_id == "enzyme_fractionation_prep":
        from phybench_v2.tasks.enzyme_fractionation_prep import EnzymeFractionationV2Lab

        return EnzymeFractionationV2Lab(seed=seed, difficulty=difficulty, episode_id=episode_id)
    if task_id == "enzyme_inhibition_identification":
        from phybench_v2.tasks.enzyme_inhibition_identification import EnzymeInhibitionV2Lab

        return EnzymeInhibitionV2Lab(seed=seed, difficulty=difficulty, episode_id=episode_id)
    if task_id == "fruit_amino_acid_diagnosis":
        from phybench_v2.tasks.fruit_amino_acid_diagnosis import FruitAminoAcidV2Lab

        return FruitAminoAcidV2Lab(seed=seed, difficulty=difficulty, episode_id=episode_id)
    if task_id == "isopentyl_acetate_prep":
        from phybench_v2.tasks.isopentyl_acetate_prep import IsopentylAcetateV2Lab

        return IsopentylAcetateV2Lab(seed=seed, difficulty=difficulty, episode_id=episode_id)
    if task_id == "isotope_flux_identification":
        from phybench_v2.tasks.isotope_flux_identification import IsotopeFluxV2Lab

        return IsotopeFluxV2Lab(seed=seed, difficulty=difficulty, episode_id=episode_id)
    if task_id == "nmr_mixture_identification":
        from phybench_v2.tasks.nmr_mixture_identification import NmrMixtureV2Lab

        return NmrMixtureV2Lab(seed=seed, difficulty=difficulty, episode_id=episode_id)
    if task_id == "protein_working_solution_prep":
        from phybench_v2.tasks.protein_working_solution_prep import ProteinWorkingSolutionV2Lab

        return ProteinWorkingSolutionV2Lab(seed=seed, difficulty=difficulty, episode_id=episode_id)
    if task_id == "recrystallization_prep":
        from phybench_v2.tasks.recrystallization_prep import RecrystallizationV2Lab

        return RecrystallizationV2Lab(seed=seed, difficulty=difficulty, episode_id=episode_id)
    if task_id == "restriction_map_identification":
        from phybench_v2.tasks.restriction_map_identification import RestrictionMapV2Lab

        return RestrictionMapV2Lab(seed=seed, difficulty=difficulty, episode_id=episode_id)
    if task_id == "solid_state_spinel_preparation":
        from phybench_v2.tasks.solid_state_spinel_preparation import SolidStateSpinelV2Lab

        return SolidStateSpinelV2Lab(seed=seed, difficulty=difficulty, episode_id=episode_id)
    if task_id == "titration":
        from phybench_v2.tasks.titration import TitrationV2Lab

        return TitrationV2Lab(seed=seed, difficulty=difficulty, episode_id=episode_id)
    raise KeyError(f"no native phybench_v2 prototype for {task_id!r}")


def _discover_task_tools(underlying: Any) -> tuple[str, ...]:
    names = {"submit"} if callable(getattr(underlying, "submit_and_grade", None)) else set()
    for attr in dir(type(underlying)):
        if attr.startswith("_") or attr in _FORBIDDEN_TOOL_NAMES:
            continue
        if callable(getattr(underlying, attr, None)):
            names.add(attr)
    return tuple(sorted(names))


class SharedLabEpisode:
    """Unified shared-lab episode facade with reusable instruments and dispatch()."""

    def __init__(
        self,
        *,
        lab_id: str,
        task_id: str,
        seed: int,
        difficulty: str,
        episode_id: str,
        underlying: Any,
        visual_only: bool,
        temp_dir: tempfile.TemporaryDirectory[str] | None = None,
    ) -> None:
        self.lab_id = str(lab_id)
        self.task_id = str(task_id)
        self.seed = int(seed)
        self.difficulty = str(difficulty).upper()
        self.episode_id = str(episode_id)
        self.underlying = underlying
        self.native_v2 = True
        self.visual_only = bool(visual_only)
        self.sc_audit_pending = self.task_id in SC_AUDIT_PENDING_TASKS
        self.g01_human_signed = self.task_id in G01_HUMAN_SIGNED_TASKS
        self.uses_material_ledger = self.task_id in MATERIAL_LEDGER_TASKS
        self._temp_dir = temp_dir
        self.dispatch_history: list[dict[str, Any]] = []
        self.host_grade: dict[str, Any] | None = None

        self.kernel: LabKernel = underlying.kernel
        self.streams: ExperimentStreams = underlying.streams
        self.tracker: DeliveryTracker = underlying.tracker
        self.ledger: MaterialLedger | None = getattr(underlying, "ledger", None)

        # Wire the five reusable shared-lab instrument components.
        self.meter = MeterDisplay(episode_id=self.episode_id, tracker=self.tracker)
        self.dc_bench: DCBenchSupply | None = DCBenchSupply() if self.lab_id == "lab1_electrical" else None
        self.material_pool: MaterialPoolTool | None = (
            MaterialPoolTool(self.ledger) if self.ledger is not None else None
        )
        self.slot_counter: FiniteSlotCounter | None = (
            FiniteSlotCounter(name=f"{self.lab_id}_slots", capacity=24)
            if self.lab_id in ("lab4_chemistry", "lab5_fluid", "lab6_mechanics")
            else None
        )
        self.spectral_detector: SpectralDetector | None = (
            SpectralDetector(meter=self.meter)
            if self.lab_id in ("lab2_optics", "lab4_chemistry")
            else None
        )
        self._task_tools: tuple[str, ...] = _discover_task_tools(self.underlying)

    def lab_tools(self) -> tuple[str, ...]:
        """Return reusable shared-lab tool names exposed alongside task tools."""
        tools = [
            "lab_kernel_status",
            "lab_meter_replay",
            "lab_meter_events",
            "lab_camera_inspect_station",
            "lab_camera_inspect_view",
        ]
        if self.dc_bench is not None:
            tools.extend([
                "lab_dc_status",
                "lab_dc_set_source",
                "lab_dc_set_load",
                "lab_dc_close_switch",
                "lab_dc_open_switch",
                "lab_dc_service",
            ])
        if self.material_pool is not None:
            tools.extend(["lab_material_balance", "lab_material_create_stock", "lab_material_transfer"])
        if self.slot_counter is not None:
            tools.extend(["lab_slot_status", "lab_slot_consume"])
        if self.spectral_detector is not None:
            tools.extend(["lab_spectral_blank", "lab_spectral_measure"])
        return tuple(tools)

    def available_tools(self) -> dict[str, list[str]]:
        return {
            "task_tools": list(self._task_tools),
            "lab_tools": list(self.lab_tools()),
        }

    def full_lab_tool_catalog(self, *, include_legacy_names: bool = False) -> dict[str, Any]:
        """Return the complete shared-lab station & tool catalog (no task pre-filtering).

        Exposes only task-agnostic physical/functional tool names by default so
        a model cannot shortcut by matching a task ID or legacy task-flavored
        alias. Includes alternative and non-essential instruments physically
        present on the shared bench. Never exposes privileged oracle names or
        private evaluator precision.
        """
        from phybench_v2.labs.shared_scene import get_shared_scene
        from phybench_v2.labs.tool_naming import dealias_tool_name

        scene = get_shared_scene(self.lab_id)
        station_tools = sorted(
            {t for st in scene.stations for t in st.shared_tools} | set(self.lab_tools())
        )
        functional_task_tools = sorted({dealias_tool_name(t) for t in self._task_tools})
        all_functional = sorted(set(station_tools) | set(functional_task_tools))
        out: dict[str, Any] = {
            "lab_id": self.lab_id,
            "scene_title": scene.title,
            "overview_camera": {
                "position_m": list(scene.overview_camera_pos_m),
                "target_m": list(scene.overview_camera_target_m),
            },
            "stations": [st.to_dict() for st in scene.stations],
            "all_lab_tools": station_tools,
            "tools": all_functional,
            "task_agnostic": True,
        }
        if include_legacy_names:
            out["legacy_task_tools"] = list(self._task_tools)
        return out

    def _dispatch_shared_tool(
        self,
        tool_name: str,
        kwargs: dict[str, Any],
    ) -> dict[str, Any]:
        if tool_name == "lab_kernel_status":
            return {
                "success": True,
                "lab_id": self.lab_id,
                "task_id": self.task_id,
                "tool_step": self.kernel.tool_step,
                "acquisition_index": self.kernel.acquisition_index,
                "max_requests": self.kernel.max_requests,
                "sc_audit_pending": self.sc_audit_pending,
                "g01_human_signed": self.g01_human_signed,
            }
        if tool_name == "lab_meter_events":
            return {"success": True, "event_ids": self.meter.event_ids()}
        if tool_name == "lab_meter_replay":
            return {"success": True, **self.meter.replay(str(kwargs["event_id"]))}
        if tool_name == "lab_camera_inspect_station":
            from phybench_v2.labs.camera import inspect_station

            pose = inspect_station(
                self.lab_id,
                str(kwargs["station"]),
                azimuth_deg=float(kwargs.get("azimuth_deg", 0.0)),
                elevation_deg=float(kwargs.get("elevation_deg", 20.0)),
                distance_scale=float(kwargs.get("distance_scale", 1.0)),
                focal_length_mm=float(kwargs.get("focal_length_mm", 28.0)),
            )
            return {"success": True, **pose.to_dict()}
        if tool_name == "lab_camera_inspect_view":
            from phybench_v2.labs.camera import inspect_view

            pose = inspect_view(
                self.lab_id,
                kwargs["target"],
                azimuth_deg=float(kwargs.get("azimuth_deg", 0.0)),
                elevation_deg=float(kwargs.get("elevation_deg", 25.0)),
                distance_m=float(kwargs.get("distance_m", 1.2)),
                focal_length_mm=float(kwargs.get("focal_length_mm", 24.0)),
            )
            return {"success": True, **pose.to_dict()}

        if self.dc_bench is not None:
            if tool_name == "lab_dc_status":
                return {"success": True, **self.dc_bench.status()}
            if tool_name == "lab_dc_set_source":
                return {"success": True, **self.dc_bench.set_source(kwargs["volts"])}
            if tool_name == "lab_dc_set_load":
                return {"success": True, **self.dc_bench.set_load(kwargs["ohm"])}
            if tool_name == "lab_dc_close_switch":
                return {"success": True, **self.dc_bench.close_switch()}
            if tool_name == "lab_dc_open_switch":
                return {"success": True, **self.dc_bench.open_switch()}
            if tool_name == "lab_dc_service":
                return {"success": True, **self.dc_bench.service_interlock()}

        if self.material_pool is not None:
            if tool_name == "lab_material_balance":
                return {"success": True, **self.material_pool.balance_summary()}
            if tool_name == "lab_material_create_stock":
                return {"success": True, **self.material_pool.create_stock(**kwargs)}
            if tool_name == "lab_material_transfer":
                return {"success": True, **self.material_pool.transfer(**kwargs)}

        if self.slot_counter is not None:
            if tool_name == "lab_slot_status":
                return {"success": True, **self.slot_counter.status()}
            if tool_name == "lab_slot_consume":
                return {"success": True, **self.slot_counter.consume(kwargs.get("count", 1))}

        if self.spectral_detector is not None:
            if tool_name == "lab_spectral_blank":
                return {"success": True, **self.spectral_detector.calibrate_blank(kwargs["raw_blank_value"])}
            if tool_name == "lab_spectral_measure":
                return {
                    "success": True,
                    **self.spectral_detector.measure(
                        raw_value=kwargs["raw_value"],
                        quantity=str(kwargs.get("quantity", "absorbance")),
                        offset=float(kwargs.get("offset", 0.0)),
                        acquisition_index=int(self.kernel.acquisition_index),
                    ),
                }

        raise KeyError(f"tool {tool_name!r} is not available in shared lab {self.lab_id!r}")

    def dispatch(
        self,
        tool_name: str,
        args: list[Any] | tuple[Any, ...] | None = None,
        kwargs: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Unified public dispatcher across shared-lab tools and task operations.

        Never exposes privileged oracle methods (`truth`, `_model`, etc.) and
        tracks every call cleanly without corrupting state on failure.
        """
        name = str(tool_name)
        call_args = list(args or ())
        call_kwargs = dict(kwargs or {})

        if name in _FORBIDDEN_TOOL_NAMES or name.startswith("_"):
            record = {"tool": name, "scope": "forbidden", "success": False, "error": "privileged tool denied"}
            self.dispatch_history.append(record)
            return copy.deepcopy(record)

        if name in self.lab_tools():
            try:
                out = self._dispatch_shared_tool(name, call_kwargs)
                self.dispatch_history.append({"tool": name, "scope": "shared_lab", "success": True})
                return out
            except Exception as exc:
                err = {"success": False, "tool": name, "error": str(exc)}
                self.dispatch_history.append({"tool": name, "scope": "shared_lab", "success": False, "error": str(exc)})
                return err

        from phybench_v2.labs.tool_naming import resolve_tool_name

        resolved_name = resolve_tool_name(name, self._task_tools)
        if resolved_name in _FORBIDDEN_TOOL_NAMES or resolved_name.startswith("_"):
            record = {"tool": name, "scope": "forbidden", "success": False, "error": "privileged tool denied"}
            self.dispatch_history.append(record)
            return copy.deepcopy(record)

        if resolved_name not in self._task_tools:
            err = {"success": False, "tool": name, "error": f"unknown tool: {name}"}
            self.dispatch_history.append({"tool": name, "scope": "unknown", "success": False, "error": err["error"]})
            return err
        name = resolved_name

        if name == "submit" and hasattr(self.underlying, "submit_and_grade"):
            # Prototype graders combine validation and grading. Only acknowledge
            # a newly frozen submission. Keep the outcome off the public path.
            if len(call_args) == 1 and not call_kwargs:
                payload = call_args[0]
            elif not call_args and set(call_kwargs) == {"payload"}:
                payload = call_kwargs["payload"]
            else:
                payload = None
            ok = False
            if not self.kernel.submitted and type(payload) is dict:
                grade = self.underlying.submit_and_grade(payload)
                if grade.get("valid") is True and self.kernel.submitted:
                    self.host_grade = grade
                    ok = True
            self.dispatch_history.append({"tool": name, "scope": "task", "success": ok})
            if ok:
                return {"success": True, "result": {"submitted": True}}
            return {"success": False, "error": "tool request failed"}
        fn = getattr(self.underlying, name, None)
        if not callable(fn):
            err = {"success": False, "tool": name, "error": f"tool not callable: {name}"}
            self.dispatch_history.append({"tool": name, "scope": "task", "success": False, "error": err["error"]})
            return err

        try:
            result = fn(*call_args, **call_kwargs)
            self.dispatch_history.append({
                "tool": name,
                "scope": "task_read_only" if name in _READ_ONLY_TASK_TOOLS else "task",
                "success": True,
            })
            if isinstance(result, dict):
                return result
            return {"success": True, "result": result}
        except Exception as exc:
            err = {"success": False, "tool": name, "error": str(exc)}
            self.dispatch_history.append({"tool": name, "scope": "task", "success": False, "error": str(exc)})
            return err

    def public_setup(self) -> dict[str, Any]:
        """Return public lab/task metadata without private evaluator precision."""
        base_setup: dict[str, Any] = {}
        setup_fn = getattr(self.underlying, "public_setup", None)
        if callable(setup_fn):
            raw = setup_fn()
            if isinstance(raw, dict):
                base_setup = dict(raw)
        return {
            **base_setup,
            "lab_id": self.lab_id,
            "task_id": self.task_id,
            "difficulty": self.difficulty,
            "native_v2": self.native_v2,
            "uses_material_ledger": self.uses_material_ledger,
            "sc_audit_pending": self.sc_audit_pending,
            "g01_human_signed": self.g01_human_signed,
            "shared_tools": list(self.lab_tools()),
            "task_tools": list(self._task_tools),
        }

    def close(self) -> None:
        if self._temp_dir is not None:
            self._temp_dir.cleanup()
            self._temp_dir = None

    def __enter__(self) -> SharedLabEpisode:
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()


class SharedLabStation:
    """Base class for one of the six BenchTop shared laboratories."""

    lab_id: str = ""
    title: str = ""
    uses_material_ledger: bool = False
    shared_instruments: tuple[str, ...] = ()

    @classmethod
    def task_ids(cls) -> tuple[str, ...]:
        return SHARED_LAB_TASKS[cls.lab_id]

    @classmethod
    def open_task(
        cls,
        task_id: str,
        *,
        seed: int = 0,
        difficulty: str = "L1",
        episode_id: str | None = None,
        output_dir: Path | str | None = None,
        visual_only: bool = False,
        prefer_native: bool = True,
        profile: str = "p0",
        enforce_sc_block: bool | None = None,
    ) -> SharedLabEpisode:
        if task_id not in cls.task_ids():
            raise KeyError(f"task {task_id!r} does not belong to shared lab {cls.lab_id!r}")
        if not task_implementation_allowed(task_id, enforce_sc_block=enforce_sc_block):
            raise PermissionError(
                f"task {task_id!r} is blocked pending G01 scientific mechanism review"
            )
        eid = episode_id or uuid4().hex
        diff = str(difficulty).upper()
        if profile not in ("prototype", "p0"):
            raise ValueError("unknown laboratory profile")
        from .p0 import REBUILT, create

        # The old preference can no longer bypass V2 accounting and review.
        # Only explicit, numerical historical controls retain prototype models.
        if profile == "p0" or visual_only or task_id in REBUILT or not prefer_native:
            return create(cls.lab_id, task_id, int(seed), diff, eid, visual_only, output_dir)
        underlying = _load_native_prototype(task_id, seed=seed, difficulty=diff, episode_id=eid)
        return SharedLabEpisode(
            lab_id=cls.lab_id,
            task_id=task_id,
            seed=seed,
            difficulty=diff,
            episode_id=eid,
            underlying=underlying,
            visual_only=False,
        )
