"""Direct-intervention and RGB-only acid-base titration laboratories."""

from __future__ import annotations
from phybench.core.sparse_observation import event_index

import math
import json
import os
import copy,secrets
from phybench.core.outcomes import OutcomeLabMixin
from phybench.robot_free.evidence_receipts import mark,received
from phybench.core.predictions import parse_prediction
from pathlib import Path
from typing import Any

import numpy as np

from phybench.agent.protocol import ToolResult
from phybench.robot_free.lab import SAFE_TAG, RobotFreeLab

from .evaluator import evaluate_episode
from .contract import evidence_requirements,HELP,SUBMISSION_CONTRACT,PREDICTION_CONTRACT
from .model import (
    ALIQUOT_ML,
    BURETTE_CAPACITY_ML,
    DILUENT_WATER_ML,
    DROP_VOLUME_ML,
    INDICATORS,
    MAX_SINGLE_ADDITION_ML,
    MODEL_FAMILIES,
    TITRANT_CONCENTRATION_M,
    AcidComposition,
    TitrationModel,
    indicator_color,
    normalize_difficulty,
    solution_ph,
)
from .visual import render_readout_png


TITRATION_DIFFICULTIES = ("L1", "L2", "L3", "L4")
MAX_SAMPLES = 6
VISUAL_VIEWS = ("overview", "burette", "ph_meter", "beaker", "readout")
READOUT_VIEWS = ("burette", "ph_meter", "beaker")


class TitrationLab(OutcomeLabMixin,RobotFreeLab):
    """Potentiometric titration bench with a hidden unknown acid."""

    task_id = "titration"
    visual_only = False

    def private_measurement_targets(self):
        if self.difficulty not in ('L2', 'L4') or not self._anomaly:
            return []
        anomaly = self._anomaly
        row = self._samples[anomaly['sample_id']]['readings'][anomaly['addition'] - 1]
        return [{'observation': {'reading_id': str(row['reading_id'])}, 'quantity': 'ph'}]

    def __init__(self, *, seed: int, output_dir: str | Path, difficulty: str | None = None):
        super().__init__(seed=seed, output_dir=output_dir)
        self._difficulty = normalize_difficulty(
            difficulty or os.environ.get("PHYBENCH_TITRATION_DIFFICULTY", "L1")
        )
        self._model = TitrationModel(seed=seed, difficulty=self._difficulty)
        self._samples: list[dict[str, Any]] = []
        self._anomaly = None
        self._episode=secrets.token_hex(8);self._displayed=[];self._evidence_receipts=set();self._queued_visual_receipts=set();self.predictions=[]
        fault_rng = np.random.default_rng(np.random.SeedSequence([seed, 93018]))
        self._fault_offset = float(fault_rng.choice([-1, 1]) * fault_rng.uniform(0.18, 0.35))

    @property
    def difficulty(self) -> str:
        return self._difficulty

    @property
    def samples(self) -> list[dict[str, Any]]:
        return [
            {**sample, "readings": [dict(row) for row in sample["readings"]]}
            for sample in self._samples
        ]

    def _current(self) -> dict[str, Any] | None:
        return self._samples[-1] if self._samples else None

    def _public_help(self) -> dict[str, Any]:
        return {
            "tools": [
                "state_hypothesis",
                "prepare_sample",
                "add_indicator",
                "add_titrant",
                "read_instruments",
                "submit",
            ],
            "titrant": f"NaOH {TITRANT_CONCENTRATION_M:.4f} mol/L (standardized)",
            "aliquot_ml": ALIQUOT_ML,
            "diluent_water_ml": DILUENT_WATER_ML,
            "burette_capacity_ml": BURETTE_CAPACITY_ML,
            "burette_resolution_ml": 0.1,
            "meniscus_estimation_ml": 0.01,
            "addition_step_ml": DROP_VOLUME_ML,
            "max_single_addition_ml": MAX_SINGLE_ADDITION_ML,
            "indicators": list(INDICATORS),
            "max_samples": MAX_SAMPLES,
            "evidence_requirements": evidence_requirements(),
            "model_families": list(MODEL_FAMILIES),
            "instrument_help":HELP,
            "submission_contract":SUBMISSION_CONTRACT,
            "prediction_contract":PREDICTION_CONTRACT,
            "notes": (
                "Each prepared sample is a fresh 25.00 mL aliquot of the same unknown acid "
                "diluted with 50 mL water and a refilled burette. The stopcock does not deliver "
                "exactly the requested volume; read the burette."
            ),
            "robot_present": False,
        }

    def public_setup(self):
        from phybench.core.discovery_contract import help_observation, REMOVED_TOOLS
        names = ["help", "state_hypothesis", *getattr(self, "operations", ()),
                 "observe" if self.visual_only else "read_instruments", "submit"]
        return help_observation(self, {"tools": [name for name in names if name not in REMOVED_TOOLS]})

    def help(self) -> dict[str, Any]:
        self._call("help", {})
        return self._result("help", ToolResult(True, "available titration tools", self._public_help()))

    def prepare_sample(self) -> dict[str, Any]:
        self._call("prepare_sample", {})
        if len(self._samples) >= MAX_SAMPLES:
            return self._result("prepare_sample", ToolResult(False, f"at most {MAX_SAMPLES} samples per episode"))
        sample_id = len(self._samples)
        initial_ph = self._model.ph(0.0)
        sample = {
            "prepared_sequence": self._sequence,
            "sample_id": sample_id,
            "indicator": None,
            "initial_reading_ml": self._model.initial_burette_reading(sample_id),
            "initial_ph_true": initial_ph,
            "initial_ph_display": self._model.ph_meter_reading(initial_ph, sample_id=sample_id, reading=0),
            "delivered_ml": 0.0,
            "readings": [],
            "observed_readings": [],
        }
        self._samples.append(sample)
        sample["reading_id"]=self._store(sample,None)
        return self._result("prepare_sample", ToolResult(True, "fresh aliquot pipetted, burette refilled", self._sample_observation(sample)))

    def _sample_observation(self, sample: dict[str, Any]) -> dict[str, Any]:
        return {
            "reading_id":sample["reading_id"],
            "sample_id": int(sample["sample_id"]),
            "aliquot_ml": ALIQUOT_ML,
            "diluent_water_ml": DILUENT_WATER_ML,
            "burette_reading_ml": round(float(sample["initial_reading_ml"]), 2),
            "ph": float(sample["initial_ph_display"]),
        }

    def add_indicator(self, indicator: str) -> dict[str, Any]:
        args = {"indicator": str(indicator)}
        self._call("add_indicator", args)
        sample = self._current()
        if sample is None:
            return self._result("add_indicator", ToolResult(False, "prepare a sample first"))
        if args["indicator"] not in INDICATORS:
            return self._result("add_indicator", ToolResult(False, f"indicator must be one of {', '.join(INDICATORS)}"))
        if sample["indicator"] is not None:
            return self._result("add_indicator", ToolResult(False, "this sample already contains an indicator"))
        sample["indicator"] = args["indicator"]
        return self._result(
            "add_indicator",
            ToolResult(True, "three drops of indicator added", self._indicator_observation(sample)),
        )

    def _indicator_observation(self, sample: dict[str, Any]) -> dict[str, Any]:
        ph = sample["readings"][-1]["ph_true"] if sample["readings"] else sample["initial_ph_true"]
        return {
            "sample_id": int(sample["sample_id"]),
            "indicator": sample["indicator"],
        }

    def add_titrant(self, volume_ml: float) -> dict[str, Any]:
        args = {"volume_ml": volume_ml}
        self._call("add_titrant", args)
        sample = self._current()
        if sample is None:
            return self._result("add_titrant", ToolResult(False, "prepare a sample first"))
        requested = args["volume_ml"]
        if isinstance(requested,bool) or not isinstance(requested,(int,float)):
            return self._result("add_titrant",ToolResult(False,"volume_ml must be a finite JSON number"))
        if not math.isfinite(requested) or not DROP_VOLUME_ML - 1e-9 <= requested <= MAX_SINGLE_ADDITION_ML:
            return self._result(
                "add_titrant",
                ToolResult(False, f"volume_ml must be between {DROP_VOLUME_ML:g} and {MAX_SINGLE_ADDITION_ML:g} mL"),
            )
        requested = round(round(requested / DROP_VOLUME_ML) * DROP_VOLUME_ML, 2)
        addition = len(sample["readings"]) + 1
        delivered = self._model.delivered_volume(requested, sample_id=sample["sample_id"], addition=addition)
        reading = float(sample["initial_reading_ml"]) + float(sample["delivered_ml"]) + delivered
        if reading > BURETTE_CAPACITY_ML:
            return self._result(
                "add_titrant",
                ToolResult(False, "the burette would pass the 50.00 mL mark; prepare a new sample"),
            )
        sample["delivered_ml"] = float(sample["delivered_ml"]) + delivered
        ph_true = self._model.ph(sample["delivered_ml"])
        row = {
            "sequence": self._sequence,
            "addition": addition,
            "requested_ml": requested,
            "delivered_ml": float(sample["delivered_ml"]),
            "burette_reading_ml": round(reading, 2),
            "burette_level_ml": reading,
            "ph_true": ph_true,
            "ph_display": self._model.ph_meter_reading(ph_true, sample_id=sample["sample_id"], reading=addition),
            "color": indicator_color(sample["indicator"], ph_true)["name"],
        }
        # One stored instrument snapshot is faulty, across both tracks. Further
        # photographs of it remain identical; a fresh aliquot provides a recheck.
        endpoint = self._model.truth()["equivalence_volumes_ml"][0]
        if self._difficulty in ('L2', 'L4') and self._anomaly is None and row["delivered_ml"] >= endpoint - 0.5 + 0.2*event_index(self.seed, self.task_id):
            row["ph_display"] = round(float(np.clip(row["ph_display"] + self._fault_offset, 0, 14)), 2)
            self._anomaly = {"sample_id": sample["sample_id"], "addition": addition,
                             "delivered_ml": row["delivered_ml"], "sequence": self._sequence}
        sample["readings"].append(row)
        row["reading_id"]=self._store(sample,row)
        return self._result("add_titrant", ToolResult(True, "titrant dispensed and solution stirred", self._reading_observation(sample, row)))

    def _reading_observation(self, sample: dict[str, Any], row: dict[str, Any]) -> dict[str, Any]:
        return {
            "sample_id": int(sample["sample_id"]),
            "reading_id":row["reading_id"],
            "requested_ml": float(row["requested_ml"]),
            "burette_reading_ml": float(row["burette_reading_ml"]),
            "ph": float(row["ph_display"]),
        }

    def read_instruments(self) -> dict[str, Any]:
        self._call("read_instruments", {})
        sample = self._current()
        if sample is None:
            return self._result("read_instruments", ToolResult(False, "prepare a sample first"))
        if not sample["readings"]:
            return self._result("read_instruments", ToolResult(True, "instrument readings", self._sample_observation(sample)))
        return self._result(
            "read_instruments",
            ToolResult(True, "instrument readings", self._reading_observation(sample, sample["readings"][-1])),
        )

    def submit(self, model_family: str, acid_concentration_M: float, pka_values: list[float], equivalence_volumes_ml: list[float], recommended_indicator: str, measurements: list[dict[str, Any]]=None, reasoning: str='', second_component_concentration_M: float | None=None) -> dict[str, Any]:
        args=dict(model_family=model_family,acid_concentration_M=acid_concentration_M,
            second_component_concentration_M=second_component_concentration_M,pka_values=pka_values,
            equivalence_volumes_ml=equivalence_volumes_ml,recommended_indicator=recommended_indicator,
            measurements=measurements,reasoning=reasoning)
        self._call('submit',args)
        from .evaluator import submission_problem
        problem=submission_problem(args)
        if problem:return self._result('submit',ToolResult(False,problem))
        self._submitted_answer=copy.deepcopy(args)
        return self._result('submit',ToolResult(True,'titration conclusion submitted',dict(submitted=True)))

    def _store(self,sample,row):
        rid=f'{self._episode}-r{len(self._displayed):04d}'
        self._displayed.append(dict(reading_id=rid,sample_id=sample['sample_id'],
            burette_reading_ml=float(row['burette_reading_ml'] if row else sample['initial_reading_ml']),
            ph=float(row['ph_display'] if row else sample['initial_ph_display']),
            sequence=self._sequence,addition=len(sample['readings'])))
        return rid

    def privileged_reference_readings(self):
        mark(self,[r['reading_id']+':'+v for r in self._displayed for v in ('burette','ph_meter')])
        return copy.deepcopy(self._displayed)

    def reference_readings(self):raise ValueError('explicit privileged_reference_readings required for CPU oracle')

    def state_hypothesis(self,statement,prediction=''):
        from .validation import FIELDS
        value=parse_prediction(prediction,FIELDS)
        if str(prediction).lstrip().startswith('{') and value is None:
            self._call('state_hypothesis',dict(statement=statement,prediction=prediction))
            return self._result('state_hypothesis',ToolResult(False,'provide exact finite prediction JSON'))
        if value is not None and (value['sample_id']!=len(self._samples) or any(p['sample_id']==value['sample_id'] for p in self.predictions)):
            self._call('state_hypothesis',dict(statement=statement,prediction=prediction))
            return self._result('state_hypothesis',ToolResult(False,'prediction must name the next unprepared, uncommitted aliquot'))
        response=super().state_hypothesis(statement,prediction)
        if value is not None and response['success']:
            self.predictions.append(dict(value,lock_sequence=self._sequence,obtained_ids=[r['reading_id'] for r in self._displayed if self.snapshot_received(r['reading_id'])]))
        return response

    def snapshot_received(self,rid):return all(received(self,rid+':'+v) for v in ('burette','ph_meter'))

    def on_capture_prepared(self,name,arguments,observation):
        rid=self._displayed[-1]['reading_id'] if self._displayed else None;entries=[]
        for f in [observation]+list(observation.get('frames',[])):
            view=f.get('view') or f.get('camera')
            if rid and f.get('image_path') and view in ('burette','ph_meter'):
                entries.append((str(Path(f['image_path']).resolve()),rid+':'+view))
        self._prepared_capture=(name,copy.deepcopy(arguments),entries)

    def on_model_images_selected(self,name,arguments,selected_images):
        pending=getattr(self,'_prepared_capture',None);self._prepared_capture=None
        if not pending or pending[:2]!=(name,arguments):return
        paths={str(Path(f['image_path']).resolve()) for f in selected_images if f.get('image_path')}
        self._queued_visual_receipts.update(rid for path,rid in pending[2] if path in paths)

    def on_model_inputs_delivered(self):mark(self,self._queued_visual_receipts);self._queued_visual_receipts.clear()

    def scene_state(self) -> dict[str, Any]:
        sample = self._current()
        if sample is None:
            return {"has_sample": False, "burette_level_ml": 0.0, "beaker_volume_ml": 0.0}
        last = sample["readings"][-1] if sample["readings"] else None
        ph_true = last["ph_true"] if last else sample["initial_ph_true"]
        # Paired benchmark uses potentiometric evidence only. Do not expose true
        # pH through indicator colour, especially when the stored LCD is faulty.
        color = indicator_color(None, ph_true)
        return {
            "has_sample": True,
            "sample_id": int(sample["sample_id"]),
            "addition": int(last["addition"]) if last else 0,
            "burette_level_ml": float(last["burette_reading_ml"]) if last else float(sample["initial_reading_ml"]),
            "beaker_volume_ml": ALIQUOT_ML + DILUENT_WATER_ML + float(sample["delivered_ml"]),
            "ph_display": float(last["ph_display"]) if last else float(sample["initial_ph_display"]),
            "indicator": sample["indicator"],
            "solution_rgb": list(color["rgb"]),
            "solution_strength": float(color["strength"]),
            "last_requested_ml": float(last["requested_ml"]) if last else 0.0,
        }

    def truth(self) -> dict[str, Any]:
        return {**self._model.truth(), "anomaly": self._anomaly}


class TitrationVisualLab(TitrationLab):
    """RGB-only track: burette, pH and colour values never enter model-visible results."""

    visual_only = True

    def help(self) -> dict[str, Any]:
        self._call("help", {})
        public = self._public_help()
        public["tools"] = ["state_hypothesis", "prepare_sample", "add_indicator", "add_titrant", "observe", "submit"]
        public["measurement_source"] = (
            "Use pH and burette readings only. Solution colour is fixed neutral and carries no endpoint evidence. "
            "Isaac RGB close-ups of the burette meniscus, the pH-meter LCD and the beaker; "
            "prepare_sample and add_titrant return these three views automatically"
        )
        public["numeric_readings_available"] = False
        return self._result("help", ToolResult(True, "available visual titration tools", public))

    @staticmethod
    def _strip(observation: dict[str, Any]) -> dict[str, Any]:
        hidden = {"burette_reading_ml", "ph", "solution_color"}
        stripped = {key: value for key, value in observation.items() if key not in hidden}
        stripped["numeric_readings_available"] = False
        return stripped

    def _sample_observation(self, sample):
        return self._strip(super()._sample_observation(sample))

    def _indicator_observation(self, sample):
        return self._strip(super()._indicator_observation(sample))

    def _reading_observation(self, sample, row):
        return self._strip(super()._reading_observation(sample, row))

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
        return self._result(
            "observe",
            ToolResult(True, "Isaac titration-bench RGB observation requested", {"camera": args["view"], "numeric_readings_available": False}),
        )

    def capture_request(self, name, arguments, result):
        if not result.get("success"):
            return None
        sample = self._current()
        if name in {"prepare_sample", "add_titrant"} and sample is not None:
            suffix = f"s{sample['sample_id']}_a{len(sample['readings']):02d}"
            return {"view": "readout", "views": list(READOUT_VIEWS), "tag": f"readout_{suffix}", "capture_mode": "views"}
        if name == "add_indicator":
            return {"view": "beaker", "tag": "indicator", "capture_mode": "single"}
        if name == "observe":
            view = str(arguments.get("view") or "readout")
            if view == "readout":
                return {"view": "readout", "views": list(READOUT_VIEWS), "tag": str(arguments.get("tag") or "bench"), "capture_mode": "views"}
            return {"view": view, "tag": str(arguments.get("tag") or view), "capture_mode": "single"}
        return None

    def on_capture_succeeded(self, name, arguments, observation):
        sample = self._current()
        if sample is None:
            return
        # Capture success alone does not establish a model receipt.
        return

    def render_readout_capture(self, tag: str = "readout") -> dict[str, Any]:
        """Offline calibrated fallback used by tests and review tooling."""

        if not SAFE_TAG.fullmatch(str(tag)):
            raise ValueError("tag must be a safe filename")
        path = self.frame_dir / f"{len(list(self.frame_dir.glob('*.png'))):03d}_{tag}.png"
        render_readout_png(path, self.scene_state())
        return {"camera": "readout", "image_path": str(path), "mime_type": "image/png", "visual_measurement_only": True}


def create_lab(*, seed: int, output_dir: str | Path, difficulty: str | None = None) -> TitrationLab:
    return TitrationLab(seed=seed, output_dir=output_dir, difficulty=difficulty)


def create_visual_lab(*, seed: int, output_dir: str | Path, difficulty: str | None = None) -> TitrationVisualLab:
    return TitrationVisualLab(seed=seed, output_dir=output_dir, difficulty=difficulty)


# ---------------------------------------------------------------------------
# Reference agent.  It only uses what an experimenter can read: the burette
# and pH meter (numeric in the CLI track; in the visual track the privileged
# ``samples`` record, the renderer inputs, stands in for a perfect reader of the
# RGB instruments).  It reports every reading it used, scout included.


def _readings(lab: TitrationLab, sample_id: int) -> list[tuple[float, float]]:
    sample = lab.samples[sample_id]
    rows = [(0.0, float(sample["initial_ph_display"]))]
    for row in sample["readings"]:
        rows.append((float(row["burette_reading_ml"]) - float(sample["initial_reading_ml"]), float(row["ph_display"])))
    return rows


def _jumps(points: list[tuple[float, float]], *, min_slope: float = 0.8, separation_ml: float = 3.0) -> list[float]:
    """Return volumes of steepest pH rise, one per resolvable jump."""

    candidates = []
    for (v0, p0), (v1, p1) in zip(points, points[1:]):
        # The first millilitre of a weak acid forms its buffer and rises
        # quickly without being an equivalence point.
        if v1 - v0 <= 1e-6 or v0 < 1.0:
            continue
        slope = (p1 - p0) / (v1 - v0)
        if slope >= min_slope:
            candidates.append((0.5 * (v0 + v1), slope))
    jumps: list[tuple[float, float]] = []
    for volume, slope in candidates:
        if jumps and volume - jumps[-1][0] < separation_ml:
            if slope > jumps[-1][1]:
                jumps[-1] = (volume, slope)
        else:
            jumps.append((volume, slope))
    return [volume for volume, _ in jumps]


def _titrate(lab: TitrationLab, *, targets: list[float] | None, window_ml: float, step_ml: float) -> int:
    prepared = lab.prepare_sample()
    sample_id = int(prepared["observation"]["sample_id"])
    lab.add_indicator("phenolphthalein")
    delivered = 0.0
    if targets is None:
        while True:
            result = lab.add_titrant(1.0)
            if not result["success"]:
                break
            points = _readings(lab, sample_id)
            delivered, ph = points[-1]
            if ph >= 11.5 or lab.samples[sample_id]["initial_reading_ml"] + delivered > 48.5:
                break
        return sample_id
    for target in sorted(targets):
        while target - window_ml - delivered > 0.3:
            gap = target - window_ml - delivered
            lab.add_titrant(min(MAX_SINGLE_ADDITION_ML, max(DROP_VOLUME_ML, round(gap / DROP_VOLUME_ML) * DROP_VOLUME_ML)))
            delivered = _readings(lab, sample_id)[-1][0]
        while delivered < target + window_ml:
            if not lab.add_titrant(step_ml)["success"]:
                return sample_id
            delivered = _readings(lab, sample_id)[-1][0]
    while delivered < max(targets) + 2.2:
        if not lab.add_titrant(1.0)["success"]:
            break
        delivered = _readings(lab, sample_id)[-1][0]
    return sample_id


def _fit_pkas(points, composition_factory, grids) -> list[float]:
    best = None
    for values in grids:
        composition = composition_factory(*values)
        error = sum((solution_ph(composition, volume) - ph) ** 2 for volume, ph in points)
        if best is None or error < best[0]:
            best = (error, values)
    return list(best[1])


def _refine(points, composition_factory, initial: list[float], spans: list[float]) -> list[float]:
    values = list(initial)
    for span in spans:
        axes = [np.linspace(value - span, value + span, 9) for value in values]
        grids = [tuple(item) for item in np.array(np.meshgrid(*axes)).reshape(len(values), -1).T]
        values = _fit_pkas(points, composition_factory, grids)
    return values


def _legacy_reference_solve(lab: TitrationLab) -> dict[str, Any]:
    lab.state_hypothesis(
        "the unknown is a monoprotic acid with one sharp equivalence point",
        "a scouting titration in 1 mL steps shows a single steep pH jump",
    )
    scout = _titrate(lab, targets=None, window_ml=0.0, step_ml=1.0)
    rough = _jumps(_readings(lab, scout), min_slope=0.6, separation_ml=2.5)
    dense_ids = [_titrate(lab, targets=rough, window_ml=1.1, step_ml=0.20)]
    first = _jumps(_readings(lab, dense_ids[0]), min_slope=1.0, separation_ml=2.5)
    refined = first if len(first) == len(rough) else rough
    scout_points = _readings(lab, scout)
    if len(first) != len(rough):
        refined = first
    # Cross-sample curve residuals expose an isolated display glitch, including
    # one at the genuine jump. Do not classify an acid from one suspect point.
    independent = _readings(lab, dense_ids[0])
    discrepancies = [abs(ph - float(np.interp(v, *zip(*independent))))
                     for v, ph in scout_points if v < min(rough) - 0.7 or v > max(rough) + 0.7]
    if len(first) != len(rough) or (discrepancies and max(discrepancies) > 0.8):
        lab.state_hypothesis("an isolated pH display may distort the scouting curve",
                             "an independent endpoint-resolved aliquot tests the scouting curve")
    estimates = []
    for sample_id in dense_ids:
        found = _jumps(_readings(lab, sample_id), min_slope=1.0, separation_ml=2.5)
        if len(found) == len(refined):
            estimates.append(found)
    volumes = [float(value) for value in np.mean(np.asarray(estimates or [refined]), axis=0)]

    # Buffer-region fits use every titration, including the coarse scout.
    dense_points = [point for sample_id in [scout, *dense_ids] for point in _readings(lab, sample_id)]
    second = None
    if len(volumes) == 1:
        concentration = TITRANT_CONCENTRATION_M * volumes[0] / ALIQUOT_ML
        strong_start = solution_ph(AcidComposition("strong_monoprotic", strong_acid_M=concentration), 0.0)
        measured_start = float(np.mean([_readings(lab, sample_id)[0][1] for sample_id in dense_ids]))
        buffer = [point for point in dense_points if 0.1 * volumes[0] < point[0] < 0.9 * volumes[0]]
        if measured_start - strong_start > 0.35:
            family = "weak_monoprotic"
            factory = lambda pka: AcidComposition("weak_monoprotic", weak_acid_M=concentration, weak_pka=pka)
            pkas = _refine(buffer, factory, [7.0], [5.0, 0.6, 0.08])
        else:
            family, pkas = "strong_monoprotic", []
    else:
        first_volume, second_volume = volumes
        if abs((second_volume - first_volume) / first_volume - 1.0) < 0.12:
            family = "diprotic"
            concentration = TITRANT_CONCENTRATION_M * (first_volume + second_volume / 2.0) / (2.0 * ALIQUOT_ML)
            factory = lambda pka1, pka2: AcidComposition(
                "diprotic", diprotic_acid_M=concentration, diprotic_pka1=pka1, diprotic_pka2=pka2
            )
            buffer = [point for point in dense_points if point[0] < 0.95 * second_volume]
            pkas = _refine(buffer, factory, [3.5, 7.5], [1.5, 0.4, 0.06])
        else:
            family = "strong_weak_mixture"
            concentration = TITRANT_CONCENTRATION_M * first_volume / ALIQUOT_ML
            second = TITRANT_CONCENTRATION_M * (second_volume - first_volume) / ALIQUOT_ML
            factory = lambda pka: AcidComposition(
                "strong_weak_mixture", strong_acid_M=concentration, weak_acid_M=second, weak_pka=pka
            )
            buffer = [point for point in dense_points if first_volume + 0.5 < point[0] < 0.95 * second_volume]
            pkas = _refine(buffer, factory, [7.0], [5.0, 0.6, 0.08])
        lab.state_hypothesis(
            "the acid system releases protons in two resolvable stages",
            "the ratio of the two titrant segments distinguishes a diprotic acid from a strong/weak mixture",
        )
    if family != 'strong_monoprotic':
        # Joint interval fit corrects endpoint-midpoint bias in short weak stages.
        # These are only the paired public displays held by the reference facade.
        from .inference import witness
        basis=[]
        for sample_id in [scout,*dense_ids]:
            basis.extend(dict(sample_id=sample_id,volume=v,ph=p) for v,p in _readings(lab,sample_id))
        supported=witness(basis,family)
        if supported:
            concentration=supported['acid_concentration_M'];second=supported['second_component_concentration_M']
            pkas=supported['pka_values'];volumes=supported['equivalence_volumes_ml']
    if family == "strong_monoprotic":
        fitted = AcidComposition("strong_monoprotic", strong_acid_M=concentration)
        residuals = [abs(solution_ph(fitted, v) - ph) for v, ph in scout_points
                     if abs(v - volumes[0]) > 0.15]
        if residuals and max(residuals) > 0.8:
            lab.state_hypothesis("the replicated strong-acid curve rejects an isolated pH display",
                                 "fresh aliquots recover one neutral equivalence point")
    if family != "strong_monoprotic":
        fitted = factory(*pkas)
        if family == "diprotic":
            targets = [.5 * volumes[0], .5 * (volumes[0] + volumes[1])]
        else:
            lo = volumes[0] if family == "strong_weak_mixture" else 0.
            targets = [lo + fraction * (volumes[-1] - lo) for fraction in (.35, .65)]
        targets = [round(round(v / DROP_VOLUME_ML) * DROP_VOLUME_ML, 2) for v in targets]
        next_sample = len(lab.samples)
        lab.state_hypothesis("the revised charge balance predicts an independent aliquot's buffer regions",
            json.dumps({"sample_id": next_sample, "volume_1_ml": targets[0], "ph_1": solution_ph(fitted, targets[0]),
                        "volume_2_ml": targets[1], "ph_2": solution_ph(fitted, targets[1])}))
        lab.prepare_sample()
        delivered = 0.
        for target in targets:
            # Approach below target, then correct using the displayed burette.
            lab.add_titrant(target - delivered - .35)
            sample = lab.samples[-1]
            delivered = sample["readings"][-1]["burette_reading_ml"] - sample["initial_reading_ml"]
            lab.add_titrant(max(DROP_VOLUME_ML, target - delivered))
            sample = lab.samples[-1]
            delivered = sample["readings"][-1]["burette_reading_ml"] - sample["initial_reading_ml"]
    measurements = []
    for sample in lab.samples:
        start = {"burette_reading_ml": sample["initial_reading_ml"], "ph_display": sample["initial_ph_display"]}
        for row in [start, *sample["readings"]]:
            measurements.append({
                "sample_id": int(sample["sample_id"]),
                "burette_reading_ml": float(row["burette_reading_ml"]),
                "ph": float(row["ph_display"]),
            })
    return lab.submit(
        model_family=family,
        acid_concentration_M=float(concentration),
        second_component_concentration_M=second,
        pka_values=[round(float(value), 3) for value in pkas],
        equivalence_volumes_ml=[round(value, 3) for value in volumes],
        recommended_indicator="bromothymol_blue" if family == "strong_monoprotic" else "phenolphthalein",
        measurements=measurements,
        reasoning="independent scouting and one endpoint-resolved titration; parameters fitted to the charge balance",
    )


__all__ = [
    "TitrationLab",
    "TitrationVisualLab",
    "create_lab",
    "create_visual_lab",
    "evaluate_episode",
    "reference_solve",
]


def reference_solve(lab,alternative=False,submit=True):
    """Public-display facade; the old fitting helpers see no internal sample state."""
    class Displays:
        visual_only=False
        def __init__(self):self.samples=[];self.answer=None;self.readings=[]
        def prepare_sample(self):
            r=lab.prepare_sample()
            if r['success']:
                row=self.receive(r)
                while len(self.samples)<row['sample_id']:self.samples.append(dict(sample_id=len(self.samples),initial_reading_ml=0.,initial_ph_display=0.,readings=[]))
                self.samples.append(dict(sample_id=row['sample_id'],initial_reading_ml=row['burette_reading_ml'],initial_ph_display=row['ph'],readings=[]))
            return r
        def receive(self,r):
            if lab.visual_only:
                rid=r['observation']['reading_id'];row=next(x for x in lab.privileged_reference_readings() if x['reading_id']==rid)
            else:row=r['observation']
            row={k:row[k] for k in ('reading_id','sample_id','burette_reading_ml','ph')};self.readings.append(row);return row
        def add_titrant(self,volume_ml):
            if alternative and len(self.samples)==1 and volume_ml==1.:volume_ml=.9
            r=lab.add_titrant(volume_ml)
            if r['success']:
                row=self.receive(r);self.samples[-1]['readings'].append(dict(burette_reading_ml=row['burette_reading_ml'],ph_display=row['ph']))
            return r
        def add_indicator(self,indicator):return lab.add_indicator(indicator)
        def state_hypothesis(self,statement,prediction=''):return lab.state_hypothesis(statement,prediction)
        def submit(self, **answer):
            if answer['model_family']=='strong_monoprotic':
                _titrate(self,targets=answer['equivalence_volumes_ml'],window_ml=.8,step_ml=.25)
            answer['measurements']=copy.deepcopy(self.readings);self.answer=answer
            return lab.submit(**answer) if submit else dict(success=True)
    displays=Displays();_legacy_reference_solve(displays);return displays.answer


# Current developer reference: fitted displays, current public final submission.
from phybench.robot_free.current_reference import current_reference as _current_reference
reference_solve = _current_reference(reference_solve)
