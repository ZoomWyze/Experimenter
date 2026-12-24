"""OpenAI ChatCompletions transport presented as the harness's Responses contract.

Enables direct evaluation of Qwen, DeepSeek, SGLang, vLLM, and other
OpenAI-compatible ``/v1/chat/completions`` endpoints without requiring a
Responses API translation proxy.
"""

from __future__ import annotations

import base64
import hashlib
import io
import json
import math
import ssl
import time
import urllib.error
import urllib.request
from typing import Any

from .openai_responses import (
    IMAGE_BUDGET_STEPS,
    OpenAIConfig,
    audit_input_items,
    image_budget_policy,
    request_audit,
)

_MAX_ERROR_BYTES = 4096


def convert_tools(tools: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    """Map Responses function schemas onto ChatCompletions tool definitions."""
    converted = []
    for tool in tools or []:
        if tool.get("type") not in (None, "function"):
            continue
        converted.append(
            {
                "type": "function",
                "function": {
                    "name": tool["name"],
                    "description": tool.get("description", ""),
                    "parameters": tool.get("parameters") or {"type": "object", "properties": {}},
                },
            }
        )
    return converted


def convert_tool_choice(tool_choice: str | dict[str, Any] | None) -> str | dict[str, Any] | None:
    if not tool_choice:
        return None
    if isinstance(tool_choice, dict):
        return dict(tool_choice)
    choice = str(tool_choice).strip()
    if not choice:
        return None
    if choice in ("auto", "required", "none"):
        return choice
    return {"type": "function", "function": {"name": choice}}


def convert_input(items: list[dict[str, Any]], *, instructions: str) -> list[dict[str, Any]]:
    """Translate Responses input items into ChatCompletions messages."""
    messages: list[dict[str, Any]] = []
    if instructions:
        messages.append({"role": "system", "content": instructions})

    pending_tool_calls: list[dict[str, Any]] = []

    def flush_tool_calls() -> None:
        if pending_tool_calls:
            messages.append({"role": "assistant", "content": None, "tool_calls": list(pending_tool_calls)})
            pending_tool_calls.clear()

    for item in items:
        kind = str(item.get("type") or "")
        if kind == "function_call":
            pending_tool_calls.append(
                {
                    "id": str(item.get("call_id") or ""),
                    "type": "function",
                    "function": {
                        "name": str(item.get("name") or ""),
                        "arguments": str(item.get("arguments") or "{}"),
                    },
                }
            )
            continue
        flush_tool_calls()
        if kind == "function_call_output":
            output = item.get("output")
            text = output if isinstance(output, str) else json.dumps(output, ensure_ascii=False)
            messages.append(
                {"role": "tool", "tool_call_id": str(item.get("call_id") or ""), "content": text}
            )
            continue
        if kind == "reasoning":
            continue
        role = str(item.get("role") or ("assistant" if kind == "message" else "user"))
        parts: list[dict[str, Any]] = []
        for part in item.get("content") or []:
            part_type = str(part.get("type") or "")
            if part_type in {"input_text", "output_text", "text"}:
                text = str(part.get("text") or "")
                if text.strip():
                    parts.append({"type": "text", "text": text})
            elif part_type in {"input_image", "image"}:
                url = str(part.get("image_url") or "")
                if url:
                    parts.append({"type": "image_url", "image_url": {"url": url}})
        if parts:
            if all(p["type"] == "text" for p in parts) and len(parts) == 1:
                messages.append({"role": role, "content": parts[0]["text"]})
            else:
                messages.append({"role": role, "content": parts})

    flush_tool_calls()
    return messages


def convert_output(result: dict[str, Any]) -> tuple[list[dict[str, Any]], str, str | None, dict[str, Any] | None]:
    """Translate one ChatCompletions response into Responses output items & status."""
    choices = result.get("choices") or []
    if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
        raise RuntimeError("ChatCompletions API returned an empty or malformed response")
    choice = choices[0]
    message = choice.get("message")
    if not isinstance(message, dict):
        raise RuntimeError("ChatCompletions API returned an empty or malformed response")

    output: list[dict[str, Any]] = []
    content = message.get("content")
    texts: list[str] = []
    if isinstance(content, str) and content.strip():
        texts.append(content)
    elif isinstance(content, list):
        for part in content:
            if isinstance(part, dict) and part.get("type") == "text" and str(part.get("text") or "").strip():
                texts.append(str(part["text"]))
    if texts:
        output.append(
            {
                "type": "message",
                "role": "assistant",
                "content": [{"type": "output_text", "text": "\n".join(texts)}],
            }
        )
    for tc in message.get("tool_calls") or []:
        if not isinstance(tc, dict):
            continue
        fn = tc.get("function") or {}
        args = fn.get("arguments")
        if not isinstance(args, str):
            args = json.dumps(args or {}, ensure_ascii=False)
        output.append(
            {
                "type": "function_call",
                "call_id": str(tc.get("id") or ""),
                "name": str(fn.get("name") or ""),
                "arguments": args,
            }
        )

    finish_reason = choice.get("finish_reason")
    if finish_reason == "length":
        status = "incomplete"
        incomplete_details = {"reason": "max_output_tokens"}
    else:
        status = "completed"
        incomplete_details = None
    return output, status, finish_reason, incomplete_details


def normalize_usage(usage: dict[str, Any] | None) -> dict[str, Any] | None:
    """Normalize ChatCompletions usage fields so ModelUsage & process_health read them."""
    if not isinstance(usage, dict):
        return None
    normalized = dict(usage)
    if "input_tokens" not in normalized and isinstance(normalized.get("prompt_tokens"), int):
        normalized["input_tokens"] = normalized["prompt_tokens"]
    if "output_tokens" not in normalized and isinstance(normalized.get("completion_tokens"), int):
        normalized["output_tokens"] = normalized["completion_tokens"]
    if "output_tokens_details" not in normalized and isinstance(normalized.get("completion_tokens_details"), dict):
        normalized["output_tokens_details"] = dict(normalized["completion_tokens_details"])
    return normalized


def _fit_chat_image_budget(payload: dict[str, Any], limit: int) -> tuple[bytes, dict[str, Any]]:
    """Compress embedded base64 images in ChatCompletions messages to fit max_request_bytes."""
    from PIL import Image, ImageOps

    fitted = dict(payload)
    fitted["messages"] = [
        dict(
            msg,
            content=[
                dict(p, image_url=dict(p["image_url"])) if isinstance(p, dict) and isinstance(p.get("image_url"), dict) else dict(p)
                for p in msg["content"]
            ],
        )
        if isinstance(msg.get("content"), list) else dict(msg)
        for msg in payload["messages"]
    ]
    image_dicts = [
        part["image_url"]
        for msg in fitted["messages"]
        if isinstance(msg.get("content"), list)
        for part in msg["content"]
        if isinstance(part, dict)
        and part.get("type") == "image_url"
        and isinstance(part.get("image_url"), dict)
        and str(part["image_url"].get("url", "")).startswith("data:")
        and ";base64," in str(part["image_url"].get("url", ""))
    ]
    originals = [img["url"] for img in image_dicts]
    for img in image_dicts:
        img["url"] = ""
    overhead = len(json.dumps(fitted, ensure_ascii=False).encode("utf-8"))
    for img, url in zip(image_dicts, originals):
        img["url"] = url
    if overhead > limit:
        raise RuntimeError(
            "ChatCompletions API request is too large: non-compressible text/tool/history "
            f"and image metadata require {overhead} bytes > OPENAI_MAX_REQUEST_BYTES={limit}."
        )

    images = []
    try:
        for url in originals:
            raw = base64.b64decode(url.partition(",")[2], validate=True)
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
        for img, image in zip(image_dicts, images):
            resized = image.copy()
            resized.thumbnail((edge, edge), Image.Resampling.LANCZOS)
            output = io.BytesIO()
            resized.save(output, format="JPEG", quality=quality, optimize=True, subsampling=0)
            candidate = "data:image/jpeg;base64," + base64.b64encode(output.getvalue()).decode("ascii")
            if len(candidate) < len(img["url"]):
                img["url"] = candidate
        body = json.dumps(fitted, ensure_ascii=False).encode("utf-8")
        if len(body) <= limit:
            return body, fitted

    body = json.dumps(fitted, ensure_ascii=False).encode("utf-8")
    raise RuntimeError(
        "ChatCompletions API request is too large after image compression: "
        f"{len(body)} bytes > OPENAI_MAX_REQUEST_BYTES={limit}."
    )


class ChatCompletionsHTTPClient:
    """Responses-shaped client backed by OpenAI-compatible /v1/chat/completions."""

    supports_request_audit = True
    supports_visual_reading_options = True

    def __init__(self, config: OpenAIConfig, *, transport=None):
        self.config = config
        self._transport = transport or self._http

    @property
    def chat_completions_url(self) -> str:
        base = self.config.base_url.rstrip("/")
        if base.endswith("/chat/completions"):
            return base
        return base + "/chat/completions"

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

    def _http(self, payload: dict[str, Any], *, payload_bytes: bytes | None = None) -> dict[str, Any]:
        body = payload_bytes if payload_bytes is not None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
        request = urllib.request.Request(
            self.chat_completions_url,
            data=body,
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
        started = time.monotonic()
        phase = "waiting_for_response_headers"
        request_sha = hashlib.sha256(body).hexdigest()
        try:
            with urllib.request.urlopen(request, timeout=self.config.timeout_seconds, context=context) as response:
                self._verify_pinned_certificate(response)
                phase = "reading_response_body"
                return json.load(response)
        except urllib.error.HTTPError as exc:
            elapsed = time.monotonic() - started
            retry_after = None
            request_id = None
            error_type = None
            error_message = None
            if exc.headers is not None:
                request_id = exc.headers.get("x-request-id") or exc.headers.get("request-id")
                raw_ra = exc.headers.get("Retry-After") or exc.headers.get("retry-after")
                if raw_ra:
                    try:
                        parsed_ra = float(raw_ra.strip())
                        if math.isfinite(parsed_ra) and parsed_ra > 0:
                            retry_after = parsed_ra
                    except ValueError:
                        pass
            try:
                raw = exc.read(_MAX_ERROR_BYTES)
                parsed = json.loads(raw.decode("utf-8", errors="replace"))
                err = parsed.get("error") if isinstance(parsed, dict) else None
                if isinstance(err, dict):
                    if isinstance(err.get("type"), str) and err["type"].strip():
                        error_type = err["type"].strip()[:100]
                    if isinstance(err.get("message"), str) and err["message"].strip():
                        error_message = err["message"].strip()[:300]
            except Exception:
                pass
            finally:
                exc.close()
            error = RuntimeError(f"Responses API HTTP {exc.code}: {error_type or 'upstream HTTP error'}; elapsed={elapsed:.3f}s")
            details: dict[str, Any] = {
                "kind": "http",
                "http_status": exc.code,
                "phase": phase,
                "elapsed_seconds": round(elapsed, 3),
                "timeout_seconds": self.config.timeout_seconds,
                "request_sha256": request_sha,
            }
            if retry_after is not None:
                details["retry_after_seconds"] = retry_after
            if request_id:
                details["provider_request_id"] = str(request_id)[:128]
            if error_type:
                details["error_type"] = error_type
            if error_message:
                details["error_message"] = error_message
            error.transport_details = details
            raise error from exc
        except (TimeoutError, urllib.error.URLError) as exc:
            timed_out = isinstance(exc, TimeoutError) or isinstance(getattr(exc, "reason", None), TimeoutError)
            elapsed = time.monotonic() - started
            error = RuntimeError(
                f"Responses API connection failed: {'timeout' if timed_out else 'transport error'} "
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
        payload: dict[str, Any] = {
            "model": self.config.model,
            "messages": convert_input(input_items, instructions=instructions),
            "max_tokens": self.config.max_output_tokens if max_output_tokens is None else max_output_tokens,
        }
        effort = self.config.reasoning_effort if reasoning_effort is None else reasoning_effort
        if self.config.send_reasoning and effort and effort != "none":
            payload["reasoning_effort"] = effort
        if self.config.temperature is not None:
            payload["temperature"] = self.config.temperature
        if self.config.top_p is not None:
            payload["top_p"] = self.config.top_p
        if self.config.api_seed is not None:
            payload["seed"] = self.config.api_seed
        if output_schema is not None:
            if not self.config.supports_json_schema:
                raise ValueError("JSON Schema output requires verified endpoint support")
            payload["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": "visual_frames", "strict": True, "schema": output_schema},
            }
        converted_tools = convert_tools(tools)
        if converted_tools:
            payload["tools"] = converted_tools
            if self.config.send_parallel_tool_calls:
                payload["parallel_tool_calls"] = False
            mapped_choice = convert_tool_choice(tool_choice)
            if mapped_choice is not None:
                payload["tool_choice"] = mapped_choice
        payload_bytes = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        if len(payload_bytes) > self.config.max_request_bytes:
            payload_bytes, payload = _fit_chat_image_budget(payload, self.config.max_request_bytes)
        if on_request is not None:
            effective = []
            for msg in payload["messages"]:
                content = msg.get("content")
                if not isinstance(content, list):
                    continue
                eff_parts = []
                for part in content:
                    if part.get("type") == "image_url":
                        eff_parts.append({"type": "input_image", "image_url": part["image_url"]["url"]})
                    elif part.get("type") == "text":
                        eff_parts.append({"type": "input_text", "text": part["text"]})
                effective.append({"role": msg["role"], "content": eff_parts})
            audit = request_audit(payload_bytes, effective, input_items, "openai_chat_completions")
            audit["image_preprocessing"] = image_budget_policy()
            audit["timeout_seconds"] = self.config.timeout_seconds
            audit["timeout_semantics"] = "socket inactivity, not total episode deadline"
            audit["generation_settings"] = {
                key: payload[key]
                for key in ("reasoning_effort", "max_tokens", "temperature", "top_p", "seed", "response_format")
                if key in payload
            }
            on_request(audit)
        result = (
            self._http(payload, payload_bytes=payload_bytes)
            if self._transport == self._http
            else self._transport(payload)
        )
        if not isinstance(result, dict):
            raise RuntimeError("ChatCompletions API returned an empty or malformed response")
        output, status, finish_reason, incomplete_details = convert_output(result)
        actual_revision = next(
            (
                result.get(key)
                for key in ("model_revision", "model_snapshot", "model_version", "snapshot_id")
                if isinstance(result.get(key), str) and result[key].strip()
            ),
            None,
        )
        if actual_revision is None and self.config.model_revision and isinstance(result.get("model"), str):
            actual_revision = result["model"]
        if self.config.model_revision and actual_revision != self.config.model_revision:
            raise RuntimeError("ChatCompletions API model revision missing or differs from frozen revision")
        return {
            "id": result.get("id"),
            "model": result.get("model", self.config.model),
            "provider_model_revision": actual_revision,
            "provider_system_fingerprint": result.get("system_fingerprint") or result.get("server_fingerprint"),
            "provider_request_id": result.get("request_id") or result.get("id"),
            "status": status,
            "finish_reason": finish_reason,
            "incomplete_details": incomplete_details,
            "usage": normalize_usage(result.get("usage")),
            "output": output,
        }


__all__ = [
    "ChatCompletionsHTTPClient",
    "convert_input",
    "convert_output",
    "convert_tool_choice",
    "convert_tools",
    "normalize_usage",
]
