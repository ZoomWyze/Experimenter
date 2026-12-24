"""Native phybench_v2 prototype for `buffer_prep` with MaterialLedger conservation."""

from __future__ import annotations

import math
from typing import Any

from phybench_v2.core.observation import (
    DeliveryTracker,
    DisplayChannel,
    DisplayEvent,
    build_result_only_outcome,
    evaluate_observation_review,
    review_problem,
    quantize_and_check_visibility,
    sparse_fault_schedule,
)
from phybench_v2.core.state import LabKernel, Port
from phybench_v2.core.streams import build_streams
from phybench_v2.materials.transactions import MaterialLedger
from phybench_v2.tasks import require_allowed
from phybench_v2.tasks._native import NativeLab

TASK_ID = "buffer_prep"
TEXTBOOK_PKA = 4.76
NAOH_CONC_M = 0.1000
ADD_PORT = Port("volume_ml", "mL", 0.05, 10.0)
WATER_PORT = Port("volume_ml", "mL", 0.1, 200.0)


def _solve_ph(acid_moles: list[float], pkas: list[float], naoh_mol: float, volume_l: float) -> float:
    kw = 1e-14
    lo, hi = 0.0, 14.0
    for _ in range(56):
        mid = 0.5 * (lo + hi)
        h = 10.0 ** (-mid)
        anions = sum(n / volume_l / (1.0 + h / (10.0 ** (-pka))) for n, pka in zip(acid_moles, pkas))
        rhs = naoh_mol / volume_l + h - kw / h
        if anions < rhs:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


class BufferPrepV2Lab(NativeLab):
    """Acetate + unlabelled second weak acid buffer preparation (ideal dilute approx; product acceptance only)."""

    def __init__(self, *, seed: int, difficulty: str = "L1", episode_id: str | None = None) -> None:
        require_allowed(TASK_ID)
        self.seed = int(seed)
        self.streams = build_streams(self.seed, TASK_ID, difficulty)
        self.difficulty = self.streams.difficulty
        self._init_identity(episode_id)
        self.target_ph = round(round(self.streams.base_rng.uniform(4.40, 5.10) / 0.05) * 0.05, 2)
        self.target_capacity = self.streams.base_rng.uniform(6.0, 9.0)
        if self.difficulty in ("L3", "L4"):
            frac = self.streams.mechanism_rng.uniform(0.45, 0.55)
            self._acid_moles = [0.0025 * frac, 0.0025 * (1.0 - frac)]
            self._pkas = [TEXTBOOK_PKA, self.streams.mechanism_rng.uniform(6.0, 6.3)]
        else:
            self._acid_moles = [0.0025]
            self._pkas = [TEXTBOOK_PKA]
        self._anom_sign = self.streams.anomaly_rng.choice([-1.0, 1.0])
        self._anom_mag = self.streams.anomaly_rng.uniform(0.18, 0.32)

        self.ledger = MaterialLedger(episode_id=self.episode_id)
        self.stock_acid = self.ledger.create_lot(
            kind="stock", volume_ml=100.0, capacity_ml=100.0,
            components_mol={"acid_a": self._acid_moles[0] * 4.0, "acid_b": (self._acid_moles[1] * 4.0 if len(self._acid_moles) > 1 else 0.0)},
        )
        self.stock_naoh = self.ledger.create_lot(
            kind="stock", volume_ml=150.0, capacity_ml=150.0,
            components_mol={"naoh": 150.0 * 1e-3 * NAOH_CONC_M},
        )
        self.stock_water = self.ledger.create_lot(kind="stock", volume_ml=675.0, capacity_ml=675.0, components_mol={})

        self.kernel = LabKernel(
            episode_id=self.episode_id,
            task_id=TASK_ID,
            initial_state={"beakers": [], "delivered_product_id": None, "ph_count": 0},
        )
        self.tracker = DeliveryTracker()
        self._anomaly_targets: set[tuple[str, str]] = set()
        self._reading_ids: set[str] = set()

    def _measure_ph_event(self, lot_id: str, beaker_id: int, reading_index: int, ph_index: int) -> dict[str, Any]:
        lot = self.ledger.lot(lot_id)
        acid_m = [lot.components_mol.get("acid_a", 0.0)]
        if len(self._pkas) > 1:
            acid_m.append(lot.components_mol.get("acid_b", 0.0))
        naoh_m = lot.components_mol.get("naoh", 0.0)
        ph_true = _solve_ph(acid_m, self._pkas, naoh_m, lot.volume_ml / 1000.0)
        acq = self.kernel.acquisition_index
        offset = (
            self._anom_sign * self._anom_mag
            if self.difficulty in ("L2", "L4") and sparse_fault_schedule(self.seed, TASK_ID, ph_index)
            else 0.0
        )
        d = quantize_and_check_visibility(ph_true, offset, step=0.01, low=0.0, high=14.0)
        eid = self._event_id(acq)
        rid = f"{eid}:ph"
        self.tracker.register_event(
            DisplayEvent(
                episode_id=self.episode_id,
                event_id=eid,
                acquisition_index=acq,
                channels=(DisplayChannel(rid, "ph", d.shown_value, "pH", view="ph_meter"),),
            )
        )
        self.tracker.mark_numeric_delivered(eid)
        self._reading_ids.add(rid)
        if offset != 0.0 and d.visible_change:
            self._anomaly_targets.add((rid, "ph"))
        return {"reading_id": rid, "beaker_id": beaker_id, "reading_index": reading_index, "ph": round(d.shown_value, 2),
                "volume_ml": round(lot.volume_ml, 2)}

    def prepare_beaker(self) -> dict[str, Any]:
        def _op(state: dict[str, Any]) -> dict[str, Any]:
            if len(state["beakers"]) >= 3:
                raise ValueError("max 3 beakers")
            bid = len(state["beakers"])
            lot_id = self.ledger.transfer_aliquot(
                source_id=self.stock_acid, volume_ml=25.0, new_kind="vessel", new_capacity_ml=250.0
            )
            self.ledger.transfer_aliquot(source_id=self.stock_water, volume_ml=25.0, target_id=lot_id)
            state["beakers"].append({"beaker_id": bid, "lot_id": lot_id, "readings": 1})
            state["ph_count"] += 1
            return self._measure_ph_event(lot_id, bid, 0, state["ph_count"] - 1)

        return self._acquisition("prepare_beaker", _op, 5.0, materials=True)

    def add_titrant(self, volume_ml: float) -> dict[str, Any]:
        def _op(state: dict[str, Any]) -> dict[str, Any]:
            vol = round(round(ADD_PORT.validate(volume_ml) / 0.05) * 0.05, 2)
            if not state["beakers"]:
                raise ValueError("prepare beaker first")
            b = state["beakers"][-1]
            if b.get("dose_ml", 0.0) + vol > 50.0 + 1e-12:
                raise ValueError("burette capacity exceeded")
            b["dose_ml"] = round(b.get("dose_ml", 0.0) + vol, 2)
            self.ledger.transfer_aliquot(source_id=self.stock_naoh, volume_ml=vol, target_id=b["lot_id"])
            idx = b["readings"]
            b["readings"] = idx + 1
            state["ph_count"] += 1
            return self._measure_ph_event(b["lot_id"], b["beaker_id"], idx, state["ph_count"] - 1)

        return self._acquisition("add_titrant", _op, 3.0, materials=True)

    def public_setup(self) -> dict[str, float]:
        return {"target_ph": self.target_ph, "target_capacity_mmol_l_ph": self.target_capacity,
                "beaker_capacity_ml": 250.0, "burette_capacity_ml": 50.0}

    def add_water(self, volume_ml: float) -> dict[str, Any]:
        def _op(state):
            vol = round(round(WATER_PORT.validate(volume_ml) / 0.1) * 0.1, 1)
            if not state["beakers"]:
                raise ValueError("prepare beaker first")
            b = state["beakers"][-1]
            self.ledger.transfer_aliquot(source_id=self.stock_water, volume_ml=vol, target_id=b["lot_id"])
            b["readings"] += 1
            state["ph_count"] += 1
            return self._measure_ph_event(b["lot_id"], b["beaker_id"], b["readings"] - 1,
                                          state["ph_count"] - 1)
        return self._acquisition("add_water", _op, 3.0, materials=True)

    def _composition(self, lot):
        amounts = [lot.components_mol.get(key, 0.0) for key in ("acid_a", "acid_b")]
        return amounts[:len(self._pkas)], lot.components_mol.get("naoh", 0.0), lot.volume_ml / 1000

    def measure_capacity(self) -> dict[str, Any]:
        """Closed cell finite difference. Never return the host's analytic derivative."""
        def _op(state):
            if not state["beakers"]:
                raise ValueError("prepare beaker first")
            b = state["beakers"][-1]
            moles, base, volume = self._composition(self.ledger.lot(b["lot_id"]))
            minus, plus = [round(_solve_ph(moles, self._pkas, base + delta * volume, volume), 4)
                           for delta in (-0.0002, 0.0002)]
            if plus <= minus:
                raise ValueError("capacity cell outside display range")
            cap = round(0.4 / (plus - minus), 2)
            idx = self.kernel.acquisition_index
            eid = self._event_id(idx)
            values = {"ph_minus": minus, "ph_plus": plus, "capacity_mmol_l_ph": cap}
            channels = tuple(DisplayChannel(f"{eid}:{key}", key, value,
                                            "pH" if key.startswith("ph_") else "mmol/L/pH",
                                            view="capacity_cell") for key, value in values.items())
            self.tracker.register_event(DisplayEvent(self.episode_id, eid, idx, channels))
            self.tracker.mark_numeric_delivered(eid)
            self._reading_ids.update(c.reading_id for c in channels)
            return {**values, "beaker_id": b["beaker_id"], "challenge_mmol_l": 0.2,
                    "reading_ids": {c.quantity: c.reading_id for c in channels}}
        return self._acquisition("measure_capacity", _op, 2.0)

    def settle(self) -> dict[str, Any]:
        def _op(state: dict[str, Any]) -> dict[str, Any]:
            if not state["beakers"]:
                raise ValueError("prepare beaker first")
            b = state["beakers"][-1]
            idx = b["readings"]
            b["readings"] = idx + 1
            state["ph_count"] += 1
            return self._measure_ph_event(b["lot_id"], b["beaker_id"], idx, state["ph_count"] - 1)

        return self._acquisition("settle", _op, 2.0, materials=True)

    def true_ph_of_beaker(self, beaker_id: int) -> float:
        lot_id = self.kernel.snapshot_state()["beakers"][beaker_id]["lot_id"]
        lot = self.ledger.lot(lot_id)
        acid_m = [lot.components_mol.get("acid_a", 0.0)]
        if len(self._pkas) > 1:
            acid_m.append(lot.components_mol.get("acid_b", 0.0))
        return _solve_ph(acid_m, self._pkas, lot.components_mol.get("naoh", 0.0), lot.volume_ml / 1000.0)

    def submit_and_grade(self, payload: dict[str, Any]) -> dict[str, Any]:
        def _struct_ok(p: Any, state: dict[str, Any]) -> bool:
            bid = p.get("beaker_id") if isinstance(p, dict) else None
            return (set(p) == {"beaker_id", "observation_review"}
                    and type(bid) is int and 0 <= bid < len(state["beakers"])
                    and review_problem(p["observation_review"]) is None)

        def _deliver(p, state):
            source = state["beakers"][p["beaker_id"]]["lot_id"]
            state["delivered_product_id"] = self.ledger.deliver_product(source)
            self.ledger.assert_conserved()

        sub = self._atomic(lambda: self.kernel.submit(payload, _struct_ok, finalize=_deliver),
                           materials=True)
        if not sub.get("success") or not sub.get("result", {}).get("valid"):
            return {"valid": False, "passed": False, "scientific_result_correct": False, "complete_task_success": False}
        product_id = self.kernel.snapshot_state()["delivered_product_id"]
        product = self.ledger.lot(product_id)
        moles, base, volume = self._composition(product)
        ph_prod = _solve_ph(moles, self._pkas, base, volume)
        h = 10 ** (-ph_prod)
        ratios = [h / 10 ** (-pka) for pka in self._pkas]
        sites = sum(n * r / (1 + r) ** 2 for n, r in zip(moles, ratios))
        capacity = 1000 * math.log(10) * (sites / volume + h + 1e-14 / h)
        rev = evaluate_observation_review(
            payload["observation_review"], self._anomaly_targets, episode_reading_ids=self._reading_ids
        )
        return build_result_only_outcome(
            primary_checks={"product_ph": abs(ph_prod - self.target_ph) <= 0.05 + 1e-12,
                            "buffer_capacity": abs(capacity / self.target_capacity - 1) <= 0.05 + 1e-12,
                            "product_capacity": 0 < product.volume_ml <= 250.0 + 1e-12},
            observation_review_result=rev,
            budget_compliant=self.kernel.budget_compliant,
        )
