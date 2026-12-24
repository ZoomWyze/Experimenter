"""Kernel state, ports, logical clock, hash-chained event log, and budget control."""

from __future__ import annotations

import copy
import hashlib
import json
from dataclasses import dataclass
from typing import Any, Callable

MAX_TOOL_REQUESTS = 200


def _check_json_types(value: Any) -> None:
    # json.dumps would silently stringify integer keys and convert tuples to lists.
    if type(value) is dict:
        for key, child in value.items():
            if type(key) is not str:
                raise ValueError("state and event keys must be strings")
            _check_json_types(child)
    elif type(value) is list:
        for child in value:
            _check_json_types(child)
    elif value is not None and type(value) not in (str, bool, int, float):
        raise ValueError("unsupported state or event type")


def canonical_digest(payload: Any) -> str:
    _check_json_types(payload)
    encoded = json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


@dataclass(frozen=True)
class Port:
    """Declared instrument port with unit and valid operating bounds."""

    name: str
    unit: str
    low: float
    high: float

    def __post_init__(self) -> None:
        if (
            isinstance(self.low, bool)
            or isinstance(self.high, bool)
            or not isinstance(self.low, (int, float))
            or not isinstance(self.high, (int, float))
            or not float("-inf") < self.low < float("inf")
            or not float("-inf") < self.high < float("inf")
            or self.low > self.high
        ):
            raise ValueError("port bounds must be finite and low must not exceed high")

    def validate(self, value: float) -> float:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"port {self.name} requires a finite numeric value")
        val = float(value)
        if val != val or val in (float("inf"), float("-inf")):
            raise ValueError(f"port {self.name} requires a finite numeric value")
        if not (self.low <= val <= self.high):
            raise ValueError(f"port {self.name} value {val} outside [{self.low}, {self.high}]")
        return val


@dataclass(frozen=True)
class EventRecord:
    """Immutable hash-chained event record."""

    sequence: int
    tool_step: int
    acquisition_index: int | None
    kind: str
    action: str
    success: bool
    payload: dict[str, Any]
    prev_event_hash: str
    event_hash: str


class LabKernel:
    """Deterministic lab kernel separating tool requests from physical acquisitions.

    - Failed actions leave state and acquisition_index unchanged.
    - Read-only queries/replays increment tool_step but never acquisition_index.
    - Event log maintains a continuous SHA-256 hash chain for offline replay checks.
    """

    def __init__(
        self,
        *,
        episode_id: str,
        task_id: str,
        max_requests: int = MAX_TOOL_REQUESTS,
        initial_state: dict[str, Any] | None = None,
    ) -> None:
        self.episode_id = str(episode_id)
        self.task_id = str(task_id)
        if type(max_requests) is not int or not 1 <= max_requests <= MAX_TOOL_REQUESTS:
            raise ValueError("request budget must be an integer within the protocol limit")
        if initial_state is not None and not isinstance(initial_state, dict):
            raise ValueError("initial state must be an object")
        self.max_requests = max_requests
        self._state: dict[str, Any] = copy.deepcopy(initial_state or {})
        canonical_digest(self._state)
        self.clock_s: float = 0.0
        self.tool_step: int = 0
        self.acquisition_index: int = 0
        self._events: list[EventRecord] = []
        self._last_hash: str = "0" * 64
        self._submitted: dict[str, Any] | None = None

    @property
    def events(self) -> tuple[EventRecord, ...]:
        return tuple(copy.deepcopy(self._events))

    @property
    def budget_compliant(self) -> bool:
        return self.submitted or self.tool_step <= self.max_requests

    @property
    def submitted(self) -> bool:
        return self._submitted is not None

    def snapshot_state(self) -> dict[str, Any]:
        return copy.deepcopy(self._state)

    def state_digest(self) -> str:
        return canonical_digest({"clock_s": self.clock_s, "state": self._state})

    def _append_event(
        self,
        *,
        kind: str,
        action: str,
        success: bool,
        acquisition_index: int | None,
        payload: dict[str, Any],
    ) -> EventRecord:
        seq = len(self._events)
        body = {
            "sequence": seq,
            "tool_step": self.tool_step,
            "acquisition_index": acquisition_index,
            "kind": kind,
            "action": action,
            "success": success,
            "payload": payload,
            "prev_event_hash": self._last_hash,
        }
        digest = canonical_digest(body)
        rec = EventRecord(
            sequence=seq,
            tool_step=self.tool_step,
            acquisition_index=acquisition_index,
            kind=kind,
            action=action,
            success=success,
            payload=copy.deepcopy(payload),
            prev_event_hash=self._last_hash,
            event_hash=digest,
        )
        self._events.append(rec)
        self._last_hash = digest
        return rec

    def run_action(
        self,
        action_name: str,
        fn: Callable[[dict[str, Any]], dict[str, Any]],
        *,
        is_acquisition: bool = False,
        advance_clock_s: float = 0.0,
    ) -> dict[str, Any]:
        """Execute an action atomically against a working copy of state."""
        if not isinstance(action_name, str) or not action_name:
            raise ValueError("invalid action name")
        if (
            isinstance(advance_clock_s, bool)
            or not isinstance(advance_clock_s, (int, float))
            or not float("-inf") < advance_clock_s < float("inf")
            or advance_clock_s < 0
        ):
            raise ValueError("clock advance must be finite and non-negative")
        self.tool_step += 1
        if self.tool_step > self.max_requests:
            self._append_event(
                kind="budget_exceeded",
                action=action_name,
                success=False,
                acquisition_index=None,
                payload={"error": "request budget exceeded"},
            )
            return {"success": False, "error": "request budget exceeded", "budget_exceeded": True}

        if self.submitted:
            self._append_event(
                kind="frozen",
                action=action_name,
                success=False,
                acquisition_index=None,
                payload={"error": "episode is frozen after a valid submission"},
            )
            return {"success": False, "error": "episode is frozen after a valid submission"}

        draft = copy.deepcopy(self._state)
        try:
            next_clock = self.clock_s + float(advance_clock_s)
            if not next_clock < float("inf"):
                raise ValueError("clock overflow")
            result = copy.deepcopy(fn(draft))
            # Do not let retained callback references mutate committed state.
            draft = copy.deepcopy(draft)
        except Exception as exc:
            # Atomic rollback: draft discarded, state & acquisition_index untouched.
            self._append_event(
                kind="error",
                action=action_name,
                success=False,
                acquisition_index=None,
                payload={"error": str(exc)},
            )
            return {"success": False, "error": str(exc)}

        acq_idx: int | None = None
        if is_acquisition:
            acq_idx = self.acquisition_index
        try:
            event_payload = result if isinstance(result, dict) else {"value": result}
            # Build the durable record before committing the draft state. A result
            # that cannot be represented as strict JSON must not partially commit.
            canonical_digest(draft)
            canonical_digest(event_payload)
            event = self._append_event(
                kind="acquisition" if is_acquisition else "control",
                action=action_name,
                success=True,
                acquisition_index=acq_idx,
                payload=event_payload,
            )
        except Exception as exc:
            self._append_event(
                kind="error",
                action=action_name,
                success=False,
                acquisition_index=None,
                payload={"error": str(exc)},
            )
            return {"success": False, "error": str(exc)}

        self._state = draft
        self.clock_s = next_clock
        if is_acquisition:
            self.acquisition_index += 1
        return {
            "success": True,
            "result": copy.deepcopy(result),
            "event_sequence": event.sequence,
            "acquisition_index": acq_idx,
        }

    def submit(
        self,
        payload: Any,
        validate: Callable[[Any, dict[str, Any]], bool],
        *,
        finalize: Callable[[dict[str, Any], dict[str, Any]], None] | None = None,
    ) -> dict[str, Any]:
        """Freeze the episode on its first structurally valid submission.

        ``validate`` is a pure structural validator and receives copies of the
        candidate payload and state snapshot. Scientific grading remains a
        separate host-private operation. Optional finalize runs on the draft
        only after validation. Callers must stage any external resources.
        """

        def validate_submission(state: dict[str, Any]) -> dict[str, bool]:
            if not isinstance(payload, dict):
                return {"valid": False}
            canonical_digest(payload)
            is_valid = validate(copy.deepcopy(payload), copy.deepcopy(state))
            if type(is_valid) is not bool:
                raise ValueError("submission validator must return bool")
            if is_valid and finalize is not None:
                finalize(copy.deepcopy(payload), state)
            return {"valid": is_valid}

        response = self.run_action("submit", validate_submission)
        if response.get("success") and response.get("result", {}).get("valid") is True:
            self._submitted = copy.deepcopy(payload)
        return response

    def verify_event_chain(self) -> bool:
        """Verify continuous sequence and SHA-256 hash chain."""
        expected_prev = "0" * 64
        for expected_seq, rec in enumerate(self._events):
            if rec.sequence != expected_seq or rec.prev_event_hash != expected_prev:
                return False
            body = {
                "sequence": rec.sequence,
                "tool_step": rec.tool_step,
                "acquisition_index": rec.acquisition_index,
                "kind": rec.kind,
                "action": rec.action,
                "success": rec.success,
                "payload": rec.payload,
                "prev_event_hash": rec.prev_event_hash,
            }
            if canonical_digest(body) != rec.event_hash:
                return False
            expected_prev = rec.event_hash
        return expected_prev == self._last_hash and len(self._events) == self.tool_step
