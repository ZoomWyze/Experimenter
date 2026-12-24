#!/usr/bin/env python3
"""Export a procedurally built task bench into ``assets/<task>/layouts/<task>_scene_layout.usda``.

The live Studio scene builds the same geometry at runtime; the exported layer makes it
inspectable in any USD viewer and pins it in review. Textures are referenced from
``assets/<task>/textures/``: generate them inside the Isaac 6.0.1 container first
(``make task-textures``) -- Pillow elsewhere draws different glyph pixels. The export stops
rather than render a missing texture on the host.

    make task-layout TASK=circuit
    # or: PYTHONPATH=src uv run --no-project --with usd-core==26.8 --with numpy --with pillow \\
    #       python tools/assets/export_bench_layout.py circuit

The bench is found by convention: ``phybench.tasks.<task>.assets.<TaskName>Bench``, built with
``(stage, root_path, texture_dir=..., texture_resolver=...)``. Only the scaffold's placeholder or
a layout this tool exported is replaced without ``--force``; hand-composed layouts (titration
has its own exporter, ``export_titration_assets.py``) are left alone.
"""

from __future__ import annotations

import argparse
import importlib
import os
import tempfile
from pathlib import Path

# Same text as tools/tasks/scaffold_experiment.PLACEHOLDER_LAYOUT_MARKER.
PLACEHOLDER_LAYOUT_MARKER = "AI4S-Experimenter placeholder layout"
EXPORTER_KEY = "phybench_exporter"
EXPORTER_NAME = "export_bench_layout"


def class_stem(task: str) -> str:
    return "".join(part.title() for part in task.split("_"))


def find_bench(task: str):
    from phybench.tasks import BUILTIN_TASKS

    if task not in BUILTIN_TASKS.ids():
        raise SystemExit(f"unknown task {task!r}; available: {', '.join(BUILTIN_TASKS.ids())}")
    if task == 'titration':
        # Match the live scene's calibrated meniscus and upright LCD segments.
        return importlib.import_module('phybench.tasks.titration.readout_assets').TitrationReadoutBench
    module_name = f"phybench.tasks.{task}.assets"
    try:
        module = importlib.import_module(module_name)
    except ModuleNotFoundError as exc:
        if exc.name == module_name:
            reused = {'buffer_prep': 'BufferBench', 'ph_meter_fault': 'CalibrationBench'}
            if task in reused:
                return getattr(importlib.import_module(f'phybench.tasks.{task}.isaac_scene'), reused[task])
            raise SystemExit(
                f"{task} has no assets.py: it reuses another bench, or builds its own in isaac_scene.py,"
                " which this exporter cannot read"
            ) from exc
        raise
    name = {'ammeter_calibration_fault': 'AmmeterBench',
            'titration': 'TitrationBench'}.get(task, f"{class_stem(task)}Bench")
    bench_class = getattr(module, name, None)
    if bench_class is None:
        raise SystemExit(f"{module_name} has no {name} class")
    return bench_class


def replaceable(layout: Path) -> bool:
    """True for a missing layout, the scaffold's placeholder, or a layout this tool wrote."""

    if not layout.exists():
        return True
    text = layout.read_text(errors="replace")
    # Accept placeholders created before the project display-name change.
    return (PLACEHOLDER_LAYOUT_MARKER in text or "BenchTop placeholder layout" in text
            or f'{EXPORTER_KEY} = "{EXPORTER_NAME}"' in text)


def _files(directory: Path) -> set[Path]:
    return {p for p in directory.rglob('*') if p.is_file()} if directory.is_dir() else set()


def export(root: Path, task: str, *, force: bool = False) -> Path:
    from pxr import Sdf, Usd, UsdGeom

    bench_class = find_bench(task)
    asset_dir = root / "assets" / task
    texture_dir = asset_dir / "textures"
    layout = asset_dir / "layouts" / f"{task}_scene_layout.usda"
    if not force and not replaceable(layout):
        raise SystemExit(f"{layout} was not written by this exporter; pass --force (make task-layout FORCE=1) to replace it")
    layout.parent.mkdir(parents=True, exist_ok=True)
    had_texture_dir = texture_dir.is_dir()
    textures_before = _files(texture_dir)
    # Export next to the layout and swap it in only when the build succeeds.
    descriptor, temporary = tempfile.mkstemp(prefix=f'.{layout.stem}-', suffix='.usda', dir=layout.parent)
    os.close(descriptor)
    staging = Path(temporary)
    staging.unlink(missing_ok=True)
    try:
        stage = Usd.Stage.CreateNew(str(staging))
        UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)
        UsdGeom.SetStageMetersPerUnit(stage, 1.0)
        world = UsdGeom.Xform.Define(stage, "/World")
        stage.SetDefaultPrim(world.GetPrim())
        previous = None
        if layout.exists():
            # Large USD layers can keep the old file mapped on Windows and
            # prevent atomic replacement. Inspect a detached copy instead.
            previous_layer = Sdf.Layer.CreateAnonymous('previous-layout.usda')
            previous_layer.ImportFromString(layout.read_text(encoding='utf-8'))
            previous_layer.subLayerPaths = [str((layout.parent / p).resolve())
                                           if not Path(p).is_absolute() else p
                                           for p in previous_layer.subLayerPaths]
            previous = Usd.Stage.Open(previous_layer)
        root_path = f"/World/{class_stem(task)}"
        if previous:
            previous_world = previous.GetPrimAtPath('/World')
            candidates = [p for p in Usd.PrimRange(previous_world)
                          if p.GetChild('Bench') and p.GetChild('Looks')] if previous_world else []
            if len(candidates) > 1:
                raise ValueError('multiple apparatus roots; refusing to change semantic paths')
            if candidates:
                root_path = str(candidates[0].GetPath())
        old_root = previous.GetPrimAtPath(root_path) if previous else None
        if previous and previous.GetPrimAtPath('/World'):
            # Apparatus and review siblings may be defined in a crate sublayer.
            # Copy the composed scene before replacing only the apparatus root.
            composed = previous.Flatten()
            Sdf.CopySpec(composed, '/World', stage.GetRootLayer(), '/World')
            stage.RemovePrim(root_path)
        stage.DefinePrim(root_path, old_root.GetTypeName() if old_root else 'Xform')
        bench_class(stage, root_path, texture_dir=texture_dir, texture_resolver=lambda path: f"../textures/{path.name}").build()
        rendered_here = sorted(_files(texture_dir) - textures_before)
        if rendered_here:
            for path in rendered_here:
                path.unlink()
            if not had_texture_dir and not any(texture_dir.iterdir()):
                texture_dir.rmdir()
            names = ", ".join(path.name for path in rendered_here)
            raise SystemExit(f"textures missing ({names}); render them first with make task-textures TASK={task}")
        layer = stage.GetRootLayer()
        metadata = dict(previous.GetRootLayer().customLayerData) if previous else {}
        metadata[EXPORTER_KEY] = EXPORTER_NAME
        layer.customLayerData = metadata
        for prim in stage.Traverse():
            for attr in prim.GetAttributes():
                value = attr.Get()
                if isinstance(value, Sdf.AssetPath) and value.path.lower().endswith(('.png', '.jpg', '.exr')):
                    if Path(value.path).is_absolute():
                        value = Sdf.AssetPath(Path(os.path.relpath(value.path, layout.parent)).as_posix())
                        attr.Set(value)
                    resolved = Path(Sdf.ComputeAssetPathRelativeToLayer(layer, value.path))
                    if not resolved.is_file():
                        raise FileNotFoundError(f'missing texture on {attr.GetPath()}: {value.path}')
        layer.Save()
        staging.replace(layout)
    finally:
        staging.unlink(missing_ok=True)
    return layout


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("task")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--force", action="store_true", help="replace a layout this tool did not write")
    args = parser.parse_args()
    print(export(args.root.resolve(), args.task, force=args.force))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
