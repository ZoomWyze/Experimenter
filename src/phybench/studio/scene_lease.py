"""Scene ownership checks independent of Isaac imports."""

from __future__ import annotations

import time


class SceneLease:
    def __init__(self, timeout: float = 600, clock=time.monotonic):
        self.timeout = timeout
        self.clock = clock
        self.owner = ""
        self.expires = 0.0

    def authorize(self, command: dict, state: dict) -> None:
        if self.owner and self.clock() >= self.expires:
            self.owner = ""
        session = str(command.get("session_id") or "")
        if not session:
            raise ValueError("scene command requires session_id")
        kind = command.get("type")
        if kind not in {"switch_task", "tool", "release_scene"}:
            raise ValueError("unknown scene command type")
        if self.owner and self.owner != session:
            raise RuntimeError("scene is owned by another episode")
        if kind != "switch_task" and (
            session != state.get("session_id") or command.get("task") != state.get("active_task")
        ):
            raise RuntimeError("stale scene session or task")
        if self.owner and command.get("task") != state.get("active_task"):
            raise RuntimeError("episode cannot change its task")

    def commit(self, command: dict) -> None:
        if command["type"] == "release_scene":
            self.owner = ""
        elif command["type"] == "switch_task" and command.get("claim_scene"):
            self.owner = command["session_id"]
        if self.owner:
            self.expires = self.clock() + self.timeout
