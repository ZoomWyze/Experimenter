"""Six BenchTop shared laboratories covering all 50 formal tasks."""

from __future__ import annotations

from pathlib import Path

from phybench_v2.labs.base import SharedLabEpisode, SharedLabStation
from phybench_v2.labs.chemistry import ChemistryLab
from phybench_v2.labs.electrical import ElectricalLab
from phybench_v2.labs.fluid import FluidLab
from phybench_v2.labs.instruments import (
    DCBenchSupply,
    FiniteSlotCounter,
    MaterialPoolTool,
    MeterDisplay,
    SpectralDetector,
)
from phybench_v2.labs.mechanics import MechanicsLab
from phybench_v2.labs.optics import OpticsLab
from phybench_v2.labs.shared_scene import (
    SHARED_LAB_SCENES,
    SharedLabSceneLayout,
    StationPlacement,
    build_lab_scene_manifest,
    get_shared_scene,
)
from phybench_v2.labs.thermal import ThermalLab
from phybench_v2.registry import SHARED_LAB_TASKS, lab_id_for_task

LAB_CLASSES: dict[str, type[SharedLabStation]] = {
    ElectricalLab.lab_id: ElectricalLab,
    OpticsLab.lab_id: OpticsLab,
    ThermalLab.lab_id: ThermalLab,
    ChemistryLab.lab_id: ChemistryLab,
    FluidLab.lab_id: FluidLab,
    MechanicsLab.lab_id: MechanicsLab,
}


def get_shared_lab(lab_id: str) -> type[SharedLabStation]:
    return LAB_CLASSES[lab_id]


def get_lab_for_task(task_id: str) -> type[SharedLabStation]:
    return LAB_CLASSES[lab_id_for_task(task_id)]


def list_all_lab_tasks() -> tuple[str, ...]:
    return tuple(tid for tasks in SHARED_LAB_TASKS.values() for tid in tasks)


def open_task_lab(
    task_id: str,
    *,
    seed: int = 0,
    difficulty: str = "L1",
    episode_id: str | None = None,
    output_dir: Path | str | None = None,
    visual_only: bool = False,
    prefer_native: bool = True,
    profile: str = "p0",
    enforce_sc_block: bool | None = None,
) -> SharedLabEpisode:
    lab_cls = get_lab_for_task(task_id)
    return lab_cls.open_task(
        task_id,
        seed=seed,
        difficulty=difficulty,
        episode_id=episode_id,
        output_dir=output_dir,
        visual_only=visual_only,
        prefer_native=prefer_native,
        profile=profile,
        enforce_sc_block=enforce_sc_block,
    )


def open_prototype(task_id, **kwargs):
    """Development controls only. Retired SC8 prototypes always use the current V2 models."""
    return open_task_lab(task_id, profile="prototype", **kwargs)


__all__ = [
    "ChemistryLab",
    "DCBenchSupply",
    "ElectricalLab",
    "FiniteSlotCounter",
    "FluidLab",
    "LAB_CLASSES",
    "MaterialPoolTool",
    "MechanicsLab",
    "MeterDisplay",
    "OpticsLab",
    "SHARED_LAB_SCENES",
    "SharedLabEpisode",
    "SharedLabSceneLayout",
    "SharedLabStation",
    "SpectralDetector",
    "StationPlacement",
    "ThermalLab",
    "build_lab_scene_manifest",
    "get_lab_for_task",
    "get_shared_lab",
    "get_shared_scene",
    "list_all_lab_tasks",
    "open_task_lab",
]
