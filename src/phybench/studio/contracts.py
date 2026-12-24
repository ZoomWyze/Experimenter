"""Lightweight contracts shared by task-owned Agent Studio plugins."""

from __future__ import annotations

import copy
from dataclasses import dataclass
from typing import Any

from phybench.core.task import validate_task_id


DECISION_FIELD = "decision_summary"


def function_schema(
    name: str,
    description: str,
    properties: dict[str, Any] | None = None,
    required: tuple[str, ...] = (),
) -> dict[str, Any]:
    """Build a Responses API function schema with an audit note.

    Optional arguments retain their Python defaults; this is not API strict mode."""

    parameters = {
        "type": "object",
        "properties": copy.deepcopy(properties or {}),
        "required": list(required),
        "additionalProperties": False,
    }
    parameters["properties"][DECISION_FIELD] = {
        "type": "string",
        "minLength": 1,
        "maxLength": 600,
        "description": (
            "A concise public lab-notebook note: evidence used, immediate purpose, "
            "and expected information. Do not reveal private chain-of-thought."
        ),
    }
    parameters["required"].append(DECISION_FIELD)
    return {
        "type": "function",
        "name": name,
        "description": description,
        "parameters": parameters,
    }


HELP = function_schema(
    "help",
    "Return the public task, controls, ranges, units, and tool contract.",
)
HYPOTHESIS = function_schema(
    "state_hypothesis",
    "Record or revise a falsifiable physical hypothesis using acquired evidence.",
    {
        "statement": {"type": "string"},
        "prediction": {"type": "string"},
    },
    ("statement",),
)


@dataclass(frozen=True)
class StudioTask:
    """Model-facing contract owned by one scientific task plugin."""

    task_id: str
    title: str
    subtitle: str
    task_prompt: str
    tools: tuple[dict[str, Any], ...]
    difficulties: tuple[dict[str, str], ...] = ()
    default_difficulty: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "task_id", validate_task_id(self.task_id))
        names = [str(tool.get("name") or "") for tool in self.tools]
        if not names or any(not name for name in names):
            raise ValueError(f"Studio task {self.task_id!r} must define named tools")
        if len(names) != len(set(names)):
            raise ValueError(f"Studio task {self.task_id!r} has duplicate tool names")

    def normalize_difficulty(self, value: Any = None) -> str | None:
        """Validate UI-only orchestration metadata without exposing it to the model."""

        if not self.difficulties:
            if value not in (None, ""):
                raise ValueError(f"task {self.task_id} does not define difficulties")
            return None
        selected = str(value or self.default_difficulty or "").strip().upper()
        allowed = {row["id"] for row in self.difficulties}
        if selected not in allowed:
            raise ValueError(
                f"unknown difficulty for {self.task_id}: {selected or '<empty>'}"
            )
        return selected

    def public(self) -> dict[str, Any]:
        return {
            "id": self.task_id,
            "title": self.title,
            "subtitle": self.subtitle,
            "task_prompt": self.task_prompt,
            "difficulties": [copy.deepcopy(row) for row in self.difficulties],
            "default_difficulty": self.default_difficulty,
            "tools": [
                {"name": row["name"], "description": row["description"]}
                for row in self.tools
            ],
        }
