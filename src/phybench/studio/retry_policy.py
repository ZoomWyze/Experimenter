"""Frozen retry rules; never use scientific outcomes to select another episode."""
from __future__ import annotations

import math
import os
import re

POLICY_VERSION = "formal-retries-v1"
TRANSIENT_HTTP_STATUSES = {408, 429, 500, 502, 503, 504}

MAX_CONSECUTIVE_DEGENERATE_TURNS = int(os.environ.get("PHYBENCH_MAX_CONSECUTIVE_DEGENERATE_TURNS", "5"))
MAX_TOTAL_DEGENERATE_TURNS = int(os.environ.get("PHYBENCH_MAX_TOTAL_DEGENERATE_TURNS", "15"))
MAX_TOTAL_MODEL_REQUESTS = int(os.environ.get("PHYBENCH_MAX_TOTAL_MODEL_REQUESTS", "620"))
GUARDRAIL_REQUEST_PHASES = (
    "decision",
    "final_submission",
    "visual_batch",
    "format_correction",
    "no_tool_call_continuation",
)


def transient_error(error: BaseException) -> bool:
    """Only positively identified transport failures qualify for retries."""
    if isinstance(error, (ConnectionError, TimeoutError)):
        return True
    text = str(error)
    match = re.match(r"^(?:Responses API|Anthropic(?: API| Messages)?) HTTP (\d{3})(?=:|\s|$)", text)
    return bool(match and int(match[1]) in TRANSIENT_HTTP_STATUSES) or text.startswith(
        ("Responses API connection failed:", "Anthropic API connection failed:", "Anthropic Messages connection failed:")
    )


def retry_delay_seconds(
    attempt: int,
    error: BaseException | None = None,
    *,
    base_delay: float = 0.75,
    max_delay: float = 30.0,
) -> float:
    """Exponential backoff honoring bounded Retry-After headers when present."""
    delay = min(max_delay, base_delay * (2 ** max(0, attempt)))
    details = getattr(error, "transport_details", None)
    if isinstance(details, dict):
        retry_after = details.get("retry_after_seconds")
        if isinstance(retry_after, (int, float)) and math.isfinite(retry_after) and retry_after > 0:
            delay = max(delay, min(max_delay, float(retry_after)))
    return delay


def malformed_response(error: BaseException) -> bool:
    return str(error) in {"Responses API returned an empty or malformed response",
                          "Anthropic Messages returned no content"}
