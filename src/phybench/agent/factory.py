"""Shared environment-driven model client factory for OpenAI and Anthropic."""

from __future__ import annotations

import os
from dataclasses import dataclass, replace
from typing import Union

from .anthropic_messages import AnthropicConfig, AnthropicMessagesClient
from .openai_chat_completions import ChatCompletionsHTTPClient
from .openai_responses import OpenAIConfig, ResponsesHTTPClient

ModelClient = Union[ResponsesHTTPClient, ChatCompletionsHTTPClient, AnthropicMessagesClient]


def _openai_client(config: OpenAIConfig) -> ResponsesHTTPClient | ChatCompletionsHTTPClient:
    if config.api_mode == "chat_completions":
        return ChatCompletionsHTTPClient(config)
    return ResponsesHTTPClient(config)


def _model_list(variable: str, fallback: tuple[str, ...]) -> list[str]:
    raw = os.environ.get(variable, ",".join(fallback))
    return [item.strip() for item in raw.split(",") if item.strip()]


@dataclass
class ModelProviderRegistry:
    """Resolved OpenAI / Anthropic configs and model routing table."""

    openai_config: OpenAIConfig | None
    anthropic_config: AnthropicConfig | None
    anthropic_models: frozenset[str]
    allowed_models: tuple[str, ...]
    default_model: str

    def __post_init__(self) -> None:
        self._clients: dict[str, ModelClient] = {}

    def normalize_model(self, value: str | None = None) -> str:
        selected = str(value or self.default_model).strip()
        if selected not in self.allowed_models:
            raise ValueError(f"unknown model: {selected or '<empty>'}")
        return selected

    def client_for_model(self, model: str | None = None) -> ModelClient:
        selected = self.normalize_model(model)
        if selected not in self._clients:
            if selected in self.anthropic_models:
                assert self.anthropic_config is not None
                self._clients[selected] = AnthropicMessagesClient(
                    replace(self.anthropic_config, model=selected)
                )
            else:
                assert self.openai_config is not None
                self._clients[selected] = _openai_client(
                    replace(self.openai_config, model=selected)
                )
        return self._clients[selected]


def load_provider_registry_from_env(
    *,
    default_openai_models: tuple[str, ...] = (),
    default_anthropic_models: tuple[str, ...] = (),
    default_model_override: str | None = None,
) -> ModelProviderRegistry:
    """Load configured OpenAI Responses and/or Anthropic Messages providers."""
    openai_config: OpenAIConfig | None = None
    anthropic_config: AnthropicConfig | None = None
    problems: list[str] = []

    try:
        openai_config = OpenAIConfig.from_env()
    except Exception as exc:
        problems.append(f"OpenAI: {type(exc).__name__}: {exc}")

    try:
        anthropic_config = AnthropicConfig.from_env(required=False)
    except Exception as exc:
        problems.append(f"Anthropic: {type(exc).__name__}: {exc}")

    if openai_config is None and anthropic_config is None:
        raise RuntimeError("no model provider is configured: " + "; ".join(problems))

    models: list[str] = []
    if openai_config is not None:
        models.append(openai_config.model)
        models.extend(_model_list("PHYBENCH_STUDIO_MODELS", default_openai_models))

    anthropic_models: list[str] = []
    if anthropic_config is not None:
        anthropic_models.append(anthropic_config.model)
        anthropic_models.extend(
            _model_list("PHYBENCH_STUDIO_ANTHROPIC_MODELS", default_anthropic_models)
        )
        models.extend(anthropic_models)

    allowed_models = tuple(dict.fromkeys(models))
    default_model = (default_model_override or "").strip()
    if not default_model:
        default_model = (
            openai_config.model if openai_config is not None else anthropic_config.model
        )
    if default_model not in allowed_models:
        raise RuntimeError(f"default model is not available: {default_model}")

    return ModelProviderRegistry(
        openai_config=openai_config,
        anthropic_config=anthropic_config,
        anthropic_models=frozenset(anthropic_models),
        allowed_models=allowed_models,
        default_model=default_model,
    )


def build_model_client_from_env(
    model: str | None = None,
    *,
    provider: str | None = None,
    default_openai_models: tuple[str, ...] = (),
    default_anthropic_models: tuple[str, ...] = (),
) -> ModelClient:
    """Build a single OpenAI Responses or Anthropic Messages client from env."""
    if provider == "openai":
        config = OpenAIConfig.from_env()
        if model and model.strip():
            config = replace(config, model=model.strip())
        return _openai_client(config)
    if provider == "chat_completions":
        config = replace(OpenAIConfig.from_env(), api_mode="chat_completions")
        if model and model.strip():
            config = replace(config, model=model.strip())
        return ChatCompletionsHTTPClient(config)
    if provider == "anthropic":
        config = AnthropicConfig.from_env(required=True)
        assert config is not None
        if model and model.strip():
            config = replace(config, model=model.strip())
        return AnthropicMessagesClient(config)
    if provider is not None:
        raise ValueError(f"unsupported provider: {provider}")

    registry = load_provider_registry_from_env(
        default_openai_models=default_openai_models,
        default_anthropic_models=default_anthropic_models,
    )
    selected = (model or "").strip() or registry.default_model
    if selected not in registry.allowed_models:
        # Allow explicit --model override against the configured primary provider.
        if registry.openai_config is not None:
            return _openai_client(replace(registry.openai_config, model=selected))
        assert registry.anthropic_config is not None
        return AnthropicMessagesClient(replace(registry.anthropic_config, model=selected))
    return registry.client_for_model(selected)


__all__ = [
    "ModelClient",
    "ModelProviderRegistry",
    "build_model_client_from_env",
    "load_provider_registry_from_env",
]
