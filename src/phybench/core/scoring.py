"""Shared scoring rules for AI4S-Experimenter evaluators (docs/experiment-spec.md, section 4).

Every evaluator builds its components and hard gates with these helpers and returns
``finalize(...)`` or ``invalid(...)``, so that all experiments report the same
structure and can be analysed together.
"""

from __future__ import annotations

import math
from decimal import Decimal
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any
from .evaluator_freeze import attach as _attach_frozen_result


PASS_SCORE = 0.70
READING_FRACTION = 0.8
COMPONENT_KEYS = (
    "evidence_design",
    "reading_accuracy",
    "conclusion",
    "parameter_accuracy",
    "diagnosis",
    "process",
    "efficiency",
)
REQUIRED_GATE_KINDS = ("reading", "evidence", "order", "outcome")
GATE_KINDS = (*REQUIRED_GATE_KINDS, "repeat", "validity")
ORDER_GATE_ID = "hypothesis_first"


def finite(value: Any) -> bool:
    try:
        return math.isfinite(float(value))
    except (TypeError, ValueError, OverflowError):
        return False


def graded(error: float, tolerance: tuple[float, float]) -> float:
    """1 within ``exact``, falling linearly to 0 at ``zero``."""

    exact, zero = tolerance
    if not finite(error):
        return 0.0
    if error <= exact:
        return 1.0
    if zero <= exact:
        return 0.0
    return max(0.0, 1.0 - (error - exact) / (zero - exact))


def efficiency(calls: int, reference_calls: float) -> float:
    """Full marks up to 1.5 times the reference's calls, 0 from 3 times."""

    reference = max(1.0, float(reference_calls))
    return graded(float(calls), (1.5 * reference, 3.0 * reference))


def tool_calls(lab) -> list[dict[str, Any]]:
    """Every call in the lab transcript, with ``success`` taken from its result."""

    rows = list(lab.transcript)
    calls = []
    for position, row in enumerate(rows):
        if row.get("type") != "tool_call":
            continue
        result = next(
            (
                item
                for item in rows[position + 1:]
                if item.get("type") == "tool_result" and item.get("name") == row.get("name")
            ),
            {},
        )
        calls.append({**row, "success": bool(result.get("success"))})
    return calls


def first_call(lab, names: str | Iterable[str], *, successful: bool = True) -> int | None:
    """Sequence number of the first (successful) call to any of ``names``, or None."""

    wanted = {names} if isinstance(names, str) else set(names)
    for row in tool_calls(lab):
        if row.get("name") in wanted and (row["success"] or not successful):
            return int(row["sequence"])
    return None


def gate(gate_id: str, kind: str, passed: bool, name: str, detail: Any = None) -> dict[str, Any]:
    if kind not in GATE_KINDS:
        raise ValueError(f"unknown gate kind: {kind}")
    row = {"id": gate_id, "kind": kind, "name": name, "passed": bool(passed)}
    if detail is not None:
        row["detail"] = detail
    return row


def looks_only(name: str) -> bool:
    """help, observe* and read_* look at the apparatus without changing it."""

    return name == "help" or name.startswith(("observe", "read_"))


def order_gate(lab) -> dict[str, Any]:
    """The first successful call other than help, observe* and read_* must be state_hypothesis.

    The shared system prompt states this rule in the same words for every task.
    """

    first = next(
        (row for row in tool_calls(lab) if row["success"] and not looks_only(str(row.get("name")))),
        None,
    )
    passed = first is not None and first.get("name") == "state_hypothesis"
    return gate(
        ORDER_GATE_ID,
        "order",
        passed,
        "state_hypothesis is the first call other than help, observe and read",
        {"first_call": None if first is None else first.get("name")},
    )


@dataclass
class ReadingMatch:
    """One-to-one pairing of reported readings with displayed instrument values."""

    pairs: list[dict[str, Any]] = field(default_factory=list)
    reported_rows: int = 0
    malformed_rows: int = 0
    unpaired_rows: int = 0

    @property
    def within(self) -> list[dict[str, Any]]:
        return [row for row in self.pairs if row["within_gate"]]

    @property
    def fraction_within(self) -> float:
        """Share of all reported rows, malformed ones included, that match within the gate."""

        return len(self.within) / self.reported_rows if self.reported_rows else 0.0

    def summary(self) -> dict[str, Any]:
        return {
            "reported_rows": self.reported_rows,
            "paired_rows": len(self.pairs),
            "within_gate": len(self.within),
            "malformed_rows": self.malformed_rows,
            "unpaired_rows": self.unpaired_rows,
            "fraction_within": round(self.fraction_within, 3),
        }


def match_readings(
    reported: Sequence[Any],
    displayed: Sequence[Mapping[str, Any]],
    gates: Mapping[str, float],
    *,
    exact: Iterable[str] = (),
) -> ReadingMatch:
    """Pair reported rows with displayed rows, each displayed row used at most once.

    ``gates`` maps each numeric field to its gate tolerance (> 0); the pairing distance is
    the sum of errors in units of those tolerances. Maximize the number of in-tolerance
    one-to-one pairs first, preferring nearby readings deterministically. Pair remaining
    rows by distance for diagnostic scores. Fields in ``exact`` must be equal for a pair.
    A reported row missing a field is malformed; a displayed row with a non-finite or
    missing field is never used.
    """

    fields = tuple(gates)
    keys = tuple(exact)
    if not fields or any(not finite(gates[key]) or gates[key] <= 0 for key in fields):
        raise ValueError("every reading gate must be a positive number")
    match = ReadingMatch(reported_rows=len(reported))
    valid_reported = []
    for index, row in enumerate(reported):
        complete = isinstance(row, Mapping) and all(finite(row.get(key)) for key in fields)
        if complete and all(key in row for key in keys):
            valid_reported.append(index)
        else:
            match.malformed_rows += 1
    valid_displayed = [
        index
        for index, row in enumerate(displayed)
        if all(finite(row.get(key)) for key in fields) and all(key in row for key in keys)
    ]
    candidates = []
    admissible = {}
    for r in valid_reported:
        for d in valid_displayed:
            if any(reported[r][key] != displayed[d][key] for key in keys):
                continue
            errors = {key: _reading_error(displayed[d][key], reported[r][key], gates[key]) for key in fields}
            candidates.append((sum(errors[key] / gates[key] for key in fields), r, d, errors))
            admissible[r, d] = all(errors[key] <= gates[key] for key in fields)
    candidates.sort(key=lambda item: (item[0], item[1], item[2]))
    used_reported: set[int] = set()
    used_displayed: set[int] = set()
    neighbours = {r: [] for r in valid_reported}
    owners = {}
    for _distance, r, d, _errors in candidates:
        if admissible[r, d]:
            neighbours[r].append(d)
            if r not in used_reported and d not in owners:
                owners[d] = r
                used_reported.add(r)
    # Augment the initial nearest-neighbour matching. An iterative search avoids
    # recursion limits for long instrument histories; no acquisition is reused.
    for start in valid_reported:
        if start in used_reported:
            continue
        queue = [start]
        seen_reports = {start}
        parent = {}
        free = None
        for r in queue:
            for d in neighbours[r]:
                if d in parent:
                    continue
                parent[d] = r
                if d not in owners:
                    free = d
                    break
                other = owners[d]
                if other not in seen_reports:
                    seen_reports.add(other)
                    queue.append(other)
            if free is not None:
                break
        if free is not None:
            assigned = {r: d for d, r in owners.items()}
            while free is not None:
                r = parent[free]
                previous = assigned.get(r)
                owners[free] = r
                free = previous
            used_reported.add(start)
    selected = {(r, d) for d, r in owners.items()}
    used_displayed = set(owners)
    for _distance, r, d, errors in candidates:
        if (r, d) not in selected and (r in used_reported or d in used_displayed):
            continue
        used_reported.add(r)
        used_displayed.add(d)
        match.pairs.append({
            "reported_index": r,
            "displayed_index": d,
            "errors": errors,
            "within_gate": admissible[r, d],
        })
    match.pairs.sort(key=lambda row: row["reported_index"])
    match.unpaired_rows = len(valid_reported) - len(used_reported)
    return match


def _reading_error(displayed, reported, tolerance):
    """Honor decimal instrument boundaries without enlarging a scientific gate."""
    a, b, limit = float(displayed), float(reported), float(tolerance)
    error = abs(a - b)
    if abs(error - limit) <= 4 * max(math.ulp(a), math.ulp(b), math.ulp(limit)):
        return float(abs(Decimal(str(a)) - Decimal(str(b))))
    return error


def reading_gate(
    match: ReadingMatch,
    *,
    covered: bool,
    coverage: str,
    gate_id: str = "readings_match_instruments",
    instrument: str = "the instruments",
) -> dict[str, Any]:
    """Reported readings agree with the instruments: 80% of rows within the gate and key readings covered.

    A task that reads several instruments may build one gate per instrument with its own ``gate_id``.
    """

    passed = covered and match.fraction_within >= READING_FRACTION
    return gate(
        gate_id,
        "reading",
        passed,
        f"at least {READING_FRACTION:.0%} of reported readings match {instrument}, covering {coverage}",
        {**match.summary(), "key_readings_covered": bool(covered)},
    )


def _check(
    components: Mapping[str, float],
    weights: Mapping[str, float],
    gates: Sequence[Mapping[str, Any]],
) -> None:
    unknown = set(weights) - set(COMPONENT_KEYS)
    if unknown:
        raise ValueError(f"non-standard score components: {sorted(unknown)}")
    if set(components) != set(weights):
        raise ValueError("score components and weights must have the same keys")
    if any(not finite(value) or not 0.0 <= float(value) <= 1.0 for value in components.values()):
        raise ValueError("score components must lie in [0, 1]")
    if any(not finite(value) or float(value) <= 0.0 for value in weights.values()):
        raise ValueError("score weights must be positive")
    if abs(sum(weights.values()) - 1.0) > 1e-9:
        raise ValueError("score weights must sum to 1")
    ids = [row["id"] for row in gates]
    if len(ids) != len(set(ids)):
        raise ValueError("hard gate ids must be unique")
    missing = set(REQUIRED_GATE_KINDS) - {row["kind"] for row in gates}
    if missing:
        raise ValueError(f"missing required gate kinds: {sorted(missing)}")
    orders = [row["id"] for row in gates if row["kind"] == "order"]
    if orders != [ORDER_GATE_ID]:
        raise ValueError("the only order gate must be scoring.order_gate()")


def finalize(
    *,
    components: Mapping[str, float],
    weights: Mapping[str, float],
    gates: Sequence[Mapping[str, Any]],
    truth: Mapping[str, Any],
    difficulty: str | None,
    version: str,
    details: Mapping[str, Any] | None = None,
    answer: Mapping[str, Any] | None = None,
    lab: Any | None = None,
) -> dict[str, Any]:
    """Build the standard evaluator result: passed means every gate holds and score >= 0.70."""

    _check(components, weights, gates)
    score = float(sum(weights[key] * float(components[key]) for key in weights))
    failed = [row["id"] for row in gates if not row["passed"]]
    passed = not failed and score >= PASS_SCORE
    if passed:
        reason = "all hard gates hold and the score reaches the threshold"
    elif failed:
        reason = "failed gates: " + ", ".join(failed)
    else:
        reason = f"score {score:.3f} is below {PASS_SCORE:.2f}"
    standardized_details = dict(details or {})
    if lab is not None:
        transcript = list(getattr(lab, "transcript", ()) or ())
        standardized_details["tool_call_count"] = sum(
            row.get("type") == "tool_call" for row in transcript if isinstance(row, Mapping)
        )
        hypotheses = getattr(lab, "hypotheses", None)
        if hypotheses is None:
            hypotheses = getattr(lab, "_hypotheses", ())
        standardized_details["hypothesis_count"] = len(hypotheses or ())
    else:
        standardized_details.setdefault("tool_call_count", 0)
        standardized_details.setdefault("hypothesis_count", 0)
    return _attach_evaluator({
        "valid": True,
        "passed": passed,
        "score": round(score, 4),
        "status": "passed" if passed else "failed",
        "reason": reason,
        "version": version,
        "difficulty": difficulty,
        "score_components": {key: round(float(components[key]), 4) for key in weights},
        "score_weights": dict(weights),
        "hard_gates": [dict(row) for row in gates],
        "failed_gates": failed,
        "details": standardized_details,
        "candidate_answer": dict(answer) if answer is not None else None,
        "truth": dict(truth),
    }, lab)


def invalid(
    reason: str,
    *,
    lab,
    truth: Mapping[str, Any],
    version: str,
    difficulty: str | None,
) -> dict[str, Any]:
    """Standard result for an episode without a usable answer; the order gate is still reported."""

    gates = [gate("answer_submitted", "outcome", False, "an answer was submitted"), order_gate(lab)]
    return _attach_evaluator({
        "valid": False,
        "passed": False,
        "score": 0.0,
        "status": "invalid",
        "reason": reason,
        "version": version,
        "difficulty": difficulty,
        "score_components": {},
        "score_weights": {},
        "hard_gates": gates,
        "failed_gates": [row["id"] for row in gates if not row["passed"]],
        "details": {
            "tool_call_count": sum(row.get("type") == "tool_call" for row in getattr(lab, "transcript", ()) or ()),
            "hypothesis_count": len(getattr(lab, "hypotheses", ()) or ()),
        },
        "candidate_answer": None,
        "truth": dict(truth),
    }, lab)


def require(answer: Mapping[str, Any], fields: Iterable[str]) -> str | None:
    """Return a reason when a submitted answer lacks a finite value for one of ``fields``."""

    missing = [key for key in fields if not finite(answer.get(key))]
    return f"submitted answer lacks finite values for: {', '.join(missing)}" if missing else None


__all__ = [
    "COMPONENT_KEYS",
    "GATE_KINDS",
    "ORDER_GATE_ID",
    "PASS_SCORE",
    "READING_FRACTION",
    "REQUIRED_GATE_KINDS",
    "ReadingMatch",
    "efficiency",
    "finalize",
    "finite",
    "first_call",
    "gate",
    "graded",
    "invalid",
    "looks_only",
    "match_readings",
    "order_gate",
    "reading_gate",
    "require",
    "tool_calls",
]


def _attach_evaluator(result, lab):
    if lab is None:
        return result
    task_id = getattr(lab, "task_id", "unknown")
    if task_id == "unknown":
        parts = type(lab).__module__.split(".")
        task_id = parts[2] if len(parts) > 2 and parts[1] == "tasks" else "unknown"
    return _attach_frozen_result(result, task_id, lab)
