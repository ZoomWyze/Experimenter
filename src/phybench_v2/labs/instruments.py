"""Five reusable cross-task instrument components for the six BenchTop shared labs.

Matches the component registry in docs/v2_design/shared_labs_spec.md:
1. DCBenchSupply       (Lab 1: controlled DC source + switch + load + interlock)
2. MeterDisplay        (Labs 1-6: quantized display + DeliveryTracker + idempotent replay)
3. MaterialPoolTool    (Lab 4 & spectral_mixture_prep: conserved MaterialLedger actions)
4. FiniteSlotCounter   (Labs 4, 5, 6: atomic finite slot / quota tracker)
5. SpectralDetector    (Lab 2 & Lab 4 spectrophotometry: dark/blank + saturation guard)
"""

from __future__ import annotations

import copy
from uuid import uuid4
from typing import Any

from phybench_v2.core.observation import (
    DeliveryTracker,
    DisplayChannel,
    DisplayEvent,
    quantize_and_check_visibility,
)
from phybench_v2.core.state import Port
from phybench_v2.materials.transactions import MaterialLedger


class DCBenchSupply:
    """Controlled DC source, switch, load box, and de-energized service interlock."""

    def __init__(
        self,
        *,
        load_low_ohm: float = 1.0,
        load_high_ohm: float = 1000.0,
        voltage_low_v: float = 0.0,
        voltage_high_v: float = 12.0,
    ) -> None:
        self.load_port = Port("load_ohm", "ohm", load_low_ohm, load_high_ohm)
        self.voltage_port = Port("source_v", "V", voltage_low_v, voltage_high_v)
        self.energized: bool = False
        self.source_v: float = 0.0
        self.load_ohm: float = max(load_low_ohm, min(load_high_ohm, 10.0))
        self.service_count: int = 0

    def set_source(self, volts: float) -> dict[str, Any]:
        val = self.voltage_port.validate(volts)
        self.source_v = val
        return {"source_v": val, "energized": self.energized}

    def set_load(self, ohm: float) -> dict[str, Any]:
        val = self.load_port.validate(ohm)
        self.load_ohm = val
        return {"load_ohm": val, "energized": self.energized}

    def close_switch(self) -> dict[str, Any]:
        self.energized = True
        return {"energized": True, "source_v": self.source_v, "load_ohm": self.load_ohm}

    def open_switch(self) -> dict[str, Any]:
        self.energized = False
        return {"energized": False, "source_v": self.source_v, "load_ohm": self.load_ohm}

    def service_interlock(self) -> dict[str, Any]:
        if self.energized:
            raise ValueError("open the switch before servicing or changing ranges")
        self.service_count += 1
        return {"serviced": True, "service_count": self.service_count, "energized": False}

    def status(self) -> dict[str, Any]:
        return {
            "energized": self.energized,
            "source_v": self.source_v,
            "load_ohm": self.load_ohm,
            "service_count": self.service_count,
        }


class MeterDisplay:
    """Shared quantized display component with DeliveryTracker and idempotent replay."""

    def __init__(self, *, episode_id: str, tracker: DeliveryTracker) -> None:
        self.episode_id = str(episode_id)
        self.tracker = tracker
        self._event_counter: int = 0
        self._namespace = uuid4().hex
        self._cached_payloads: dict[str, dict[str, Any]] = {}

    def emit(
        self,
        *,
        quantity: str,
        true_value: float,
        unit: str,
        step: float,
        low: float,
        high: float,
        view: str,
        offset: float = 0.0,
        acquisition_index: int = 0,
        event_id: str | None = None,
    ) -> dict[str, Any]:
        decision = quantize_and_check_visibility(
            float(true_value), float(offset), step=float(step), low=float(low), high=float(high)
        )
        eid = event_id or f"{self._namespace}:meter:{self._event_counter:04d}"
        self._event_counter += 1
        rid = f"{eid}:{quantity}"
        self.tracker.register_event(
            DisplayEvent(
                episode_id=self.episode_id,
                event_id=eid,
                acquisition_index=int(acquisition_index),
                channels=(
                    DisplayChannel(rid, str(quantity), decision.shown_value, str(unit), view=str(view)),
                ),
            )
        )
        self.tracker.mark_numeric_delivered(eid)
        adjusted = float(true_value) + float(offset)
        clamped = (adjusted < float(low)) or (adjusted > float(high))
        payload = {
            "event_id": eid,
            "reading_id": rid,
            "quantity": str(quantity),
            "value": float(decision.shown_value),
            "unit": str(unit),
            "view": str(view),
            "clamped": bool(clamped),
            "visible_change": bool(decision.visible_change),
        }
        self._cached_payloads[eid] = copy.deepcopy(payload)
        return payload

    def replay(self, event_id: str) -> dict[str, Any]:
        if event_id not in self._cached_payloads:
            raise KeyError(f"unknown display event {event_id!r}")
        payload = copy.deepcopy(self._cached_payloads[event_id])
        payload["replayed"] = True
        return payload

    def event_ids(self) -> list[str]:
        return list(self._cached_payloads.keys())


class MaterialPoolTool:
    """Action-level conserved material ledger wrapper with atomic rollback."""

    def __init__(self, ledger: MaterialLedger) -> None:
        self.ledger = ledger

    def _run_atomic(self, fn):
        snapshot = copy.deepcopy(vars(self.ledger))
        try:
            return fn()
        except Exception:
            vars(self.ledger).clear()
            vars(self.ledger).update(snapshot)
            raise

    def create_stock(
        self,
        *,
        volume_ml: float,
        capacity_ml: float | None = None,
        components_mol: dict[str, float] | None = None,
    ) -> dict[str, Any]:
        cap = float(volume_ml if capacity_ml is None else capacity_ml)
        lot_id = self._run_atomic(
            lambda: self.ledger.create_lot(
                kind="stock",
                volume_ml=float(volume_ml),
                capacity_ml=cap,
                components_mol=dict(components_mol or {}),
            )
        )
        return {"lot_id": lot_id, "volume_ml": float(volume_ml), "capacity_ml": cap}

    def transfer(
        self,
        *,
        source_lot: str,
        volume_ml: float,
        target_lot: str | None = None,
        new_kind: str = "sample",
        new_capacity_ml: float | None = None,
    ) -> dict[str, Any]:
        dest = self._run_atomic(
            lambda: self.ledger.transfer_aliquot(
                source_id=source_lot,
                volume_ml=float(volume_ml),
                target_id=target_lot,
                new_kind=new_kind,
                new_capacity_ml=new_capacity_ml,
            )
        )
        return {
            "source_lot": source_lot,
            "target_lot": dest,
            "transferred_ml": float(volume_ml),
            "source_remaining_ml": float(self.ledger.lot(source_lot).volume_ml),
            "target_volume_ml": float(self.ledger.lot(dest).volume_ml),
        }

    def balance_summary(self) -> dict[str, Any]:
        lots = {}
        for lot_id in sorted(self.ledger._lots.keys()):
            lot = self.ledger.lot(lot_id)
            lots[lot_id] = {
                "kind": lot.kind,
                "volume_ml": float(lot.volume_ml),
                "capacity_ml": float(lot.capacity_ml),
                "components_mol": dict(lot.components_mol),
            }
        return {"lot_count": len(lots), "lots": lots}


class FiniteSlotCounter:
    """Atomic finite integer slot / consumable quota counter."""

    def __init__(self, *, name: str, capacity: int) -> None:
        if isinstance(capacity, bool) or not isinstance(capacity, int) or capacity < 0:
            raise ValueError("slot capacity must be a non-negative integer")
        self.name = str(name)
        self.capacity = capacity
        self.used = 0

    def consume(self, count: int = 1) -> dict[str, Any]:
        if isinstance(count, bool) or not isinstance(count, int) or count <= 0:
            raise ValueError("consume count must be a positive integer")
        if self.used + count > self.capacity:
            raise ValueError(f"{self.name} exhausted: {self.used}/{self.capacity} used")
        self.used += count
        return self.status()

    def status(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "used": self.used,
            "capacity": self.capacity,
            "remaining": self.capacity - self.used,
        }


class SpectralDetector:
    """Shared optical / diffraction / spectral detector with blank and saturation guard."""

    def __init__(
        self,
        *,
        meter: MeterDisplay,
        unit: str = "AU",
        step: float = 0.001,
        low: float = 0.0,
        high: float = 2.0,
        view: str = "spectrophotometer",
    ) -> None:
        self.meter = meter
        self.unit = str(unit)
        self.step = float(step)
        self.low = float(low)
        self.high = float(high)
        self.view = str(view)
        self.blank_baseline: float = 0.0

    def calibrate_blank(self, raw_blank_value: float) -> dict[str, Any]:
        val = float(raw_blank_value)
        if val != val or val in (float("inf"), float("-inf")):
            raise ValueError("blank value must be finite")
        self.blank_baseline = val
        return {"blank_baseline": self.blank_baseline, "unit": self.unit}

    def measure(
        self,
        *,
        raw_value: float,
        quantity: str = "absorbance",
        offset: float = 0.0,
        acquisition_index: int = 0,
    ) -> dict[str, Any]:
        corrected = float(raw_value) - self.blank_baseline
        reading = self.meter.emit(
            quantity=quantity,
            true_value=corrected,
            unit=self.unit,
            step=self.step,
            low=self.low,
            high=self.high,
            view=self.view,
            offset=offset,
            acquisition_index=acquisition_index,
        )
        reading["saturated"] = bool(reading["clamped"] and reading["value"] >= self.high - 1e-12)
        return reading
