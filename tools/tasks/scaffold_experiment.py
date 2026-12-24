#!/usr/bin/env python3
"""Create the skeleton for a new AI4S-Experimenter experiment, with both tracks wired up.

The templates in ``task_template/`` follow docs/experiment-spec.md and are filled in with
``string.Template``. Without ``--bench`` the task gets its own bench: ``assets.py``, an Isaac
scene and a placeholder layout. With ``--bench <task>`` it reuses that task's bench, as
buffer_prep and ph_meter_fault reuse the titration bench.
"""

from __future__ import annotations

import argparse
import ast
import importlib.util
from pathlib import Path
from string import Template

from phybench.core.task import validate_task_id


TEMPLATES = Path(__file__).with_name("task_template")
TASK_DIR = "src/phybench/tasks/$task"
# Marks a layout that still has to be exported; the shared tests reject it in a finished task.
PLACEHOLDER_LAYOUT_MARKER = "AI4S-Experimenter placeholder layout"

# Output path -> template file.
FILES = {
    TASK_DIR + "/__init__.py": "__init__.py.tmpl",
    TASK_DIR + "/spec.py": "spec.py.tmpl",
    TASK_DIR + "/model.py": "model.py.tmpl",
    TASK_DIR + "/robot_free.py": "robot_free.py.tmpl",
    TASK_DIR + "/evaluator.py": "evaluator.py.tmpl",
    TASK_DIR + "/contract.py": "contract.py.tmpl",
    TASK_DIR + "/studio.py": "studio.py.tmpl",
    TASK_DIR + "/README.md": "README.md.tmpl",
    TASK_DIR + "/configs/README.md": "configs_README.md.tmpl",
    TASK_DIR + "/starters/cli/starter/solution.py": "cli_solution.py.tmpl",
    TASK_DIR + "/starters/visual/starter.py": "visual_starter.py.tmpl",
    "tests/unit/test_$task.py": "test.py.tmpl",
}
NEW_BENCH_FILES = {
    TASK_DIR + "/assets.py": "assets.py.tmpl",
    TASK_DIR + "/isaac_scene.py": "isaac_scene.py.tmpl",
    "assets/$task/README.md": "assets_README.md.tmpl",
    "assets/$task/layouts/${task}_scene_layout.usda": "layout_placeholder.usda.tmpl",
}
REUSED_BENCH_FILES = {
    TASK_DIR + "/isaac_scene.py": "isaac_scene_reuse.py.tmpl",
}


def bench_values(bench: str) -> dict[str, str]:
    """Paths and the Isaac scene class of an existing task whose bench a new task reuses."""

    from phybench.tasks import get_task

    task = get_task(bench)
    module = f"phybench.tasks.{task.id}.isaac_scene"
    spec = importlib.util.find_spec(module)
    if spec is None or not spec.origin:
        raise ValueError(f"task {task.id!r} has no isaac_scene.py to reuse")
    tree = ast.parse(Path(spec.origin).read_text(encoding="utf-8"))
    for node in tree.body:
        if not isinstance(node, ast.ClassDef):
            continue
        for statement in node.body:
            if (
                isinstance(statement, ast.Assign)
                and any(isinstance(target, ast.Name) and target.id == "task_id" for target in statement.targets)
                and isinstance(statement.value, ast.Constant)
                and statement.value.value == task.id
            ):
                bases = {base.id for base in node.bases if isinstance(base, ast.Name)}
                titration = "TitrationIsaacScene" in bases | {node.name}
                return {
                    "bench": task.id,
                    "bench_scene": node.name,
                    "stage_path": task.stage_path,
                    "assets_dir": task.assets_dir,
                    # Only the titration scene takes a swappable bench_class with new reagent labels.
                    "reuse_note": (
                        " To relabel the reagents, set bench_class to a relabelled_bench(...);\n"
                        "see phybench.tasks.ph_meter_fault.isaac_scene."
                    ) if titration else "",
                }
    raise ValueError(f"{module} has no scene class with task_id = {task.id!r}")


def scaffold(root: Path, task: str, title: str, *, bench: str | None = None) -> list[Path]:
    task = validate_task_id(task)
    title = title.strip()
    if not title:
        raise ValueError("title must not be empty")
    values = {"task": task, "title": title, "class_name": "".join(part.title() for part in task.split("_"))}
    if bench:
        values.update(bench_values(bench))
        files = {**FILES, **REUSED_BENCH_FILES}
    else:
        values.update(stage_path=f"assets/{task}/layouts/{task}_scene_layout.usda", assets_dir=f"assets/{task}")
        files = {**FILES, **NEW_BENCH_FILES}
    rendered = {
        Template(path).substitute(values): Template((TEMPLATES / template).read_text(encoding="utf-8")).substitute(values)
        for path, template in files.items()
    }
    conflicts = [root / path for path in rendered if (root / path).exists()]
    if conflicts:
        joined = "\n".join(f"- {path}" for path in conflicts)
        raise FileExistsError(f"refusing to overwrite existing task files:\n{joined}")
    created = []
    for relative, content in rendered.items():
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        created.append(path)
    return created


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("task")
    parser.add_argument("--title", required=True)
    parser.add_argument("--bench", default=None, help="reuse this existing task's bench instead of building a new one")
    parser.add_argument("--root", type=Path, default=Path.cwd())
    args = parser.parse_args()
    try:
        task = validate_task_id(args.task)
        created = scaffold(args.root.resolve(), task, args.title, bench=args.bench or None)
    except (KeyError, ValueError, FileExistsError) as exc:
        # KeyError quotes its message; show it plainly.
        raise SystemExit(exc.args[0] if isinstance(exc, KeyError) and exc.args else str(exc)) from exc
    print(f"created {len(created)} files for {task}")
    for path in created:
        print(path.relative_to(args.root.resolve()))
    print(
        f"next: add {task!r} to IN_PROGRESS in tests/unit/task_status.py, then follow "
        "docs/adding-an-experiment.md: task card, numeric track, visual track, finish"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
