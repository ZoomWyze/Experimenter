"""Current V2 task route and visual delivery boundary."""
from __future__ import annotations

import copy
import inspect
import tempfile
from pathlib import Path
from uuid import uuid4
from types import MethodType

from . import wiring
from .base import SharedLabEpisode
from .tool_naming import dealias_tool_name
from .station_links import connections
from ..materials.transactions import MaterialLedger
from ..tasks import rebuilt as r
from ..tasks.buffer_prep import BufferPrepV2Lab
from ..tasks.circuit import CircuitV2Lab
from ..tasks.rebuilt_products import Column, Spectral
from ..tasks.rc_diagnosis_v2 import RCDiagnosisV2Lab

REBUILT = {
    "ammeter_calibration_fault": r.Ammeter,
    "collision_1d": r.Collision,
    "column_chromatography_prep": Column,
    "gravity": r.Gravity,
    "michelson_refractivity_identification": r.Michelson,
    "ph_meter_fault": r.Electrode,
    "spectral_mixture_prep": Spectral,
    "venturi_meter_fault_diagnosis": r.Venturi,
}


DIRECT = {
    "rc_circuit_fault": RCDiagnosisV2Lab,
    "circuit": CircuitV2Lab,
    "buffer_prep": BufferPrepV2Lab,
}


def create(lab_id, task, seed, level, eid, visual_only, output_dir):
    temp = None
    if task in REBUILT:
        engine = REBUILT[task](task, seed, level, eid)
    elif task in DIRECT:
        engine = DIRECT[task](seed=seed, difficulty=level, episode_id=eid)
    else:
        # Every remaining formal task already has a task-owned native V2
        # implementation. Keep the registered solver available for reference
        # replay, but never route the current kernel through its adapter.
        from .base import _load_native_prototype

        engine = _load_native_prototype(task, seed=seed, difficulty=level, episode_id=eid)
    return Session(
        lab_id=lab_id,
        task_id=task,
        seed=seed,
        difficulty=level,
        episode_id=eid,
        underlying=engine,
        visual_only=visual_only,
        temp_dir=temp,
    )


class Session(SharedLabEpisode):
    def __init__(self, **kw):
        super().__init__(**kw)
        self._task_tools = getattr(self.underlying, "_operations", self._task_tools)
        self._task_tools = tuple(sorted(set(self._task_tools) | {"help", "calculate"}))
        self.ports = connections(self.lab_id, self.task_id, self._task_tools)
        self.station_displays = {}
        self.active_station = None
        self._last_controls = self.dc_bench.status() if self.dc_bench else None
        if self.task_id == "rc_circuit_fault":
            self.dc_bench.set_source(5.0)
        self.aliases = {dealias_tool_name(k): k for k in self._task_tools}
        if len(self.aliases) != len(self._task_tools):
            raise ValueError("ambiguous task tool")
        # A separate practice pool cannot change any graded stock or create a product.
        if self.material_pool is not None:
            from .instruments import MaterialPoolTool

            self.material_pool = MaterialPoolTool(MaterialLedger(episode_id=self.episode_id))
        self.frames = {}
        self._history = {}
        self.pending = None
        self.pose = None
        self.tracker.visual_only = self.visual_only

    def lab_tools(self):
        return super().lab_tools() + ("lab_station_use", "lab_station_ports", "lab_camera_overview") + wiring.TOOLS

    def full_lab_tool_catalog(self, *, include_legacy_names=False):
        catalog = super().full_lab_tool_catalog(include_legacy_names=include_legacy_names)
        shared = set(self.lab_tools())
        catalog["all_lab_tools"] = sorted(shared)
        catalog["tools"] = sorted(shared | set(self.aliases))
        for st in catalog["stations"]:
            st["shared_tools"] = sorted(shared.intersection(st["shared_tools"]))
            st["operations"] = sorted(k for k, v in self.ports.items() if v == st["instrument_id"])
        catalog["wiring"] = wiring.GUIDE
        catalog["wiring_stations"] = sorted(wiring.WIRE_STATIONS[self.lab_id])
        catalog["max_requests"] = self.kernel.max_requests
        return catalog

    def _native_help(self):
        if self.task_id == "circuit":
            return {
                "goal": "Identify the dry cell from open and loaded measurements. "
                        "Submit emf_v, internal_resistance_ohm and polarization_ohm_per_a "
                        "(quadratic voltage drop coefficient, zero if absent).",
                "instructions": "Set resistance_ohm from 2 to 20. Open or close the switch to read "
                                "0-3 V and 0-0.6 A meters. Ammeter resistance 0.1 ohm. "
                                "The auxiliary DC supply does not replace the cell.",
            }
        if self.task_id == "buffer_prep":
            return {**self.underlying.public_setup(),
                    "goal": "Deliver the mixed buffer at the indicated pH and capacity. Submit beaker_id.",
                    "instructions": "Prepare a fresh beaker with stock and water. Use the listed "
                                    "dispensing and measurement operations on the current beaker."}
        task_help = {}
        help_method = getattr(self.underlying, "_help", None)
        if callable(help_method):
            task_help = dict(help_method())
        operations = []
        for name in self._task_tools:
            if name in ("submit", "help", "calculate"):
                continue
            fn = getattr(self.underlying, name)
            signature = inspect.signature(fn)
            operations.append({
                "name": name,
                "parameters": [p for p in signature.parameters if p != "self"],
                "description": inspect.getdoc(fn) or "",
            })
        return {
            **task_help,
            "goal": f"Complete the {self.task_id} experiment using public instrument readings.",
            "instructions": "Use the listed task operations to acquire evidence and submit the task result. "
                            "Every final submission must include observation_review.",
            "operations": operations,
        }

    def _calculate(self, program):
        from ..core.arithmetic import calculate
        return calculate(program)

    def _dispatch_shared_tool(self, tool_name, kwargs):
        if tool_name == "lab_station_ports":
            return {"success": True, "operations": dict(self.ports),
                    "usage": "Use lab_station_use(station, operation, parameters) with a listed "
                             "station and operation. Parameters is an object of operation arguments."}
        if tool_name == "lab_camera_overview":
            return {"success": True, "action": "overview"}
        if tool_name == "lab_meter_events":
            return {"success": True, "event_ids": list(self._history) + self.meter.event_ids()}
        if tool_name == "lab_meter_replay" and kwargs.get("event_id") in self._history:
            return {
                "success": True,
                "replayed": True,
                "event_id": kwargs["event_id"],
                "record": copy.deepcopy(self._history[kwargs["event_id"]]),
            }
        if tool_name == "lab_spectral_measure" and "offset" in kwargs:
            raise ValueError("offset is not a public instrument control")
        return super()._dispatch_shared_tool(tool_name, kwargs)

    def candidate_tools(self):
        """Broker-facing actions use the same aliases and budget as the development server."""
        if self.visual_only:
            raise ValueError("visual sessions require a frame renderer")

        def bind(name):
            def invoke(session, *args, **kwargs):
                out = session.dispatch(name, args, kwargs)
                if not out.get("success"):
                    return {"success": False}
                return {
                    "success": True,
                    "result": out.get("result", {k: v for k, v in out.items() if k != "success"}),
                }

            return MethodType(invoke, self)

        return {n: bind(n) for n in (*self.aliases, *self.lab_tools())}

    def scene_path(self, directory):
        path = Path(directory) / (self.lab_id + ".usdc")
        if not path.is_file():
            raise FileNotFoundError("Build shared lab assets before opening the visual scene")
        return path

    def public_setup(self):
        # Do not publish engineering flags or the level in the observation surface.
        setup = super().public_setup()
        for key in ("difficulty", "sc_audit_pending", "g01_human_signed", "task_tools"):
            setup.pop(key, None)
        setup["tools"] = sorted([*self.lab_tools(), *self.aliases])
        return setup

    def _reject(self, name):
        def reject(state):
            raise ValueError("tool request failed")

        return self.kernel.run_action(name or "invalid_request", reject)

    def dispatch(self, tool_name, args=None, kwargs=None):
        if (not isinstance(tool_name, str) or
                (args is not None and not isinstance(args, (list, tuple))) or
                (kwargs is not None and not isinstance(kwargs, dict))):
            return self._reject("invalid_request")
        name = self.aliases.get(str(tool_name), str(tool_name))
        args, kwargs = list(args or ()), dict(kwargs or {})
        if name == "submit":
            payload = kwargs if kwargs else (args[0] if args and isinstance(args[0], dict) else {})
            if not isinstance(payload, dict) or not any(k != "observation_review" for k in payload):
                return self._reject("submit")
        if self.kernel.submitted or self.kernel.tool_step >= self.kernel.max_requests:
            return self._reject(name)
        if self.pending is not None:
            return self._reject(name)
        if name not in self.lab_tools() and name not in self._task_tools:
            return self._reject(name)
        if name == "lab_station_use":
            op = kwargs.get("operation")
            if (args or set(kwargs) - {"station", "operation", "parameters"}
                    or not isinstance(op, str) or op not in self.ports
                    or self.ports[op] != kwargs.get("station")
                    or not isinstance(kwargs.get("parameters", {}), dict)):
                return self._reject(name)
            name, kwargs = self.aliases[op], kwargs.get("parameters", {})
        if name in ("help", "public_setup", "lab_camera_overview", "lab_station_ports") and (args or kwargs):
            return self._reject(name)
        # Common controls that operate on the active apparatus share its state.
        if (
            self.task_id == "rc_circuit_fault"
            and name in ("replace_component", "read_isolated_ohmmeter", "select_branch")
            and self.dc_bench.energized
        ):
            return self._reject(name)
        if self.task_id == "rc_circuit_fault" and name == "lab_dc_set_source":
            if args or set(kwargs) != {"volts"}:
                return self._reject(name)
            name, kwargs = "set_source", {"voltage_v": kwargs.get("volts")}
        if self.task_id == "circuit" and name == "lab_dc_set_load":
            if args or set(kwargs) != {"ohm"}:
                return self._reject(name)
            name, kwargs = "set_rheostat", {"resistance_ohm": kwargs.get("ohm")}
        if self.task_id == "circuit" and name in ("lab_dc_close_switch", "lab_dc_open_switch"):
            if args or kwargs:
                return self._reject(name)
            name = name.removeprefix("lab_dc_")
        if self.task_id == "spectral_mixture_prep" and name == "lab_spectral_measure":
            name = "measure_absorbance"
        if self.task_id == "spectral_mixture_prep" and name == "lab_spectral_blank":
            name = "set_blank"
        controls = self.dc_bench.status() if self.dc_bench else None
        if controls and name in ("close_switch", "open_switch", "set_rheostat",
                                  "lab_dc_close_switch", "lab_dc_open_switch", "lab_dc_set_load"):
            if self.kernel.snapshot_state().get("patch_panel", {}).get("volts"):
                return self._reject(name)
        controls_before = copy.deepcopy(self._last_controls)
        before = self.kernel.tool_step
        index = self.kernel.acquisition_index
        try:
            if name == "calculate" and not hasattr(self.underlying, "_bench"):
                response = self.kernel.run_action(name, lambda s: self._calculate(*args, **kwargs))
            elif name == "help" and self.task_id in ("circuit", "buffer_prep"):
                response = self.kernel.run_action(name, lambda s: self._native_help())
            elif name == "help" and not callable(getattr(self.underlying, "help", None)):
                response = self.kernel.run_action(name, lambda s: self._native_help())
            elif name == "public_setup" and self.task_id == "buffer_prep":
                response = self.kernel.run_action(name, lambda s: self.underlying.public_setup())
            elif name in self.lab_tools():
                if args:
                    return self._reject(name)

                def shared(state):
                    if name == "lab_kernel_status":
                        return {
                            "tool_step": self.kernel.tool_step,
                            "max_requests": self.kernel.max_requests,
                            "acquisition_index": self.kernel.acquisition_index,
                        }
                    if name in wiring.TOOLS:
                        return wiring.operate(self.lab_id, state, self.dc_bench, name, kwargs)
                    result = self._dispatch_shared_tool(name, kwargs)
                    if not result["success"]:
                        raise ValueError("invalid shared operation")
                    return result

                receipt = self.kernel.run_action(name, shared)
                if not receipt["success"]:
                    return {"success": False, "error": "shared action failed"}
                response = {**receipt["result"], "success": True}
                if name.startswith("lab_camera_"):
                    self.pose = None if name == "lab_camera_overview" else copy.deepcopy(response)
            elif name == "submit":
                if not args and "payload" not in kwargs:
                    args, kwargs = [kwargs], {}
                response = super().dispatch(name, args=args, kwargs=kwargs)
            elif hasattr(self.underlying, "_invoke"):
                response = self.underlying._invoke(name, args, kwargs)
            else:
                response = super().dispatch(name, args=args, kwargs=kwargs)
        except (TypeError, ValueError, KeyError, OverflowError, ArithmeticError):
            if self.kernel.tool_step == before:
                return self._reject(name)
            return {"success": False, "error": "tool request failed"}
        if self.kernel.tool_step == before:
            if not response.get("success"):
                return self._reject(name)
            self.kernel.run_action(name, lambda state: {"acknowledged": True})
        if not response.get("success"):
            return {"success": False, "error": "tool request failed"}
        if self.dc_bench:
            self._last_controls = self.dc_bench.status()
        if name == "help":
            from ..core.observation import PUBLIC_CONTRACT
            info = response["result"]
            info["wiring"] = wiring.GUIDE
            info["wiring_stations"] = sorted(wiring.WIRE_STATIONS[self.lab_id])
            info["max_requests"] = self.kernel.max_requests
            info["station_operations"] = dict(self.ports)
            info["public_actions"] = sorted(self.aliases)
            if "numeric_readings_available" in info:
                info["numeric_readings_available"] = not self.visual_only
            if "tools" in info:
                info["tools"] = sorted(self.aliases)
            if not hasattr(self.underlying, "_bench"):
                info["observation_review"] = PUBLIC_CONTRACT + (
                    " Use observation.reading_id and quantity on each item."
                )
                info["calculate"] = "Use lab_op_calculate(program) with constants, steps and outputs."
            info["station_usage"] = "Call lab_station_use(station, operation, parameters) with named arguments."
        if self.task_id == "circuit" and name in ("close_switch", "open_switch"):
            self.dc_bench.energized = name == "close_switch"
        if self.task_id == "rc_circuit_fault" and name == "set_source":
            self.dc_bench.set_source(response["result"]["source_v"])
        if self.task_id == "circuit" and name == "set_rheostat":
            self.dc_bench.set_load(response["result"]["rheostat_ohm"])
        if self.kernel.acquisition_index != index:
            eid = self.underlying._event_id(index)
            self._history[eid] = copy.deepcopy(response["result"])
        station = self.ports.get(dealias_tool_name(name))
        if station:
            self.active_station = station
            self.station_displays[station] = copy.deepcopy(response["result"])
            if self.task_id == "circuit" and name in ("close_switch", "open_switch"):
                for meter, key in (("analog_voltmeter", "voltage_v"), ("analog_ammeter", "current_a")):
                    self.station_displays[meter] = {key: response["result"][key]}
        if not self.visual_only or name in (
            "help",
            "submit",
            "calculate",
            "public_setup",
            "state_hypothesis",
            "lab_station_ports",
        ):
            return response
        # A visual-only client receives no numeric fallback. The host binds all pages before ack.
        tag = uuid4().hex
        ids = ()
        if self.kernel.acquisition_index != index:
            event = self.tracker.replay_event(self.underlying._event_id(index))
            ids = tuple(c.reading_id for c in event.channels)
        elif response.get("event_id") in self.tracker._events:
            event = self.tracker.replay_event(response["event_id"])
            ids = tuple(c.reading_id for c in event.channels)
        frame = copy.deepcopy(response)
        frame["_stations"] = copy.deepcopy(self.station_displays)
        frame["_patch"] = self.kernel.snapshot_state().get("patch_panel", {})
        frame["_controls"] = (controls, self._last_controls)
        frame["_active"] = self.active_station
        self.frames[tag] = (frame, ids, copy.deepcopy(self.pose))
        self.pending = tag
        return {"success": True, "result": {"capture": tag}}

    def prepare_frame(self, tag, renderer, directory):
        """Host-only renderer returns one or more ordered paths for the entire receipt."""
        if not self.visual_only or self.pending != tag:
            raise ValueError("unexpected frame")
        response, ids, pose = copy.deepcopy(self.frames[tag])
        paths = tuple(str(p) for p in renderer(self.scene_path(directory), pose, response, tag))
        if (
            not paths
            or len(set(paths)) != len(paths)
            or any(not Path(p).is_file() or not Path(p).stat().st_size for p in paths)
        ):
            raise ValueError("incomplete capture")
        self.tracker.on_capture_prepared(tag, [(p, ids) for p in paths])
        return paths

    def complete_frame(self, tag, selected_paths, *, delivered):
        if self.pending != tag or tag not in self.tracker._prepared:
            raise ValueError("unexpected frame")
        required = tuple(p for p, _ in self.tracker._prepared[tag])
        ok = delivered is True and tuple(map(str, selected_paths)) == required
        self.tracker.on_model_images_selected(tag, set(required) if ok else set())
        if ok:
            self.tracker.on_model_inputs_delivered()
            self.pending = None
            del self.frames[tag]
        else:
            self.tracker.on_model_images_discarded()
        return ok
