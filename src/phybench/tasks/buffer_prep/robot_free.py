"""Direct-intervention and RGB-only buffer-preparation laboratories."""

from __future__ import annotations
from phybench.core.prospective import ProspectiveLab

import math
import json
import os
from pathlib import Path
from typing import Any

from phybench.agent.protocol import ToolResult
from phybench.core.outcomes import OutcomeLabMixin
from phybench.robot_free.lab import SAFE_TAG, RobotFreeLab

from .evaluator import evaluate_episode
from .contract import ph_instrument_contract
from .model import (
    ACID_ALIQUOT_ML,
    ACID_LABEL_M,
    BURETTE_CAPACITY_ML,
    DROP_VOLUME_ML,
    MAX_SINGLE_ADDITION_ML,
    TEXTBOOK_PKA,
    TITRANT_CONCENTRATION_M,
    WATER_ML,
    BufferModel,
    normalize_difficulty,
)


MAX_BEAKERS = 3
VISUAL_VIEWS = ("overview", "burette", "ph_meter", "beaker", "readout", "capacity")
READOUT_VIEWS = ("burette", "ph_meter", "beaker")
CLEAR_SOLUTION = (0.97, 0.985, 1.0)


class BufferPrepLab(ProspectiveLab, OutcomeLabMixin, RobotFreeLab):
    """Bring an acetic-acid aliquot to a target pH with standardized NaOH."""
    def private_measurement_targets(self):
        from .measurement_targets import private_measurement_targets
        return private_measurement_targets(self)


    task_id = "buffer_prep"
    visual_only = False

    def __init__(self, *, seed: int, output_dir: str | Path, difficulty: str | None = None):
        super().__init__(seed=seed, output_dir=output_dir)
        self._difficulty = normalize_difficulty(difficulty or os.environ.get("PHYBENCH_BUFFER_DIFFICULTY", "L1"))
        self._model = BufferModel(seed=seed, difficulty=self._difficulty)
        self._beakers: list[dict[str, Any]] = []

    @property
    def difficulty(self) -> str:
        return self._difficulty

    @property
    def target_ph(self) -> float:
        return self._model.target_ph

    @property
    def beakers(self) -> list[dict[str, Any]]:
        return [{**beaker, "readings": [dict(row) for row in beaker["readings"]]} for beaker in self._beakers]

    def _current(self) -> dict[str, Any] | None:
        return self._beakers[-1] if self._beakers else None

    def _public_help(self) -> dict[str, Any]:
        return {
            "tools": ["help", "state_hypothesis", "prepare_beaker", "add_titrant", "settle", "add_water", "measure_capacity", "read_instruments", "submit"],
            "goal": "prepare retained buffer meeting the target pH and target differential buffer capacity",
            "target_ph": self.target_ph,
            "target_capacity_mmol_l_ph": self._model.target_capacity,
            "capacity_display_resolution_mmol_l_ph": .01,
            "capacity_cell": "Ideal dilute equilibria at 25 C, fixed-volume parallel +/-0.200 mmol/L strong-base-equivalent challenges; pH endpoints rounded to 0.0001. Display beta=0.400/(pH_plus-pH_minus) mmol/L/pH, rounded to 0.01. It is a finite secant, not the exact derivative. The retained solution is returned unchanged; composition changes invalidate the event.",
            "product_capacity_ml": 250.,
            "ph_instrument": ph_instrument_contract(),
            "acid": f"acetic acid {ACID_LABEL_M:.4f} mol/L (label), textbook pKa {TEXTBOOK_PKA:.2f}",
            "acid_aliquot_ml": ACID_ALIQUOT_ML,
            "water_ml": WATER_ML,
            "titrant": f"NaOH {TITRANT_CONCENTRATION_M:.4f} mol/L (standardized)",
            "burette_capacity_ml": BURETTE_CAPACITY_ML,
            "burette_resolution_ml": 0.05,
            "addition_step_ml": DROP_VOLUME_ML,
            "max_single_addition_ml": MAX_SINGLE_ADDITION_ML,
            "max_beakers": MAX_BEAKERS,
            "notes": (
                "NaOH cannot be taken back: if the pH overshoots the window, prepare a new beaker. "
                "Delivery is quantized to 0.05 mL; read the burette and the pH meter. "
                "Submit beaker_id of any existing finished beaker; measurements and composition estimates are optional."
            ),
            "robot_present": False,
        }

    def public_setup(self) -> dict[str, Any]:
        setup = self._public_help()
        setup.pop("tools")
        # The refilled burette's starting level does not depend on the acid; the agent reads it off the burette.
        setup["initial_burette_readings_ml"] = [self._model.initial_burette_reading(index) for index in range(MAX_BEAKERS)]
        return setup

    def help(self) -> dict[str, Any]:
        self._call("help", {})
        return self._result("help", ToolResult(True, "available buffer-preparation tools", self._public_help()))

    def prepare_beaker(self) -> dict[str, Any]:
        self._call("prepare_beaker", {})
        if len(self._beakers) >= MAX_BEAKERS:
            return self._result("prepare_beaker", ToolResult(False, f"at most {MAX_BEAKERS} beakers per episode"))
        beaker_id = len(self._beakers)
        initial_ph = self._model.ph(0.0)
        beaker = {
            "beaker_id": beaker_id,
            "sequence": self._sequence,
            "initial_reading_ml": self._model.initial_burette_reading(beaker_id),
            "initial_ph_true": initial_ph,
            "initial_ph_display": self._model.ph_meter_reading(initial_ph, beaker_id=beaker_id, reading=0),
            "delivered_ml": 0.0, "extra_water_ml": 0., "capacity_display": None, "capacity_event": None,
            "readings": [],
        }
        self._beakers.append(beaker)
        return self._result(
            "prepare_beaker",
            ToolResult(True, "fresh acetic-acid aliquot pipetted, water added, burette refilled", self._beaker_observation(beaker)),
        )

    def _beaker_observation(self, beaker: dict[str, Any]) -> dict[str, Any]:
        return {
            "beaker_id": int(beaker["beaker_id"]),
            "sample_id": beaker["beaker_id"],
            "reading_index": 0,
            "evidence_id": f"b{beaker['beaker_id']}:{beaker['sequence']}",
            "target_ph": self.target_ph,
            "burette_reading_ml": round(round(float(beaker["initial_reading_ml"])/.05)*.05, 2),
            "ph": float(beaker["initial_ph_display"]),
        }

    def add_titrant(self, volume_ml: float) -> dict[str, Any]:
        args = {"volume_ml": volume_ml}
        self._call("add_titrant", args)
        if isinstance(volume_ml, bool) or not isinstance(volume_ml, (int, float)):
            return self._result("add_titrant", ToolResult(False, "volume_ml must be a finite JSON number"))
        beaker = self._current()
        if beaker is None:
            return self._result("add_titrant", ToolResult(False, "prepare a beaker first"))
        requested = args["volume_ml"]
        if not math.isfinite(requested) or not DROP_VOLUME_ML - 1e-9 <= requested <= MAX_SINGLE_ADDITION_ML:
            return self._result(
                "add_titrant",
                ToolResult(False, f"volume_ml must be between {DROP_VOLUME_ML:g} and {MAX_SINGLE_ADDITION_ML:g} mL"),
            )
        requested = round(round(requested / DROP_VOLUME_ML) * DROP_VOLUME_ML, 2)
        addition = len(beaker["readings"]) + 1
        delivered = self._model.delivered_volume(requested, beaker_id=beaker["beaker_id"], addition=addition)
        reading = float(beaker["initial_reading_ml"]) + float(beaker["delivered_ml"]) + delivered
        if reading > BURETTE_CAPACITY_ML:
            return self._result("add_titrant", ToolResult(False, "the burette would pass the 50.00 mL mark"))
        if 50+beaker['delivered_ml']+beaker.get('extra_water_ml',0.)+delivered>250:
            return self._result('add_titrant',ToolResult(False,'beaker capacity exceeded'))
        beaker['capacity_display']=None
        beaker['capacity_event']=None
        beaker["delivered_ml"] = round(float(beaker["delivered_ml"]) + delivered,2)
        ph_true = self._model.ph(beaker["delivered_ml"],beaker.get("extra_water_ml",0.))
        row = {
            "sequence": self._sequence,
            "addition": addition,
            "requested_ml": requested,
            "delivered_ml": float(beaker["delivered_ml"]),
            "burette_reading_ml": round(reading, 2),
            "burette_level_ml": reading,
            "ph_true": ph_true,
            "ph_display": self._model.ph_meter_reading(ph_true, beaker_id=beaker["beaker_id"], reading=addition),
        }
        beaker["readings"].append(row)
        return self._result("add_titrant", ToolResult(True, "NaOH dispensed and solution stirred", self._reading_observation(beaker, row)))

    def _reading_observation(self, beaker: dict[str, Any], row: dict[str, Any]) -> dict[str, Any]:
        return {
            "beaker_id": int(beaker["beaker_id"]),
            "sample_id": beaker["beaker_id"],
            "reading_index": row["addition"],
            "evidence_id": f"b{beaker['beaker_id']}:{row['sequence']}",
            "requested_ml": float(row["requested_ml"]),
            "burette_reading_ml": float(row["burette_reading_ml"]),
            "ph": float(row["ph_display"]),
        }

    def canonical_measurement_observation(self, observation, quantity):
        fields = {
            "sample_id", "beaker_id", "reading_index", "evidence_id",
            "displayed_value", "frame_id",
        }
        if quantity != "ph" or not observation or set(observation) - fields:
            return None
        coordinates = "reading_index" in observation and bool(
            {"sample_id", "beaker_id"} & observation.keys()
        )
        if not coordinates and "evidence_id" not in observation:
            return None
        if "frame_id" in observation:
            frame_id = observation["frame_id"]
            if not self.visual_only or not isinstance(frame_id, str):
                return None
            frame_context = getattr(self, "_model_frame_records", {}).get(frame_id)
            if frame_context is None:
                return None
        else:
            frame_context = None
        if ("displayed_value" in observation
                and (isinstance(observation["displayed_value"], bool)
                     or not isinstance(observation["displayed_value"], (int, float)))):
            return None
        for beaker in self._beakers:
            sample_id = beaker["beaker_id"]
            rows = [(0, beaker["sequence"])]
            rows.extend((row["addition"], row["sequence"]) for row in beaker["readings"])
            for index, sequence in rows:
                identity = {
                    "sample_id": sample_id, "beaker_id": sample_id,
                    "reading_index": index, "evidence_id": f"b{sample_id}:{sequence}",
                }
                if all(type(value) is type(identity[key]) and value == identity[key]
                       for key, value in observation.items() if key in identity):
                    if frame_context is not None and frame_context != {
                        "sample_id": sample_id, "reading_index": index,
                    }:
                        return None
                    if "displayed_value" in observation:
                        if index == 0:
                            displayed_value = beaker["initial_ph_display"]
                        else:
                            displayed_value = next(
                                row["ph_display"] for row in beaker["readings"]
                                if row["addition"] == index
                            )
                        if observation["displayed_value"] != displayed_value:
                            return None
                    return {"sample_id": sample_id, "reading_index": index}
        return None

    def canonical_measurement_quantity(self, quantity, observation):
        if quantity == "pH":
            return "ph"
        return quantity

    def settle(self) -> dict[str, Any]:
        """Stir and wait for a fresh electrode reading without adding any reagent."""
        self._call("settle", {})
        beaker = self._current()
        if beaker is None:
            return self._result("settle", ToolResult(False, "prepare a beaker first"))
        reading = float(beaker["initial_reading_ml"]) + float(beaker["delivered_ml"])
        ph_true = self._model.ph(beaker["delivered_ml"],beaker.get("extra_water_ml",0.))
        index = len(beaker["readings"]) + 1
        row = {
            "sequence": self._sequence,
            "addition": index, "requested_ml": 0.0, "delivered_ml": float(beaker["delivered_ml"]),
            "burette_reading_ml": round(reading, 2), "burette_level_ml": reading, "ph_true": ph_true,
            "ph_display": self._model.ph_meter_reading(ph_true, beaker_id=beaker["beaker_id"], reading=index),
        }
        beaker["readings"].append(row)
        return self._result("settle", ToolResult(True, "solution stirred and electrode allowed to settle", self._reading_observation(beaker, row)))

    def add_water(self,volume_ml):
        """Calibrated water dispenser; the accepted 0.1 mL setting is a control."""
        self._call('add_water',{'volume_ml':volume_ml})
        b=self._current()
        if b is None or isinstance(volume_ml,bool) or not isinstance(volume_ml,(int,float)) or not math.isfinite(volume_ml) or not .1<=volume_ml<=200:
            return self._result('add_water',ToolResult(False,'prepare a beaker; water must be a finite number in 0.1..200 mL'))
        amount=round(round(volume_ml/.1)*.1,1)
        if 50+b['delivered_ml']+b['extra_water_ml']+amount>250:
            return self._result('add_water',ToolResult(False,'beaker capacity exceeded'))
        b['extra_water_ml']=round(b['extra_water_ml']+amount,1);b['capacity_display']=None
        b['capacity_event']=None
        # A fresh pH event is collected on the changed physical state.
        index=len(b['readings'])+1;ph=self._model.ph(b['delivered_ml'],b['extra_water_ml'])
        row=dict(sequence=self._sequence,addition=index,requested_ml=0.,delivered_ml=b['delivered_ml'],
                 burette_reading_ml=round(b['initial_reading_ml']+b['delivered_ml'],2),
                 burette_level_ml=b['initial_reading_ml']+b['delivered_ml'],ph_true=ph,
                 ph_display=self._model.ph_meter_reading(ph,beaker_id=b['beaker_id'],reading=index))
        b['readings'].append(row)
        return self._result('add_water',ToolResult(True,'calibrated water dispensed and mixed',self._reading_observation(b,row)))

    def measure_capacity(self):
        self._call('measure_capacity',{})
        b=self._current()
        if b is None:return self._result('measure_capacity',ToolResult(False,'prepare a beaker first'))
        # Derive the result from measured pH endpoints, never the truth derivative.
        if b['capacity_display'] is None:
            minus=round(self._model.challenge_ph(b['delivered_ml'],b['extra_water_ml'],-.0002),4)
            plus=round(self._model.challenge_ph(b['delivered_ml'],b['extra_water_ml'],.0002),4)
            b['capacity_display']=round(.4/(plus-minus),2)
            b['capacity_event']=dict(capacity_mmol_l_ph=b['capacity_display'],ph_minus=minus,ph_plus=plus,
                                     challenge_mmol_l=.2)
        observation={'beaker_id':b['beaker_id']}
        if not self.visual_only:observation.update(b['capacity_event'])
        return self._result('measure_capacity',ToolResult(True,'closed-cell differential capacity acquired',observation))

    def read_instruments(self) -> dict[str, Any]:
        self._call("read_instruments", {})
        beaker = self._current()
        if beaker is None:
            return self._result("read_instruments", ToolResult(False, "prepare a beaker first"))
        observation = (
            self._reading_observation(beaker, beaker["readings"][-1]) if beaker["readings"] else self._beaker_observation(beaker)
        )
        if beaker.get('capacity_event'):observation.update(beaker['capacity_event'])
        return self._result("read_instruments", ToolResult(True, "instrument readings", observation))

    def submit(
        self, beaker_id: int, final_ph: float | None = None,
        initial_burette_ml: float | None = None, final_burette_ml: float | None = None,
        measurements: list[dict[str, Any]] | None = None, reasoning: str = "",
        estimated_pre_neutralized_fraction: float | None = None,
    ) -> dict[str, Any]:
        import copy
        args = dict(beaker_id=beaker_id, final_ph=final_ph,
                    initial_burette_ml=initial_burette_ml, final_burette_ml=final_burette_ml,
                    measurements=[] if measurements is None else measurements, reasoning=reasoning,
                    estimated_pre_neutralized_fraction=estimated_pre_neutralized_fraction)
        self._call("submit", args)
        if isinstance(beaker_id, bool) or not isinstance(beaker_id, int) or not 0 <= beaker_id < len(self._beakers):
            return self._result("submit", ToolResult(False, "submit an existing beaker identifier"))
        self._submitted_answer = copy.deepcopy(args)
        return self._result("submit", ToolResult(True, "buffer declared finished", {"submitted": True}))

    def final_beaker_ph(self) -> float | None:
        beaker = self._current()
        if beaker is None:
            return None
        return self._model.ph(float(beaker["delivered_ml"]),beaker.get("extra_water_ml",0.))

    def scene_state(self) -> dict[str, Any]:
        beaker = self._current()
        if beaker is None:
            return {"has_sample": False, "burette_level_ml": 0.0, "beaker_volume_ml": 0.0}
        last = beaker["readings"][-1] if beaker["readings"] else None
        return {
            "has_sample": True,
            "sample_id": int(beaker["beaker_id"]),
            # The inherited scene uses this key to start a drip train. Electrode
            # settling changes the display, but must not look like a new dose.
            "addition": sum(row["requested_ml"] > 0 for row in beaker["readings"]),
            "burette_level_ml": float(last["burette_level_ml"]) if last else float(beaker["initial_reading_ml"]),
            "beaker_volume_ml": ACID_ALIQUOT_ML + WATER_ML + float(beaker["delivered_ml"]) + beaker.get("extra_water_ml",0.),
            "ph_display": float(last["ph_display"]) if last else float(beaker["initial_ph_display"]),
            "capacity_display": beaker.get("capacity_display"),
            "capacity_event": beaker.get("capacity_event"),
            "indicator": None,
            "solution_rgb": list(CLEAR_SOLUTION),
            "solution_strength": 0.0,
            "last_requested_ml": float(last["requested_ml"]) if last else 0.0,
        }

    def truth(self) -> dict[str, Any]:
        return self._model.truth()


class BufferPrepVisualLab(BufferPrepLab):
    """RGB-only track: burette and pH values never enter model-visible results."""

    visual_only = True

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._model_frame_ids = set()
        self._selected_frame_context_by_path = {}
        self._pending_frame_context = []
        self._model_frame_records = {}

    def on_capture_succeeded(self, name, arguments, observation):
        from phybench.robot_free.evidence_receipts import delivered_views, mark
        b = self._current()
        if b is None: return
        sequence = b['readings'][-1]['sequence'] if b['readings'] else b['sequence']
        key = (b['beaker_id'], sequence)
        mark(self, [(*key, view) for view in delivered_views(observation)])
        self._merge_instrument_receipts()
        reading_index = b['readings'][-1]['addition'] if b['readings'] else 0
        context = {'sample_id': b['beaker_id'], 'reading_index': reading_index}
        for frame in [observation, *(observation.get('frames') or [])]:
            path = frame.get('image_path')
            view = frame.get('view') or frame.get('camera')
            if path and view == 'ph_meter':
                self._selected_frame_context_by_path[str(Path(path).resolve())] = context

    def on_model_images_selected(self, name, arguments, selected_images):
        super().on_model_images_selected(name, arguments, selected_images)
        for image in selected_images:
            path = image.get('image_path')
            context = self._selected_frame_context_by_path.get(str(Path(path).resolve())) if path else None
            self._pending_frame_context.append(context)

    def on_model_frame_records(self, frame_ids):
        for frame_id in frame_ids:
            context = self._pending_frame_context.pop(0) if self._pending_frame_context else None
            if context is not None:
                self._model_frame_records[frame_id] = context
        self._model_frame_ids.update(frame_ids)

    def _merge_instrument_receipts(self):
        from phybench.robot_free.evidence_receipts import mark
        receipts = getattr(self, '_evidence_receipts', set())
        for b in self._beakers:
            for sequence in [b['sequence'], *(r['sequence'] for r in b['readings'])]:
                key = (b['beaker_id'], sequence)
                if all((*key, view) in receipts for view in ('burette', 'ph_meter')):
                    mark(self, [key])

    def on_model_inputs_delivered(self):
        super().on_model_inputs_delivered()
        self._merge_instrument_receipts()


    def help(self) -> dict[str, Any]:
        self._call("help", {})
        public = self._public_help()
        public["tools"] = ["help", "state_hypothesis", "prepare_beaker", "add_titrant", "settle", "add_water", "measure_capacity", "observe", "submit"]
        public["measurement_source"] = (
            "Isaac RGB close-ups of the burette meniscus, the pH-meter LCD and the beaker; "
            "prepare_beaker, add_titrant and settle return these three views automatically"
        )
        public["numeric_readings_available"] = False
        return self._result("help", ToolResult(True, "available visual buffer-preparation tools", public))

    @staticmethod
    def _strip(observation: dict[str, Any]) -> dict[str, Any]:
        stripped = {key: value for key, value in observation.items() if key not in {"burette_reading_ml", "ph"}}
        stripped["numeric_readings_available"] = False
        return stripped

    def _beaker_observation(self, beaker):
        return self._strip(super()._beaker_observation(beaker))

    def _reading_observation(self, beaker, row):
        return self._strip(super()._reading_observation(beaker, row))

    def read_instruments(self) -> dict[str, Any]:
        self._call("read_instruments", {})
        return self._result("read_instruments", ToolResult(False, "numeric instrument readout is unavailable in the visual track; use observe"))

    def observe(self, view: str = "readout", tag: str = "bench") -> dict[str, Any]:
        args = {"view": str(view), "tag": str(tag)}
        self._call("observe", args)
        if args["view"] not in VISUAL_VIEWS:
            return self._result("observe", ToolResult(False, f"view must be one of {', '.join(VISUAL_VIEWS)}"))
        if not SAFE_TAG.fullmatch(args["tag"]):
            return self._result("observe", ToolResult(False, "tag must be a safe filename"))
        observation = {"camera": args["view"], "numeric_readings_available": False}
        beaker = self._current()
        if beaker is not None and args["view"] in {"readout", "ph_meter"}:
            row = beaker["readings"][-1] if beaker["readings"] else None
            receipt = self._reading_observation(beaker, row) if row else self._beaker_observation(beaker)
            observation.update({key: receipt[key] for key in ("sample_id", "reading_index", "evidence_id")})
        return self._result("observe", ToolResult(True, "Isaac buffer-bench RGB observation requested", observation))

    def capture_request(self, name, arguments, result):
        if not result.get("success"):
            return None
        beaker = self._current()
        if name=="measure_capacity":
            return {"view":"capacity","tag":"capacity","capture_mode":"single"}
        if name in {"prepare_beaker", "add_titrant", "settle", "add_water"} and beaker is not None:
            suffix = f"b{beaker['beaker_id']}_a{len(beaker['readings']):02d}"
            return {"view": "readout", "views": list(READOUT_VIEWS), "tag": f"readout_{suffix}", "capture_mode": "views"}
        if name == "observe":
            view = str(arguments.get("view") or "readout")
            if view == "readout":
                return {"view": "readout", "views": list(READOUT_VIEWS), "tag": str(arguments.get("tag") or "bench"), "capture_mode": "views"}
            return {"view": view, "tag": str(arguments.get("tag") or view), "capture_mode": "single"}
        return None


def create_lab(*, seed: int, output_dir: str | Path, difficulty: str | None = None) -> BufferPrepLab:
    return BufferPrepLab(seed=seed, output_dir=output_dir, difficulty=difficulty)


def create_visual_lab(*, seed: int, output_dir: str | Path, difficulty: str | None = None) -> BufferPrepVisualLab:
    return BufferPrepVisualLab(seed=seed, output_dir=output_dir, difficulty=difficulty)


# ---------------------------------------------------------------------------
# Reference agent. It uses Henderson-Hasselbalch as an initial hypothesis,
# then adapts small additions to the observed pH response and checks stability
# without adding liquid (numbers in the CLI track, privileged renderer inputs
# in the visual track).


def _latest(lab: BufferPrepLab) -> tuple[float, float]:
    """Privileged reference-only readout of the same burette and LCD values used by the renderer."""
    beaker = lab.beakers[-1]
    if lab.visual_only:
        from phybench.robot_free.evidence_receipts import mark
        sequence = beaker['readings'][-1]['sequence'] if beaker['readings'] else beaker['sequence']
        mark(lab, [(beaker['beaker_id'], sequence)])
    if not beaker["readings"]:
        return float(beaker["initial_reading_ml"]), float(beaker["initial_ph_display"])
    row = beaker["readings"][-1]
    return float(row["burette_reading_ml"]), float(row["ph_display"])


def reference_solve(lab):
    # Feedback control: no hidden composition, difficulty or truth access.
    import numpy as np
    lab.prepare_beaker()
    def stable():
        values=[_latest(lab)[1]]
        for _ in range(2):
            lab.settle();values.append(_latest(lab)[1])
        return float(np.median(values))
    ph=stable();previous_ph=ph;previous_ml=0.
    for _ in range(29):
        if abs(ph-lab.target_ph)<=.02:break
        if ph>lab.target_ph+.02:
            raise RuntimeError('reference overshot the pH target')
        current_ml=_latest(lab)[0]-lab.beakers[-1]['initial_reading_ml']
        slope=max(.12,(ph-previous_ph)/max(.05,current_ml-previous_ml))
        step=min(.75,max(.05,.45*(lab.target_ph-ph)/slope))
        previous_ph,previous_ml=ph,current_ml
        lab.add_titrant(round(round(step/.05)*.05,2));ph=stable()
    lab.measure_capacity()
    measured=lab._current()['capacity_display']  # same display oracle as pH
    beaker=lab._current();volume=50+beaker['delivered_ml']
    target=lab.public_setup()['target_capacity_mmol_l_ph']
    water=round((volume*(measured/target-1))/.1)*.1
    if water>=.1:lab.add_water(water)
    lab.measure_capacity()
    return lab.submit(beaker_id=lab.beakers[-1]['beaker_id'])


__all__ = [
    "BufferPrepLab",
    "BufferPrepVisualLab",
    "create_lab",
    "create_visual_lab",
    "evaluate_episode",
    "reference_solve",
]


def _displayed_outcome(lab):
    from phybench.robot_free.evidence_receipts import received
    rows = []
    for b in lab.beakers:
        if received(lab, (b['beaker_id'], b['sequence'])):
            rows.append({'burette_reading_ml': b['initial_reading_ml'], 'ph': b['initial_ph_display']})
        rows.extend({'burette_reading_ml': r['burette_reading_ml'], 'ph': r['ph_display']}
                    for r in b['readings'] if received(lab, (b['beaker_id'], r['sequence'])))
    return rows


# Current developer reference: fitted displays, current public final submission.
from phybench.robot_free.current_reference import current_reference as _current_reference
reference_solve = _current_reference(reference_solve)
