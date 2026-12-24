"""Stateful Responses API tool loop for the interactive studio."""

from __future__ import annotations

import json
import math
import os
import re
import time
from pathlib import Path
from typing import Any, Callable, Optional

from phybench.agent.usage import ModelUsage, TOOL_OUTPUT_ENCODING, tool_output_json

from phybench.agent.openai_chat_completions import ChatCompletionsHTTPClient
from phybench.agent.openai_responses import (
    OpenAIConfig,
    ResponsesHTTPClient,
    audit_input_items,
    image_message,
    image_budget_policy,
    reasoning_summaries,
)
from phybench.robot_free.plugins import get_robot_free_plugin
from phybench.robot_free.isolation import dispatch, sanitize_public
from phybench.core.execution import (
    EXECUTION_PROTOCOL,
    MAX_TOOL_REQUESTS,
    atomic_json,
    record_tool_request,
)
from phybench.core.evaluator_freeze import FrozenEvaluator
from phybench.core.execution import InfrastructureError
from phybench.core.provenance import capture_provenance

from .catalog import BENCHMARK_USER_MESSAGE, DECISION_FIELD, SYSTEM_INSTRUCTIONS, StudioTask, system_instructions_for
from .visual_batches import VisualBatchReader, REVIEW_TOOL, VisualFormatError
from .retry_policy import (
    POLICY_VERSION,
    MAX_CONSECUTIVE_DEGENERATE_TURNS,
    MAX_TOTAL_DEGENERATE_TURNS,
    MAX_TOTAL_MODEL_REQUESTS,
    transient_error,
    malformed_response,
    retry_delay_seconds,
)


EventSink = Callable[[str, dict[str, Any]], None]
SceneSink = Callable[[str, dict[str, Any], dict[str, Any]], Optional[dict[str, Any]]]
DEFAULT_MAX_TOOL_ROUNDS = 100
MAX_NO_TOOL_CALL_CONTINUATIONS = 2
NO_TOOL_CALL_CONTINUATION_PROMPT = (
    "No function call was issued and no final submission has been recorded. "
    "Call an available laboratory function to continue the experiment, or call "
    "the submit tool with your final scientific result and observation_review "
    "when ready."
)
FINAL_SUBMISSION_PROMPT = (
    "The remaining opportunity is reserved for your final submission. "
    "Call submit with your final scientific result and observation_review."
)


class ModelOutputError(RuntimeError):
    """Model returned an unusable response, rather than a transport failure."""


class ModelRequestLimitExhausted(RuntimeError):
    """Pre-request guardrail triggered when total model requests hit cap."""


def _json_default(value: Any) -> Any:
    if hasattr(value, "item"):
        return value.item()
    raise TypeError(f"not JSON serializable: {type(value).__name__}")


def compact_for_event(value: Any, *, depth: int = 0) -> Any:
    """Keep browser events readable without discarding model-visible evidence."""

    if depth > 5:
        return "…"
    if isinstance(value, dict):
        return {str(key): compact_for_event(item, depth=depth + 1) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        # Frame metadata is intentionally retained in full so the browser can
        # render the complete visual sequence, while large numeric arrays still
        # use the compact head/tail representation below.
        if len(value) > 18 and all(
            isinstance(item, dict) and "image_path" in item for item in value
        ):
            return [compact_for_event(item, depth=depth + 1) for item in value]
        if len(value) > 18:
            numeric = [float(item) for item in value if isinstance(item, (int, float))]
            summary: dict[str, Any] = {
                "count": len(value),
                "head": [compact_for_event(item, depth=depth + 1) for item in value[:4]],
                "tail": [compact_for_event(item, depth=depth + 1) for item in value[-3:]],
            }
            if len(numeric) == len(value) and numeric:
                summary.update({"min": min(numeric), "max": max(numeric)})
            return {"array_summary": summary}
        return [compact_for_event(item, depth=depth + 1) for item in value]
    if isinstance(value, float) and not math.isfinite(value):
        return str(value)
    return value


def model_visible(value: Any, run_dir: Path) -> Any:
    """Return the copy of a tool result that the model may read.

    The run folder is named after the task, model and session, so a file path
    would tell the model more than the instrument does.  Every path inside the
    run folder is rewritten relative to it, for example ``frames/12-scale.png``.
    """

    name = Path(run_dir).name
    # A path starts after a separator, so the scan stays linear on long strings.
    start = r"(?<![^\s\"'()\[\]{}<>,=])[^\s\"'()\[\]{}<>,=]*/" + re.escape(name)
    end = r"(?=$|[\s\"'()\[\]{}<>,;:]|\.(?:\s|$))"
    inside = re.compile(start + r"/(?=[^\s\"'()\[\]{}<>,])")
    folder = re.compile(start + "/?" + end)

    def clean(item: Any) -> Any:
        if isinstance(item, dict):
            return {key: clean(child) for key, child in item.items() if key != 'duration_ms'}
        if isinstance(item, (list, tuple)):
            return [clean(child) for child in item]
        if isinstance(item, str) and name in item:
            # Runs on Windows and Isaac/Linux use different path separators.
            # Normalize before stripping so host paths cannot reveal the run.
            return folder.sub(".", inside.sub("", item.replace("\\", "/")))
        return item

    return clean(value)


def effective_instructions(task) -> str:
    return (
        system_instructions_for(task)
        + "\n\nCURRENT TASK\n"
        + task.task_prompt
        + f"\nThe current task id is {task.task_id}."
        + "\nAll captured frames are read in bounded visual batches. Their per-frame records "
          "are model observations, not ground truth. Use review_visual_frames to recheck "
          "original pixels by frame_id, especially ambiguous readings."
    )


def build_request_contract(task, client, *, session_mode="benchmark", max_rounds=None, max_model_images=None) -> dict[str, Any]:
    """Describe an actual request without a lab, scene, session or model call."""
    if max_rounds is None:
        max_rounds = int(os.environ.get("PHYBENCH_STUDIO_MAX_TOOL_ROUNDS", DEFAULT_MAX_TOOL_ROUNDS))
    if max_model_images is None:
        configured = getattr(client.config, "max_model_images", None)
        max_model_images = configured if configured is not None else int(os.environ.get("OPENAI_MAX_MODEL_IMAGES", os.environ.get("PHYBENCH_MAX_MODEL_IMAGES", "0")))
    if not 1 <= max_rounds <= 500 or max_model_images < 0:
        raise ValueError("invalid runtime request limits")
    config = client.config
    return {
        "model": client.config.model,
        "system_instructions": system_instructions_for(task),
        "task_prompt": task.task_prompt,
        "effective_instructions": effective_instructions(task),
        "initial_input": [],
        "session_mode": session_mode,
        "benchmark_user_message": BENCHMARK_USER_MESSAGE if session_mode == "benchmark" else None,
        "function_schemas": list(task.tools) + [REVIEW_TOOL],
        "tool_choice": "auto",
        "parallel_tool_calls": False,
        "reasoning": {
            "effort": getattr(config, "reasoning_effort", "unknown"),
            "summary": getattr(config, "reasoning_summary", "unknown"),
        },
        "max_output_tokens": getattr(config, "max_output_tokens", None),
        "sampling": {key: getattr(config, key, None) for key in ('temperature', 'top_p', 'api_seed')
                     if key == 'api_seed' or getattr(config, key, None) is not None},
        "model_revision": getattr(config, "model_revision", None) or None,
        "tool_output_encoding": TOOL_OUTPUT_ENCODING,
        "model_usage_policy": "all model requests, including visual readers, retries and final summaries; passive accounting, no equal-budget claim",
        "transport": {
            "schema": "ai4s-experimenter.transport.v1",
            "automatic_retries": 0,
            "model_request_transient_retries": 2,
            "retry_policy_version": POLICY_VERSION,
            "max_request_bytes": getattr(config, "max_request_bytes", None),
            "timeout_seconds": getattr(config, "timeout_seconds", None),
            "timeout_semantics": "socket inactivity, not total episode deadline",
            "max_model_images": max_model_images,
            "image_sampling": ("all_captured_frames" if max_model_images == 0 else
                               "uniform_including_endpoints; limit_one_keeps_last"),
            "image_retention": "all_frames_read_in_batches_with_reviewable_originals",
            "visual_batching": VisualBatchReader.policy(client),
            "image_preprocessing": (image_budget_policy()
                                    if isinstance(client, (ResponsesHTTPClient, ChatCompletionsHTTPClient)) else None),
            "request_audit": "finalized_request" if getattr(client, "supports_request_audit", False) else "caller_history_only",
        },
        "runtime_boundary": {
            "execution_protocol": EXECUTION_PROTOCOL,
            "max_tool_requests_per_episode": MAX_TOOL_REQUESTS,
            "automatic_retries": 0,
            "benchmark_functions": len(task.tools),
            "max_tool_rounds_per_message": max_rounds,
            "max_no_tool_call_continuations": MAX_NO_TOOL_CALL_CONTINUATIONS,
            "no_tool_call_continuation_scope": "consecutive_responses_without_a_complete_tool_call",
            "incomplete_response_policy": "audit_but_do_not_execute_or_retain_partial_output",
            "final_submission_policy": "submit_only_on_last_round_or_last_tool_request",
            "codex_tools": 0,
            "shell": False,
            "simulator_state": False,
            "private_chain_of_thought": False,
        },
    }


class StudioAgent:
    """One persistent model conversation bound to one task-specific lab."""

    def __init__(
        self,
        *,
        task: StudioTask,
        lab: Any,
        output_dir: Path,
        emit: EventSink,
        update_scene: SceneSink,
        client: ResponsesHTTPClient | None = None,
        session_mode: str = "interactive",
        enable_visual_reader: bool = True,
        max_consecutive_degenerate_turns: int | None = None,
        max_total_degenerate_turns: int | None = None,
        max_total_model_requests: int | None = None,
    ):
        if session_mode not in ("benchmark", "interactive"):
            raise ValueError("session_mode must be benchmark or interactive")
        self.session_mode = session_mode
        self._benchmark_started = False
        self.task = task
        self.lab = lab
        self.output_dir = output_dir
        self.frozen_evaluator = FrozenEvaluator(task.task_id, lab, output_dir)
        self.model_usage = ModelUsage()
        self._observed_model_revisions = set()
        self._observed_system_fingerprints = set()
        def audited_emit(kind, payload):
            if kind == "model_response":
                for key, observed in (("model_revision", self._observed_model_revisions),
                                      ("system_fingerprint", self._observed_system_fingerprints)):
                    value = payload.get(key)
                    if isinstance(value, str) and value.strip():
                        observed.add(value.strip())
            if self.model_usage.observe(kind, payload):
                # This small independent artifact keeps final summaries and
                # failed attempts visible after scientific scoring is saved.
                atomic_json(self.output_dir / "model_usage.json", self.model_usage.snapshot())
            emit(kind, payload)
        self.emit = audited_emit
        self.update_scene = update_scene
        # Any client presenting the Responses contract works here; the studio
        # ships a Responses transport and an Anthropic Messages transport.
        self.client = client or ResponsesHTTPClient(OpenAIConfig.from_env())
        self.history: list[dict[str, Any]] = []
        self.max_rounds = int(
            os.environ.get("PHYBENCH_STUDIO_MAX_TOOL_ROUNDS", DEFAULT_MAX_TOOL_ROUNDS)
        )
        if not 1 <= self.max_rounds <= 500:
            raise ValueError("PHYBENCH_STUDIO_MAX_TOOL_ROUNDS must be between 1 and 500")
        self._submitted = False
        self.terminal_status: str | None = None
        self.saved_result: dict[str, Any] | None = None
        self.tool_requests = 0
        self.lab._execution_tool_requests = 0
        self.no_tool_call_continuations = 0
        self.max_consecutive_degenerate_turns = (
            MAX_CONSECUTIVE_DEGENERATE_TURNS
            if max_consecutive_degenerate_turns is None
            else int(max_consecutive_degenerate_turns)
        )
        self.max_total_degenerate_turns = (
            MAX_TOTAL_DEGENERATE_TURNS
            if max_total_degenerate_turns is None
            else int(max_total_degenerate_turns)
        )
        self.max_total_model_requests = (
            MAX_TOTAL_MODEL_REQUESTS
            if max_total_model_requests is None
            else int(max_total_model_requests)
        )
        self.failure_class = None
        self._audited_history_count = 0
        configured_images = getattr(self.client.config, "max_model_images", None)
        self.max_model_images = (configured_images if configured_images is not None else
                                 int(os.environ.get("OPENAI_MAX_MODEL_IMAGES", os.environ.get("PHYBENCH_MAX_MODEL_IMAGES", "0"))))
        if self.max_model_images < 0:
            raise ValueError("max_model_images must be non-negative (0 = all frames)")
        self.enable_visual_reader = bool(enable_visual_reader)
        if self.enable_visual_reader:
            self.visual_reader = VisualBatchReader(self.client, self.output_dir, self.emit, self.task.task_prompt)
            self.visual_reader.before_request = self._check_model_request_guardrail
            frame_record_callback = getattr(lab, "on_model_frame_records", None)
            if callable(frame_record_callback):
                self.visual_reader.frame_observer = frame_record_callback
            elif hasattr(lab, "_model_frame_ids"):
                self.visual_reader.frame_observer = lab._model_frame_ids.update
        else:
            self.visual_reader = None
        self.provenance = capture_provenance(self.request_contract())

    @property
    def model(self) -> str:
        return self.client.config.model

    def _instructions(self) -> str:
        return effective_instructions(self.task)

    def request_contract(self) -> dict[str, Any]:
        return build_request_contract(self.task, self.client, session_mode=self.session_mode,
                                      max_rounds=self.max_rounds, max_model_images=self.max_model_images)

    def _check_benchmark_identity(self):
        bound = getattr(self, 'benchmark_identity', None)
        if bound is not None:
            from .benchmark_identity import build_identity, for_task
            current = for_task(build_identity([self.task.task_id], self.lab.difficulty, self.client), self.task.task_id)
            if current != bound:
                raise RuntimeError('Benchmark identity changed during episode')

    def _emit_model_request(
        self,
        *,
        tools: list[dict[str, Any]],
        tool_choice: str | None,
        round_index: int | None = None,
        phase: str | None = None,
        transport: dict[str, Any] | None = None,
    ) -> None:
        """Keep a history delta and a separate authoritative transport audit."""

        payload: dict[str, Any] = {
            "model": self.model,
            "max_tool_rounds": self.max_rounds,
            "history_items": len(self.history),
            "new_input_items": audit_input_items(
                self.history[self._audited_history_count :]
            ),
            "tool_names": [tool["name"] for tool in tools],
            "tool_choice": tool_choice,
            "audit_scope": "finalized_request" if transport is not None else "caller_history_only",
            "new_input_items_scope": "caller_history_delta",
        }
        if transport is not None:
            payload["transport"] = transport
            if transport.get("is_transport_retry"):
                payload["is_transport_retry"] = True
        self._audited_history_count = len(self.history)
        if round_index is not None:
            payload["round"] = round_index
        if phase is not None:
            payload["phase"] = phase
        self.emit("model_request", payload)

    def _check_model_request_guardrail(self) -> None:
        if self.model_usage.total_model_requests >= self.max_total_model_requests:
            raise ModelRequestLimitExhausted("model_request_limit_exhausted")

    def _degenerate_limit_reached(self) -> bool:
        return (
            self.model_usage.consecutive_degenerate_turns >= self.max_consecutive_degenerate_turns
            or self.model_usage.total_degenerate_turns >= self.max_total_degenerate_turns
        )

    def _request_model(self, *, tools, tool_choice="auto", round_index=None, phase=None):
        self._check_benchmark_identity()
        self._check_model_request_guardrail()
        if self.visual_reader is not None:
            self.visual_reader.consume(self.history, round_index=round_index)
        self._check_model_request_guardrail()
        if tools and phase != "final_submission" and self.visual_reader is not None:
            tools = list(tools) + [REVIEW_TOOL]
        kwargs = dict(instructions=self._instructions(), tools=tools, tool_choice=tool_choice)
        audit_args = dict(tools=tools, tool_choice=tool_choice, round_index=round_index, phase=phase)
        if getattr(self.client, "supports_request_audit", False):
            kwargs["on_request"] = lambda audit: self._emit_model_request(**audit_args, transport=audit)
        for attempt in range(3):
            try:
                if not getattr(self.client, "supports_request_audit", False):
                    self._emit_model_request(
                        **audit_args,
                        **({"transport": {"is_transport_retry": True}} if attempt > 0 else {}),
                    )
                return self.client.create(self.history, **kwargs)
            except Exception as exc:
                if malformed_response(exc):
                    raise ModelOutputError(str(exc)) from exc
                if not transient_error(exc) or attempt == 2:
                    raise
                delay = retry_delay_seconds(attempt, exc)
                self.emit("model_transport_retry", {"reason": "transient_transport",
                          "transport_details": getattr(exc, "transport_details", None),
                          "attempt": attempt + 1, "next_attempt": attempt + 2,
                          "delay_seconds": delay, "phase": phase,
                          "round": round_index, "retry_policy_version": POLICY_VERSION})
                time.sleep(delay)

    def _emit_model_response(
        self,
        response: dict[str, Any],
        output: list[dict[str, Any]],
        *,
        round_index: int | None = None,
        phase: str | None = None,
    ) -> None:
        calls = [item for item in output if item.get("type") == "function_call"]
        revision=response.get("provider_model_revision")
        system_fingerprint=response.get("provider_system_fingerprint")
        if isinstance(revision,str) and revision.strip():self._observed_model_revisions.add(revision.strip())
        if isinstance(system_fingerprint,str) and system_fingerprint.strip():self._observed_system_fingerprints.add(system_fingerprint.strip())
        payload: dict[str, Any] = {
            "response_id": response.get("id"),
            "status": response.get("status"),
            "finish_reason": response.get("finish_reason"),
            "stop_reason": response.get("stop_reason"),
            "incomplete_details": ({"reason": response.get("incomplete_details", {}).get("reason")}
                                   if isinstance(response.get("incomplete_details"), dict) else None),
            "model": response.get("model", self.model),
            "model_revision": response.get("provider_model_revision"),
            "system_fingerprint": response.get("provider_system_fingerprint"),
            "provider_request_id": response.get("provider_request_id"),
            "tool_call_count": len(calls),
            "usage": response.get("usage"),
            # Encrypted/raw reasoning is deliberately excluded. Public summaries,
            # messages, and function calls are retained by audit_input_items.
            "output": audit_input_items(output),
        }
        if round_index is not None:
            payload["round"] = round_index
        if phase is not None:
            payload["phase"] = phase
        self.emit("model_response", payload)

    def _invoke(self, name: str, arguments: dict[str, Any], *, round_index: int | None = None) -> dict[str, Any]:
        self._check_benchmark_identity()
        if name == REVIEW_TOOL["name"] and self.visual_reader is not None:
            return self.visual_reader.review(
                arguments.get("frame_ids"),
                arguments.get("question", ""),
                round_index=round_index,
            )
        allowed = {tool["name"] for tool in self.task.tools}
        if name not in allowed:
            return {"success": False, "message": f"unknown or unavailable tool: {name}"}
        method = getattr(self.lab, name, None)
        if method is None:
            return {"success": False, "message": f"lab does not implement tool: {name}"}
        if getattr(self.lab, '_submitted_answer', None) is not None:
            return {'success': False, 'message': 'The submitted experiment is closed', 'observation': {}}
        # Use the same submit bridge as the numerical broker. It rejects
        # missing or malformed public reviews before freezing the experiment,
        # then verifies scientific correctness only in the evaluator.
        from phybench.core.discovery_contract import enabled as discovery_enabled
        if name == 'submit' or (name == 'state_hypothesis' and discovery_enabled(self.lab.task_id)):
            return dispatch({name: method}, {'name': name, 'args': [], 'kwargs': arguments})
        try:
            value = method(**arguments)
        except Exception as exc:
            self.emit('tool_exception', {'tool': name, 'error_type': type(exc).__name__, 'error': str(exc)})
            return {"success": False, "message": "Tool invocation failed; check the public tool schema and current instrument state."}
        if isinstance(value, dict):
            return sanitize_public(value)
        return {"success": True, "observation": {"value": sanitize_public(value)}}

    def _save(self, terminal_status: str | None = None, reason: str = "") -> dict[str, Any] | None:
        self._check_benchmark_identity()
        answer = self.lab.submitted_answer
        plugin = get_robot_free_plugin(self.task.task_id)
        self.frozen_evaluator.check()
        if terminal_status == "infra_error":
            result = {"valid": False, "passed": False, "score": 0.0, "status": "infra_error",
                      "reason": reason, "candidate_answer": answer,
                      "difficulty": getattr(self.lab, "difficulty", None),
                      "score_components": {}, "score_weights": {}, "hard_gates": [],
                      "failed_gates": [], "details": {}}
            if self.saved_result is not None:
                result["scientific_result"] = self.saved_result
        else:
            result = None
            if answer is not None or terminal_status:
                try:
                    result = plugin.evaluate_episode(self.lab, answer)
                except Exception as exc:
                    from phybench.core.result_only import EvaluatorConfigurationError
                    configuration_error = isinstance(exc, EvaluatorConfigurationError)
                    error_status = "configuration_error" if configuration_error else "evaluator_error"
                    self.failure_class = "evaluator_configuration" if configuration_error else "evaluator_execution"
                    result = {
                        "valid": False, "passed": False, "score": 0.0,
                        "status": error_status,
                        "reason": "Evaluator configuration error" if configuration_error else "Evaluator execution error",
                        "failure_class": self.failure_class,
                        "outcome": {"success": False, "complete_task_success": False,
                                    "scientific_result_correct": None,
                                    "failure_class": self.failure_class},
                        "error_type": type(exc).__name__, "error": str(exc)[:2000],
                        "candidate_answer": answer,
                        "difficulty": getattr(self.lab, "difficulty", None),
                        "score_components": {}, "score_weights": {}, "hard_gates": [],
                        "failed_gates": [], "details": {},
                    }
            if result is not None and terminal_status:
                result.update(valid=False, passed=False, score=0.0, status="invalid", reason=reason)
                if isinstance(result.get('outcome'), dict):
                    result['outcome'].update(success=False, complete_task_success=False)
        if result is not None:
            result = self.frozen_evaluator.attach(result)
        metadata = {
            "seed": getattr(self.lab, "seed", None),
            "evaluator_sha256": self.frozen_evaluator.identity["sha256"],
            "session_mode": self.session_mode,
            "benchmark_user_message": BENCHMARK_USER_MESSAGE if self.session_mode == "benchmark" else None,
            "execution_protocol": EXECUTION_PROTOCOL,
            "tool_requests": self.tool_requests,
            "tool_output_encoding": TOOL_OUTPUT_ENCODING,
            "model_usage_at_scoring": self.model_usage.snapshot(),
            "model_usage": self.model_usage.snapshot(),
            "model_usage_artifact": "model_usage.json",
            "max_tool_requests": MAX_TOOL_REQUESTS,
            "automatic_retries": 0,
            "automatic_retries_scope": "scientific_outcomes",
            "model_request_transient_retries": 2,
            "no_tool_call_continuations": self.no_tool_call_continuations,
            "max_no_tool_call_continuations": MAX_NO_TOOL_CALL_CONTINUATIONS,
            "consecutive_degenerate_turns": self.model_usage.consecutive_degenerate_turns,
            "total_degenerate_turns": self.model_usage.total_degenerate_turns,
            "format_correction_count": self.model_usage.format_correction_count,
            "model_request_count": self.model_usage.total_model_requests,
            "decision_requests": self.model_usage.phase_requests("decision"),
            "visual_batch_requests": self.model_usage.phase_requests("visual_batch"),
            "max_consecutive_degenerate_turns": self.max_consecutive_degenerate_turns,
            "max_total_degenerate_turns": self.max_total_degenerate_turns,
            "max_total_model_requests": self.max_total_model_requests,
            "termination_reason": reason or ("submitted" if answer is not None else None),
            "failure_class": self.failure_class or (result.get("failure_class") if result else None),
            "retry_policy_version": POLICY_VERSION,
            **({"visual_retry_policy": self.visual_reader.policy(self.client)}
               if self.visual_reader is not None else {}),
            "provenance": self.provenance,
            "benchmark_identity": getattr(self, 'benchmark_identity', None),
            "model_revision": (getattr(getattr(self.client,'config',None),'model_revision','')
                               or (next(iter(self._observed_model_revisions)) if len(self._observed_model_revisions)==1 else None)),
            "observed_model_revisions": sorted(self._observed_model_revisions),
            "observed_system_fingerprints": sorted(self._observed_system_fingerprints),
        }
        if result is not None:
            from phybench.tasks import get_task
            result.setdefault("version", get_task(self.task.task_id).metadata.get("version"))
            result.update(task=self.task.task_id,
                          track="benchmark-studio" if self.session_mode == "benchmark" else "interactive-studio",
                          model=self.model, robot_present=False,
                          **metadata)
        episode = self.lab.export_episode()
        episode.update({"result": result, "model": self.model, "task": self.task.task_id, **metadata})
        self.output_dir.mkdir(parents=True, exist_ok=True)
        atomic_json(self.output_dir / "full_result.json", episode, default=_json_default)
        temporary = self.output_dir / "transcript.jsonl.tmp"
        with temporary.open("w", encoding="utf-8") as stream:
            for row in self.lab.transcript:
                stream.write(json.dumps(row, ensure_ascii=False, allow_nan=False, default=_json_default) + "\n")
        temporary.replace(self.output_dir / "transcript.jsonl")
        if result is not None:
            atomic_json(self.output_dir / "result.json", result, default=_json_default)
            self.saved_result = result
            from phybench.robot_free.dashboard import build_dashboard
            build_dashboard(self.output_dir)
        return result

    def _refresh_model_usage(self) -> None:
        """Persist post-scoring calls without reevaluating the scientific answer."""
        if self.saved_result is None:
            return
        self.frozen_evaluator.check()
        usage = self.model_usage.snapshot()
        result = {**self.saved_result, "model_usage": usage}
        path = self.output_dir / "full_result.json"
        episode = json.loads(path.read_text(encoding="utf-8"))
        episode.update(result=result, model_usage=usage)
        atomic_json(path, episode, default=_json_default)
        atomic_json(self.output_dir / "result.json", result, default=_json_default)
        self.saved_result = result

    def fail(self, reason: str, *, infrastructure: bool = True, force: bool = False,
             failure_class: str | None = None) -> None:
        if self.terminal_status is not None and not force:
            return
        status = "infra_error" if infrastructure else "invalid"
        self.failure_class = failure_class or ("unclassified_environment" if infrastructure else "model_capability")
        result = self._save(status, reason)
        status = result["status"] if result is not None else status
        self.terminal_status = status
        self.emit("evaluation", {"result": compact_for_event(result)})
        self.emit("status", {"state": "error", "terminal": True, "episode_status": status,
                             "label": "环境执行失败" if infrastructure else "评测未完成"})

    def _final_summary(self) -> None:
        prompt = {
            "role": "user",
            "content": [
                {
                    "type": "input_text",
                    "text": (
                        "The experiment has been submitted. Summarise briefly for the user: the "
                        "evidence collected, the key calculation, the conclusion and its uncertainty. "
                        "Do not call any more tools."
                    ),
                }
            ],
        }
        self.history.append(prompt)
        response = self._request_model(tools=[], tool_choice=None, phase="final_summary")
        output = response.get("output") or []
        if not isinstance(output, list):
            raise RuntimeError("Responses API returned invalid final summary output")
        self.history.extend(output)
        summaries = reasoning_summaries(output)
        if summaries:
            self.emit("reasoning", {"summary": summaries, "phase": "final_summary"})
        texts = [
            str(part.get("text", ""))
            for item in output
            if item.get("type") == "message"
            for part in item.get("content") or []
            if part.get("type") == "output_text" and str(part.get("text", "")).strip()
        ]
        if texts:
            self.emit("assistant_message", {"text": "\n".join(texts), "final": True})
        self._emit_model_response(response, output, phase="final_summary")

    def prepare_message(self, message: str) -> str:
        """Validate before starting a worker or mutating the conversation."""
        if self.terminal_status is not None or self._submitted:
            raise RuntimeError("episode has ended; create a new session")
        if self.session_mode == "benchmark":
            if self._benchmark_started:
                raise RuntimeError("benchmark episode already started; create a new session")
            if message not in ("", BENCHMARK_USER_MESSAGE):
                raise ValueError("benchmark opening message is fixed; custom messages are not allowed")
            return BENCHMARK_USER_MESSAGE
        message = str(message).strip()
        if not message:
            raise ValueError("message must not be empty")
        return message

    def chat(self, message: str) -> None:
        message = self.prepare_message(message)
        if self.session_mode == "benchmark":
            self._benchmark_started = True
        try:
            self._run_message(message)
        except (VisualFormatError, ModelOutputError) as exc:
            self.fail(str(exc), infrastructure=False, failure_class="model_interface")
            raise
        except Exception as exc:
            self.fail("Model, renderer, or artifact infrastructure failed",
                      failure_class=("transient_transport" if transient_error(exc) else
                                     "image_transport" if isinstance(exc, InfrastructureError) and str(exc) in {
                                         "Isaac control or capture unavailable", "Isaac capture returned no images",
                                         "Isaac capture omitted a required instrument view"} else "unclassified_environment"))
            raise

    def _run_message(self, message: str) -> None:
        self.history.append(
            {"role": "user", "content": [{"type": "input_text", "text": message}]}
        )
        self.emit("user_message", {"text": message})
        self.emit("status", {"state": "thinking", "label": f"{self.model} 正在分析"})

        for round_index in range(1, self.max_rounds + 1):
            if self.tool_requests >= MAX_TOOL_REQUESTS:
                self.fail("Tool request budget exhausted", infrastructure=False)
                return
            final_submission = (self.session_mode == "benchmark" and
                                (round_index == self.max_rounds or self.tool_requests == MAX_TOOL_REQUESTS - 1))
            tools = [t for t in self.task.tools if t.get("name") == "submit"] if final_submission else list(self.task.tools)
            if final_submission:
                if len(tools) != 1:
                    raise RuntimeError("Benchmark requires exactly one submit tool")
                self.history.append({"role": "user", "content": [{"type": "input_text", "text": FINAL_SUBMISSION_PROMPT}]})
            try:
                response = self._request_model(
                    tools=tools,
                    tool_choice="auto",
                    round_index=round_index,
                    phase="final_submission" if final_submission else None,
                )
            except ModelRequestLimitExhausted:
                self.fail("model_request_limit_exhausted", infrastructure=False)
                return
            output = response.get("output") or []
            if not isinstance(output, list) or any(not isinstance(item, dict) for item in output):
                raise ModelOutputError("Responses API returned invalid output")
            delivered_inputs = getattr(self.lab, "on_model_inputs_delivered", None)
            if callable(delivered_inputs):
                delivered_inputs()
            incomplete = response.get("status") in ("incomplete", "max_tokens")
            if not incomplete:
                self.history.extend(output)

            summaries = reasoning_summaries(output)
            if summaries:
                self.emit("reasoning", {"summary": summaries, "round": round_index})

            texts = [
                str(part.get("text", ""))
                for item in output
                if item.get("type") == "message"
                for part in item.get("content") or []
                if part.get("type") == "output_text" and str(part.get("text", "")).strip()
            ]
            if texts:
                self.emit("assistant_message", {"text": "\n".join(texts), "round": round_index})

            calls = [] if incomplete else [item for item in output if item.get("type") == "function_call"]
            self._emit_model_response(response, output, round_index=round_index)
            if final_submission and calls and any(call.get("name") != "submit" for call in calls):
                self.fail("Final response must use the submit tool", infrastructure=False, failure_class="model_interface")
                return
            if not calls:
                if self.session_mode == "benchmark":
                    self.no_tool_call_continuations += 1
                    self.model_usage.record_degenerate_turn("no_tool_call_continuation")
                    if self._degenerate_limit_reached():
                        self.fail("degenerate_loop_aborted", infrastructure=False)
                        return
                    if (round_index < self.max_rounds
                            and self.tool_requests < MAX_TOOL_REQUESTS):
                        self.emit(
                            "no_tool_call_continuation",
                            {
                                "round": round_index,
                                "attempt": self.no_tool_call_continuations,
                                "max_attempts": self.max_consecutive_degenerate_turns,
                                "had_assistant_text": bool(texts),
                            },
                        )
                        self.history.append({
                            "role": "user",
                            "content": [{"type": "input_text", "text": NO_TOOL_CALL_CONTINUATION_PROMPT}],
                        })
                        self.emit("status", {"state": "thinking", "label": f"{self.model} 正在继续实验"})
                        continue
                    self.fail("Model stopped without submitting", infrastructure=False)
                    return
                self.emit("status", {"state": "idle", "label": "等待你的指令"})
                self._save()
                return

            for call in calls:
                if (self.session_mode == "benchmark" and self.tool_requests >= MAX_TOOL_REQUESTS - 1
                        and call.get("name") != "submit"):
                    self.fail("Final tool request is reserved for submission", infrastructure=False)
                    return
                self.tool_requests = record_tool_request(self.lab)
                if self.tool_requests > MAX_TOOL_REQUESTS:
                    self.fail("Tool request budget exhausted", infrastructure=False)
                    return
                scene_update_allowed = False
                call_id = str(call.get("call_id") or f"round-{round_index}")
                name = str(call.get("name") or "")
                try:
                    arguments = json.loads(call.get("arguments") or "{}")
                    if not isinstance(arguments, dict):
                        raise TypeError("arguments must be an object")
                except (json.JSONDecodeError, TypeError) as exc:
                    decision = ""
                    arguments = {}
                    result = {"success": False, "message": f"invalid arguments: {exc}"}
                    self.model_usage.record_degenerate_turn("format_correction")
                    if self._degenerate_limit_reached():
                        self.fail("degenerate_loop_aborted", infrastructure=False)
                        return
                else:
                    scene_update_allowed = name in {tool["name"] for tool in self.task.tools}
                    decision = str(arguments.pop(DECISION_FIELD, "")).strip()
                    self.emit(
                        "tool_call",
                        {
                            "call_id": call_id,
                            "name": name,
                            "arguments": arguments,
                            "decision_summary": decision,
                            "round": round_index,
                        },
                    )
                    self.emit("status", {"state": "tool", "label": f"执行 {name}"})
                    started = time.monotonic()
                    try:
                        result = self._invoke(name, arguments, round_index=round_index)
                    except ModelRequestLimitExhausted:
                        self.fail("model_request_limit_exhausted", infrastructure=False)
                        return
                    result["duration_ms"] = round((time.monotonic() - started) * 1000, 2)
                    if result.get("success") or (name == "submit" and self.tool_requests >= MAX_TOOL_REQUESTS):
                        self.model_usage.reset_consecutive_degenerate_turns()
                    elif result.get("message", "").startswith("unknown or unavailable tool:"):
                        self.model_usage.record_degenerate_turn("format_correction")
                        if self._degenerate_limit_reached():
                            self.fail("degenerate_loop_aborted", infrastructure=False)
                            return
                    else:
                        self.model_usage.reset_consecutive_degenerate_turns()

                scene = None
                if (scene_update_allowed and name != REVIEW_TOOL["name"]
                        and not (name == "submit" and not result.get("success"))):
                    scene = self.update_scene(name, arguments, result)
                self.emit(
                    "tool_result",
                    {
                        "call_id": call_id,
                        "name": name,
                        "result": compact_for_event(result),
                        "success": bool(result.get("success")),
                    },
                )
                self.history.append(
                    {
                        "type": "function_call_output",
                        "call_id": call_id,
                        "output": tool_output_json(
                            model_visible(result, self.output_dir),
                            default=_json_default,
                        ),
                    }
                )
                if result.get("success"):
                    selected_images: list[dict[str, Any]] = []
                    visual_message = image_message(
                        result,
                        allowed_root=self.output_dir / "frames",
                        max_images=self.max_model_images,
                        selected_images=selected_images,
                    )
                    if visual_message is not None:
                        self.history.append(visual_message)
                        delivered_callback = getattr(self.lab, "on_model_images_selected", None)
                        if callable(delivered_callback):
                            delivered_callback(name, arguments, selected_images)
                        observation = result.get("observation") or {}
                        frame_rows = observation.get("frames") if isinstance(observation, dict) else None
                        frame_paths = [
                            row.get("image_path")
                            for row in frame_rows
                            if isinstance(row, dict) and row.get("image_path")
                        ] if isinstance(frame_rows, list) else []
                        self.emit(
                            "model_visual_input",
                            {
                                "call_id": call_id,
                                "name": name,
                                "camera": observation.get("camera", "unknown"),
                                "image_path": selected_images[0]["image_path"],
                                "image_paths": [row["image_path"] for row in selected_images],
                                "captured_image_paths": frame_paths or [observation.get("image_path")],
                                "selected_images": selected_images,
                                "selected_image_count": len(selected_images),
                                "delivery_state": "selected_for_next_request",
                                "capture_mode": observation.get("capture_mode", "single"),
                                "frame_count": observation.get("frame_count", len(frame_paths) or 1),
                                "fps": observation.get("fps"),
                                "scene": compact_for_event(scene),
                            },
                        )

                if name == "submit" and result.get("success"):
                    self._submitted = True
                    evaluation = self._save()
                    if evaluation is not None:
                        self.emit("evaluation", {"result": compact_for_event(evaluation)})
                    self.terminal_status = "submitted"
                    try:
                        self._final_summary()
                    except Exception as exc:
                        self.emit("summary_warning", {"message": f"Final summary unavailable: {type(exc).__name__}"})
                    self._refresh_model_usage()
                    self.emit("status", {"state": "complete", "terminal": True, "label": "实验已提交"})
                    return

        self.fail("Model request round limit exhausted", infrastructure=False)
