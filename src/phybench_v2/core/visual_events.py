"""F02 visual event contract primitives (capture_panel, crop_history, replay_view, inspect_live).

Enforces the four F02 invariants without touching v1 runtime or live GPU renderers:
- capture_panel: binds to an existing display event without duplicating acquisition or advancing clock.
- crop_history: produces a derived crop referencing only the original frozen frame digest/pixels.
- replay_view: renders strictly from a frozen historical snapshot; fails closed when snapshot is missing.
- inspect_live: explicitly marks live timestamp & creates a fresh acquisition event (never labeled historical).
"""

from __future__ import annotations

import hashlib
import json
import math
import uuid
from dataclasses import dataclass
from typing import Any


def _digest(payload: Any) -> str:
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


@dataclass(frozen=True)
class FrozenFrame:
    """Immutable captured display frame bound to a single display event."""

    frame_id: str
    event_id: str
    acquisition_index: int
    timestamp_s: float
    is_live: bool
    width: int
    height: int
    pixel_sha256: str
    channels: int
    source_frame_id: str | None = None
    crop_box: tuple[int, int, int, int] | None = None


class VisualEventStore:
    """Host-side store enforcing F02 immutability, crop lineage, and replay/live separation."""

    def __init__(self) -> None:
        self._frames: dict[str, FrozenFrame] = {}
        self._pixels: dict[str, bytes] = {}
        self._private_readings: dict[str, str] = {}
        self._event_to_frame: dict[str, str] = {}
        self._clock_s: float = 0.0
        self._next_acq: int = 0

    @property
    def clock_s(self) -> float:
        return self._clock_s

    @property
    def acquisition_count(self) -> int:
        return self._next_acq

    def record_acquisition(
        self,
        *,
        event_id: str,
        timestamp_s: float,
        width: int,
        height: int,
        pixel_bytes: bytes,
        readings: dict[str, Any],
        is_live: bool = False,
    ) -> FrozenFrame:
        """Freeze tightly packed, row-major 8-bit grayscale, RGB or RGBA pixels."""
        if type(event_id) is not str or not event_id.strip() or event_id in self._event_to_frame:
            raise ValueError("missing or duplicate event_id")
        if type(timestamp_s) not in (int, float) or not math.isfinite(timestamp_s) or timestamp_s < self._clock_s:
            raise ValueError("expected a finite, nondecreasing timestamp")
        if any(type(n) is not int or n <= 0 for n in (width, height)):
            raise ValueError("invalid frame dimensions")
        if type(is_live) is not bool or type(pixel_bytes) not in (bytes, bytearray):
            raise ValueError("invalid frame payload")
        pixels = bytes(pixel_bytes)
        channels, remainder = divmod(len(pixels), width * height)
        if remainder or channels not in (1, 3, 4):
            raise ValueError("expected tightly packed L, RGB or RGBA bytes")
        if not isinstance(readings, dict):
            raise ValueError("expected host readings mapping")
        private = json.dumps(readings, allow_nan=False)
        frame_id = "f:" + uuid.uuid4().hex
        frame = FrozenFrame(
            frame_id=frame_id,
            event_id=event_id,
            acquisition_index=self._next_acq,
            timestamp_s=float(timestamp_s),
            is_live=is_live,
            width=width,
            height=height,
            pixel_sha256=hashlib.sha256(pixels).hexdigest(),
            channels=channels,
        )
        self._pixels[frame_id] = pixels
        self._private_readings[event_id] = private
        self._next_acq += 1
        self._clock_s = frame.timestamp_s
        self._frames[frame_id] = frame
        self._event_to_frame[event_id] = frame_id
        return frame

    def frame_pixels(self, frame_id: str) -> bytes:
        """Resolve a frame only inside its owning session."""
        return self._pixels[frame_id]

    def host_readings(self, event_id: str) -> dict[str, Any]:
        """Host audit only. Never attach numeric readings to visual receipts."""
        return json.loads(self._private_readings[event_id])

    def capture_panel(self, event_id: str) -> dict[str, Any]:
        """Bind panel capture to an existing display event without new acquisition or clock advance."""
        if event_id not in self._event_to_frame:
            raise KeyError(f"unknown display event_id: {event_id}")
        frame = self._frames[self._event_to_frame[event_id]]
        self.frame_pixels(frame.frame_id)
        return {
            "action": "capture_panel",
            "event_id": frame.event_id,
            "frame_id": frame.frame_id,
            "acquisition_index": frame.acquisition_index,
            "timestamp_s": frame.timestamp_s,
            "pixel_sha256": frame.pixel_sha256,
            "shared_event": True,
            "clock_advanced": False,
        }

    def crop_history(
        self,
        source_frame_id: str,
        box: tuple[int, int, int, int],
        *,
        injected_readings: dict[str, Any] | None = None,
    ) -> FrozenFrame:
        """Crop strictly from an existing historical frame; reject injected readings."""
        if source_frame_id not in self._frames:
            raise KeyError(f"missing source frame: {source_frame_id}")
        if injected_readings is not None:
            raise ValueError("crop_history cannot inject readings not present in original frame")
        src = self._frames[source_frame_id]
        if not isinstance(box, (tuple, list)) or len(box) != 4 or any(type(n) is not int for n in box):
            raise ValueError("expected four integer crop coordinates")
        box = tuple(box)
        x0, y0, x1, y1 = box
        if not (0 <= x0 < x1 <= src.width and 0 <= y0 < y1 <= src.height):
            raise ValueError("crop box out of bounds")
        crop_id = "c:" + _digest([src.frame_id, box])
        if crop_id in self._frames:
            return self._frames[crop_id]
        source = self.frame_pixels(src.frame_id)
        pixels = b"".join(
            source[(y * src.width + x0) * src.channels:(y * src.width + x1) * src.channels]
            for y in range(y0, y1)
        )
        cropped = FrozenFrame(
            frame_id=crop_id,
            event_id=src.event_id,
            acquisition_index=src.acquisition_index,
            timestamp_s=src.timestamp_s,
            is_live=False,
            width=x1 - x0,
            height=y1 - y0,
            pixel_sha256=hashlib.sha256(pixels).hexdigest(),
            channels=src.channels,
            source_frame_id=src.frame_id,
            crop_box=box,
        )
        self._pixels[crop_id] = pixels
        self._frames[crop_id] = cropped
        return cropped

    def replay_view(self, event_id: str) -> dict[str, Any]:
        """Replay strictly from frozen snapshot; fail closed if snapshot is missing."""
        if event_id not in self._event_to_frame:
            raise KeyError(f"snapshot missing for event_id: {event_id}; refusing to substitute live state")
        frame = self._frames[self._event_to_frame[event_id]]
        self.frame_pixels(frame.frame_id)
        return {
            "action": "replay_view",
            "event_id": frame.event_id,
            "frame_id": frame.frame_id,
            "acquisition_index": frame.acquisition_index,
            "timestamp_s": frame.timestamp_s,
            "is_live": False,
            "pixel_sha256": frame.pixel_sha256,
            "is_historical_replay": True,
        }

    def inspect_live(
        self,
        *,
        event_id: str,
        timestamp_s: float,
        width: int,
        height: int,
        pixel_bytes: bytes,
        readings: dict[str, Any],
    ) -> dict[str, Any]:
        """Create a fresh live acquisition with explicit timestamp; never labeled historical replay."""
        frame = self.record_acquisition(
            event_id=event_id,
            timestamp_s=timestamp_s,
            width=width,
            height=height,
            pixel_bytes=pixel_bytes,
            readings=readings,
            is_live=True,
        )
        return {
            "action": "inspect_live",
            "event_id": frame.event_id,
            "frame_id": frame.frame_id,
            "acquisition_index": frame.acquisition_index,
            "timestamp_s": frame.timestamp_s,
            "is_live": True,
            "is_historical_replay": False,
            "pixel_sha256": frame.pixel_sha256,
        }
