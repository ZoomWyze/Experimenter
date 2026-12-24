"""Responses API transport and multimodal audit helpers.

This module belongs to the task-agnostic harness layer.  Task packages provide
their own instructions and function schemas; the transport only sends them and
returns the Responses API payload.
"""

from __future__ import annotations

import base64
import hashlib
import io
import json
import mimetypes
import os
import math
import time
import ssl
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any


DEFAULT_MODEL = "gpt-5.6-sol"
SAMPLING_OMITTED_PROFILES: frozenset[tuple[str, str]] = frozenset({
    ("gpt-6-sol", "medium"),
})

# Stop at a readability floor rather than silently dropping current evidence.
# Floor raised from (768, 75) to (1024, 75): instrument dial needle reading
# needs at least ~1024 px max edge to resolve 0.45 mm-scale tick marks after
# JPEG compression.  The 768 px steps caused visual-track reading failures.
IMAGE_BUDGET_STEPS = ((1600, 85), (1600, 75), (1280, 85), (1280, 75),
                      (1024, 85), (1024, 75))


def image_budget_policy() -> dict[str, Any]:
    return {"version": "jpeg-budget-v3", "trigger": "serialized_request_exceeds_limit",
            "steps": [dict(max_edge=edge, jpeg_quality=quality) for edge, quality in IMAGE_BUDGET_STEPS],
            "upscale": False, "alpha_background": "white", "retain_smaller_original": True,
            "retain_images": "all_current_and_historical_in_original_order",
            "on_budget_exhausted": "fail_before_transport",
            "capture_metadata_policy": "decoded_pixels_only_png_v1"}


def _read_env_file(path: str | Path) -> dict[str, str]:
    values: dict[str, str] = {}
    source = Path(path)
    if not source.is_file():
        raise FileNotFoundError(f"OpenAI config does not exist: {source}")
    for raw in source.read_text().splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, value = line.split("=", 1)
        values[name.strip()] = value.strip().strip("'\"")
    return values


def _flag(value: str | None) -> bool:
    return str(value or "").strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class OpenAIConfig:
    """Non-secret and secret configuration for a Responses-compatible endpoint."""

    base_url: str
    api_key: str
    model: str = DEFAULT_MODEL
    reasoning_effort: str = "medium"
    timeout_seconds: float = 120.0
    max_output_tokens: int = 8192
    reasoning_summary: str = "auto"
    insecure_skip_verify: bool = False
    tls_cert_sha256: str = ""
    max_request_bytes: int = 16_000_000
    max_model_images: int = 0  # Zero means all captured frames, without sampling.
    temperature: float | None = 0.0
    top_p: float | None = 1.0
    api_seed: int | None = None
    model_revision: str = ""
    supports_json_schema: bool = False  # Enable only for a verified endpoint/model.
    visual_reader_max_output_tokens: int = 8192
    visual_reader_reasoning_effort: str = ""  # Empty inherits the decision setting.
    supports_sampling_controls: bool | None = None
    api_mode: str = "responses"  # "responses" or "chat_completions"
    send_reasoning: bool = True
    send_parallel_tool_calls: bool = True

    def __post_init__(self):
        if self.api_mode not in ("responses", "chat_completions"):
            raise ValueError("api_mode must be 'responses' or 'chat_completions'")
        if type(self.send_reasoning) is not bool:
            raise ValueError("send_reasoning must be boolean")
        if type(self.send_parallel_tool_calls) is not bool:
            raise ValueError("send_parallel_tool_calls must be boolean")
        if self.supports_sampling_controls is None:
            resolved_sampling = (self.model, self.reasoning_effort) not in SAMPLING_OMITTED_PROFILES
            object.__setattr__(self, "supports_sampling_controls", resolved_sampling)
        elif type(self.supports_sampling_controls) is not bool:
            raise ValueError("supports_sampling_controls must be boolean or null")
        if not self.supports_sampling_controls:
            object.__setattr__(self, "temperature", None)
            object.__setattr__(self, "top_p", None)
        if not math.isfinite(self.timeout_seconds) or self.timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be finite and positive")
        if self.max_request_bytes <= 0 or self.max_model_images < 0:
            raise ValueError("max_request_bytes must be positive and max_model_images non-negative (0 = all frames)")
        if self.temperature is not None and (not math.isfinite(self.temperature) or not 0.0 <= self.temperature <= 2.0):
            raise ValueError("temperature must be finite and between 0 and 2")
        if self.top_p is not None and (not math.isfinite(self.top_p) or not 0.0 < self.top_p <= 1.0):
            raise ValueError("top_p must be finite and in (0, 1]")
        if self.api_seed is not None and (type(self.api_seed) is not int or self.api_seed < 0):
            raise ValueError("api_seed must be null or a non-negative integer")
        if not isinstance(self.model_revision, str):
            raise ValueError("model_revision must be a string")
        if type(self.supports_json_schema) is not bool:
            raise ValueError("supports_json_schema must be boolean")
        if type(self.visual_reader_max_output_tokens) is not int or self.visual_reader_max_output_tokens <= 0:
            raise ValueError("visual_reader_max_output_tokens must be a positive integer")
        if self.visual_reader_reasoning_effort not in ("", "none", "minimal", "low", "medium", "high", "xhigh"):
            raise ValueError("invalid visual_reader_reasoning_effort")

    @classmethod
    def from_env(cls) -> "OpenAIConfig":
        values: dict[str, str] = {}
        config_path = os.environ.get("PHYBENCH_OPENAI_CONFIG")
        if config_path:
            values.update(_read_env_file(config_path))

        for name in (
            "OPENAI_BASE_URL",
            "OPENAI_API_BASE",
            "OPENAI_API_KEY",
            "OPENAI_MODEL",
            "OPENAI_REASONING_EFFORT",
            "OPENAI_TIMEOUT_SECONDS",
            "OPENAI_MAX_OUTPUT_TOKENS",
            "OPENAI_REASONING_SUMMARY",
            "OPENAI_INSECURE_SKIP_VERIFY",
            "OPENAI_TLS_CERT_SHA256",
            "OPENAI_MAX_REQUEST_BYTES",
            "OPENAI_MAX_MODEL_IMAGES",
            "OPENAI_TEMPERATURE",
            "OPENAI_TOP_P",
            "OPENAI_API_SEED",
            "OPENAI_MODEL_REVISION",
            "OPENAI_SUPPORTS_JSON_SCHEMA",
            "OPENAI_VISUAL_READER_MAX_OUTPUT_TOKENS",
            "OPENAI_VISUAL_READER_REASONING_EFFORT",
            "OPENAI_SUPPORTS_SAMPLING_CONTROLS",
            "OPENAI_API_MODE",
            "OPENAI_SEND_REASONING",
            "OPENAI_SEND_PARALLEL_TOOL_CALLS",
        ):
            if name in os.environ:
                values[name] = os.environ[name]

        # This non-secret override is useful when the endpoint is reached via a
        # host-side tunnel.  The API key remains in the configured secret file.
        if os.environ.get("PHYBENCH_OPENAI_BASE_URL"):
            values["OPENAI_BASE_URL"] = os.environ["PHYBENCH_OPENAI_BASE_URL"]

        base_url = values.get("OPENAI_BASE_URL") or values.get("OPENAI_API_BASE")
        api_key = values.get("OPENAI_API_KEY")
        if not base_url:
            raise RuntimeError("OPENAI_BASE_URL (or OPENAI_API_BASE) is required")
        if not api_key:
            raise RuntimeError("OPENAI_API_KEY is required")

        supports_sampling = (
            _flag(values["OPENAI_SUPPORTS_SAMPLING_CONTROLS"])
            if "OPENAI_SUPPORTS_SAMPLING_CONTROLS" in values
            else None
        )
        return cls(
            base_url=base_url.rstrip("/"),
            api_key=api_key,
            model=values.get("OPENAI_MODEL", DEFAULT_MODEL),
            reasoning_effort=values.get("OPENAI_REASONING_EFFORT", "medium"),
            timeout_seconds=float(values.get("OPENAI_TIMEOUT_SECONDS", "120")),
            max_output_tokens=int(values.get("OPENAI_MAX_OUTPUT_TOKENS", "8192")),
            reasoning_summary=values.get("OPENAI_REASONING_SUMMARY", "auto"),
            insecure_skip_verify=_flag(values.get("OPENAI_INSECURE_SKIP_VERIFY")),
            tls_cert_sha256=values.get("OPENAI_TLS_CERT_SHA256", ""),
            max_request_bytes=int(values.get("OPENAI_MAX_REQUEST_BYTES", "16000000")),
            max_model_images=int(values.get("OPENAI_MAX_MODEL_IMAGES", "0")),
            temperature=(None if not values.get("OPENAI_TEMPERATURE", "0").strip()
                         else float(values.get("OPENAI_TEMPERATURE", "0"))),
            top_p=(None if not values.get("OPENAI_TOP_P", "1").strip()
                   else float(values.get("OPENAI_TOP_P", "1"))),
            api_seed=(int(values["OPENAI_API_SEED"]) if values.get("OPENAI_API_SEED", "").strip() else None),
            model_revision=values.get("OPENAI_MODEL_REVISION", "").strip(),
            supports_json_schema=_flag(values.get("OPENAI_SUPPORTS_JSON_SCHEMA")),
            visual_reader_max_output_tokens=int(values.get("OPENAI_VISUAL_READER_MAX_OUTPUT_TOKENS", "8192")),
            visual_reader_reasoning_effort=values.get("OPENAI_VISUAL_READER_REASONING_EFFORT", "").strip(),
            supports_sampling_controls=supports_sampling,
            api_mode=values.get("OPENAI_API_MODE", "responses").strip().lower() or "responses",
            send_reasoning=(_flag(values["OPENAI_SEND_REASONING"]) if "OPENAI_SEND_REASONING" in values else True),
            send_parallel_tool_calls=(_flag(values["OPENAI_SEND_PARALLEL_TOOL_CALLS"]) if "OPENAI_SEND_PARALLEL_TOOL_CALLS" in values else True),
        )

    @property
    def responses_url(self) -> str:
        if self.base_url.endswith("/responses"):
            return self.base_url
        return self.base_url + "/responses"


class ResponsesHTTPClient:
    """Small Responses API client with one HTTP attempt per create call."""

    supports_request_audit = True
    supports_visual_reading_options = True

    def __init__(self, config: OpenAIConfig):
        self.config = config

    def _verify_pinned_certificate(self, response: Any) -> None:
        expected = self.config.tls_cert_sha256.replace(":", "").strip().lower()
        if not expected:
            return
        if len(expected) != 64 or any(char not in "0123456789abcdef" for char in expected):
            raise RuntimeError("OPENAI_TLS_CERT_SHA256 must be a SHA-256 hex fingerprint")
        raw = getattr(getattr(getattr(response, "fp", None), "raw", None), "_sock", None)
        if raw is None or not hasattr(raw, "getpeercert"):
            raise RuntimeError("could not inspect peer certificate for pin verification")
        certificate = raw.getpeercert(binary_form=True)
        actual = hashlib.sha256(certificate).hexdigest()
        if actual != expected:
            raise ssl.SSLError(
                f"OpenAI endpoint certificate pin mismatch: expected {expected}, got {actual}"
            )

    def create(
        self,
        input_items: list[dict[str, Any]],
        *,
        instructions: str,
        tools: list[dict[str, Any]] | None = None,
        tool_choice: str | None = "auto",
        on_request=None,
        output_schema: dict[str, Any] | None = None,
        max_output_tokens: int | None = None,
        reasoning_effort: str | None = None,
    ) -> dict[str, Any]:
        if self.config.send_reasoning:
            reasoning = {"effort": self.config.reasoning_effort if reasoning_effort is None else reasoning_effort}
            if self.config.reasoning_summary:
                reasoning["summary"] = self.config.reasoning_summary
        else:
            reasoning = None
        payload: dict[str, Any] = {
            "model": self.config.model,
            "instructions": instructions,
            "input": input_items,
            "max_output_tokens": self.config.max_output_tokens if max_output_tokens is None else max_output_tokens,
        }
        if reasoning is not None:
            payload["reasoning"] = reasoning
        if self.config.temperature is not None:
            payload["temperature"] = self.config.temperature
        if self.config.top_p is not None:
            payload["top_p"] = self.config.top_p
        if self.config.api_seed is not None:
            payload["seed"] = self.config.api_seed
        if output_schema is not None:
            if not self.config.supports_json_schema:
                raise ValueError("JSON Schema output requires verified endpoint support")
            payload["text"] = {"format": {"type": "json_schema", "name": "visual_frames",
                                          "strict": True, "schema": output_schema}}
        selected_tools = [] if tools is None else tools
        if selected_tools:
            payload["tools"] = selected_tools
            if self.config.send_parallel_tool_calls:
                payload["parallel_tool_calls"] = False
            if tool_choice:
                payload["tool_choice"] = tool_choice
        payload_bytes = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        if len(payload_bytes) > self.config.max_request_bytes:
            payload_bytes = _fit_image_budget(payload, self.config.max_request_bytes)
        request = urllib.request.Request(
            self.config.responses_url,
            data=payload_bytes,
            headers={
                "Authorization": "Bearer " + self.config.api_key,
                "Content-Type": "application/json",
                "User-Agent": "AI4S-Experimenter-Agent-Studio/1.0",
            },
            method="POST",
        )
        context = (
            ssl._create_unverified_context()
            if self.config.insecure_skip_verify or self.config.tls_cert_sha256
            else ssl.create_default_context()
        )
        if on_request is not None:
            audit = request_audit(payload_bytes, payload["input"], input_items, "responses")
            audit["image_preprocessing"] = image_budget_policy()
            audit["timeout_seconds"] = self.config.timeout_seconds
            audit["timeout_semantics"] = "socket inactivity, not total episode deadline"
            audit["generation_settings"] = {key: payload[key] for key in
                ("reasoning", "max_output_tokens", "temperature", "top_p", "seed", "text") if key in payload}
            on_request(audit)
        started = time.monotonic()
        phase = "waiting_for_response_headers"
        try:
            with urllib.request.urlopen(
                request, timeout=self.config.timeout_seconds, context=context,
            ) as response:
                self._verify_pinned_certificate(response)
                phase = "reading_response_body"
                result = json.load(response)
        except urllib.error.HTTPError as exc:
            elapsed = time.monotonic() - started
            retry_after = None
            if exc.headers is not None:
                raw_ra = exc.headers.get("Retry-After") or exc.headers.get("retry-after")
                if raw_ra:
                    try:
                        parsed_ra = float(raw_ra.strip())
                        if math.isfinite(parsed_ra) and parsed_ra > 0:
                            retry_after = parsed_ra
                    except ValueError:
                        pass
            # An upstream error page can itself block or contain credentials.
            # The status and request fingerprint suffice for safe retry auditing.
            exc.close()
            error = RuntimeError(f"Responses API HTTP {exc.code}: upstream HTTP error; elapsed={elapsed:.3f}s")
            error.transport_details = {"kind": "http", "http_status": exc.code,
                                       "phase": phase, "elapsed_seconds": round(elapsed, 3),
                                       "timeout_seconds": self.config.timeout_seconds,
                                       "request_sha256": hashlib.sha256(payload_bytes).hexdigest(),
                                       **({"retry_after_seconds": retry_after} if retry_after is not None else {})}
            raise error from exc
        except (TimeoutError, urllib.error.URLError) as exc:
            timed_out = isinstance(exc, TimeoutError) or isinstance(getattr(exc, "reason", None), TimeoutError)
            elapsed = time.monotonic() - started
            error = RuntimeError(
                f"Responses API connection failed: {'timeout' if timed_out else 'transport error'} "
                f"during {phase}; elapsed={elapsed:.3f}s; "
                f"socket_timeout={self.config.timeout_seconds:g}s"
            )
            error.transport_details = {"kind": "timeout" if timed_out else "connection",
                                       "phase": phase, "elapsed_seconds": round(elapsed, 3),
                                       "timeout_seconds": self.config.timeout_seconds,
                                       "request_sha256": hashlib.sha256(payload_bytes).hexdigest()}
            raise error from exc
        if not (isinstance(result, dict) and str(result.get("id") or "").strip()
                and isinstance(result.get("output"), list)):
            raise RuntimeError("Responses API returned an empty or malformed response")
        actual_revision = next((result.get(key) for key in
            ("model_revision", "model_snapshot", "model_version", "snapshot_id")
            if isinstance(result.get(key), str) and result[key].strip()), None)
        if actual_revision is None and self.config.model_revision and isinstance(result.get("model"), str):
            actual_revision = result["model"]
        if self.config.model_revision and actual_revision != self.config.model_revision:
            raise RuntimeError("Responses API model revision missing or differs from frozen revision")
        result["provider_model_revision"] = actual_revision
        result["provider_system_fingerprint"] = result.get("system_fingerprint") or result.get("server_fingerprint")
        result["provider_request_id"] = result.get("request_id") or result.get("id")
        return result


def reasoning_summaries(output: list[dict[str, Any]]) -> list[str]:
    """Extract only model-authored public reasoning summaries."""

    summaries: list[str] = []
    for item in output:
        if item.get("type") != "reasoning":
            continue
        for part in item.get("summary") or []:
            if part.get("type") == "summary_text" and str(part.get("text", "")).strip():
                summaries.append(str(part["text"]).strip())
    return summaries


def audit_input_items(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Describe replayable model input without duplicating embedded image data."""

    audited: list[dict[str, Any]] = []
    for item in items:
        kind = str(item.get("type") or item.get("role") or "item")
        if kind == "function_call":
            audited.append(
                {
                    "type": kind,
                    "call_id": item.get("call_id"),
                    "name": item.get("name"),
                    "arguments": item.get("arguments", "{}"),
                }
            )
            continue
        if kind == "function_call_output":
            raw_output = item.get("output", "")
            try:
                output = json.loads(raw_output)
            except (json.JSONDecodeError, TypeError):
                output = raw_output
            audited.append({"type": kind, "call_id": item.get("call_id"), "output": output})
            continue
        if kind == "reasoning":
            audited.append({"type": kind, "summary": reasoning_summaries([item])})
            continue
        content = []
        for part in item.get("content") or []:
            part_type = str(part.get("type", "content"))
            if part_type == "input_image":
                source = str(part.get("image_url", ""))
                content.append(
                    {
                        "type": part_type,
                        "transport": "embedded_data_url" if source.startswith("data:") else "url",
                        "encoded_chars": len(source),
                        "source_sha256": hashlib.sha256(source.encode("utf-8")).hexdigest(),
                        **({"image_sha256": hashlib.sha256(base64.b64decode(source.partition(",")[2])).hexdigest()}
                           if source.startswith("data:") and ";base64," in source else {}),
                    }
                )
            elif part_type in {"input_text", "output_text"}:
                content.append({"type": part_type, "text": part.get("text", "")})
            else:
                content.append({"type": part_type})
        audited.append({"type": kind, "role": item.get("role"), "content": content})
    return audited


def request_audit(body: bytes, effective: list[dict[str, Any]], original: list[dict[str, Any]], provider: str) -> dict[str, Any]:
    """Sanitize the finalized request, before its sole transport attempt."""
    def images(items):
        return [dict(part, item_index=i, content_index=j)
                for i, item in enumerate(audit_input_items(items))
                for j, part in enumerate(item.get("content", []))
                if part.get("type") == "input_image"]
    selected = images(effective)
    originals = images(original)
    by_position = {(p["item_index"], p["content_index"]): p for p in originals}
    retained = set()
    transformed = []
    for part in selected:
        source = by_position.get((part["item_index"], part["content_index"]))
        if source is not None:
            retained.add((source["item_index"], source["content_index"]))
            if source["source_sha256"] != part["source_sha256"]:
                part["original_image_sha256"] = source.get("image_sha256")
                from PIL import Image
                for record, items in ((source, original), (part, effective)):
                    url = items[record["item_index"]]["content"][record["content_index"]]["image_url"]
                    with Image.open(io.BytesIO(base64.b64decode(url.partition(",")[2]))) as image:
                        record.update(width=image.width, height=image.height, format=image.format)
                transformed.append({"item_index": part["item_index"], "content_index": part["content_index"],
                                    "original": source, "transmitted": dict(part)})
    return {
        "schema": "ai4s-experimenter.transport.v1", "provider": provider,
        "audit_scope": "finalized_request", "automatic_retries": 0,
        "request_bytes": len(body), "body_sha256": hashlib.sha256(body).hexdigest(),
        "input_items": audit_input_items(effective), "images": selected,
        "input_items_scope": "effective_responses_input",
        "image_count": len(selected),
        "transformed_images": transformed,
        "omitted_images": [p for p in originals
                           if (p["item_index"], p["content_index"]) not in retained],
    }


def _fit_image_budget(payload: dict[str, Any], limit: int) -> bytes:
    """Prepare one request locally; never retry HTTP or change caller history."""
    from PIL import Image, ImageOps

    # Own all containers that will be changed. Tool/reasoning items stay intact.
    payload["input"] = [dict(item, content=[dict(p) for p in item["content"]])
                        if isinstance(item.get("content"), list) else dict(item)
                        for item in payload["input"]]
    parts = [part for item in payload["input"] for part in item.get("content", [])
             if isinstance(part, dict) and part.get("type") == "input_image"
             and str(part.get("image_url", "")).startswith("data:")
             and ";base64," in str(part.get("image_url", ""))]
    sources = [part["image_url"] for part in parts]
    for part in parts:
        part["image_url"] = ""
    overhead = len(json.dumps(payload, ensure_ascii=False).encode("utf-8"))
    for part, source in zip(parts, sources):
        part["image_url"] = source
    if overhead > limit:
        raise RuntimeError("Responses API request is too large: non-compressible text/tool/history "
                           f"and image metadata require {overhead} bytes > OPENAI_MAX_REQUEST_BYTES={limit}. "
                           "Start a new conversation or reduce text/tool output; image compression cannot fit it.")

    images = []
    try:
        for source in sources:
            raw = base64.b64decode(source.partition(",")[2], validate=True)
            with Image.open(io.BytesIO(raw)) as opened:
                image = ImageOps.exif_transpose(opened)
                if "A" in image.getbands() or "transparency" in image.info:
                    rgba = image.convert("RGBA")
                    rgb = Image.new("RGB", image.size, "white")
                    rgb.paste(rgba, mask=rgba.getchannel("A"))
                    image = rgb
                else:
                    image = image.convert("RGB")
                images.append(image)
    except (ValueError, OSError) as exc:
        raise RuntimeError("Cannot compress an invalid embedded image; request was not sent") from exc

    for edge, quality in IMAGE_BUDGET_STEPS:
        for part, image in zip(parts, images):
            resized = image.copy()
            resized.thumbnail((edge, edge), Image.Resampling.LANCZOS)
            output = io.BytesIO()
            resized.save(output, format="JPEG", quality=quality, optimize=True, subsampling=0)
            candidate = "data:image/jpeg;base64," + base64.b64encode(output.getvalue()).decode("ascii")
            if len(candidate) < len(part["image_url"]):
                part["image_url"] = candidate
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        if len(body) <= limit:
            return body
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    raise RuntimeError("Responses API request is too large after image compression: "
                       f"{len(body)} bytes > OPENAI_MAX_REQUEST_BYTES={limit}; "
                       f"non-compressible bytes={overhead}, retained embedded images={len(parts)}. "
                       "Reached 1024px / JPEG quality 75 floor; request was not sent. "
                       "Configure a verified higher gateway limit; no current or historical images were dropped.")


def image_message(
    tool_result: dict[str, Any],
    *,
    allowed_root: str | Path | None = None,
    max_images: int | None = None,
    selected_images: list[dict[str, Any]] | None = None,
) -> dict[str, Any] | None:
    """Convert a safe raster observation into one Responses multimodal message.

    A sequence observation is deliberately represented as a single user message
    containing ordered ``input_image`` parts.  This keeps the frame order and
    timestamp metadata together while remaining compatible with the Responses
    API format used for single-frame observations.
    """

    observation = tool_result.get("observation")
    if not isinstance(observation, dict):
        return None
    frame_rows = observation.get("frames")
    paths: list[tuple[str, int | None]] = []
    if isinstance(frame_rows, list):
        for row in frame_rows:
            if not isinstance(row, dict) or not row.get("image_path"):
                continue
            frame_index = row.get("frame_index")
            paths.append((str(row["image_path"]), int(frame_index) if frame_index is not None else None))
    if not paths and observation.get("image_path"):
        paths.append((str(observation["image_path"]), None))
    if not paths:
        return None
    if max_images is None:
        max_images = int(os.environ.get("OPENAI_MAX_MODEL_IMAGES", os.environ.get("PHYBENCH_MAX_MODEL_IMAGES", "0")))
    if max_images < 0:
        raise ValueError("max_images must be non-negative (0 = all frames)")
    views = observation.get("views")
    if max_images > 0 and len(paths) > max_images:
        indexes = [round(index * (len(paths) - 1) / (max_images - 1)) for index in range(max_images)] if max_images > 1 else [len(paths) - 1]
        paths = [paths[index] for index in indexes]
        if isinstance(views, list) and len(views) == len(frame_rows or []):
            views = [views[index] for index in indexes]

    allowed_root = Path(
        allowed_root or os.environ.get("PHYBENCH_IMAGE_ROOT", "/outputs/frames")
    ).resolve()
    camera = str(observation.get("camera", "unknown"))
    mode = str(observation.get("capture_mode", "single"))
    frame_count = int(observation.get("frame_count", len(paths)))
    fps = observation.get("fps")
    label = f"Visual evidence captured from the {camera} camera"
    if mode == "views" and isinstance(views, list) and views:
        label = f"Visual evidence captured from {len(paths)} instrument cameras in order: {', '.join(map(str, views))}."
    elif mode == "sequence" or len(paths) > 1:
        rate = f" at {float(fps):g} fps" if fps is not None else ""
        label += f" as an ordered {len(paths)}-frame sequence{rate}."
    else:
        label += "."
    content: list[dict[str, Any]] = [
        {
            "type": "input_text",
            "text": label
            + " Read only visible pixels; frame timestamps are part of the instrument display."
            + f" Reported frame count: {frame_count}.",
        }
    ]
    for raw_path, _frame_index in paths:
        path = Path(raw_path).resolve()
        try:
            path.relative_to(allowed_root)
        except ValueError as exc:
            raise RuntimeError(f"camera image escaped allowed root: {path}") from exc
        if not path.is_file():
            raise FileNotFoundError(f"camera image does not exist: {path}")
        if path.stat().st_size > 20 * 1024 * 1024:
            raise RuntimeError(f"camera image is unexpectedly large: {path.stat().st_size} bytes")
        mime = mimetypes.guess_type(path.name)[0] or "image/png"
        if mime not in {"image/png", "image/jpeg", "image/webp"}:
            continue
        original_bytes = path.read_bytes()
        # File comments, EXIF, XMP, ancillary chunks and trailing data are not
        # instrument observations. Keep the source file for audit; send pixels.
        from PIL import Image, ImageOps
        try:
            with Image.open(io.BytesIO(original_bytes)) as opened:
                oriented = ImageOps.exif_transpose(opened)
                mode = oriented.mode if oriented.mode in ('RGB','RGBA','L') else 'RGBA'
                decoded = oriented.convert(mode)
                pixels = Image.frombytes(mode, decoded.size, decoded.tobytes())
                output = io.BytesIO()
                pixels.save(output, format='PNG')
                image_bytes = output.getvalue()
        except (OSError, ValueError) as exc:
            raise RuntimeError('invalid captured image') from exc
        mime = 'image/png'
        encoded = base64.b64encode(image_bytes).decode("ascii")
        content.append({"type": "input_image", "image_url": f"data:{mime};base64,{encoded}"})
        if selected_images is not None:
            selected_images.append({"image_path": str(path), "frame_index": _frame_index,
                                    "image_sha256": hashlib.sha256(original_bytes).hexdigest(),
                                    "delivered_image_sha256": hashlib.sha256(image_bytes).hexdigest()})
    if len(content) == 1:
        return None
    return {"role": "user", "content": content}


__all__ = [
    "DEFAULT_MODEL",
    "OpenAIConfig",
    "ResponsesHTTPClient",
    "audit_input_items",
    "image_message",
    "reasoning_summaries",
]
