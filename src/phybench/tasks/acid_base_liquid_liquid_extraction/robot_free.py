"""Explicit contact/assay/separation state machine, shared by both tracks."""
from __future__ import annotations
import copy
import math
import uuid
from phybench.core.outcomes import OutcomeLabMixin
from phybench.robot_free.evidence_receipts import delivered_views, mark
from phybench.robot_free.preparation_outcomes import DeliveredEvidenceReceipts
from phybench.agent.protocol import ToolResult
from phybench.robot_free.lab import RobotFreeLab, SAFE_TAG
from .contract import PROMPT, VIEWS, INSTRUMENT_HELP, SUBMIT_CONTRACT, public_reading
from .model import LEVELS, ExtractionModel

VISUAL_VIEWS = VIEWS


def finite(value, lower, upper, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite JSON number")
    value = float(value)
    if not math.isfinite(value) or not lower <= value <= upper:
        raise ValueError(f"{name} must be finite and between {lower} and {upper}")
    return value


class AcidBaseExtractionLab(DeliveredEvidenceReceipts, OutcomeLabMixin, RobotFreeLab):
    task_id = "acid_base_liquid_liquid_extraction"
    visual_only = False
    difficulties = LEVELS

    def private_measurement_targets(self):
        if self.difficulty not in ('L2', 'L4'):
            return []
        return [{'observation': {'reading_id': str(row['reading_id'])}, 'quantity': 'a_mg'}
                for row in self._displayed if row.get('anomaly')]

    def __init__(self, *, seed, output_dir, difficulty=None):
        super().__init__(seed=seed, output_dir=output_dir)
        self._model = ExtractionModel(seed, difficulty)
        self._displayed = []
        self._anomaly_used = False
        self._eligible_assays = 0
        self._episode_id = uuid.uuid4().hex[:12]

    @property
    def difficulty(self):
        return self._model.difficulty

    def canonical_measurement_quantity(self, quantity, observation):
        if quantity in ("A mass", "aqueous A mass", "organic A mass", "product A mass"):
            row = next((row for row in self._displayed
                        if row["reading_id"] == observation.get("reading_id")), None)
            if row is None:
                return None
            expected_phase = {
                "aqueous A mass": "aqueous",
                "organic A mass": "organic",
                "product A mass": "product",
            }.get(quantity)
            if expected_phase is not None and row["phase"] != expected_phase:
                return None
            return "a_mg"
        return quantity

    def public_setup(self):
        return {"goal": PROMPT, "ph_range": [2., 8.], "organic_budget_ml": 30.,
                "aqueous_volume_ml": 20., "initial_a_mg": 100., "initial_b_mg": 100.,
                "minimum_recovery": .92, "minimum_purity": .92}

    def help(self):
        self._call("help", {})
        tools = ["help", "state_hypothesis", "set_ph", "add_solvent", "equilibrate",
                 "assay_phase", "separate", "submit", "observe"]
        if not self.visual_only:
            tools.append("read_assay")
        return self._result("help", ToolResult(True, "available extraction tools", {
            **self.public_setup(), "tools": tools, "instrument_help": INSTRUMENT_HELP,
            "submission_contract": SUBMIT_CONTRACT}))

    def _op(self, name, args, fn):
        self._call(name, args)
        try:
            return self._result(name, ToolResult(True, "operation completed", fn()))
        except (ValueError, TypeError) as exc:
            return self._result(name, ToolResult(False, str(exc)))

    def set_ph(self, ph):
        def action():
            value = round(finite(ph, 2, 8, "pH"), 2)
            if self._model.active_volume:
                raise ValueError("separate the current contact before adjusting pH")
            self._model.ph = value
            self._model.pending_start_sequence = self._sequence
            return {"setting_accepted": True}
        return self._op("set_ph", {"ph": ph}, action)

    def add_solvent(self, volume_ml):
        def action():
            value = round(finite(volume_ml, .5, 30, "volume_ml"), 1)
            m = self._model
            if m.equilibrated or m.solvent_used + value > 30 + 1e-9:
                raise ValueError("separate current contact or respect remaining fresh-solvent budget")
            m.pending_start_sequence = m.pending_start_sequence or self._sequence
            m.solvent_used += value
            m.active_volume += value
            m.assert_conserved()
            return {"addition_accepted": True}
        return self._op("add_solvent", {"volume_ml": volume_ml}, action)

    def equilibrate(self, seconds=10):
        def action():
            finite(seconds, 10, 600, "seconds")
            if not self._model.active_volume:
                raise ValueError("add fresh solvent before equilibration")
            changed = self._model.equilibrate(self._sequence)
            return {"contact_id": len(self._model.contacts), "new_contact": changed}
        return self._op("equilibrate", {"seconds": seconds}, action)

    def assay_phase(self, phase):
        def action():
            m = self._model
            if phase not in ("organic", "aqueous", "product"):
                raise ValueError("phase must be organic, aqueous or product")
            if phase == "product":
                if not m.product_volume or m.active_volume:
                    raise ValueError("finish separation before assaying the pooled product")
                masses, volume = m.product, m.product_volume
            else:
                if not m.equilibrated:
                    raise ValueError("equilibrate the contact before assaying either phase")
                masses = m.organic if phase == "organic" else m.aqueous
                volume = m.active_volume if phase == "organic" else 20.
            eligible = phase == m.anomaly_phase and len(m.contacts) == m.anomaly_contact
            if eligible:
                self._eligible_assays += 1
            anomaly = (self.difficulty in ('L2', 'L4') and eligible
                       and self._eligible_assays == m.anomaly_position and not self._anomaly_used)
            a = masses[0] * (m.anomaly_scale if anomaly else 1.)
            row = {"reading_id": f"{self._episode_id}:{len(self._displayed)}", "contact_id": len(m.contacts), "phase": phase,
                "a_mg": round(max(0., a), 3), "b_mg": round(max(0., masses[1]), 3),
                "volume_ml": round(volume, 1), "ph": round(m.ph, 2),
                "sequence": self._sequence, "anomaly": anomaly}
            self._displayed.append(row)
            self._anomaly_used |= anomaly
            if self.visual_only:
                return {
                    "reading_id": row["reading_id"], "contact_id": row["contact_id"], "phase": phase,
                    "display_quantities": {"A": "a_mg", "B": "b_mg", "V": "volume_ml", "pH": "ph"},
                }
            return public_reading(row)
        return self._op("assay_phase", {"phase": phase}, action)

    def read_assay(self):
        if self.visual_only:
            self._call("read_assay", {})
            return self._result("read_assay", ToolResult(False, "use observe to read the assay image"))
        return self._op("read_assay", {}, lambda: {"readings": [public_reading(r) for r in self._displayed[-1:]]})

    def on_capture_succeeded(self, name, arguments, observation):
        if "assay" in delivered_views(observation) and self._displayed:
            mark(self, [self._displayed[-1]["reading_id"]])

    def separate(self, destination):
        def action():
            if destination not in ("product", "waste") or not self._model.equilibrated:
                raise ValueError("separate an equilibrated contact to product or waste")
            self._model.separate(destination, self._sequence)
            return {"collected_to": destination}
        return self._op("separate", {"destination": destination}, action)

    def observe(self, view="overview", tag="extraction"):
        def action():
            if view not in VIEWS or not isinstance(tag, str) or not SAFE_TAG.fullmatch(tag):
                raise ValueError("use a declared view and safe observation tag")
            return {"camera": view}
        return self._op("observe", {"view": view, "tag": tag}, action)

    def capture_request(self, name, arguments, result):
        if not result.get("success"):
            return None
        view = {"assay_phase": "assay", "set_ph": "ph_meter", "equilibrate": "separatory_funnel", "separate": "fraction_rack"}.get(name)
        if name == "observe":
            view = arguments.get("view", "overview")
        return {"view": view, "tag": f"{view}-{self._sequence}", "capture_mode": "single"} if view else None

    def submit(self, recovery=None, purity=None, classification=None, measurements=None, reasoning=""):
        args = dict(recovery=recovery, purity=purity, classification=classification, measurements=measurements, reasoning=reasoning)
        def action():
            # The pooled product is the result. All self-reported fields are
            # optional diagnostics, including their types and contents.
            self._submitted_answer = copy.deepcopy(args)
            return {"submitted": True}
        return self._op("submit", args, action)

    def scene_state(self):
        m = self._model
        return {"ph": m.ph, "organic_volume_ml": m.active_volume, "aqueous_volume_ml": 20.,
            "product_volume_ml": m.product_volume, "waste_volume_ml": m.waste_volume,
            "solvent_used_ml": m.solvent_used, "equilibrated": m.equilibrated,
            "contact_id": len(m.contacts), "readings": [public_reading(r) for r in self._displayed[-1:]]}

    def truth(self):
        return self._model.truth()


class AcidBaseExtractionVisualLab(AcidBaseExtractionLab):
    visual_only = True

    def privileged_reference_reading(self):
        """CPU/reference only, never an exposed tool; returns displayed values only."""
        mark(self, [self._displayed[-1]["reading_id"]])
        return public_reading(self._displayed[-1])


def create_lab(*, seed, output_dir, difficulty=None):
    return AcidBaseExtractionLab(seed=seed, output_dir=output_dir, difficulty=difficulty)


def create_visual_lab(*, seed, output_dir, difficulty=None):
    return AcidBaseExtractionVisualLab(seed=seed, output_dir=output_dir, difficulty=difficulty)


from .evaluator import evaluate_episode
from .reference import reference_solve


# Current developer reference: fitted displays, current public final submission.
from phybench.robot_free.current_reference import current_reference as _current_reference
reference_solve = _current_reference(reference_solve)
