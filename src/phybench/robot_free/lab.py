"""Shared audit and artifact helpers for robot-free experiment APIs."""

from __future__ import annotations

import html
import re
from pathlib import Path
from typing import Any

from phybench.agent.protocol import ToolCall, ToolResult
from phybench.robot_free.user_arithmetic import UserArithmetic


SAFE_TAG = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")


class RobotFreeLab:
    """Base class for tools that directly manipulate an apparatus state.

    Robot-free means that an intervention changes the experimental apparatus
    directly. There is no hidden pick/place policy and no Franka articulation.
    Every requested intervention and public observation is still recorded.
    """

    task_id = "unknown"

    def __init__(self, *, seed: int, output_dir: str | Path):
        self.seed = int(seed)
        self.output_dir = Path(output_dir)
        self.frame_dir = self.output_dir / "frames"
        self.frame_dir.mkdir(parents=True, exist_ok=True)
        self._sequence = 0
        self._transcript: list[dict[str, Any]] = []
        self._hypotheses: list[dict[str, Any]] = []
        self._submitted_answer: dict[str, Any] | None = None

    def _call(self, name: str, arguments: dict[str, Any]) -> None:
        self._sequence += 1
        self._transcript.append(
            {
                "sequence": self._sequence,
                "type": "tool_call",
                **ToolCall(name, arguments).to_dict(),
            }
        )

    def _result(self, name: str, result: ToolResult) -> dict[str, Any]:
        self._sequence += 1
        public = result.to_dict()
        from phybench.core.discovery_contract import enabled, help_observation
        if name == 'help' and public.get('success') and enabled(self.task_id):
            public['observation'] = help_observation(self, public.get('observation', {}))
        if name == 'help' and public.get('success'):
            from phybench.core.public_diagnosis import ALTERNATIVES, project, PUBLIC_HELP
            public['observation']=project(self.task_id,public.get('observation',{}))
            if self.task_id in ALTERNATIVES:
                public['observation']['diagnosis_format']=PUBLIC_HELP
            from phybench.core.public_neutrality import neutral
            public['observation']=neutral(public.get('observation',{}))
            from phybench.tasks import get_task
            from phybench.core.observation_review import PUBLIC_CONTRACT
            meta = get_task(self.task_id).metadata
            if meta.get('evaluation_protocol') == 'scientific-result-only-v1':
                public['observation']['observation_review_requirement']=PUBLIC_CONTRACT
            if meta.get('user_arithmetic_protocol') == 'bounded-user-arithmetic-v1':
                from phybench.robot_free.user_arithmetic import HELP as ARITHMETIC_HELP
                obs = public['observation']
                if isinstance(obs.get('tools'), list) and 'calculate' not in obs['tools']:
                    obs['tools'] = [*obs['tools'], 'calculate']
                obs.setdefault('calculation_help', ARITHMETIC_HELP)
        self._transcript.append(
            {
                "sequence": self._sequence,
                "type": "tool_result",
                "name": name,
                **public,
            }
        )
        return public

    def calculate(self, program):
        return UserArithmetic.calculate(self, program)

    def public_setup(self) -> dict[str, Any]:
        """What the agent can know before it measures: goals, labels, ranges, first readings.

        It depends on the seed only and must be identical at every hidden level
        (docs/experiment-spec.md, section 2).
        """

        raise NotImplementedError(f"{type(self).__name__} must define public_setup()")

    def state_hypothesis(self, statement: str, prediction: str = "") -> dict[str, Any]:
        arguments = {"statement": str(statement).strip(), "prediction": str(prediction).strip()}
        self._call("state_hypothesis", arguments)
        if not arguments["statement"]:
            return self._result(
                "state_hypothesis", ToolResult(False, "hypothesis statement must not be empty")
            )
        row = {"revision": len(self._hypotheses) + 1, **arguments}
        self._hypotheses.append(row)
        return self._result(
            "state_hypothesis", ToolResult(True, "hypothesis recorded", row)
        )

    def capture_request(
        self,
        name: str,
        arguments: dict[str, Any],
        result: dict[str, Any],
    ) -> dict[str, str] | None:
        """Return an optional Isaac capture request for one successful tool call.

        Task plugins own the mapping from scientific observation functions to
        renderer views.  The Studio server deliberately has no task-specific
        function names or camera knowledge.
        """

        return None

    def on_capture_succeeded(
        self,
        name: str,
        arguments: dict[str, Any],
        observation: dict[str, Any],
    ) -> None:
        """Allow a task to record evaluator-only evidence after a real capture."""

        return None

    def _write_svg(self, tag: str, body: str, *, width: int = 960, height: int = 540) -> str:
        if not SAFE_TAG.fullmatch(tag):
            raise ValueError("observation tag must be a safe filename")
        path = self.frame_dir / f"{tag}.svg"
        svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}">'
            '<rect width="100%" height="100%" fill="#09111f"/>'
            f"{body}</svg>"
        )
        path.write_text(svg)
        return str(path)

    @staticmethod
    def svg_text(x: float, y: float, value: Any, *, size: int = 18, color: str = "#dce8ff") -> str:
        return (
            f'<text x="{x:.1f}" y="{y:.1f}" fill="{color}" font-size="{size}" '
            f'font-family="ui-monospace,monospace">{html.escape(str(value))}</text>'
        )

    @staticmethod
    def svg_polyline(points, *, color: str, width: float = 2.0, opacity: float = 1.0) -> str:
        encoded = " ".join(f"{float(x):.2f},{float(y):.2f}" for x, y in points)
        return (
            f'<polyline points="{encoded}" fill="none" stroke="{color}" '
            f'stroke-width="{width:.1f}" opacity="{opacity:.3f}"/>'
        )

    @property
    def transcript(self) -> list[dict[str, Any]]:
        return [dict(row) for row in self._transcript]

    @property
    def hypotheses(self) -> list[dict[str, Any]]:
        return [dict(row) for row in self._hypotheses]

    @property
    def submitted_answer(self) -> dict[str, Any] | None:
        return None if self._submitted_answer is None else dict(self._submitted_answer)

    def export_episode(self) -> dict[str, Any]:
        return {
            "task": self.task_id,
            "seed": self.seed,
            "hypotheses": self.hypotheses,
            "transcript": self.transcript,
            "candidate_answer": self.submitted_answer,
        }
