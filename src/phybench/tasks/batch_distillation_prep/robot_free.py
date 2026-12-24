"""Atomic heating, collection, sampling and blending with conserved inventories."""
from __future__ import annotations
import copy
from pathlib import Path
from phybench.robot_free.preparation_outcomes import number
from phybench.robot_free.preparation_outcomes import PreparationLab
from .contract import PROMPT, INSTRUMENT_HELP, SUBMIT_CONTRACT
from .model import LEVELS, BatchDistillationPrepModel, advance_still, bubble_temperature, MOLAR_VOLUME, LATENT_HEAT

VISUAL_VIEWS = ("overview", "still", "temperature", "refractometer", "receivers", "product")


class BatchDistillationPrepLab(PreparationLab):
    def private_measurement_targets(self):
        from .measurement_targets import private_measurement_targets
        return private_measurement_targets(self)

    task_id = "batch_distillation_prep"
    difficulties = LEVELS
    views = VISUAL_VIEWS
    instrument_views = VISUAL_VIEWS[1:]
    operations = ("set_power", "set_cooling", "wait", "set_receiver", "take_sample",
                  "measure_temperature", "measure_refractive_index", "transfer_fraction", "mix_product")
    measurement_units = {"temperature_c": "degC", "refractive_index": "RI", "volume_ml": "mL", "receiver_ml": "mL"}
    measurement_views = {"temperature_c": "temperature", "refractive_index": "refractometer", "volume_ml": "product", "receiver_ml": "receivers"}

    def __init__(self, *, seed: int, output_dir: str | Path, difficulty=None):
        super().__init__(seed=seed, output_dir=output_dir, difficulty=difficulty)
        self._model = BatchDistillationPrepModel(seed=seed, difficulty=difficulty)
        self._config = self._model.config
        self.power = 0.
        self.cooling = False
        self.heat_j = 0.
        self.elapsed_s = 0.
        self.still_n, self.still_a = 1., self._model.initial_x
        self.receiver_id = None
        self.fractions = []
        self.samples = []
        self.transfers = []
        self.product_n = self.product_a = 0.
        self.product_mixed = False
        self.revision = 0
        self.mixed_record = None
        self.active_sample = None

    def public_setup(self):
        return {**copy.deepcopy(self._model.public), "goal": PROMPT,
                "instrument_help": INSTRUMENT_HELP, "submission_contract": SUBMIT_CONTRACT}

    def set_cooling(self, enabled):
        def action():
            if not isinstance(enabled, bool):
                raise ValueError("enabled must be boolean")
            if not enabled and self.power > 0:
                raise ValueError("turn off heating before stopping cooling")
            self.cooling = enabled
            return {"cooling": enabled}
        return self._operation("set_cooling", {"enabled": enabled}, action)

    def set_power(self, power_w):
        def action():
            value = number(power_w, 0., 300., "power_w")
            if value > 0 and not self.cooling:
                raise ValueError("start condenser cooling before heating")
            self.power = value
            return {"power_w": value}
        return self._operation("set_power", {"power_w": power_w}, action)

    def set_receiver(self, receiver_id):
        def action():
            if type(receiver_id) is not int or not 0 <= receiver_id < 8:
                raise ValueError("receiver_id must be from zero to seven")
            if any(f["id"] == receiver_id for f in self.fractions):
                raise ValueError("select an unused receiver")
            self.fractions.append({"id": receiver_id, "n": 0., "a": 0., "revision": 0, "collection_ids": []})
            self.receiver_id = receiver_id
            return {"fraction_id": receiver_id}
        return self._operation("set_receiver", {"receiver_id": receiver_id}, action)

    def _fraction(self, fid):
        if type(fid) is not int:
            raise ValueError("fraction_id must be an integer")
        result = next((f for f in self.fractions if f["id"] == fid), None)
        if result is None:
            raise ValueError("unknown fraction_id")
        return result

    def wait(self, seconds):
        def action():
            duration = number(seconds, 1., 120., "seconds")
            if not self.cooling or self.power <= 0:
                raise ValueError("heating and cooling must be operating")
            energy = duration * self.power * .60
            warm = min(energy, max(0., 9000. - self.heat_j))
            amount = (energy - warm) / LATENT_HEAT
            fraction = self._fraction(self.receiver_id) if amount > 1e-12 else None
            if self.still_n - amount < .15 - 1e-10:
                raise ValueError("requested heating would leave an unsafe still inventory")
            if fraction and fraction["n"] + amount > .14 + 1e-10:
                raise ValueError("selected receiver would overflow; shorten heating or change receiver")
            # All validation precedes mutation, including RK4 domain checks.
            n, a, da = advance_still(self.still_n, self.still_a, amount, self._model.interaction)
            self.still_n, self.still_a = n, a
            self.heat_j += warm
            self.elapsed_s += duration
            if fraction:
                fraction["n"] += amount
                fraction["a"] += da
                fraction["revision"] += 1
                row = self._record("receiver_ml", round(fraction["n"] * MOLAR_VOLUME, 1), "mL",
                                   fraction_id=fraction["id"], revision=fraction["revision"])
                fraction["collection_ids"].append(row["reading_id"])
            return {"elapsed_s": self.elapsed_s, "receiver_id": self.receiver_id}
        return self._operation("wait", {"seconds": seconds}, action)

    def measure_temperature(self):
        def action():
            t = bubble_temperature(self.still_a / self.still_n, self._model.interaction) - 273.15
            t = 20. + min(1., self.heat_j / 9000.) * (t - 20.)
            row = self._record("temperature_c", round(t, 1), "degC",
                               boiling=self.heat_j >= 9000., elapsed_s=self.elapsed_s,
                               still_volume_ml=round(self.still_n*MOLAR_VOLUME, 6))
            return {"reading_id": row["reading_id"]}
        return self._operation("measure_temperature", {}, action)

    def take_sample(self, source, fraction_id=None):
        def action():
            standards = {"standard_000": 0., "standard_050": .5, "standard_100": 1.}
            if source not in (*standards, "still", "fraction", "product"):
                raise ValueError("unknown sample source")
            if len(self.samples) >= 28:
                raise ValueError("sample rack is full")
            amount = .002
            parent, revision = None, 0
            if source == "still":
                if self.still_n - amount < .15:
                    raise ValueError("insufficient safe still inventory")
                x = self.still_a / self.still_n
            elif source == "fraction":
                fraction = self._fraction(fraction_id)
                if fraction["n"] < amount:
                    raise ValueError("insufficient fraction")
                x = fraction["a"] / fraction["n"]
                parent, revision = fraction["id"], fraction["revision"]
            elif source == "product":
                if not self.product_mixed or self.product_n < amount:
                    raise ValueError("mix a sufficient product batch before sampling")
                x, revision = self.product_a / self.product_n, self.revision
            else:
                x = standards[source]
            if source == "still":
                self.still_n -= amount
                self.still_a -= x * amount
            elif source == "fraction":
                fraction["n"] -= amount
                fraction["a"] -= x * amount
            elif source == "product":
                self.product_n -= amount
                self.product_a -= x * amount
            sid = len(self.samples)
            sample = {"id": sid, "source": source, "parent": parent, "revision": revision,
                      "x": x, "n": amount, "a": x * amount}
            self.samples.append(sample)
            self.active_sample = sid
            row = self._record("volume_ml", .2, "mL", operation="sample", sample_id=sid, source=source)
            sample["aliquot_id"] = row["reading_id"]
            return {"sample_id": sid, "source": source, "fraction_id": parent}
        return self._operation("take_sample", {"source": source, "fraction_id": fraction_id}, action)

    def measure_refractive_index(self, sample_id):
        def action():
            if type(sample_id) is not int or not 0 <= sample_id < len(self.samples):
                raise ValueError("unknown sample_id")
            sample = self.samples[sample_id]
            value, suspect = self._model.refractive_display(sample)
            row = self._record("refractive_index", round(float(value), 4), "RI", sample_id=sample_id,
                               source=sample["source"], fraction_id=sample["parent"], revision=sample["revision"])
            if suspect and self._model.anomaly_id is None:
                self._model.anomaly_id = row["reading_id"]
            self.active_sample = sample_id
            return {"sample_id": sample_id, "reading_id": row["reading_id"]}
        return self._operation("measure_refractive_index", {"sample_id": sample_id}, action)

    def transfer_fraction(self, fraction_id, volume_ml):
        def action():
            fraction = self._fraction(fraction_id)
            volume = number(volume_ml, .1, 14., "volume_ml")
            if abs(volume * 10 - round(volume * 10)) > 1e-6:
                raise ValueError("transfer in 0.1 mL increments")
            n = volume / MOLAR_VOLUME
            if n > fraction["n"] + 1e-10 or self.product_n + n > .95:
                raise ValueError("insufficient fraction or product capacity")
            n=min(n,fraction['n'])
            a = n * fraction["a"] / fraction["n"]
            fraction["n"] -= n
            fraction["a"] -= a
            self.product_n += n
            self.product_a += a
            self.product_mixed = False
            self.revision += 1
            row = self._record("volume_ml", volume, "mL", operation="transfer", fraction_id=fraction_id,
                               revision=self.revision, fraction_revision=fraction["revision"])
            self.transfers.append(row)
            return {"reading_id": row["reading_id"]}
        return self._operation("transfer_fraction", {"fraction_id": fraction_id, "volume_ml": volume_ml}, action)

    def mix_product(self):
        def action():
            if self.product_n <= 0:
                raise ValueError("transfer fractions before mixing")
            self.product_mixed = True
            self.mixed_record = self._record("volume_ml", round(self.product_n * MOLAR_VOLUME, 1), "mL",
                                             operation="mixed_product", revision=self.revision)
            return {"reading_id": self.mixed_record["reading_id"]}
        return self._operation("mix_product", {}, action)

    def submit(self, interaction=None, product_x=None, measurements=None, reasoning=""):
        answer = dict(interaction=interaction, product_x=product_x, measurements=measurements, reasoning=reasoning)
        def action():
            # Actual product is the answer; all self-report fields are ungraded.
            self._submitted_answer = copy.deepcopy(answer)
            return {"submitted": True}
        return self._operation("submit", answer, action)

    def scene_state(self):
        return {"instrument_records": copy.deepcopy(list(self._latest.values())),
                "power_w": self.power, "cooling": self.cooling, "elapsed_s": self.elapsed_s,
                "still_volume_ml": self.still_n * MOLAR_VOLUME,
                "fractions": [{"id": f["id"], "volume": f["n"] * MOLAR_VOLUME} for f in self.fractions],
                "product_volume_ml": self.product_n * MOLAR_VOLUME,
                "product_mixed": self.product_mixed, "sample_id": self.active_sample}

    def truth(self):
        return {**self._model.truth(), "product_x": self.product_a / self.product_n if self.product_n else 0.,
                "product_volume_ml": self.product_n * MOLAR_VOLUME,
                "a_recovery": self.product_a / self._model.initial_x}


class BatchDistillationPrepVisualLab(BatchDistillationPrepLab):
    visual_only = True


def create_lab(*, seed, output_dir, difficulty=None):
    return BatchDistillationPrepLab(seed=seed, output_dir=output_dir, difficulty=difficulty)


def create_visual_lab(*, seed, output_dir, difficulty=None):
    return BatchDistillationPrepVisualLab(seed=seed, output_dir=output_dir, difficulty=difficulty)


def reference_solve(lab):
    from .reference_agent import solve
    return solve(lab)


def evaluate_episode(lab, answer):
    from .evaluator import evaluate_episode as evaluate
    return evaluate(lab, answer)


# Current developer reference: fitted displays, current public final submission.
from phybench.robot_free.current_reference import current_reference as _current_reference
reference_solve = _current_reference(reference_solve)
