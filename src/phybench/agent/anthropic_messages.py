"""Anthropic Messages transport presented as the harness's Responses contract.

The studio agent, the auditing helpers and the task plugins all speak the
Responses API item vocabulary (``function_call``, ``function_call_output``,
``input_image`` …).  This module keeps that vocabulary and translates it to and
from the Anthropic Messages API, so a Claude endpoint can drive exactly the same
experiment loop, transcript and evaluator as an OpenAI endpoint.

Raw ``thinking`` blocks are never converted into studio output: the studio shows
public reasoning summaries, and a model's private chain of thought must not be
published as one.
"""

from __future__ import annotations

import base64
import hashlib
import io
import json
import math
import os
import ssl
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, replace
from typing import Any

from .openai_responses import (
    IMAGE_BUDGET_STEPS,
    _flag,
    _read_env_file,
    audit_input_items,
    image_budget_policy,
    request_audit,
)

DEFAULT_MODEL = "claude-fable-5"
DEFAULT_ANTHROPIC_VERSION = "2023-06-01"
_MAX_ERROR_BYTES = 4096


@dataclass(frozen=True)
class AnthropicConfig:
    """Configuration for an Anthropic Messages endpoint or a compatible relay."""

    base_url: str
    api_key: str
    model: str = DEFAULT_MODEL
    max_output_tokens: int = 8192
    timeout_seconds: float = 180.0
    thinking_budget_tokens: int = 0
    anthropic_version: str = DEFAULT_ANTHROPIC_VERSION
    beta: str = ""
    user_agent: str = "AI4S-Experimenter-Agent-Studio/1.0"
    system_prefix: str = ""
    extra_headers: tuple[tuple[str, str], ...] = ()
    # Reported in the studio's request contract next to the OpenAI fields.
    reasoning_effort: str = "none"
    reasoning_summary: str = "none"
    temperature: float | None = None
    top_p: float | None = None
    api_seed: int | None = None
    model_revision: str = ""
    supports_json_schema: bool = False
    visual_reader_max_output_tokens: int = 8192
    visual_reader_reasoning_effort: str = ""
    max_request_bytes: int = 16_000_000
    insecure_skip_verify: bool = False
    tls_cert_sha256: str = ""

    def __post_init__(self):
        if not math.isfinite(self.timeout_seconds) or self.timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be finite and positive")
        if self.max_request_bytes <= 0:
            raise ValueError("max_request_bytes must be positive")
        if self.thinking_budget_tokens < 0:
            raise ValueError("thinking_budget_tokens must be non-negative")
        if self.temperature is not None and (not math.isfinite(self.temperature) or not 0.0 <= self.temperature <= 1.0):
            raise ValueError("temperature must be finite and in [0, 1]")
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
    def from_env(cls, *, required: bool = True) -> "AnthropicConfig | None":
        values: dict[str, str] = {}
        config_path = os.environ.get("PHYBENCH_ANTHROPIC_CONFIG")
        if config_path:
            values.update(_read_env_file(config_path))
        for name in (
            "ANTHROPIC_BASE_URL",
            "ANTHROPIC_API_KEY",
            "ANTHROPIC_MODEL",
            "ANTHROPIC_MAX_OUTPUT_TOKENS",
            "ANTHROPIC_TIMEOUT_SECONDS",
            "ANTHROPIC_THINKING_BUDGET_TOKENS",
            "ANTHROPIC_VERSION",
            "ANTHROPIC_BETA",
            "ANTHROPIC_USER_AGENT",
            "ANTHROPIC_SYSTEM_PREFIX",
            "ANTHROPIC_EXTRA_HEADERS",
            "ANTHROPIC_TEMPERATURE",
            "ANTHROPIC_TOP_P",
            "ANTHROPIC_API_SEED",
            "ANTHROPIC_MODEL_REVISION",
            "ANTHROPIC_SUPPORTS_JSON_SCHEMA",
            "ANTHROPIC_VISUAL_READER_MAX_OUTPUT_TOKENS",
            "ANTHROPIC_VISUAL_READER_REASONING_EFFORT",
            "ANTHROPIC_MAX_REQUEST_BYTES",
            "ANTHROPIC_INSECURE_SKIP_VERIFY",
            "ANTHROPIC_TLS_CERT_SHA256",
        ):
            if name in os.environ:
                values[name] = os.environ[name]
        if os.environ.get("PHYBENCH_ANTHROPIC_BASE_URL"):
            values["ANTHROPIC_BASE_URL"] = os.environ["PHYBENCH_ANTHROPIC_BASE_URL"]

        base_url = (values.get("ANTHROPIC_BASE_URL") or "").rstrip("/")
        api_key = values.get("ANTHROPIC_API_KEY") or ""
        if not base_url or not api_key:
            if required:
                raise RuntimeError("ANTHROPIC_BASE_URL and ANTHROPIC_API_KEY are required")
            return None

        extra: list[tuple[str, str]] = []
        for pair in (values.get("ANTHROPIC_EXTRA_HEADERS") or "").split(";"):
            if ":" in pair:
                name, value = pair.split(":", 1)
                if name.strip():
                    extra.append((name.strip(), value.strip()))
        temp_raw = values.get("ANTHROPIC_TEMPERATURE", "").strip()
        top_p_raw = values.get("ANTHROPIC_TOP_P", "").strip()
        return cls(
            base_url=base_url,
            api_key=api_key,
            model=values.get("ANTHROPIC_MODEL", DEFAULT_MODEL),
            max_output_tokens=int(values.get("ANTHROPIC_MAX_OUTPUT_TOKENS", "8192")),
            timeout_seconds=float(values.get("ANTHROPIC_TIMEOUT_SECONDS", "180")),
            thinking_budget_tokens=int(values.get("ANTHROPIC_THINKING_BUDGET_TOKENS", "0")),
            anthropic_version=values.get("ANTHROPIC_VERSION", DEFAULT_ANTHROPIC_VERSION),
            beta=values.get("ANTHROPIC_BETA", ""),
            user_agent=values.get("ANTHROPIC_USER_AGENT", "AI4S-Experimenter-Agent-Studio/1.0"),
            system_prefix=values.get("ANTHROPIC_SYSTEM_PREFIX", ""),
            extra_headers=tuple(extra),
            temperature=float(temp_raw) if temp_raw else None,
            top_p=float(top_p_raw) if top_p_raw else None,
            api_seed=(int(values["ANTHROPIC_API_SEED"]) if values.get("ANTHROPIC_API_SEED", "").strip() else None),
            model_revision=values.get("ANTHROPIC_MODEL_REVISION", "").strip(),
            supports_json_schema=_flag(values.get("ANTHROPIC_SUPPORTS_JSON_SCHEMA")),
            visual_reader_max_output_tokens=int(values.get("ANTHROPIC_VISUAL_READER_MAX_OUTPUT_TOKENS", "8192")),
            visual_reader_reasoning_effort=values.get("ANTHROPIC_VISUAL_READER_REASONING_EFFORT", "").strip(),
            max_request_bytes=int(values.get("ANTHROPIC_MAX_REQUEST_BYTES", "16000000")),
            insecure_skip_verify=_flag(values.get("ANTHROPIC_INSECURE_SKIP_VERIFY")),
            tls_cert_sha256=values.get("ANTHROPIC_TLS_CERT_SHA256", ""),
        )

    @property
    def messages_url(self) -> str:
        if self.base_url.endswith("/messages"):
            return self.base_url
        if self.base_url.endswith("/v1"):
            return self.base_url + "/messages"
        return self.base_url + "/v1/messages"

    def models(self) -> tuple[str, ...]:
        return (self.model,)


def convert_tools(tools: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    """Map Responses function schemas onto Anthropic tool definitions."""

    converted = []
    for tool in tools or []:
        if tool.get("type") not in (None, "function"):
            continue
        converted.append(
            {
                "name": tool["name"],
                "description": tool.get("description", ""),
                "input_schema": tool.get("parameters") or {"type": "object", "properties": {}},
            }
        )
    return converted


def convert_tool_choice(tool_choice: str | dict[str, Any] | None) -> dict[str, Any] | None:
    """Translate Responses tool_choice values onto Anthropic tool_choice."""
    if not tool_choice:
        return None
    if isinstance(tool_choice, dict):
        return dict(tool_choice)
    choice = str(tool_choice).strip()
    if not choice:
        return None
    if choice == "auto":
        return {"type": "auto", "disable_parallel_tool_use": True}
    if choice in ("required", "any"):
        return {"type": "any", "disable_parallel_tool_use": True}
    if choice == "none":
        return {"type": "none"}
    return {"type": "tool", "name": choice, "disable_parallel_tool_use": True}


def _image_block(image_url: str) -> dict[str, Any] | None:
    if not image_url.startswith("data:"):
        return {"type": "image", "source": {"type": "url", "url": image_url}}
    header, _, payload = image_url.partition(",")
    media_type = header[5:].split(";")[0] or "image/png"
    if ";base64" not in header:
        return None
    return {"type": "image", "source": {"type": "base64", "media_type": media_type, "data": payload}}


def convert_input(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Translate Responses input items into Anthropic messages.

    Blocks are emitted in order and consecutive blocks of the same role are
    merged, which keeps ``tool_result`` first in the user turn that answers a
    ``tool_use`` and keeps captured images attached to that same turn.
    """

    blocks: list[tuple[str, dict[str, Any]]] = []
    for item in items:
        kind = str(item.get("type") or "")
        if kind == "function_call":
            try:
                arguments = json.loads(item.get("arguments") or "{}")
            except json.JSONDecodeError:
                arguments = {}
            blocks.append(
                ("assistant", {"type": "tool_use", "id": str(item.get("call_id")), "name": str(item.get("name")), "input": arguments})
            )
            continue
        if kind == "function_call_output":
            output = item.get("output")
            text = output if isinstance(output, str) else json.dumps(output, ensure_ascii=False)
            blocks.append(
                ("user", {"type": "tool_result", "tool_use_id": str(item.get("call_id")), "content": [{"type": "text", "text": text}]})
            )
            continue
        if kind == "reasoning":
            continue
        role = str(item.get("role") or ("assistant" if kind == "message" else "user"))
        for part in item.get("content") or []:
            part_type = str(part.get("type") or "")
            if part_type in {"input_text", "output_text", "text"}:
                text = str(part.get("text") or "")
                if text.strip():
                    blocks.append((role, {"type": "text", "text": text}))
            elif part_type in {"input_image", "image"}:
                block = _image_block(str(part.get("image_url") or ""))
                if block is not None:
                    blocks.append((role, block))
    messages: list[dict[str, Any]] = []
    for role, block in blocks:
        if messages and messages[-1]["role"] == role:
            messages[-1]["content"].append(block)
        else:
            messages.append({"role": role, "content": [block]})
    return messages


def convert_output(result: dict[str, Any]) -> list[dict[str, Any]]:
    """Translate one Anthropic message into Responses output items."""

    output: list[dict[str, Any]] = []
    texts: list[str] = []
    for block in result.get("content") or []:
        block_type = str(block.get("type") or "")
        if block_type == "text":
            text = str(block.get("text") or "")
            if text.strip():
                texts.append(text)
        elif block_type == "tool_use":
            if texts:
                output.append({"type": "message", "role": "assistant", "content": [{"type": "output_text", "text": "\n".join(texts)}]})
                texts = []
            output.append(
                {
                    "type": "function_call",
                    "call_id": str(block.get("id")),
                    "name": str(block.get("name")),
                    "arguments": json.dumps(block.get("input") or {}, ensure_ascii=False),
                }
            )
    if texts:
        output.append({"type": "message", "role": "assistant", "content": [{"type": "output_text", "text": "\n".join(texts)}]})
    return output


def _fit_anthropic_image_budget(payload: dict[str, Any], limit: int) -> tuple[bytes, dict[str, Any]]:
    """Downsample embedded Anthropic base64 images to fit max_request_bytes."""
    from PIL import Image, ImageOps

    fitted = dict(payload)
    fitted["messages"] = [
        dict(
            msg,
            content=[
                dict(b, source=dict(b["source"])) if isinstance(b, dict) and isinstance(b.get("source"), dict) else dict(b)
                for b in msg["content"]
            ],
        )
        if isinstance(msg.get("content"), list) else dict(msg)
        for msg in payload["messages"]
    ]
    sources = [
        block["source"]
        for msg in fitted["messages"]
        for block in msg.get("content", [])
        if isinstance(block, dict)
        and block.get("type") == "image"
        and isinstance(block.get("source"), dict)
        and block["source"].get("type") == "base64"
        and isinstance(block["source"].get("data"), str)
    ]
    originals = [(src.get("media_type", "image/png"), src["data"]) for src in sources]
    for src in sources:
        src["data"] = ""
    overhead = len(json.dumps(fitted, ensure_ascii=False).encode("utf-8"))
    for src, (media_type, data) in zip(sources, originals):
        src["media_type"] = media_type
        src["data"] = data
    if overhead > limit:
        raise RuntimeError(
            "Anthropic Messages request is too large: non-compressible text/tool/history "
            f"and image metadata require {overhead} bytes > ANTHROPIC_MAX_REQUEST_BYTES={limit}. "
            "Start a new conversation or reduce text/tool output; image compression cannot fit it."
        )

    images = []
    try:
        for _, data in originals:
            raw = base64.b64decode(data, validate=True)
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
        for src, image in zip(sources, images):
            resized = image.copy()
            resized.thumbnail((edge, edge), Image.Resampling.LANCZOS)
            output = io.BytesIO()
            resized.save(output, format="JPEG", quality=quality, optimize=True, subsampling=0)
            encoded = base64.b64encode(output.getvalue()).decode("ascii")
            if len(encoded) < len(src["data"]):
                src["media_type"] = "image/jpeg"
                src["data"] = encoded
        body = json.dumps(fitted, ensure_ascii=False).encode("utf-8")
        if len(body) <= limit:
            return body, fitted

    body = json.dumps(fitted, ensure_ascii=False).encode("utf-8")
    raise RuntimeError(
        "Anthropic Messages request is too large after image compression: "
        f"{len(body)} bytes > ANTHROPIC_MAX_REQUEST_BYTES={limit}; "
        f"non-compressible bytes={overhead}, retained embedded images={len(sources)}. "
        "Reached 1024px / JPEG quality 75 floor; request was not sent."
    )


def _sanitized_http_error(exc: urllib.error.HTTPError) -> tuple[str, dict[str, Any]]:
    """Extract bounded, structured error fields without leaking raw HTML/secrets."""
    request_id = None
    if exc.headers is not None:
        request_id = exc.headers.get("request-id") or exc.headers.get("x-request-id")
    error_type = None
    error_message = None
    try:
        raw = exc.read(_MAX_ERROR_BYTES)
        parsed = json.loads(raw.decode("utf-8", errors="replace"))
        if isinstance(parsed, dict):
            request_id = request_id or parsed.get("request_id")
            err = parsed.get("error")
            if isinstance(err, dict):
                if isinstance(err.get("type"), str) and err["type"].strip():
                    error_type = err["type"].strip()[:100]
                if isinstance(err.get("message"), str) and err["message"].strip():
                    error_message = err["message"].strip()[:300]
    except Exception:
        pass
    finally:
        exc.close()
    label = error_type or "upstream HTTP error"
    details: dict[str, Any] = {"kind": "http", "http_status": exc.code}
    if request_id:
        details["provider_request_id"] = str(request_id)[:128]
    if error_type:
        details["error_type"] = error_type
    if error_message:
        details["error_message"] = error_message
    return label, details


class AnthropicMessagesClient:
    """Responses-shaped client backed by the Anthropic Messages API."""

    supports_request_audit = True
    supports_visual_reading_options = True

    def __init__(self, config: AnthropicConfig, *, transport=None):
        self.config = config
        self._transport = transport or self._http

    def _headers(self) -> dict[str, str]:
        headers = {
            "x-api-key": self.config.api_key,
            "authorization": "Bearer " + self.config.api_key,
            "anthropic-version": self.config.anthropic_version,
            "content-type": "application/json",
            "accept": "application/json",
            "user-agent": self.config.user_agent,
        }
        if self.config.beta:
            headers["anthropic-beta"] = self.config.beta
        headers.update({name: value for name, value in self.config.extra_headers})
        return headers

    def _verify_pinned_certificate(self, response: Any) -> None:
        expected = self.config.tls_cert_sha256.replace(":", "").strip().lower()
        if not expected:
            return
        if len(expected) != 64 or any(char not in "0123456789abcdef" for char in expected):
            raise RuntimeError("ANTHROPIC_TLS_CERT_SHA256 must be a SHA-256 hex fingerprint")
        raw = getattr(getattr(getattr(response, "fp", None), "raw", None), "_sock", None)
        if raw is None or not hasattr(raw, "getpeercert"):
            raise RuntimeError("could not inspect peer certificate for pin verification")
        certificate = raw.getpeercert(binary_form=True)
        actual = hashlib.sha256(certificate).hexdigest()
        if actual != expected:
            raise ssl.SSLError(
                f"Anthropic endpoint certificate pin mismatch: expected {expected}, got {actual}"
            )

    def _http(self, payload: dict[str, Any], *, payload_bytes: bytes | None = None) -> dict[str, Any]:
        body = payload_bytes if payload_bytes is not None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
        request = urllib.request.Request(
            self.config.messages_url,
            data=body,
            headers=self._headers(),
            method="POST",
        )
        context = (
            ssl._create_unverified_context()
            if self.config.insecure_skip_verify or self.config.tls_cert_sha256
            else ssl.create_default_context()
        )
        started = time.monotonic()
        phase = "waiting_for_response_headers"
        request_sha = hashlib.sha256(body).hexdigest()
        try:
            with urllib.request.urlopen(
                request, timeout=self.config.timeout_seconds, context=context,
            ) as response:
                self._verify_pinned_certificate(response)
                phase = "reading_response_body"
                return json.load(response)
        except urllib.error.HTTPError as exc:
            elapsed = time.monotonic() - started
            label, details = _sanitized_http_error(exc)
            details.update(
                phase=phase,
                elapsed_seconds=round(elapsed, 3),
                timeout_seconds=self.config.timeout_seconds,
                request_sha256=request_sha,
            )
            error = RuntimeError(f"Anthropic Messages HTTP {exc.code}: {label}; elapsed={elapsed:.3f}s")
            error.transport_details = details
            raise error from exc
        except (TimeoutError, urllib.error.URLError) as exc:
            timed_out = isinstance(exc, TimeoutError) or isinstance(getattr(exc, "reason", None), TimeoutError)
            elapsed = time.monotonic() - started
            error = RuntimeError(
                f"Anthropic Messages connection failed: {'timeout' if timed_out else 'transport error'} "
                f"during {phase}; elapsed={elapsed:.3f}s; "
                f"socket_timeout={self.config.timeout_seconds:g}s"
            )
            error.transport_details = {
                "kind": "timeout" if timed_out else "connection",
                "phase": phase,
                "elapsed_seconds": round(elapsed, 3),
                "timeout_seconds": self.config.timeout_seconds,
                "request_sha256": request_sha,
            }
            raise error from exc

    def create(
        self,
        input_items: list[dict[str, Any]],
        *,
        instructions: str,
        tools: list[dict[str, Any]] | None = None,
        tool_choice: str | dict[str, Any] | None = "auto",
        on_request=None,
        output_schema: dict[str, Any] | None = None,
        max_output_tokens: int | None = None,
        reasoning_effort: str | None = None,
    ) -> dict[str, Any]:
        system: list[dict[str, Any]] = []
        if self.config.system_prefix:
            system.append({"type": "text", "text": self.config.system_prefix})
        system.append({"type": "text", "text": instructions})
        payload: dict[str, Any] = {
            "model": self.config.model,
            "max_tokens": self.config.max_output_tokens if max_output_tokens is None else max_output_tokens,
            "system": system,
            "messages": convert_input(input_items),
        }
        thinking_enabled = self.config.thinking_budget_tokens > 0 and reasoning_effort != "none"
        if thinking_enabled:
            payload["thinking"] = {"type": "enabled", "budget_tokens": self.config.thinking_budget_tokens}
            if self.config.temperature == 1.0:
                payload["temperature"] = 1.0
        else:
            if self.config.temperature is not None:
                payload["temperature"] = self.config.temperature
            elif self.config.top_p is not None:
                payload["top_p"] = self.config.top_p
        if output_schema is not None:
            if not self.config.supports_json_schema:
                raise ValueError("JSON Schema output requires verified endpoint support")
            payload["output_config"] = {"format": {"type": "json_schema", "schema": output_schema}}
        converted_tools = convert_tools(tools)
        if converted_tools:
            payload["tools"] = converted_tools
            mapped_choice = convert_tool_choice(tool_choice)
            if mapped_choice is not None:
                payload["tool_choice"] = mapped_choice
        payload_bytes = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        if len(payload_bytes) > self.config.max_request_bytes:
            payload_bytes, payload = _fit_anthropic_image_budget(payload, self.config.max_request_bytes)
        if on_request is not None:
            effective = []
            wire_messages = []
            for message in payload["messages"]:
                content = []
                wire_content = []
                for block in message["content"]:
                    if block["type"] == "image":
                        source = block["source"]
                        url = (f'data:{source["media_type"]};base64,{source["data"]}'
                               if source["type"] == "base64" else source["url"])
                        content.append({"type": "input_image", "image_url": url})
                        wire_content.append(audit_input_items([{"content": [content[-1]]}])[0]["content"][0])
                    elif block["type"] == "text":
                        content.append({"type": "input_text", "text": block["text"]})
                        wire_content.append(block)
                    else:
                        wire_content.append(block)
                effective.append({"role": message["role"], "content": content})
                wire_messages.append({"role": message["role"], "content": wire_content})
            audit = request_audit(payload_bytes, effective, input_items, "anthropic_messages")
            audit["image_preprocessing"] = image_budget_policy()
            audit["messages"] = wire_messages
            audit["input_items_scope"] = "translated_message_text_and_images"
            gen_settings = {key: payload[key] for key in
                            ("thinking", "max_tokens", "temperature", "top_p", "output_config") if key in payload}
            if reasoning_effort is not None:
                gen_settings["requested_reasoning_effort"] = reasoning_effort
            audit["generation_settings"] = gen_settings
            on_request(audit)
        result = (
            self._http(payload, payload_bytes=payload_bytes)
            if self._transport == self._http
            else self._transport(payload)
        )
        if not isinstance(result, dict) or result.get("type") == "error":
            raise RuntimeError(f"Anthropic Messages error: {json.dumps(result, ensure_ascii=False)[:500]}")
        if not isinstance(result.get("content"), list):
            raise RuntimeError("Anthropic Messages returned no content")
        actual_revision = next((result.get(key) for key in
            ("model_revision", "model_snapshot", "model_version", "snapshot_id")
            if isinstance(result.get(key), str) and result[key].strip()), None)
        if actual_revision is None and self.config.model_revision and isinstance(result.get("model"), str):
            actual_revision = result["model"]
        if self.config.model_revision and actual_revision != self.config.model_revision:
            raise RuntimeError("Anthropic API model revision missing or differs from frozen revision")
        return {
            "id": result.get("id"),
            "model": result.get("model", self.config.model),
            "provider_model_revision": actual_revision,
            "provider_system_fingerprint": result.get("system_fingerprint") or result.get("server_fingerprint"),
            "provider_request_id": result.get("request_id") or result.get("id"),
            "status": result.get("stop_reason"),
            "stop_reason": result.get("stop_reason"),
            "usage": result.get("usage"),
            "output": convert_output(result),
        }


def client_for(config: AnthropicConfig, model: str) -> AnthropicMessagesClient:
    return AnthropicMessagesClient(replace(config, model=model))


__all__ = [
    "AnthropicConfig",
    "AnthropicMessagesClient",
    "DEFAULT_MODEL",
    "client_for",
    "convert_input",
    "convert_output",
    "convert_tool_choice",
    "convert_tools",
]
