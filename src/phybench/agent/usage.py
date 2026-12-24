"""Passive, cross-track accounting; never estimates missing provider usage."""
from __future__ import annotations

import copy
import json


TOOL_OUTPUT_ENCODING = "compact-json-lossless-v1"


def tool_output_json(value, *, default=None):
    """Remove whitespace only: retain all fields, samples and float precision."""
    return json.dumps(value, ensure_ascii=False,
                      separators=(",", ":"), default=default)


class ModelUsage:
    def __init__(self):
        self.phases = {}
        self.transport_retry_count = 0
        self.format_correction_count = 0
        self.no_tool_call_continuations = 0
        self.consecutive_degenerate_turns = 0
        self.total_degenerate_turns = 0
        self._guardrail_requests = 0

    @property
    def total_model_requests(self) -> int:
        return self._guardrail_requests

    def phase_requests(self, phase: str) -> int:
        return int(self.phases.get(phase, {}).get("requests", 0))

    def record_degenerate_turn(self, kind: str) -> None:
        if kind == "format_correction":
            self.format_correction_count += 1
        elif kind == "no_tool_call_continuation":
            self.no_tool_call_continuations += 1
        self.consecutive_degenerate_turns += 1
        self.total_degenerate_turns += 1

    def reset_consecutive_degenerate_turns(self) -> None:
        self.consecutive_degenerate_turns = 0

    def observe(self, kind, payload):
        if kind == "model_transport_retry":
            self.transport_retry_count += 1
            return True
        if kind not in ("model_request", "model_response"):
            return False
        phase = payload.get("phase") or "decision"
        row = self.phases.setdefault(phase, dict(requests=0, responses=0,
            responses_with_usage=0, input_tokens=0, output_tokens=0,
            responses_with_input_tokens=0, responses_with_output_tokens=0))
        if kind == "model_request":
            row["requests"] += 1
            if not payload.get("is_transport_retry") and phase != "final_summary":
                self._guardrail_requests += 1
        else:
            row["responses"] += 1
            usage = payload.get("usage")
            if isinstance(usage, dict):
                row["responses_with_usage"] += 1
                # Responses and Messages providers use these names. Cached and
                # reasoning token details are subsets, never add them again.
                for field in ("input_tokens", "output_tokens"):
                    value = usage.get(field)
                    if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
                        row[field] += value
                        row["responses_with_" + field] += 1
        return True

    def snapshot(self):
        keys = ("requests", "responses", "responses_with_usage", "input_tokens", "output_tokens",
                "responses_with_input_tokens", "responses_with_output_tokens")
        total = {k: sum(row[k] for row in self.phases.values()) for k in keys}
        total["requests_without_response_event"] = sum(
            max(0, row["requests"] - row["responses"]) for row in self.phases.values())
        total["usage_complete_for_responses"] = (
            total["responses_with_input_tokens"] == total["responses"]
            and total["responses_with_output_tokens"] == total["responses"])
        return {"schema": "model-usage-v1", "scope": "all_emitted_model_events_so_far",
                "budget_enforced": False, "totals": total, "phases": copy.deepcopy(self.phases),
                "degenerate_turns": {
                    "format_correction_count": self.format_correction_count,
                    "no_tool_call_continuations": self.no_tool_call_continuations,
                    "consecutive_degenerate_turns": self.consecutive_degenerate_turns,
                    "total_degenerate_turns": self.total_degenerate_turns,
                    "transport_retry_count": self.transport_retry_count,
                },
                "limitations": "Provider-reported usage only; failed requests may be billed without usage. "
                "Input includes repeated context. Cached/reasoning subsets are not added twice. "
                "This accounting does not equalize budgets or estimate monetary cost."}
