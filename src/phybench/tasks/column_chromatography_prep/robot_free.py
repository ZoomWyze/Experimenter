"""Numeric and visual laboratories for preparative column chromatography."""
from __future__ import annotations

import copy
from pathlib import Path

from phybench.robot_free.preparation_outcomes import number
from phybench.robot_free.preparation_outcomes import PreparationLab
from .contract import PROMPT, INSTRUMENT_HELP, SUBMIT_CONTRACT
from .model import ColumnChromatographyPrepModel, FEED_MG, LEVELS
from .evaluator import evaluate_episode

VISUAL_VIEWS = ("overview", "tlc_plate", "column", "fraction_rack", "detector", "product")


class ColumnChromatographyPrepLab(PreparationLab):
    def private_measurement_targets(self):
        from .measurement_targets import private_measurement_targets
        return private_measurement_targets(self)

    task_id = "column_chromatography_prep"
    difficulties = LEVELS
    views = VISUAL_VIEWS
    instrument_views = VISUAL_VIEWS[1:]
    operations = ("spot_sample", "develop_plate", "set_eluent", "load_column", "advance_column",
                  "assay_fraction", "transfer_fraction", "mix_product", "take_product_sample",
                  "assay_product")
    measurement_units = {"tlc_position_mm": "mm", "solvent_strength": "fraction", "column_volume_ml": "mL",
                         "fraction_a_mg": "mg", "fraction_b_mg": "mg", "product_mass_mg": "mg",
                         "detector_a_fraction": "fraction", "detector_b_fraction": "fraction"}
    measurement_views = {"tlc_position_mm": "tlc_plate", "solvent_strength": "tlc_plate",
                         "column_volume_ml": "column", "fraction_a_mg": "detector",
                         "fraction_b_mg": "detector", "product_mass_mg": "product",
                         "detector_a_fraction": "detector", "detector_b_fraction": "detector"}

    def __init__(self, *, seed, output_dir, difficulty=None):
        super().__init__(seed=seed, output_dir=output_dir, difficulty=difficulty)
        self._model = ColumnChromatographyPrepModel(seed=seed, difficulty=difficulty)
        self._model.difficulty = self._difficulty
        self._displayed = []
        self.plates, self.fractions, self.samples = [], [], []
        self.spots = []
        self.strength = None
        self.loaded = False
        self.column_volume = 0.0
        self.product_a = self.product_b = 0.0
        self.product_mixed = False
        self.product_revision = 0

    def public_setup(self):
        return {**copy.deepcopy(self._model.public), "goal": PROMPT,
                "instrument_help": INSTRUMENT_HELP, "submission_contract": SUBMIT_CONTRACT}

    def spot_sample(self):
        def action():
            spot_id = len(self.spots)
            self.spots.append({"id": spot_id, "developed": False})
            return {"spot_id": spot_id}
        return self._operation("spot_sample", {}, action)

    def develop_plate(self, spot_id, strength):
        def action():
            if type(spot_id) is not int or not 0 <= spot_id < len(self.spots) or self.spots[spot_id]["developed"]:
                raise ValueError("spot a fresh sample before developing the plate")
            s = number(strength, .25, .80, "strength")
            if abs(s * 20 - round(s * 20)) > 1e-6:
                raise ValueError("solvent strength is set in 0.05 increments")
            plate_id = len(self.plates)
            self.spots[spot_id]["developed"] = True
            rf_a, rf_b = self._model.tlc_display(s, plate_id)
            front = 80.0
            pos_a, pos_b = round(rf_a * front * 2)/2, round(rf_b * front * 2)/2
            self.plates.append({"id": plate_id, "spot_id": spot_id, "strength": s,
                                "a": pos_a, "b": pos_b})
            ra = self._record("tlc_position_mm", pos_a, "mm", plate_id=plate_id, component="A", strength=s)
            rb = self._record("tlc_position_mm", pos_b, "mm", plate_id=plate_id, component="B", strength=s)
            self._record("solvent_strength", s, "fraction", plate_id=plate_id)
            return {"plate_id": plate_id, "reading_ids": [ra["reading_id"], rb["reading_id"]]}
        return self._operation("develop_plate", {"spot_id": spot_id, "strength": strength}, action)

    def set_eluent(self, strength):
        def action():
            s = number(strength, .25, .80, "strength")
            if abs(s * 20 - round(s * 20)) > 1e-6:
                raise ValueError("solvent strength is set in 0.05 increments")
            if self.loaded:
                raise ValueError("the isocratic eluent is locked after loading")
            self.strength = s
            return {"strength": s}
        return self._operation("set_eluent", {"strength": strength}, action)

    def load_column(self):
        def action():
            if self.loaded or self.strength is None:
                raise ValueError("select the eluent before loading the column")
            self.loaded = True
            return {"feed_mass_mg": FEED_MG}
        return self._operation("load_column", {}, action)

    def advance_column(self, volume_ml):
        def action():
            if not self.loaded:
                raise ValueError("load the sample before advancing the column")
            volume = number(volume_ml, .25, 1.0, "volume_ml")
            if abs(volume * 20 - round(volume * 20)) > 1e-6:
                raise ValueError("advance in 0.05 mL increments")
            start, end = self.column_volume, self.column_volume + volume
            masses = self._model.interval_release(self.strength, start, end)
            fid = len(self.fractions)
            fraction = {"id": fid, "start_ml": start, "end_ml": end,
                        "a": masses["A"], "b": masses["B"], "assays": []}
            self.fractions.append(fraction)
            self.column_volume = end
            self._record("column_volume_ml", end, "mL", fraction_id=fid)
            return {"fraction_id": fid, "volume_ml": volume}
        return self._operation("advance_column", {"volume_ml": volume_ml}, action)

    def assay_fraction(self, fraction_id):
        def action():
            f = self._fraction(fraction_id)
            total = f["a"] + f["b"]
            a, b = (f["a"] / total, f["b"] / total) if total > 0 else (0., 0.)
            ra = self._record("fraction_a_mg", round(a * total, 2), "mg", fraction_id=fraction_id)
            rb = self._record("fraction_b_mg", round(b * total, 2), "mg", fraction_id=fraction_id)
            f["assays"].extend([ra["reading_id"], rb["reading_id"]])
            return {"reading_ids": list(f["assays"])}
        return self._operation("assay_fraction", {"fraction_id": fraction_id}, action)

    def _fraction(self, fraction_id):
        if type(fraction_id) is not int or not 0 <= fraction_id < len(self.fractions):
            raise ValueError("unknown fraction_id")
        return self.fractions[fraction_id]

    def transfer_fraction(self, fraction_id, mass_mg):
        def action():
            f = self._fraction(fraction_id)
            mass = number(mass_mg, .1, 100., "mass_mg")
            total = f["a"] + f["b"]
            if total <= 0 or mass > total + 1e-9 or self.product_a + self.product_b + mass > 100.:
                raise ValueError("transfer exceeds available fraction or product capacity")
            mass=min(mass,total)
            a, b = mass * f["a"] / total, mass * f["b"] / total
            f["a"] -= a
            f["b"] -= b
            self.product_a += a
            self.product_b += b
            self.product_revision += 1
            self.product_mixed = False
            self._record("product_mass_mg", round(mass,2), "mg", operation="transfer", fraction_id=fraction_id,
                         product_revision=self.product_revision)
            return {"fraction_id": fraction_id, "mass_mg": mass}
        return self._operation("transfer_fraction", {"fraction_id": fraction_id, "mass_mg": mass_mg}, action)

    def mix_product(self):
        def action():
            if self.product_a + self.product_b <= 0:
                raise ValueError("transfer fractions before mixing")
            self.product_mixed = True
            self._record("product_mass_mg", round(self.product_a + self.product_b,2), "mg", operation="mixed_product",
                         product_revision=self.product_revision)
            return {"mixed": True}
        return self._operation("mix_product", {}, action)

    def take_product_sample(self):
        def action():
            if not self.product_mixed or self.product_a + self.product_b < .2:
                raise ValueError("mix a sufficient product batch before sampling")
            total = self.product_a + self.product_b
            sample = {"id": len(self.samples), "a_fraction": self.product_a / total,
                      "product_revision": self.product_revision,
                      "mix_id": next(r["reading_id"] for r in reversed(self._displayed)
                                     if r.get("operation") == "mixed_product")}
            self.samples.append(sample)
            self.product_a *= (total - .2) / total
            self.product_b *= (total - .2) / total
            # Removing a representative aliquot does not unmix a homogeneous pool.
            return {"sample_id": sample["id"]}
        return self._operation("take_product_sample", {}, action)

    def assay_product(self, sample_id):
        def action():
            if type(sample_id) is not int or not 0 <= sample_id < len(self.samples):
                raise ValueError("unknown product sample")
            x = self.samples[sample_id]["a_fraction"]
            a = self._record("detector_a_fraction", round(x, 3), "fraction", sample_id=sample_id)
            b = self._record("detector_b_fraction", round(1.0 - x, 3), "fraction", sample_id=sample_id)
            return {"reading_ids": [a["reading_id"], b["reading_id"]]}
        return self._operation("assay_product", {"sample_id": sample_id}, action)

    def scene_state(self):
        return {"column_volume_ml": self.column_volume, "strength": self.strength or 0.0,
                "fractions": [{"id": f["id"], "mass": f["a"] + f["b"]} for f in self.fractions],
                "product_mass_mg": self.product_a + self.product_b, "product_mixed": self.product_mixed,
                "plates": copy.deepcopy(self.plates),
                "instrument_records": copy.deepcopy(list(self._displayed))}

    def submit(self, measurements=None, reasoning=""):
        answer = {"measurements": measurements, "reasoning": reasoning}
        def action():
            self._submitted_answer=copy.deepcopy(answer)
            return {'submitted':True}
        return self._operation('submit',answer,action)

    def truth(self):
        total = self.product_a + self.product_b
        feed_a = FEED_MG * self._model.feed_a_fraction
        return {**self._model.truth(), "product_purity": self.product_a / total if total else 0.0,
                "product_mass_mg": total, "recovery_fraction": self.product_a / feed_a,
                "tlc_anomaly_id": self._model.tlc_anomaly_id}


class ColumnChromatographyPrepVisualLab(ColumnChromatographyPrepLab):
    visual_only = True


def create_lab(*, seed, output_dir, difficulty=None):
    return ColumnChromatographyPrepLab(seed=seed, output_dir=output_dir, difficulty=difficulty)


def create_visual_lab(*, seed, output_dir, difficulty=None):
    return ColumnChromatographyPrepVisualLab(seed=seed, output_dir=output_dir, difficulty=difficulty)


def reference_solve(lab):
    """Observation-only policy; visual CPU checks use the explicit display bypass."""
    rows = []
    def call(name, **args):
        result = getattr(lab, name)(**args)
        if not result['success']:
            raise RuntimeError(result['message'])
        observed = result.get('observation', {}).get('readings', [])
        if lab.visual_only:
            ids = {r['reading_id'] for r in observed}
            observed = [r for r in lab.reference_readings() if r['reading_id'] in ids]
        rows.extend(observed)
        return result.get('observation', {}), observed
    scouting = []
    def scout(strength, repeat=True):
        import statistics
        pairs=[]
        for _ in range(2 if repeat else 1):
            obs, _ = call('spot_sample')
            _, display = call('develop_plate', spot_id=obs['spot_id'], strength=strength)
            pairs.append({r.get('component'):r['value']/80 for r in display if r['instrument']=='tlc_position_mm'})
        if repeat and pairs[0]!=pairs[1]:
            obs,_=call('spot_sample')
            _,display=call('develop_plate',spot_id=obs['spot_id'],strength=strength)
            pairs.append({r.get('component'):r['value']/80 for r in display if r['instrument']=='tlc_position_mm'})
        values={k:statistics.median(p[k] for p in pairs) for k in ('A','B')}
        selectivity = (1/values['B']-1)/(1/values['A']-1)
        scouting.append((selectivity, strength))
    for index in range(6):
        scout(round(.25 + index*.10, 2))
    # Refine around the measured best coarse condition, leaving budget for collection.
    best_strength = max(scouting)[1]
    for strength in (round(best_strength-.05, 2), round(best_strength+.05, 2)):
        if .25 <= strength <= .80:
            scout(strength,repeat=False)
    call('set_eluent', strength=max(scouting)[1])
    call('load_column')
    characterized = 0
    pooled_a = 0.
    # Conservative recovery bound uses the public feed-composition interval, not truth.
    target = .30 * 100 * lab.public_setup()['feed_a_fraction_range'][1] + .15
    step = 1.
    for _ in range(30):
        obs, _ = call('advance_column', volume_ml=step)
        fid = obs['fraction_id']
        _, display = call('assay_fraction', fraction_id=fid)
        values = {r['instrument']: r['value'] for r in display}
        a, b = values['fraction_a_mg'], values['fraction_b_mg']
        characterized += int(a+b>=.25)
        if a+b>=.1:
            step = .5
        if a+b>=.35 and (a-.005)/(a+b+.01)>=.90:
            # Avoid requesting more material than rounded detector readings guarantee.
            mass = round(a+b-.02, 3)
            call('transfer_fraction', fraction_id=fid, mass_mg=mass)
            pooled_a += mass * a/(a+b)
        if pooled_a>=target:
            break
    call('mix_product')
    return lab.submit()


__all__ = ["create_lab", "create_visual_lab", "evaluate_episode", "reference_solve"]


# Current developer reference: fitted displays, current public final submission.
from phybench.robot_free.current_reference import current_reference as _current_reference
reference_solve = _current_reference(reference_solve)
