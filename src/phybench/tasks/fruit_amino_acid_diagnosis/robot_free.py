"""Event-recorded extraction, SPE fraction collection and assay operations."""
from __future__ import annotations
from phybench.robot_free.obtained_readings import ObtainedLab

import copy
from pathlib import Path

from phybench.robot_free.measured_lab import MeasuredLab, number
from .model import FAMILIES, PEAK_RESPONSE, SPIKE_UMOL, FruitPrepModel
from .contract import PUBLIC

VISUAL_VIEWS = ("overview", "extractor", "column", "sample_rack", "analyzer")
INSTRUMENT_VIEWS = ("extractor", "column", "sample_rack", "analyzer")


class FruitAminoAcidDiagnosisLab(ObtainedLab):
    def private_measurement_targets(self):
        from .measurement_targets import private_measurement_targets
        return private_measurement_targets(self)

    task_id = "fruit_amino_acid_diagnosis"
    difficulties = ("L1", "L2", "L3", "L4")
    views = VISUAL_VIEWS
    instrument_views = INSTRUMENT_VIEWS
    operations = ("take_sample", "extract_sample", "condition_column", "load_column",
                  "elute_column", "transfer_standard", "measure_peak", "measure_color", "take_aliquot", "dilute_sample", "start_validation")
    measurement_units = {"mass_g": "g", "volume_ml": "mL", "peak_area": "area units", "color_au": "AU"}
    measurement_views = {"mass_g": "extractor", "volume_ml": "column", "peak_area": "analyzer", "color_au": "analyzer"}

    def __init__(self, *, seed: int, output_dir: str | Path, difficulty: str | None = None):
        super().__init__(seed=seed, output_dir=output_dir, difficulty=difficulty)
        self._model = FruitPrepModel(self.seed, self.difficulty)
        self._config = self._model.config
        self.samples: list[dict] = []
        self.columns: list[dict] = []
        self.active_sample = None
        self.active_column = None
        self.active_view = "overview"
        self.phase = "diagnosis"
        self.validation_start = None

    def public_setup(self):return copy.deepcopy(PUBLIC)

    def help(self):
        return super().help()

    def _sample(self, sample_id):
        if isinstance(sample_id, bool) or not isinstance(sample_id, int) or not 0 <= sample_id < len(self.samples):
            raise ValueError("unknown sample_id")
        return self.samples[sample_id]

    def _new_sample(self, **fields):
        sample_id = len(self.samples)
        self.samples.append({"id": sample_id, "amount": 0.0, "native": 0.0, "spike": 0.0, "pigment": 0.0, "stage": "blank",
                             "root": None, "spikes": [], "evidence_ids": [], "volume": 5.0, "matrix": False,
                             "processed": False, "phase": self.phase, **fields})
        self.samples[-1]["original_stage"] = self.samples[-1]["stage"]
        return self.samples[-1]

    def take_sample(self, source, mass_g=1.0):
        def action():
            if source not in ("fruit", "solvent_blank", "certified_standard"):
                raise ValueError("unknown sample source")
            mass = number(mass_g, .5, 1.5, "mass_g") if source == "fruit" else 0.0
            if source == "fruit" and abs(mass*100-round(mass*100))>1e-7:raise ValueError("mass_g must be a multiple of 0.01")
            if len(self.samples) >= 60:
                raise ValueError("sample rack is full")
            if source == "fruit":
                sample = self._new_sample(stage="raw", root=len(self.samples), mass=mass,
                    amount=self._model.analyte_per_g * mass, native=self._model.analyte_per_g * mass, pigment=self._model.pigment_per_g * mass,
                    matrix=True, volume=5.0)
            elif source == "certified_standard":
                sample = self._new_sample(stage="standard", root=None, amount=SPIKE_UMOL, spike=SPIKE_UMOL,
                    matrix=False, volume=0.5, spikes=[{"stage": "standard", "amount": SPIKE_UMOL}])
            else:
                sample = self._new_sample(stage="blank", root=None, matrix=False, volume=5.0)
            row = self._record("mass_g", mass if source == "fruit" else 0.0, "g", sample_id=sample["id"], source=source)
            sample["mass_id"] = row["reading_id"]
            sample["evidence_ids"] = [row["reading_id"]]
            self.active_sample = sample["id"]
            return {"sample_id": sample["id"], "source": source, "reading_id": row["reading_id"]}
        return self._operation("take_sample", {"source": source, "mass_g": mass_g}, action)

    def extract_sample(self, sample_id, method):
        def action():
            raw = self._sample(sample_id)
            if raw["stage"] not in ("raw", "residue") or raw["processed"]:
                raise ValueError("extraction requires unprocessed fruit or extraction residue")
            if method not in ("shake", "ultrasound"):
                raise ValueError("select shake or ultrasound extraction")
            if len(self.samples) + 2 > 60:
                raise ValueError("sample rack is full")
            eta = self._model.extraction_fraction(method, residue=raw["stage"] == "residue")
            native = raw["native"] * eta
            spike = raw["spike"] * .98
            extracted = native + spike
            pigment = raw["pigment"] * min(.94, eta + .08)
            raw["amount"] -= extracted
            raw["native"] -= native
            raw["spike"] -= spike
            raw["pigment"] -= pigment
            raw["processed"] = True
            extract = self._new_sample(stage="extract", root=raw["root"], amount=extracted, native=native, spike=spike,
                pigment=pigment, matrix=True, volume=5.0, parent=sample_id, method=method)
            residue = self._new_sample(stage="residue", root=raw["root"], amount=raw["amount"], native=raw["native"], spike=raw["spike"],
                pigment=raw["pigment"], matrix=True, volume=5.0, parent=sample_id, method=method)
            raw["amount"] = 0.0
            raw["native"] = raw["spike"] = 0.0
            raw["pigment"] = 0.0
            raw["stage"] = "spent"
            row = self._record("volume_ml", 5.0, "mL", sample_id=extract["id"], fraction="extract")
            dependencies = [*raw["evidence_ids"], row["reading_id"]]
            extract["evidence_ids"] = list(dependencies)
            residue["evidence_ids"] = list(dependencies)
            self.active_sample = extract["id"]
            return {"extract_sample_id": extract["id"], "residue_sample_id": residue["id"],
                    "reading_id": row["reading_id"], "method": method}
        return self._operation("extract_sample", {"sample_id": sample_id, "method": method}, action)

    def transfer_standard(self, sample_id, standard_id):
        def action():
            sample, standard = self._sample(sample_id), self._sample(standard_id)
            if standard["stage"] != "standard" or standard["amount"] <= 0:
                raise ValueError("source must be an unused certified standard")
            if sample["stage"] not in ("raw", "extract", "flowthrough", "eluate", "blank"):
                raise ValueError("standard cannot be added at this preparation stage")
            amount = standard["amount"]
            volume = standard["volume"]
            if sample["volume"]+volume>30:raise ValueError("liquid volume limit exceeded")
            standard["amount"] = 0.0
            standard["spike"] = 0.0
            standard["volume"] = 0.0
            standard["stage"] = "spent"
            sample["amount"] += amount
            sample["spike"] += amount
            sample["spikes"].append({"stage": sample["stage"], "amount": amount,
                                      "before_reading_count": len(self._displayed)})
            sample["volume"] += volume
            row = self._record("volume_ml", volume, "mL", sample_id=sample_id,
                               source_sample_id=standard_id, operation="standard_addition")
            sample["evidence_ids"] = list(dict.fromkeys([
                *sample["evidence_ids"], *standard["evidence_ids"], row["reading_id"]]))
            self.active_sample = sample_id
            return {"sample_id": sample_id, "standard_id": standard_id, "reading_id": row["reading_id"]}
        return self._operation("transfer_standard", {"sample_id": sample_id, "standard_id": standard_id}, action)

    def condition_column(self, ph, column_type):
        def action():
            value = number(ph, 2., 5., "pH")
            if column_type not in ("anion_exchange", "high_capacity"):
                raise ValueError("unknown cartridge chemistry")
            if len(self.columns) >= 12:
                raise ValueError("cartridge rack is full")
            cid = len(self.columns)
            self.columns.append({"id": cid, "ph": value, "type": column_type, "retained": 0.,
                "pigment": 0., "matrix_factor": 1., "loaded": False, "passes": 0, "root": None})
            row = self._record("volume_ml", 2.0, "mL", column_id=cid, operation="condition")
            self.columns[cid]["evidence_ids"] = [row["reading_id"]]
            self.active_column = cid
            return {"column_id": cid, "reading_id": row["reading_id"]}
        return self._operation("condition_column", {"ph": ph, "column_type": column_type}, action)

    def load_column(self, column_id, sample_id):
        def action():
            if isinstance(column_id, bool) or not isinstance(column_id, int) or not 0 <= column_id < len(self.columns):
                raise ValueError("unknown column_id")
            column, sample = self.columns[column_id], self._sample(sample_id)
            if column["loaded"] or sample["stage"] not in ("extract", "eluate"):
                raise ValueError("load an unused cartridge with an extract")
            if len(self.samples) >= 60:
                raise ValueError("sample rack is full")
            retained_fraction = self._model.retention_fraction(column["ph"])
            native = sample["native"] * (1 - retained_fraction)
            spike = sample["spike"] * (1 - retained_fraction)
            passed = native + spike
            passed_pigment = sample["pigment"] * self._model.pigment_fraction(column["type"])
            column["retained"] = sample["amount"] - passed
            column["native"] = sample["native"] - native
            column["spike"] = sample["spike"] - spike
            column["pigment"] = sample["pigment"] - passed_pigment
            column["root"] = sample["root"]
            volume = sample["volume"]
            sample["amount"] = 0.0
            sample["native"] = sample["spike"] = 0.0
            sample["volume"] = 0.0
            sample["pigment"] = 0.0
            sample["stage"] = "spent"
            column["loaded"] = True
            flow = self._new_sample(stage="flowthrough", root=column["root"], amount=passed, native=native, spike=spike,
                pigment=passed_pigment, matrix=True, volume=volume, parent=sample_id, column_id=column_id)
            row = self._record("volume_ml", volume, "mL", sample_id=flow["id"], fraction="flowthrough")
            column["evidence_ids"] = [*sample["evidence_ids"], *column["evidence_ids"]]
            flow["evidence_ids"] = [*column["evidence_ids"], row["reading_id"]]
            self.active_sample, self.active_column = flow["id"], column_id
            return {"flowthrough_sample_id": flow["id"], "reading_id": row["reading_id"]}
        return self._operation("load_column", {"column_id": column_id, "sample_id": sample_id}, action)

    def elute_column(self, column_id, strength, volume_ml=4.0):
        def action():
            if isinstance(column_id, bool) or not isinstance(column_id, int) or not 0 <= column_id < len(self.columns):
                raise ValueError("unknown column_id")
            column = self.columns[column_id]
            if not column["loaded"] or strength not in ("strong", "very_strong"):
                raise ValueError("load the column and select a supported eluent")
            volume = number(volume_ml, 1., 8., "volume_ml")
            if abs(volume*10-round(volume*10))>1e-7:raise ValueError("volume_ml must be a multiple of 0.1")
            if len(self.samples) >= 60 or column["passes"] >= 3:
                raise ValueError("fraction capacity exhausted")
            fraction = 1.0 - __import__("math").exp(-volume * (0.7 if strength == "strong" else 1.4))
            amount = column["retained"] * fraction
            native, spike = column["native"] * fraction, column["spike"] * fraction
            pigment = column["pigment"] * fraction
            column["retained"] -= amount
            column["native"] -= native
            column["spike"] -= spike
            column["pigment"] -= pigment
            column["passes"] += 1
            eluate = self._new_sample(stage="eluate", root=column["root"], amount=amount, native=native, spike=spike,
                pigment=pigment, matrix=True, volume=volume,
                parent=column_id, elution_strength=strength, pass_number=column["passes"])
            row = self._record("volume_ml", volume, "mL", sample_id=eluate["id"],
                               fraction="eluate", column_id=column_id)
            column["evidence_ids"].append(row["reading_id"])
            eluate["evidence_ids"] = list(column["evidence_ids"])
            self.active_sample, self.active_column = eluate["id"], column_id
            return {"eluate_sample_id": eluate["id"], "reading_id": row["reading_id"],
                    "pass_number": column["passes"]}
        return self._operation("elute_column", {"column_id": column_id, "strength": strength, "volume_ml": volume_ml}, action)

    def _sample_measurement(self, sample_id):
        sample = self._sample(sample_id)
        if sample["stage"] in ("spent", "raw", "residue") or sample['volume'] <= 0:
            raise ValueError("measure a liquid fraction; solids require extraction first")
        matrix_factor = self._model.response_factor(sample["pigment"], sample["volume"])
        value = self._model.peak(sample["amount"]/sample["volume"], matrix_factor)
        row = self._record("peak_area", value, "area units", sample_id=sample_id, stage=sample["stage"],
                           addition_count=len(sample["spikes"]), phase=self.phase,
                           assay_volume_ml=sample['volume'], evidence_ids=list(sample["evidence_ids"]),
                           aliquot_parent=sample.get('parent') if sample.get('aliquot') else None)
        self.active_sample = sample_id
        return row, sample, False

    def take_aliquot(self, sample_id, volume_ml=0.5):
        def action():
            source = self._sample(sample_id)
            volume = number(volume_ml, .1, 1., "volume_ml")
            if abs(volume*10-round(volume*10))>1e-7:raise ValueError("volume_ml must be a multiple of 0.1")
            if source["stage"] in ("spent", "raw", "residue") or source["volume"] < volume:
                raise ValueError("a sufficient liquid sample is required")
            if len(self.samples) >= 60:
                raise ValueError("sample rack is full")
            ratio = volume / source["volume"]
            contents = {key: source[key] * ratio for key in ("native", "spike", "amount", "pigment")}
            child = self._new_sample(stage=source["stage"], root=source["root"], volume=volume,
                                     parent=sample_id, aliquot=True, spikes=copy.deepcopy(source['spikes']), **contents)
            for key, value in contents.items():
                source[key] -= value
            source["volume"] -= volume
            row = self._record("volume_ml", volume, "mL", sample_id=child["id"],
                               source_sample_id=sample_id, operation="aliquot")
            child["aliquot_id"] = row["reading_id"]
            source["evidence_ids"].append(row["reading_id"])
            child["evidence_ids"] = list(source["evidence_ids"])
            return {"sample_id": child["id"], "reading_id": row["reading_id"]}
        return self._operation("take_aliquot", {"sample_id": sample_id, "volume_ml": volume_ml}, action)

    def measure_peak(self, sample_id):
        def action():
            row, sample, _ = self._sample_measurement(sample_id)
            return {"sample_id": sample_id, "stage": sample["stage"], "reading_id": row["reading_id"]}
        return self._operation("measure_peak", {"sample_id": sample_id}, action)

    def measure_color(self, sample_id, wavelength_nm=520):
        def action():
            sample = self._sample(sample_id)
            if wavelength_nm not in (450, 520, 650):
                raise ValueError("select 450, 520 or 650 nm")
            if sample["stage"] in ("spent", "raw", "residue") or sample['volume'] <= 0:
                raise ValueError("measure a liquid fraction")
            value = sample["pigment"] / sample["volume"] * ({450: 1.0, 520: .55, 650: .12}[wavelength_nm])
            row = self._record("color_au", round(value, 3), "AU", sample_id=sample_id, wavelength_nm=wavelength_nm)
            self.active_sample = sample_id
            return {"sample_id": sample_id, "wavelength_nm": wavelength_nm, "reading_id": row["reading_id"]}
        return self._operation("measure_color", {"sample_id": sample_id, "wavelength_nm": wavelength_nm}, action)

    def start_validation(self):
        def action():
            if self.phase != "diagnosis":
                raise ValueError("validation already started")
            self.phase = "validation"
            self.validation_start = len(self.samples)
            return {"phase": "validation"}
        return self._operation("start_validation", {}, action)

    def dilute_sample(self,sample_id,solvent_ml):
        def action():
            s=self._sample(sample_id);v=number(solvent_ml,.1,20.,"solvent_ml")
            if abs(v*10-round(v*10))>1e-7:raise ValueError("solvent_ml must be a multiple of 0.1")
            if s["stage"] in ("raw","residue","spent") or s["volume"]<=0:raise ValueError("a liquid sample is required")
            if s["volume"]+v>30:raise ValueError("liquid volume limit exceeded")
            s["volume"]+=v
            self._record("volume_ml",round(s["volume"],1),"mL",sample_id=sample_id,operation="dilution")
            self.active_sample=sample_id
            return {"sample_id":sample_id}
        return self._operation("dilute_sample",dict(sample_id=sample_id,solvent_ml=solvent_ml),action)

    def submit(self,diagnosis,recovered_umol,final_sample_id,native_umol_per_g,extraction_fraction,
               retention_fraction,matrix_response_coefficients,measurements=None,reasoning=None):
        answer=dict(diagnosis=diagnosis,recovered_umol=recovered_umol,final_sample_id=final_sample_id,
                    native_umol_per_g=native_umol_per_g,extraction_fraction=extraction_fraction,
                    retention_fraction=retention_fraction,matrix_response_coefficients=matrix_response_coefficients,
                    measurements=measurements,reasoning=reasoning)
        def action():
            from .evaluator import validate_answer
            problem=validate_answer(answer)
            if problem:raise ValueError(problem)
            self._sample(final_sample_id)
            self._submitted_answer=copy.deepcopy(answer)
            return {"submitted":True}
        return self._operation("submit",answer,action)

    def scene_state(self):
        return {"instrument_records": copy.deepcopy(list(self._latest.values())),
                "samples": [{"id": s["id"], "stage": s["stage"], "volume": s["volume"], "pigment": s["pigment"]}
                            for s in self.samples], "sample_id": self.active_sample,
                "column_id": self.active_column,
                "columns": [{k: c[k] for k in ('id', 'ph', 'type', 'loaded', 'passes')} for c in self.columns],
                "view": self.active_view}

    def truth(self):
        result = self._model.truth()
        result.update({"native_umol_per_g": self._model.analyte_per_g})
        return result




class FruitAminoAcidDiagnosisVisualLab(FruitAminoAcidDiagnosisLab):
    visual_only = True


def create_lab(*, seed, output_dir, difficulty=None):
    return FruitAminoAcidDiagnosisLab(seed=seed, output_dir=output_dir, difficulty=difficulty)


def create_visual_lab(*, seed, output_dir, difficulty=None):
    return FruitAminoAcidDiagnosisVisualLab(seed=seed, output_dir=output_dir, difficulty=difficulty)


def reference_solve(lab):
    from .reference_agent import solve
    return solve(lab)


def evaluate_episode(lab, answer):
    from .evaluator import evaluate_episode as evaluate
    return evaluate(lab, answer)


__all__ = ["create_lab", "create_visual_lab", "evaluate_episode", "reference_solve"]


# Current developer reference: fitted displays, current public final submission.
from phybench.robot_free.current_reference import current_reference as _current_reference
reference_solve = _current_reference(reference_solve)
