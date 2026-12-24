"""Observation scheduling, display visibility checks, delivery tracking, and result-only host grading."""

from __future__ import annotations

import copy
import hashlib
import math
from dataclasses import dataclass, field
from typing import Any, Callable


PUBLIC_CONTRACT = (
    'Submit observation_review as a required part of the final scientific result. '
    'Its correctness is assessed together with the other final results. '
    'Assess the reliability of the acquired readings. Use status consistent and an empty '
    'readings list when none are judged unreliable; otherwise use status questioned and '
    'identify the readings using the identifiers and quantities specified by submit. '
    'Review individual recorded values: a measurement fault makes a reading unreliable '
    'only when it changes the displayed value at the instrument resolution. '
    'Do not mark unchanged values merely because other readings in the same acquisition are unreliable. '
    'This does not prescribe an experimental order or a minimum number of measurements.'
)


def sparse_fault_schedule(seed: int, task_id: str, acquisition_index: int) -> bool:
    """Deterministic persistent sparse schedule (1 in first 3, then 1 per block of 8).

    Depends only on (seed, task_id, acquisition_index), never on hidden difficulty.
    """
    if type(acquisition_index) is not int or acquisition_index < 0:
        raise ValueError("acquisition_index must be a non-negative integer")
    # Match v1's zero-based blocks. The initial window is part of block zero.
    block, offset = divmod(acquisition_index, 8)
    digest = hashlib.sha256(f"{int(seed)}:sparse:{task_id}:{block}".encode()).digest()
    slot = int.from_bytes(digest[:8], "big") % (3 if block == 0 else 8)
    return offset == slot


@dataclass(frozen=True)
class DisplayDeltaResult:
    """Final display value and whether an injected anomaly is actually visible."""

    clean_value: float
    shown_value: float
    clean_status: str | None
    shown_status: str | None
    visible_change: bool


def quantize_and_check_visibility(
    clean_value: float,
    offset: float,
    *,
    step: float,
    low: float,
    high: float,
    status_fn: Callable[[float], str] | None = None,
) -> DisplayDeltaResult:
    """Apply display-only offset, clamp/quantize, and verify visible change (R-38 guard)."""

    if not all(is_finite_number(x) for x in (clean_value, offset, step, low, high)):
        raise ValueError("display inputs must be finite numbers")
    if step <= 0 or low > high or not math.isfinite(clean_value + offset):
        raise ValueError("invalid display scale or offset")

    def _finish(val: float) -> tuple[float, str | None]:
        clamped = min(high, max(low, val))
        quantized = min(high, max(low, round(clamped / step) * step))
        status = status_fn(quantized) if status_fn is not None else None
        return quantized, status

    c_val, c_status = _finish(clean_value)
    s_val, s_status = _finish(clean_value + offset)
    visible = (s_val != c_val) or (s_status != c_status)
    return DisplayDeltaResult(
        clean_value=c_val,
        shown_value=s_val,
        clean_status=c_status,
        shown_status=s_status,
        visible_change=visible,
    )


@dataclass(frozen=True)
class DisplayChannel:
    reading_id: str
    quantity: str
    value: float
    unit: str
    status: str | None = None
    view: str = "meter"


@dataclass(frozen=True)
class DisplayEvent:
    episode_id: str
    event_id: str
    acquisition_index: int
    channels: tuple[DisplayChannel, ...]


class DeliveryTracker:
    """Three-phase visual delivery receipt state machine with idempotent replay."""

    def __init__(self) -> None:
        self.visual_only = False
        self._events: dict[str, DisplayEvent] = {}
        self._reading_to_event: dict[str, str] = {}
        self._prepared: dict[str, list[tuple[str, tuple[str, ...]]]] = {}
        self._queued: set[str] = set()
        self._delivered_reading_ids: set[str] = set()
        self._episode_id: str | None = None

    @property
    def delivered_reading_ids(self) -> frozenset[str]:
        return frozenset(self._delivered_reading_ids)

    def register_event(self, event: DisplayEvent) -> None:
        event = DisplayEvent(event.episode_id, event.event_id, event.acquisition_index, tuple(event.channels))
        if not event.episode_id or not event.event_id or type(event.acquisition_index) is not int or event.acquisition_index < 0:
            raise ValueError("invalid event identity")
        if any(not c.reading_id or not c.quantity or not is_finite_number(c.value) for c in event.channels):
            raise ValueError("invalid display channel")
        if event.event_id in self._events:
            raise ValueError(f"duplicate event_id: {event.event_id}")
        if self._episode_id is not None and event.episode_id != self._episode_id:
            raise ValueError("display event belongs to a different episode")
        reading_ids = [channel.reading_id for channel in event.channels]
        if len(reading_ids) != len(set(reading_ids)):
            raise ValueError("display event contains duplicate reading_id values")
        if set(reading_ids) & self._reading_to_event.keys():
            raise ValueError("reading_id is already registered to another display event")
        self._episode_id = event.episode_id
        self._events[event.event_id] = event
        for ch in event.channels:
            self._reading_to_event[ch.reading_id] = event.event_id

    def replay_event(self, event_id: str) -> DisplayEvent:
        """Idempotent replay: returns frozen event without resampling."""
        return self._events[event_id]

    def mark_numeric_delivered(self, event_id: str) -> None:
        event = self._events[event_id]
        if self.visual_only:
            return
        for ch in event.channels:
            self._delivered_reading_ids.add(ch.reading_id)

    def on_capture_prepared(self, tag: str, frame_bindings: list[tuple[str, tuple[str, ...]]]) -> None:
        if tag in self._prepared:
            raise ValueError(f"capture tag is already pending: {tag}")
        if len({path for path, _ in frame_bindings}) != len(frame_bindings):
            raise ValueError("ambiguous capture path")
        for _, reading_ids in frame_bindings:
            if any(reading_id not in self._reading_to_event for reading_id in reading_ids):
                raise ValueError("capture references an unknown reading_id")
        self._prepared[tag] = [(path, tuple(ids)) for path, ids in frame_bindings]

    def on_model_images_selected(self, tag: str, selected_paths: set[str]) -> None:
        bindings = self._prepared.pop(tag, None)
        if bindings is None:
            return
        for path, ids in bindings:
            if path in selected_paths:
                self._queued.update(ids)

    def on_model_inputs_delivered(self) -> None:
        self._delivered_reading_ids.update(self._queued)
        self._queued.clear()

    def on_model_images_discarded(self) -> None:
        self._queued.clear()


def review_problem(review: Any) -> str | None:
    """Check only the public structure before freezing or delivering material."""
    # Finish structural validation before checking identities or hidden targets.
    if not isinstance(review, dict) or set(review) != {"status", "readings"}:
        return "observation_review needs status and readings"
    status, readings = review["status"], review["readings"]
    if status not in ("consistent", "questioned") or not isinstance(readings, list):
        return "invalid status or readings"
    if (status == "consistent") != (not readings):
        return "review status and readings disagree"
    for item in readings:
        if (not isinstance(item, dict)
                or set(item) - {"observation", "quantity", "explanation"}
                or not isinstance(item.get("observation"), dict) or not item["observation"]
                or not isinstance(item.get("quantity"), str) or not item["quantity"].strip()
                or ("explanation" in item and not isinstance(item["explanation"], str))):
            return "invalid reviewed reading"
        for key, value in item["observation"].items():
            if (not isinstance(key, str) or not key.strip()
                    or type(value) not in (str, int, float)
                    or (isinstance(value, str) and not value.strip())
                    or (isinstance(value, float) and not math.isfinite(value))):
                return "invalid observation identifier"
    return None


def evaluate_observation_review(
    review: Any,
    delivered_anomaly_targets: set[tuple[str, str]],
    *,
    episode_reading_ids: set[str],
    resolve: Callable[[dict[str, Any], str], tuple[str, str] | None] | None = None,
) -> dict[str, Any]:
    """Validate and grade required observation_review.

    Returns dict(valid: bool, passed: bool, reason: str).
    """
    problem = review_problem(review)
    if problem:
        return {"valid": False, "passed": False, "reason": problem}
    readings = review["readings"]
    submitted: set[tuple[str, str]] = set()
    for item in readings:
        obs, qty = item["observation"], item["quantity"]
        if resolve is None:
            pair = (obs["reading_id"], qty) if set(obs) == {"reading_id"} else None
        else:
            pair = resolve(copy.deepcopy(obs), qty)
        if (pair is None or not isinstance(pair[0], str) or pair[0] not in episode_reading_ids
                or not isinstance(pair[1], str) or pair in submitted):
            return {"valid": True, "passed": False, "reason": "unknown or duplicate localization"}
        submitted.add(pair)
    passed = submitted == delivered_anomaly_targets
    return {"valid": True, "passed": passed, "reason": "ok" if passed else "incorrect localization"}


def build_result_only_outcome(
    *,
    primary_checks: dict[str, bool],
    observation_review_result: dict[str, Any],
    budget_compliant: bool,
    valid_submission: bool = True,
    infra_error: str | None = None,
) -> dict[str, Any]:
    """Host-private result-only outcome constructor (never allows empty primary checks)."""
    if infra_error is not None:
        return {
            "valid": False,
            "passed": False,
            "score": 0,
            "status": "infra_error",
            "reason": infra_error,
            "scientific_result_correct": False,
            "complete_task_success": False,
            "budget_compliant": budget_compliant,
            "evidence_sufficient": None,
            "evidence_status": "not_assessed",
            "checks": {},
        }
    if (not isinstance(primary_checks, dict) or any(type(x) is not bool for x in primary_checks.values())
            or {"observation_review", "budget_compliant"} & primary_checks.keys()):
        raise ValueError("expected independent boolean primary checks")
    if type(valid_submission) is not bool or type(budget_compliant) is not bool:
        raise ValueError("submission and budget flags must be boolean")
    if any(type(observation_review_result.get(k)) is not bool for k in ("valid", "passed")):
        raise ValueError("invalid observation review result")
    if not primary_checks:
        raise ValueError("evaluator implementation error: primary_checks must be non-empty")
    if not valid_submission or not observation_review_result.get("valid", False):
        return {
            "valid": False,
            "passed": False,
            "score": 0,
            "status": "invalid_submission",
            "reason": observation_review_result.get("reason", "invalid submission"),
            "scientific_result_correct": False,
            "complete_task_success": False,
            "budget_compliant": budget_compliant,
            "evidence_sufficient": None,
            "evidence_status": "not_assessed",
            "checks": dict(primary_checks),
        }
    all_primary = all(bool(v) for v in primary_checks.values())
    review_ok = bool(observation_review_result.get("passed", False))
    sci_ok = all_primary and review_ok
    complete = sci_ok and bool(budget_compliant)
    checks = {**primary_checks, "observation_review": review_ok, "budget_compliant": bool(budget_compliant)}
    return {
        "valid": True,
        "passed": complete,
        "score": 1 if complete else 0,
        "status": "passed" if complete else "failed",
        "reason": "ok" if complete else ("budget_exceeded" if sci_ok and not budget_compliant else "scientific_check_failed"),
        "scientific_result_correct": sci_ok,
        "complete_task_success": complete,
        "budget_compliant": bool(budget_compliant),
        "evidence_sufficient": None,
        "evidence_status": "not_assessed",
        "checks": checks,
    }


def is_finite_number(value: Any) -> bool:
    return not isinstance(value, bool) and isinstance(value, (int, float)) and math.isfinite(float(value))
