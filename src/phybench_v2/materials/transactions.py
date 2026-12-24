"""Atomic, mass-conserving material lots with independent identity and lineage (C03)."""

from __future__ import annotations

import copy
import math
from dataclasses import dataclass, field


def _pos_finite(value: float, name: str, *, allow_zero: bool = False) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite numeric value")
    val = float(value)
    if not math.isfinite(val):
        raise ValueError(f"{name} must be finite")
    if allow_zero:
        if val < 0.0:
            raise ValueError(f"{name} must be non-negative")
    elif val <= 0.0:
        raise ValueError(f"{name} must be strictly positive")
    return val


@dataclass
class MaterialLot:
    """One tracked vessel/aliquot/sample/waste/product lot with conserved components."""

    lot_id: str
    kind: str  # stock, vessel, sample, waste, product
    volume_ml: float
    capacity_ml: float
    components_mol: dict[str, float] = field(default_factory=dict)
    parent_ids: tuple[str, ...] = ()
    parent_versions: tuple[tuple[str, int], ...] = ()
    revision: int = 0
    water_added_ml: float = 0.0

    def total_moles(self) -> float:
        return sum(self.components_mol.values())

    def snapshot(self) -> MaterialLot:
        return copy.deepcopy(self)


class MaterialLedger:
    """Atomic ledger guaranteeing conservation and zero partial writes on failure."""

    def __init__(self, *, episode_id: str) -> None:
        self.episode_id = str(episode_id)
        self._lots: dict[str, MaterialLot] = {}
        self._history: dict[tuple[str, int], MaterialLot] = {}
        self._counter = 0
        self._initial_totals: dict[str, float] = {}
        self._initial_volume: float = 0.0

    def _next_id(self, prefix: str) -> str:
        self._counter += 1
        return f"{self.episode_id}:{prefix}-{self._counter:04d}"

    def _get(self, lot_id: str) -> MaterialLot:
        if lot_id not in self._lots:
            raise ValueError(f"unknown lot_id: {lot_id}")
        return self._lots[lot_id]

    def create_lot(
        self,
        *,
        kind: str,
        volume_ml: float,
        capacity_ml: float,
        components_mol: dict[str, float] | None = None,
    ) -> str:
        if kind not in ("stock", "vessel", "sample"):
            raise ValueError("create initial stock, vessel or sample only")
        vol = _pos_finite(volume_ml, "volume_ml", allow_zero=True)
        cap = _pos_finite(capacity_ml, "capacity_ml")
        if vol > cap + 1e-12:
            raise ValueError("initial volume exceeds vessel capacity")
        comps: dict[str, float] = {}
        for k, v in (components_mol or {}).items():
            comps[str(k)] = _pos_finite(v, f"component {k}", allow_zero=True)
        if not math.isfinite(self._initial_volume + vol) or any(
            not math.isfinite(self._initial_totals.get(k, 0.0) + n) for k, n in comps.items()
        ):
            raise ValueError("non-finite inventory")
        lid = self._next_id(kind)
        self._lots[lid] = MaterialLot(
            lot_id=lid,
            kind=kind,
            volume_ml=vol,
            capacity_ml=cap,
            components_mol=comps,
        )
        self._initial_volume += vol
        for k, v in comps.items():
            self._initial_totals[k] = self._initial_totals.get(k, 0.0) + v
        return lid

    def lot(self, lot_id: str, revision: int | None = None) -> MaterialLot:
        current = self._get(lot_id)
        if revision is None or revision == current.revision:
            return current.snapshot()
        if (lot_id, revision) not in self._history:
            raise ValueError("unknown lot revision")
        return self._history[lot_id, revision].snapshot()

    def _snapshot_all(self) -> tuple[dict[str, MaterialLot], int]:
        return {k: v.snapshot() for k, v in self._lots.items()}, self._counter

    def _restore_all(self, snap: tuple[dict[str, MaterialLot], int]) -> None:
        self._lots, self._counter = snap

    def transfer_aliquot(
        self,
        *,
        source_id: str,
        volume_ml: float,
        target_id: str | None = None,
        new_kind: str = "sample",
        new_capacity_ml: float | None = None,
    ) -> str:
        """Proportionally transfer volume_ml from source to target (or new lot), atomically."""
        snap = self._snapshot_all()
        try:
            src = self._get(source_id)
            vol = _pos_finite(volume_ml, "volume_ml")
            if src.kind == "waste":
                raise ValueError("discarded material cannot be reused")
            if target_id is None and new_kind not in ("vessel", "sample", "waste", "product"):
                raise ValueError("invalid destination kind")
            if not src.volume_ml or vol > src.volume_ml + 1e-12:
                raise ValueError("insufficient volume in source lot")
            vol = min(vol, src.volume_ml)
            frac = vol / src.volume_ml if src.volume_ml > 0 else 0.0
            moved = {k: v * frac for k, v in src.components_mol.items()}

            if target_id is None:
                cap = new_capacity_ml if new_capacity_ml is not None else max(vol, src.capacity_ml)
                cap = _pos_finite(cap, "new_capacity_ml")
                if vol > cap + 1e-12:
                    raise ValueError("aliquot exceeds target capacity")
                tid = self._next_id(new_kind)
                self._lots[tid] = MaterialLot(
                    lot_id=tid,
                    kind=new_kind,
                    volume_ml=vol,
                    capacity_ml=cap,
                    components_mol=moved,
                    parent_ids=(source_id,),
                    parent_versions=((source_id, src.revision),),
                    water_added_ml=src.water_added_ml * frac,
                )
            else:
                tgt = self._get(target_id)
                if tgt.lot_id == src.lot_id:
                    raise ValueError("cannot transfer lot into itself")
                if tgt.volume_ml + vol > tgt.capacity_ml + 1e-12:
                    raise ValueError("transfer would exceed target capacity")
                tid = tgt.lot_id
                tgt.volume_ml += vol
                tgt.water_added_ml += src.water_added_ml * frac
                for k, v in moved.items():
                    tgt.components_mol[k] = tgt.components_mol.get(k, 0.0) + v
                tgt.parent_ids = tuple(dict.fromkeys((*tgt.parent_ids, source_id)))
                tgt.parent_versions = ((tid, tgt.revision), (source_id, src.revision))
                tgt.revision += 1

            src.volume_ml = max(0.0, src.volume_ml - vol)
            src.water_added_ml = max(0.0, src.water_added_ml - src.water_added_ml * frac)
            for k, v in moved.items():
                src.components_mol[k] = max(0.0, src.components_mol[k] - v)
            src.parent_versions = ((source_id, src.revision),)
            src.revision += 1

            self.assert_conserved()
            for key in (source_id, target_id):
                if key is not None:
                    old = snap[0][key]
                    self._history[key, old.revision] = old
            return tid
        except Exception:
            self._restore_all(snap)
            raise

    def discard_waste(self, source_id: str, volume_ml: float) -> str:
        return self.transfer_aliquot(source_id=source_id, volume_ml=volume_ml, new_kind="waste")

    def deliver_product(self, source_id: str, *, volume_ml: float | None = None) -> str:
        src = self._get(source_id)
        vol = src.volume_ml if volume_ml is None else volume_ml
        return self.transfer_aliquot(source_id=source_id, volume_ml=vol, new_kind="product")

    def assert_conserved(self, tol: float = 1e-9) -> None:
        total_vol = sum(l.volume_ml for l in self._lots.values())
        if abs(total_vol - self._initial_volume) > tol:
            raise AssertionError(f"volume conservation failed: {total_vol} != {self._initial_volume}")
        totals: dict[str, float] = {}
        for l in self._lots.values():
            for k, v in l.components_mol.items():
                totals[k] = totals.get(k, 0.0) + v
        for k in set(self._initial_totals) | set(totals):
            if abs(totals.get(k, 0.0) - self._initial_totals.get(k, 0.0)) > tol:
                raise AssertionError(
                    f"component conservation failed for {k}: {totals.get(k, 0.0)} != {self._initial_totals.get(k, 0.0)}"
                )
