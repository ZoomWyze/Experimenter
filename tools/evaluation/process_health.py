"""Operational process-health gates for model benchmark batches.

This module observes provider-reported usage and episode outcomes only. It does
not inspect private reasoning text or participate in scientific scoring.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable

SCHEMA_VERSION = 2
BASELINE_SCHEMA = "phybench.process-health-baseline.v2"
SUMMARY_SCHEMA = "phybench.process-health-summary.v2"


def _reasoning_tokens(event: dict[str, Any]) -> int | None:
    usage = event.get("usage")
    if not isinstance(usage, dict):
        return None
    candidates = [
        (usage.get("output_tokens_details") or {}).get("reasoning_tokens")
        if isinstance(usage.get("output_tokens_details"), dict) else None,
        (usage.get("completion_tokens_details") or {}).get("reasoning_tokens")
        if isinstance(usage.get("completion_tokens_details"), dict) else None,
        usage.get("reasoning_tokens"),
    ]
    for value in candidates:
        if type(value) is int and value >= 0:
            return value
    return None


def _has_standard_usage(event: dict[str, Any]) -> bool:
    usage = event.get("usage")
    if not isinstance(usage, dict) or not usage:
        return False
    return any(
        type(usage.get(key)) is int and usage.get(key) >= 0
        for key in ("input_tokens", "output_tokens", "prompt_tokens", "completion_tokens", "total_tokens")
    )


def _row_reasoning_status(row: dict[str, Any]) -> str:
    status = row.get("reasoning_usage_status")
    if status in ("complete", "unsupported", "incomplete"):
        return status
    return "complete" if row.get("reasoning_usage_complete") else "incomplete"


def validate_baseline(probe_baseline: dict[str, Any]) -> None:
    """Reject legacy baselines that used per-response reasoning averages."""
    if not isinstance(probe_baseline, dict):
        raise ValueError("Process-health baseline must be a JSON object")
    version = probe_baseline.get("schema_version")
    if version != SCHEMA_VERSION or "mean_reasoning_tokens_per_episode" not in probe_baseline:
        raise ValueError(
            "Incompatible legacy process-health baseline (missing schema_version=2 or "
            "mean_reasoning_tokens_per_episode); regenerate the baseline with "
            "tools/evaluation/build_process_baseline.py before running."
        )


def episode_metrics(result: dict[str, Any] | None,
                    events: Iterable[dict[str, Any]]) -> dict[str, Any]:
    responses = [e for e in events if e.get("type") == "model_response"]
    values = [_reasoning_tokens(e) for e in responses]
    known = [v for v in values if v is not None]
    if not responses:
        usage_status = "incomplete"
    elif len(known) == len(responses):
        usage_status = "complete"
    elif len(known) > 0:
        usage_status = "incomplete"
    elif all(_has_standard_usage(e) for e in responses):
        usage_status = "unsupported"
    else:
        usage_status = "incomplete"
    total = sum(known) if usage_status == "complete" else None
    result = result or {}
    reason = result.get("termination_reason")
    return {
        "reasoning_tokens": total,
        "mean_reasoning_tokens_per_response": sum(known) / len(known) if usage_status == "complete" else None,
        "reasoning_usage_status": usage_status,
        "reasoning_usage_complete": usage_status == "complete",
        "reasoning_response_count": len(responses),
        "reasoning_zero": total == 0 if usage_status == "complete" else None,
        "tool_requests": result.get("tool_requests") if type(result.get("tool_requests")) is int else None,
        "stopped_without_submitting": reason == "Model stopped without submitting",
        "termination_reason": reason,
        "status": result.get("status"),
    }


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    statuses = [_row_reasoning_status(r) for r in rows]
    reasoning = [r for r, s in zip(rows, statuses) if s == "complete"]
    unsupported = [r for r, s in zip(rows, statuses) if s == "unsupported"]
    reasoning_sum = sum(r["reasoning_tokens"] for r in reasoning)
    response_count = sum(r.get("reasoning_response_count", 0) for r in reasoning)
    zeros = [r["reasoning_zero"] for r in rows if r.get("reasoning_zero") is not None]
    tools = [r["tool_requests"] for r in rows if type(r["tool_requests"]) is int]
    stopped = [r for r in rows if r.get("termination_reason") is not None]
    if not rows or any(s == "incomplete" for s in statuses):
        aggregate_status = "incomplete"
    elif len(reasoning) == len(rows):
        aggregate_status = "complete"
    elif len(unsupported) == len(rows):
        aggregate_status = "unsupported"
    else:
        aggregate_status = "incomplete"
    per_response = reasoning_sum / response_count if response_count else None
    per_episode = reasoning_sum / len(reasoning) if reasoning else None
    return {
        "schema": SUMMARY_SCHEMA,
        "schema_version": SCHEMA_VERSION,
        "episode_count": len(rows),
        "reasoning_usage_status": aggregate_status,
        "reasoning_assessed_episodes": len(reasoning),
        "reasoning_unsupported_episodes": len(unsupported),
        "reasoning_response_count": response_count,
        "mean_reasoning_tokens": per_response,
        "mean_reasoning_tokens_per_response": per_response,
        "mean_reasoning_tokens_per_episode": per_episode,
        "reasoning_zero_episode_ratio": sum(zeros) / len(zeros) if zeros else None,
        "tool_request_assessed_episodes": len(tools),
        "mean_tool_requests": sum(tools) / len(tools) if tools else None,
        "termination_assessed_episodes": len(stopped),
        "model_stopped_without_submitting_ratio": (
            sum(r["stopped_without_submitting"] for r in stopped) / len(stopped) if stopped else None),
    }


@dataclass(frozen=True)
class HealthPolicy:
    min_episodes: int = 3
    watch_first_episodes: int = 20
    minimum_reasoning_tokens_per_episode: float = 100.0
    minimum_reasoning_fraction_of_probe: float = 0.5
    maximum_zero_reasoning_ratio: float = 0.5
    minimum_tool_request_fraction_of_probe: float = 0.5
    maximum_stopped_without_submit_ratio: float = 0.2


def assess(rows: list[dict[str, Any]], probe_baseline: dict[str, Any],
           policy: HealthPolicy = HealthPolicy()) -> dict[str, Any]:
    """Return an operational circuit-breaker decision for the early batch."""
    validate_baseline(probe_baseline)
    watched = rows[:policy.watch_first_episodes]
    current = summarize(watched)
    alerts: list[str] = []
    warnings: list[str] = []
    reasoning_status = current["reasoning_usage_status"]
    baseline_status = probe_baseline.get("reasoning_usage_status", "complete")
    if len(watched) >= policy.min_episodes:
        if reasoning_status == "unsupported" or baseline_status == "unsupported":
            warnings.append("reasoning_usage_unsupported")
        elif reasoning_status == "incomplete":
            alerts.append("reasoning_usage_incomplete")
            if current["mean_reasoning_tokens_per_episode"] is None:
                alerts.append("reasoning_usage_missing")
        else:
            mean_reasoning_episode = current["mean_reasoning_tokens_per_episode"]
            baseline_reasoning_episode = probe_baseline.get("mean_reasoning_tokens_per_episode")
            if mean_reasoning_episode is None:
                alerts.append("reasoning_usage_missing")
            elif mean_reasoning_episode < policy.minimum_reasoning_tokens_per_episode:
                alerts.append("reasoning_tokens_below_floor")
            elif (type(baseline_reasoning_episode) in (int, float) and baseline_reasoning_episode > 0
                  and mean_reasoning_episode < baseline_reasoning_episode * policy.minimum_reasoning_fraction_of_probe):
                alerts.append("reasoning_tokens_dropped_from_probe")
            zero_ratio = current["reasoning_zero_episode_ratio"]
            if zero_ratio is not None and zero_ratio >= policy.maximum_zero_reasoning_ratio:
                alerts.append("many_zero_reasoning_episodes")
        mean_tools = current["mean_tool_requests"]
        baseline_tools = probe_baseline.get("mean_tool_requests")
        if current["tool_request_assessed_episodes"] < len(watched):
            alerts.append("tool_request_usage_incomplete")
        if (type(mean_tools) in (int, float) and type(baseline_tools) in (int, float)
                and baseline_tools > 0 and mean_tools < baseline_tools * policy.minimum_tool_request_fraction_of_probe):
            alerts.append("tool_requests_dropped_from_probe")
        stopped_ratio = current["model_stopped_without_submitting_ratio"]
        if stopped_ratio is not None and stopped_ratio > policy.maximum_stopped_without_submit_ratio:
            alerts.append("many_model_stops_without_submit")
    return {"status": "pause_and_alert" if alerts else "continue",
            "alerts": alerts, "warnings": warnings,
            "reasoning_usage_status": reasoning_status,
            "window_episodes": len(watched), "metrics": current,
            "policy": policy.__dict__}


def probe_passes(rows: list[dict[str, Any]], required_count: int = 3) -> tuple[bool, list[str]]:
    """Require successful scientific results and usable process telemetry."""
    reasons: list[str] = []
    if len(rows) < required_count:
        reasons.append("too_few_probe_episodes")
    if any(r.get("complete_task_success") is not True for r in rows):
        reasons.append("probe_scientific_result_failed")
    if any(r.get("observation_review_correct") is not True for r in rows):
        reasons.append("probe_observation_review_failed")
    telemetry = [r.get("process_metrics") or {} for r in rows]
    metrics = summarize(telemetry)
    status = metrics["reasoning_usage_status"]
    if status == "incomplete":
        reasons.append("probe_reasoning_usage_incomplete")
    elif status == "complete":
        if any(type(m.get("reasoning_tokens")) is not int or m["reasoning_tokens"] == 0 for m in telemetry):
            reasons.append("probe_reasoning_tokens_zero_or_missing")
        per_episode = metrics["mean_reasoning_tokens_per_episode"]
        if per_episode is None or per_episode < 100:
            reasons.append("probe_reasoning_tokens_below_floor")
    if metrics["mean_tool_requests"] is None or metrics["mean_tool_requests"] <= 0:
        reasons.append("probe_tool_requests_missing")
    if metrics["termination_assessed_episodes"] < len(telemetry):
        reasons.append("probe_termination_status_missing")
    if (metrics["model_stopped_without_submitting_ratio"] is not None
            and metrics["model_stopped_without_submitting_ratio"] > 0.2):
        reasons.append("probe_model_stopped_without_submit")
    return not reasons, reasons
