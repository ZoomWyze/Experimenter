from __future__ import annotations

import base64
import json
from pathlib import Path
from types import SimpleNamespace

from phybench.core.outcomes import classify_result, derive_outcome_category
from phybench.studio.agent import StudioAgent, BENCHMARK_USER_MESSAGE
from phybench.studio.contracts import StudioTask
from phybench.tasks.conductometric_kinetics.reference_encoding import encode
from phybench.tasks.conductometric_kinetics.robot_free import ConductometricKineticsLab


_TINY_PNG_B64 = (
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8"
    "/x8AAwMCAO+ip1sAAAAASUVORK5CYII="
)


def _mock_task() -> StudioTask:
    return StudioTask(
        task_id="conductometric_kinetics",
        title="Conductometric Kinetics",
        subtitle="Mock",
        task_prompt="Identify kinetics.",
        tools=(
            {
                "type": "function",
                "name": "help",
                "description": "Help",
                "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
            },
            {
                "type": "function",
                "name": "observe",
                "description": "Observe",
                "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
            },
            {
                "type": "function",
                "name": "submit",
                "description": "Submit",
                "parameters": {"type": "object", "properties": {}, "additionalProperties": True},
            },
        ),
        difficulties=("L1",),
        default_difficulty="L1",
    )


class _ScriptedClient:
    def __init__(self, handler):
        self._handler = handler
        self.config = SimpleNamespace(
            model="mock-model",
            reasoning_effort="",
            max_output_tokens=1024,
            visual_reader_max_output_tokens=1024,
            visual_reader_reasoning_effort="",
            supports_json_schema=False,
            max_model_images=0,
        )
        self.calls = 0

    def create(self, inputs, **kwargs):
        self.calls += 1
        return self._handler(self.calls, inputs, kwargs)


def _text_response(text: str, idx: int) -> dict:
    return {
        "id": f"resp-{idx}",
        "status": "completed",
        "model": "mock-model",
        "usage": {"input_tokens": 10, "output_tokens": 5},
        "output": [
            {
                "type": "message",
                "content": [{"type": "output_text", "text": text}],
            }
        ],
    }


def _call_response(name: str, arguments: str, idx: int) -> dict:
    return {
        "id": f"resp-{idx}",
        "status": "completed",
        "model": "mock-model",
        "usage": {"input_tokens": 10, "output_tokens": 5},
        "output": [
            {
                "type": "function_call",
                "call_id": f"call-{idx}",
                "name": name,
                "arguments": arguments,
            }
        ],
    }


def _run_agent(tmp_path: Path, client: _ScriptedClient, *, enable_visual_reader: bool = False):
    lab = ConductometricKineticsLab(seed=12100, difficulty="L1", output_dir=tmp_path)
    events: list[tuple[str, dict]] = []
    agent = StudioAgent(
        task=_mock_task(),
        lab=lab,
        output_dir=tmp_path,
        emit=lambda kind, payload: events.append((kind, payload)),
        update_scene=lambda name, args, res: None,
        client=client,
        session_mode="benchmark",
        enable_visual_reader=enable_visual_reader,
    )
    agent.chat(BENCHMARK_USER_MESSAGE)
    result = json.loads((tmp_path / "result.json").read_text(encoding="utf-8"))
    return agent, lab, result, events


def test_consecutive_degenerate_turns_aborts_gracefully(tmp_path: Path):
    client = _ScriptedClient(lambda idx, _in, _kw: _text_response("just thinking out loud", idx))
    agent, _lab, result, _events = _run_agent(tmp_path, client)
    assert client.calls == 5
    assert result["termination_reason"] == "degenerate_loop_aborted"
    assert result["status"] == "invalid"
    assert result["status"] != "infra_error"
    assert result["passed"] is False
    assert result["consecutive_degenerate_turns"] == 5
    assert result["total_degenerate_turns"] == 5
    assert classify_result(result) == "failed_degenerate_loop"


def test_alternating_degenerate_and_valid_calls_hits_total_limit(tmp_path: Path):
    # Pattern per 4-step cycle: 3 invalid JSON tool calls, then 1 valid help call.
    # Cycle 1..3: 9 errors, 3 helps. Cycle 4: 3 errors, 1 help (12 errors).
    # Cycle 5: 3rd error is the 15th total degenerate turn -> aborts with consecutive == 3.
    def handler(idx, _in, _kw):
        if idx % 4 == 0:
            return _call_response("help", "{}", idx)
        return _call_response("help", "{bad-json", idx)

    client = _ScriptedClient(handler)
    _agent, _lab, result, _events = _run_agent(tmp_path, client)
    assert result["termination_reason"] == "degenerate_loop_aborted"
    assert result["status"] == "invalid"
    assert result["passed"] is False
    assert result["total_degenerate_turns"] == 15
    assert result["consecutive_degenerate_turns"] == 3
    assert classify_result(result) == "failed_degenerate_loop"


def test_visual_batch_requests_are_bounded_independently_of_200_tool_rounds(tmp_path: Path):
    # Each observe returns 4 tiny PNG frames -> 2 visual_batch calls (BATCH_SIZE=2) per observe.
    # Each decision + 2 visual_batch = 3 model requests per round -> hits 220 before 200 tool_requests.
    frame_path = tmp_path / "frames" / "f.png"
    frame_path.parent.mkdir(parents=True, exist_ok=True)
    frame_path.write_bytes(base64.b64decode(_TINY_PNG_B64))

    class _VisualLab(ConductometricKineticsLab):
        def observe(self):
            return {
                "success": True,
                "observation": {
                    "camera": "conductivity_meter",
                    "frames": [{"image_path": str(frame_path)} for _ in range(4)],
                },
            }

    def handler(idx, inputs, kwargs):
        # VisualBatchReader passes tools=[] (or no tools key) and instructions containing "frames"
        if not kwargs.get("tools"):
            # Extract frame_ids from user prompt items
            import re
            ids = re.findall(r"frame-\d{6}", json.dumps(inputs))
            payload = {"frames": [{"frame_id": fid, "observation": "1.0", "uncertainty": "0.01"} for fid in ids]}
            return _text_response(json.dumps(payload), idx)
        return _call_response("observe", "{}", idx)

    lab = _VisualLab(seed=12100, difficulty="L1", output_dir=tmp_path)
    client = _ScriptedClient(handler)
    agent = StudioAgent(
        task=_mock_task(),
        lab=lab,
        output_dir=tmp_path,
        emit=lambda kind, payload: None,
        update_scene=lambda name, args, res: None,
        client=client,
        session_mode="benchmark",
        enable_visual_reader=True,
        max_total_model_requests=220,
    )
    agent.chat(BENCHMARK_USER_MESSAGE)
    result = json.loads((tmp_path / "result.json").read_text(encoding="utf-8"))
    assert result["termination_reason"] == "model_request_limit_exhausted"
    assert result["status"] == "invalid"
    assert result["passed"] is False
    assert result["model_request_count"] == 220
    assert result["visual_batch_requests"] > 0
    assert classify_result(result) == "failed_degenerate_loop"


def test_199_tool_calls_plus_200th_valid_submit_passes(tmp_path: Path):
    lab = ConductometricKineticsLab(seed=12100, difficulty="L1", output_dir=tmp_path)
    prog = encode(lab._model)
    submit_args = json.dumps({
        "response_model": prog,
        "observation_review": {"status": "consistent", "readings": []},
        "reasoning": "exact reference model",
    })

    def handler(idx, _in, kwargs):
        if idx < 200:
            return _call_response("help", "{}", idx)
        if kwargs.get("phase") == "final_summary" or not kwargs.get("tools"):
            return _text_response("Summary complete.", idx)
        return _call_response("submit", submit_args, idx)

    client = _ScriptedClient(handler)
    agent = StudioAgent(
        task=_mock_task(),
        lab=lab,
        output_dir=tmp_path,
        emit=lambda kind, payload: None,
        update_scene=lambda name, args, res: None,
        client=client,
        session_mode="benchmark",
        enable_visual_reader=False,
    )
    agent.chat(BENCHMARK_USER_MESSAGE)
    result = json.loads((tmp_path / "result.json").read_text(encoding="utf-8"))
    assert result["status"] == "passed"
    assert result["passed"] is True
    assert result["termination_reason"] == "submitted"
    assert result["tool_requests"] == 200
    assert classify_result(result) == "passed"


def test_derive_outcome_category_priorities():
    assert derive_outcome_category("infra_error", "degenerate_loop_aborted") == "infra_error"
    assert derive_outcome_category("passed") == "passed"
    assert derive_outcome_category("invalid", "degenerate_loop_aborted") == "failed_degenerate_loop"
    assert derive_outcome_category("invalid", "model_request_limit_exhausted") == "failed_degenerate_loop"
    assert derive_outcome_category("invalid", "Model request round limit exhausted") == "failed_budget_exhausted"
    assert derive_outcome_category("invalid", "submitted", ["valid_submission"], "not finite") == "failed_uncomputable_model"
    assert derive_outcome_category("failed", "submitted", ["k_ref_correct"]) == "failed_physics_only"
    assert derive_outcome_category("failed", "submitted", ["measurement_diagnosis"]) == "failed_review_only"
    assert derive_outcome_category("failed", "submitted", ["k_ref_correct", "measurement_diagnosis"]) == "failed_both"
