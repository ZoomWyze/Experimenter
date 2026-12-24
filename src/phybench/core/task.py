"""Declarative task and track contracts for extensible benchmark tasks."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any, Mapping


TASK_ID_PATTERN = re.compile(r"^[a-z][a-z0-9_]*$")


def validate_task_id(value: str) -> str:
    """Return a normalized task id or raise a useful validation error."""

    task_id = str(value).strip().lower().replace("-", "_")
    if not TASK_ID_PATTERN.fullmatch(task_id):
        raise ValueError(
            "task id must start with a letter and contain only lowercase letters, "
            f"digits, and underscores: {value!r}"
        )
    return task_id


def _relative_path(value: str, *, field_name: str) -> str:
    path = PurePosixPath(value)
    if path.is_absolute() or ".." in path.parts:
        raise ValueError(f"{field_name} must be a repository-relative path: {value!r}")
    return path.as_posix()


@dataclass(frozen=True)
class TrackSpec:
    """One execution track belonging to a benchmark task."""

    id: str
    title: str
    runner: str
    description: str
    rendered: bool
    candidate_template: str | None = None
    required_artifacts: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "id", validate_task_id(self.id))
        object.__setattr__(self, "runner", _relative_path(self.runner, field_name="runner"))
        if self.candidate_template is not None:
            object.__setattr__(
                self,
                "candidate_template",
                _relative_path(self.candidate_template, field_name="candidate_template"),
            )

    def repository_paths(self) -> tuple[str, ...]:
        paths = [self.runner]
        if self.candidate_template:
            paths.append(self.candidate_template)
        return tuple(paths)


@dataclass(frozen=True)
class TaskSpec:
    """The discoverable contract for one scientific benchmark task."""

    id: str
    title: str
    summary: str
    stage_path: str
    assets_dir: str
    benchmark_dir: str
    config_dir: str
    evaluator: str
    tracks: tuple[TrackSpec, ...]
    metadata: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "id", validate_task_id(self.id))
        for name in ("stage_path", "assets_dir", "benchmark_dir", "config_dir"):
            object.__setattr__(self, name, _relative_path(getattr(self, name), field_name=name))
        track_ids = [track.id for track in self.tracks]
        if not track_ids:
            raise ValueError(f"task {self.id!r} must define at least one track")
        if len(track_ids) != len(set(track_ids)):
            raise ValueError(f"task {self.id!r} has duplicate track ids")
        if ":" not in self.evaluator:
            raise ValueError("evaluator must use 'module.path:callable' syntax")

    def track(self, track_id: str) -> TrackSpec:
        normalized = validate_task_id(track_id)
        for track in self.tracks:
            if track.id == normalized:
                return track
        available = ", ".join(track.id for track in self.tracks)
        raise KeyError(f"unknown track {track_id!r} for {self.id}; available: {available}")

    @property
    def package_dir(self) -> str:
        return f"src/phybench/tasks/{self.id}"

    def repository_paths(self) -> tuple[str, ...]:
        paths = [
            self.package_dir,
            self.stage_path,
            self.assets_dir,
            self.benchmark_dir,
            self.config_dir,
        ]
        for track in self.tracks:
            paths.extend(track.repository_paths())
        return tuple(dict.fromkeys(paths))

    def validate_layout(self, root: Path) -> list[str]:
        """Return repository-relative paths required by the task but currently missing."""

        root = Path(root)
        return [path for path in self.repository_paths() if not (root / path).exists()]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
