#!/usr/bin/env python3
"""Render a task's procedural textures into ``assets/<task>/textures``.

Run it inside the Isaac Sim 6.0.1 image so the PNGs match what the live runtime renders:

    make task-textures TASK=circuit

Generate into an empty temporary directory, then publish generated files without deleting
other textures. Dynamic readouts, imported maps and older layouts may still reference them.
A manifest records this run's generated files; pruning is a separate explicit operation.
Tasks may provide ``prepare_layout_textures(directory)`` to generate initial public displays.
This generates image assets, not RTX scene renders.
"""

from __future__ import annotations

import argparse
import importlib
import inspect
import json
import os
import shutil
import tempfile
from pathlib import Path


def render_textures(module, target: Path) -> dict[str, Path]:
    """Refresh generated images while preserving every unowned existing file."""
    target = Path(target).resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.textures-new-', dir=target.parent) as folder:
        staging = Path(folder)
        paths = module.ensure_textures(staging)
        prepare = getattr(module, 'prepare_layout_textures', None)
        if prepare is not None:
            prepare(staging)
        relative_paths = {}
        for name, path in paths.items():
            relative_paths[name] = Path(path).resolve().relative_to(staging.resolve())
            if not Path(path).is_file():
                raise FileNotFoundError(path)
        generated = sorted(path for path in staging.rglob('*') if path.is_file())
        target.mkdir(parents=True, exist_ok=True)
        for source in generated:
            destination = target / source.relative_to(staging)
            destination.parent.mkdir(parents=True, exist_ok=True)
            # Atomic per file; never leave a truncated map behind on interruption.
            with tempfile.NamedTemporaryFile(dir=destination.parent, delete=False) as output:
                temporary = Path(output.name)
            try:
                shutil.copyfile(source, temporary)
                os.replace(temporary, destination)
            finally:
                temporary.unlink(missing_ok=True)
        manifest = {'generator': module.__name__, 'files': [p.relative_to(staging).as_posix() for p in generated],
                    'preserves_other_files': True}
        (target / '.generated-textures.json').write_text(json.dumps(manifest, indent=2)+'\n', encoding='utf-8')
        return {name: target / relative for name, relative in relative_paths.items()}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("task")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    args = parser.parse_args()
    from phybench.tasks import BUILTIN_TASKS

    if args.task not in BUILTIN_TASKS.ids():
        raise SystemExit(f"unknown task {args.task!r}; available: {', '.join(BUILTIN_TASKS.ids())}")
    module_name = f"phybench.tasks.{args.task}.textures"
    try:
        module = importlib.import_module(module_name)
    except ModuleNotFoundError as exc:
        if exc.name in {f"phybench.tasks.{args.task}", module_name}:
            raise SystemExit(f"{args.task} has no textures.py") from exc
        raise
    extra = [
        parameter.name
        for parameter in list(inspect.signature(module.ensure_textures).parameters.values())[1:]
        if parameter.default is inspect.Parameter.empty
    ]
    if extra:
        raise SystemExit(f"{module_name}.ensure_textures also needs {', '.join(extra)}; render it with the task's own exporter")
    target = args.root / "assets" / args.task / "textures"
    paths = render_textures(module, target)
    for name, path in sorted(paths.items()):
        print(f"{name}: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
