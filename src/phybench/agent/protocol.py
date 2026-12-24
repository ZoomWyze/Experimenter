"""Small, serializable protocol shared by benchmark agents and environments."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(frozen=True)
class ToolCall:
    """One agent-requested environment operation."""

    name: str
    arguments: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ToolResult:
    """Observable result returned by a benchmark tool.

    ``debug`` is written only to the privileged environment trace and must not
    be exposed to a benchmark agent.
    """

    success: bool
    message: str
    observation: dict[str, Any] = field(default_factory=dict)
    debug: dict[str, Any] = field(default_factory=dict)

    def to_dict(self, *, include_debug: bool = False) -> dict[str, Any]:
        data = {
            "success": self.success,
            "message": self.message,
            "observation": self.observation,
        }
        if include_debug:
            data["debug"] = self.debug
        return data
