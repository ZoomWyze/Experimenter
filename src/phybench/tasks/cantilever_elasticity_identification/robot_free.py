"""Event-based numerical and image-only labs for the cantilever task."""
from __future__ import annotations

import uuid
import copy
from pathlib import Path
from phybench.robot_free.measured_lab import MeasuredLab, number
from .model import (CantileverElasticityIdentificationModel as Model, WIDTH_MM, LENGTHS_MM,
                    LOADS_N, deflection_mm)
from .evaluator import evaluate_episode
from .contract import TASK_PROMPT, SUBMISSION_CONTRACT
from phybench.core.outcomes import OutcomeLabMixin
from phybench.core.prospective import ProspectiveLab
from phybench.robot_free.evidence_receipts import MeasuredEvidenceReceipts, mark

VISUAL_VIEWS = ("overview", "caliper", "length_scale", "load_cell", "dial_gauge", "beam")


class CantileverLab(ProspectiveLab, MeasuredEvidenceReceipts, OutcomeLabMixin, MeasuredLab):
    def private_measurement_targets(self):
        from .measurement_targets import private_measurement_targets
        return private_measurement_targets(self)

    difficulties = ("L1", "L2", "L3", "L4")
    task_id = "cantilever_elasticity_identification"
    measurement_units = {"width_mm": "mm", "thickness_mm": "mm", "length_mm": "mm",
                         "load_n": "N", "zero_mm": "mm", "deflection_mm": "mm"}
    measurement_views = {"width_mm": "caliper", "thickness_mm": "caliper", "length_mm": "length_scale",
                         "load_n": "load_cell", "zero_mm": "dial_gauge", "deflection_mm": "dial_gauge"}
    views = VISUAL_VIEWS
    instrument_views = ("caliper", "length_scale", "load_cell", "dial_gauge", "beam")
    operations = ("measure_geometry", "set_length", "set_load", "unload", "acquire_deflection", "commit_prediction")

    def __init__(self, *, seed, output_dir, difficulty=None):
        super().__init__(seed=seed, output_dir=output_dir, difficulty=difficulty)
        self._model = Model(seed=seed, difficulty=difficulty)
        self._episode_id = uuid.uuid4().hex
        self._commitments = []
        self._loaded_conditions = set()
        self.length_id = self.load_id = None
        self.length_mm = None
        self.load_n = None
        self.zero_id = None
        self.loaded_lengths = set()
        self.calibration_lengths = set()
        self.prediction = None
        self.prediction_length = None
        self._prediction_locked = False

    def _record(self, instrument, value, unit, **condition):
        step = 1. if instrument == 'length_mm' else .01
        value = round(round(value / step) * step, 2)
        row = super()._record(instrument, value, unit, **condition)
        row['reading_id'] = f"{self._episode_id}:{len(self._displayed)-1}"
        return row

    def _public_rows(self, rows):
        if not self.visual_only:
            mark(self, [r['reading_id'] for r in rows])
        return super()._public_rows(rows)

    def public_setup(self):
        return {**self._model.public, 'goal': TASK_PROMPT,
                'submission_contract': SUBMISSION_CONTRACT}

    def measure_geometry(self):
        def action():
            self._record("width_mm", WIDTH_MM, "mm")
            self._record("thickness_mm", self._model.thickness_mm, "mm")
        return self._operation("measure_geometry", {}, action)

    def set_length(self, length_mm):
        def action():
            if self.load_n is not None:
                raise ValueError("remove the load before changing the free length")
            self.length_mm = number(length_mm, min(LENGTHS_MM), max(LENGTHS_MM), "length_mm")
            if self.length_mm not in LENGTHS_MM:
                raise ValueError("choose one marked free length")
            self.length_id = self._record("length_mm", self.length_mm, "mm")["reading_id"]
            self.load_id = None
            self.load_n = None
            self.zero_id = None
        return self._operation("set_length", {"length_mm": length_mm}, action)

    def set_load(self, load_n):
        def action():
            if self.length_mm is None:
                raise ValueError("select a free length first")
            if self.load_n is not None:
                raise ValueError("unload and acquire a new zero before changing load")
            self.load_n = number(load_n, min(LOADS_N), max(LOADS_N), "load_n")
            if self.load_n not in LOADS_N:
                raise ValueError("choose one calibrated load")
            self.load_id = self._record("load_n", self.load_n, "N")["reading_id"]
            self._loaded_conditions.add((self.length_mm,self.load_n))
        return self._operation("set_load", {"load_n": load_n}, action)

    def unload(self):
        def action():
            if self.length_mm is None:
                raise ValueError("select a free length first")
            self.load_n = None
            self.zero_id = self._record("zero_mm", 0.0, "mm", length_mm=self.length_mm)["reading_id"]
        return self._operation("unload", {}, action)

    def acquire_deflection(self):
        def action():
            if self.length_mm is None or self.load_n is None or self.zero_id is None:
                raise ValueError("select length and load and record an unloaded zero first")
            acquisition_index = sum(1 for r in self._displayed if r['instrument'] == 'deflection_mm')
            row = self._record("deflection_mm", self._model.display(self.load_n, self.length_mm,
                              len(self._displayed), acquisition_index=acquisition_index), "mm", length_mm=self.length_mm,
                              load_n=self.load_n, zero_id=self.zero_id,
                              length_id=self.length_id, load_id=self.load_id)
            self.loaded_lengths.add(self.length_mm)
            if self.prediction_length != self.length_mm:
                self.calibration_lengths.add(self.length_mm)
            return {"reading_id": row["reading_id"]}
        return self._operation("acquire_deflection", {}, action)

    def commit_prediction(self, length_mm, deflection_mm, load_n=1.0):
        def action():
            from phybench.core.outcomes import require_numbers
            problem=require_numbers(dict(length_mm=length_mm,deflection_mm=deflection_mm,load_n=load_n),('length_mm','deflection_mm','load_n'))
            if problem:raise ValueError(problem)
            length=number(length_mm,min(LENGTHS_MM),max(LENGTHS_MM),'length_mm')
            load=number(load_n,min(LOADS_N),max(LOADS_N),'load_n')
            prediction=number(deflection_mm,0.,12.,'deflection_mm')
            if length not in LENGTHS_MM or load not in LOADS_N:
                raise ValueError('choose a marked length and calibrated load')
            from .evidence import obtained
            acquired=[r for r in obtained(self) if r['instrument']=='deflection_mm']
            all_generated=[r for r in self._displayed if r['instrument']=='deflection_mm']
            if (length,load) in self._loaded_conditions:
                raise ValueError('prediction condition must not have been acquired before')
            if len({r['length_mm'] for r in acquired if r['length_mm']!=length})<2:
                raise ValueError('obtain at least two calibration lengths before prediction')
            if not self._commitments and any(l==length for l,p in self._loaded_conditions):
                raise ValueError('the first validation length must be previously unloaded')
            self.prediction_length,self.prediction=length,prediction
            self._prediction_locked=True
            self._commitments.append(dict(sequence=self._sequence,length_mm=length,load_n=load,
                deflection_mm=prediction,basis_ids=[r['reading_id'] for r in obtained(self)]))
        return self._operation('commit_prediction',dict(length_mm=length_mm,deflection_mm=deflection_mm,load_n=load_n),action)

    def submit(self, young_modulus_gpa, clamp_stiffness_nm_per_rad, measurements=None, reasoning='', clamp_regime='near_rigid', measurement_assessment=None):
        answer=dict(young_modulus_gpa=young_modulus_gpa,clamp_stiffness_nm_per_rad=clamp_stiffness_nm_per_rad,
                    clamp_regime=clamp_regime,measurements=measurements,reasoning=reasoning,measurement_assessment=measurement_assessment)
        def action():
            from .evaluator import submission_problem
            problem=submission_problem(answer)
            if problem:raise ValueError(problem)
            self._submitted_answer=copy.deepcopy(answer)
            return {'submitted':True}
        return self._operation('submit',answer,action)

    def truth(self):
        return {**self._model.truth(), "anomaly_id": (None if self._model.anomaly_id is None else f"{self._episode_id}:{self._model.anomaly_id}"), "prediction_mm": self.prediction,
                "prediction_length_mm": self.prediction_length}

    def scene_state(self):
        actual = deflection_mm(self.load_n,self.length_mm,WIDTH_MM,self._model.thickness_mm,
            self._model.modulus_gpa,self._model.clamp_nm_per_rad) if self.load_n and self.length_mm else 0.
        clamp = 1000*self.load_n*(self.length_mm/1000)**2/self._model.clamp_nm_per_rad if self.load_n and self.length_mm else 0.
        return {'physical_tip_deflection_mm':actual,'clamp_tip_deflection_mm':clamp,"free_length_mm": self.length_mm or 100.0, "load_n": self.load_n or 0.0,
                "thickness_mm": self._model.thickness_mm,
                "instrument_records": list(self._displayed)}


class CantileverVisualLab(CantileverLab):
    visual_only = True


def create_lab(*, seed, output_dir, difficulty=None):
    return CantileverLab(seed=seed, output_dir=output_dir, difficulty=difficulty)


def create_visual_lab(*, seed, output_dir, difficulty=None):
    return CantileverVisualLab(seed=seed, output_dir=output_dir, difficulty=difficulty)


def reference_solve(lab):
    from .reference import solve
    return solve(lab)


DEMO_SHOTS = {"measure_geometry": ("caliper",), "set_length": ("length_scale", "beam"),
              "set_load": ("load_cell", "beam"), "acquire_deflection": ("dial_gauge", "beam")}


# Current developer reference: fitted displays, current public final submission.
from phybench.robot_free.current_reference import current_reference as _current_reference
reference_solve = _current_reference(reference_solve)
