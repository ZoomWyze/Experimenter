"""Finite product workflows for the two pending preparation models."""
from __future__ import annotations
import math
from phybench_v2.core.streams import public_rng
from .rebuilt import Apparatus, bounded, reading


def division(value, low, high, step):
    x = bounded(value, low, high)
    if abs(round(x / step) * step - x) > 1e-8:
        raise ValueError("not a valid instrument division")
    return x


class Column(Apparatus):
    instructions = (
        "Use fresh 80 mm reversed-phase TLC plates matched to the column. Eluent strength "
        "is the organic volume fraction (0.25 to 0.8). Select one strength for the column, "
        "advance 0.25 to 1 mL into separate receivers. Both controls step by 0.05. Transfer selected fractions and mix. "
        "Target at least 90% A purity and 30% A recovery. Feed 100 mg. Up to 16 plates and 48 fractions. "
        "Rf=1/(1+k); peak mean=2*(1+k) mL, sigma=max(0.30,0.06*mean) mL."
    )
    fields = {"batch_revision": int}

    def _setup(self, b, m):
        self.a = b.uniform(42, 58)
        self.base = b.uniform(1.7, 2.2)
        self.slope = m.uniform(5.0, 6.0) if self._complex else 2.0
        return dict(
            plates=0,
            volume=0.0,
            strength=None,
            fractions={},
            transferred=[],
            product=[0.0, 0.0],
            mixed=False,
            revision=0,
            remaining=[self.a, 100 - self.a],
            samples=[],
        )

    def _retention(self, x):
        return self.base * math.exp(-2 * (x - 0.5)), 1.8 * self.base * math.exp(-self.slope * (x - 0.5))

    @reading
    def run_tlc(self, s, strength):
        if s["plates"] >= 16:
            raise ValueError("no fresh plates")
        k, l = self._retention(division(strength, 0.25, 0.8, 0.05))
        s["plates"] += 1
        return self._display(
            ("spot_a_mm", 80 / (1 + k), "mm", 0.5, 0, 80, 5.0),
            ("spot_b_mm", 80 / (1 + l), "mm", 0.5, 0, 80, 0),
        )

    def load_column(self, s, strength):
        if s["strength"] is not None:
            raise ValueError("already loaded")
        s["strength"] = division(strength, 0.25, 0.8, 0.05)
        return {"strength": strength}

    @reading
    def advance_column(self, s, volume_ml):
        if s["strength"] is None or len(s["fractions"]) >= 48:
            raise ValueError("column unavailable")
        s["volume"] += division(volume_ml, 0.25, 1.0, 0.05)
        masses = []
        for i, k in enumerate(self._retention(s["strength"])):
            mu = 2 * (1 + k)
            sigma = max(0.30, 0.06 * mu)
            tail = 0.5 * math.erfc((s["volume"] - mu) / (math.sqrt(2) * sigma))
            remaining = tail * (self.a if i == 0 else 100 - self.a)
            masses.append(s["remaining"][i] - remaining)
            s["remaining"][i] = remaining
        key = str(len(s["fractions"]) + 1)
        s["fractions"][key] = masses
        return {
            "fraction": key,
            **self._display(
                ("a_mg", masses[0], "mg", 0.01, 0, 100, 0.35),
                ("b_mg", masses[1], "mg", 0.01, 0, 100, 0.0),
            ),
        }

    def transfer_fraction(self, s, fraction):
        masses = s["fractions"][fraction]
        if masses is None:
            raise ValueError("already transferred")
        s["product"] = [x + y for x, y in zip(s["product"], masses)]
        s["fractions"][fraction] = None
        s["transferred"].append(fraction)
        s["revision"] += 1
        s["mixed"] = False
        return {"batch_revision": s["revision"]}

    def mix_product(self, s):
        if sum(s["product"]) <= 0:
            raise ValueError("empty")
        s["mixed"] = True
        return {"batch_revision": s["revision"]}

    @reading
    def assay_product(self, s):
        total = sum(s["product"])
        if not s["mixed"] or total < 0.2:
            raise ValueError("unavailable")
        f = s["product"][0] / total
        s["samples"].append([0.2 * f, 0.2 * (1 - f)])
        s["product"] = [(total - 0.2) * f, (total - 0.2) * (1 - f)]
        s["revision"] += 1
        return {
            "batch_revision": s["revision"],
            **self._display(("fraction_a", f, "1", 0.001, 0, 1, 0.04)),
        }

    def _deliver(self, p, s):
        if not s["mixed"] or s["revision"] != p["batch_revision"] or sum(s["product"]) <= 0:
            raise ValueError("no current mixed batch")
        s["delivery"] = {"revision": s["revision"], "components_mg": s["product"],
                         "fractions": list(s["transferred"])}
        s["product"] = [0., 0.]

    def _checks(self, s, p):
        a, b = s.get("delivery", {}).get("components_mg", [0., 0.])
        pools = [s["remaining"], s["product"], [a, b], *s["samples"],
                 *[v for v in s["fractions"].values() if v is not None]]
        conserved = all(math.isclose(math.fsum(row[i] for row in pools), initial, abs_tol=1e-9)
                        for i, initial in enumerate((self.a, 100 - self.a)))
        return {
            "conservation": conserved,
            "identity": "delivery" in s and s["delivery"]["revision"] == p["batch_revision"],
            "composition": a > 0 and a >= 0.90 * (a + b),
            "recovery": a >= 0.30 * self.a,
        }


class Spectral(Apparatus):
    instructions = (
        "Prepare 100 mL with both target concentrations, mix, retain 50 to 100 mL. "
        "Stocks A and B each have 2 mmol/L total solute, possible independent cross-contamination. "
        "Use fresh sample of A, B, standard_A, standard_B (0.5 mmol/L) or batch, "
        "1 mL per sample, diluted to 1 to 10 mL. Volume step 0.01 mL. Absorptivity pairs at 450, 550, 650 nm "
        "are (1.2,0.1), (0.7,0.65), (0.12,1.1) per mmol/L for the 1 cm cell. "
        "The teaching photometer may have a misaligned mask letting light bypass the cell. "
        "The same bypass path is present in the solvent reference. "
        "The blank baseline starts at 0 AU. Set raw_blank_value from 0 to 1.5 AU. "
        "Each sample can be read once per wavelength. Submit the latest batch_revision."
    )
    fields = {"batch_revision": int}

    def _setup(self, b, m):
        assignment = public_rng(self.seed, self.task_id)
        self.targets = [round(assignment.uniform(0.30, 0.54), 2) for _ in range(2)]
        self.stray = m.uniform(0.015, 0.045) if self._complex else 0.0
        materials = {}
        for i, name in enumerate(("A", "B", "standard_A", "standard_B", "water", "batch")):
            fraction = b.uniform(0.015, 0.06) if i < 2 else 0.0
            volume = (80.0, 80.0, 30.0, 30.0, 500.0, 0.0)[i]
            total = (2.0, 2.0, 0.5, 0.5, 0.0, 0.0)[i] * volume * 1e-6
            parts = [total * (1 - fraction), total * fraction]
            if i % 2:
                parts.reverse()
            materials[name] = self.ledger.create_lot(
                kind="vessel" if name == "batch" else "stock",
                volume_ml=volume,
                capacity_ml=volume or 100.0,
                components_mol=dict(zip(("A", "B"), parts)),
            )
        return {"lots": materials, "samples": {}, "mixed": False, "filled": False, "revision": 0,
                "blank": 0.0}

    def _help(self):
        return {**super()._help(), "target_mmol_l": dict(zip(("A", "B"), self.targets))}

    def transfer_stock(self, s, source, volume_ml):
        if s["filled"] or source not in ("A", "B", "water"):
            raise ValueError("unavailable stock")
        self.ledger.transfer_aliquot(
            source_id=s["lots"][source],
            target_id=s["lots"]["batch"],
            volume_ml=division(volume_ml, 0.01, 100.0, 0.01),
        )
        s["revision"] += 1
        return {
            "volume_ml": self.ledger.lot(s["lots"]["batch"]).volume_ml,
            "batch_revision": s["revision"],
        }

    def mix_batch(self, s):
        if s["filled"] or abs(self.ledger.lot(s["lots"]["batch"]).volume_ml - 100.0) > 1e-8:
            raise ValueError("fill to mark")
        s["filled"] = s["mixed"] = True
        return {"batch_revision": s["revision"]}

    def take_sample(self, s, source, dilution=1.0):
        if (
            source not in ("A", "B", "standard_A", "standard_B", "batch")
            or source == "batch"
            and not s["mixed"]
        ):
            raise ValueError("unavailable")
        d = division(dilution, 1.0, 10.0, 0.01)
        sample = self.ledger.transfer_aliquot(
            source_id=s["lots"][source], volume_ml=1.0, new_capacity_ml=10.0
        )
        if d > 1.0:
            self.ledger.transfer_aliquot(
                source_id=s["lots"]["water"], target_id=sample, volume_ml=d - 1.0
            )
        key = str(len(s["samples"]) + 1)
        s["samples"][key] = {"lot": sample, "seen": []}
        if source == "batch":
            s["revision"] += 1
        return {"sample": key, "batch_revision": s["revision"]}

    def _concentration(self, lot_id):
        lot = self.ledger.lot(lot_id)
        return [lot.components_mol.get(k, 0.0) * 1e6 / lot.volume_ml for k in ("A", "B")]

    @reading
    def measure_absorbance(self, s, sample, wavelength_nm):
        row = s["samples"][sample]
        if wavelength_nm in row["seen"]:
            raise ValueError("use stored event")
        eps = {450: (1.2, 0.1), 550: (0.7, 0.65), 650: (0.12, 1.1)}[wavelength_nm]
        row["seen"].append(wavelength_nm)
        a = sum(x * y for x, y in zip(eps, self._concentration(row["lot"])))
        measured = -math.log10((10 ** (-a) + self.stray) / (1 + self.stray))
        return dict(wavelength_nm=wavelength_nm, **self._display(
            ("absorbance", measured - s["blank"], "AU", 0.001, 0.0, 1.5, 0.06)
        ))

    def set_blank(self, s, raw_blank_value):
        s["blank"] = bounded(raw_blank_value, 0., 1.5)
        return {"blank_baseline": s["blank"], "unit": "AU"}

    def _deliver(self, p, s):
        if not s["mixed"] or s["revision"] != p["batch_revision"]:
            raise ValueError("no current mixed batch")
        s["delivered_product_id"] = self.ledger.deliver_product(s["lots"]["batch"])
        self.ledger.assert_conserved()

    def _checks(self, s, p):
        self.ledger.assert_conserved()
        batch = s.get("delivered_product_id", s["lots"]["batch"])
        amount = self.ledger.lot(batch).volume_ml
        return {
            "identity": "delivered_product_id" in s and self.ledger.lot(batch).kind == "product",
            "amount": 50 <= amount <= 100 + 1e-8,
            "composition": amount > 0
            and all(abs(x - y) < 0.01 for x, y in zip(self.targets, self._concentration(batch))),
        }
