"""The hidden level must never reach the model.

For every Studio task and every level it offers, the scripted reference runs
on the visual lab with one seed.  Each tool result is turned into exactly what
StudioAgent sends to the model, and must carry no level, no run folder and no
absolute path.  The prompt and the tool schemas are shared by all levels by
construction (one StudioTask per task), and the task prompts and tool schemas
must not mention the levels; the help text must be the same at every level.
Images, error branches and whether a level changes the public set-up are not
covered here (docs/experiment-spec.md, section 2).
"""

import inspect
import functools
import json
import os
import re
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch


from phybench.robot_free.plugins import get_robot_free_plugin  # noqa: E402
from phybench.studio.agent import model_visible  # noqa: E402
from phybench.studio.catalog import TASKS  # noqa: E402
with patch.dict(os.environ, {"PHYBENCH_STUDIO_ACCESS_TOKEN": "test-token-" + "x" * 32}):
    from phybench.studio.server import run_dir_name  # noqa: E402
from tests.unit.task_status import IN_PROGRESS  # noqa: E402


LEVEL_KEYS = {"difficulty", "benchmark_difficulty", "level"}
# "_" counts as a word character, so the level is matched by hand: scene_l2.png must fail.
LEVEL_TEXT = re.compile(r"(?i)(?<![a-z0-9])l[1-4](?![0-9])|difficulty|\btier\b|难度|等级")


def _keys(value):
    if isinstance(value, dict):
        for key, item in value.items():
            yield key
            yield from _keys(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from _keys(item)


def _strings(value):
    if isinstance(value, dict):
        for item in value.values():
            yield from _strings(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from _strings(item)
    elif isinstance(value, str):
        yield value


def _model_inputs(task_id: str, level: str, run_dir: Path) -> list[dict]:
    """Run the reference and return each visual tool result as the model reads it."""

    plugin = get_robot_free_plugin(task_id)
    lab = plugin.create_visual_lab(seed=3, output_dir=run_dir, difficulty=level)
    seen: list[dict] = []

    def wrap(name, method):
        @functools.wraps(method)
        def call(*args, **kwargs):
            result = method(*args, **kwargs)
            bound = inspect.signature(method).bind(*args, **kwargs)
            bound.apply_defaults()
            request = getattr(lab, "capture_request", None)
            spec = request(name, dict(bound.arguments), result) if request else None
            if isinstance(spec, dict) and result.get("success"):
                # What Isaac adds in Studio: a frame stored in the run folder.
                frame = f"1700000000000-{spec.get('view', 'overview')}.png"
                result.setdefault("observation", {})["image_path"] = str(run_dir / "frames" / frame)
            seen.append(json.loads(json.dumps(model_visible(result, run_dir), default=str)))
            return result

        call.__self__ = lab
        return call

    for tool in TASKS[task_id].tools:
        method = getattr(lab, tool["name"], None)
        if callable(method):
            setattr(lab, tool["name"], wrap(tool["name"], method))
    plugin.reference_solve(lab)
    return seen


def _ready():
    only = [item for item in os.environ.get("PHYBENCH_CONFORMANCE_TASKS", "").split(",") if item]
    if only:
        unknown = set(only) - set(TASKS)
        if unknown:
            raise ValueError(f"Unknown conformance tasks: {sorted(unknown)}")
        return [(task_id, TASKS[task_id]) for task_id in sorted(set(only))]
    return [(task_id, task) for task_id, task in TASKS.items() if task_id not in IN_PROGRESS]


class LevelBlindTests(unittest.TestCase):
    def test_prompt_and_tools_do_not_name_the_levels(self):
        for task_id, task in _ready():
            with self.subTest(task=task_id):
                text = task.task_prompt + json.dumps(task.tools, ensure_ascii=False)
                self.assertIsNone(LEVEL_TEXT.search(text), LEVEL_TEXT.search(text))

    def test_run_folder_name_has_no_level(self):
        name = run_dir_name("gravity", "gpt-5.6-sol", "abcdef123456")
        self.assertNotRegex(name, r"(?i)-l[1-4]-")

    def test_model_visible_paths_are_relative_to_the_run_folder(self):
        run_dir = Path("/workspace/phybench/runs/studio/20261009-120000-gravity-l3-gpt-abcdef")
        result = {
            "observation": {"image_path": f"{run_dir}/frames/1-measurement.png"},
            "message": f"Isaac image capture failed: missing {run_dir}/frames/2.png",
        }
        visible = model_visible(result, run_dir)
        self.assertEqual(visible["observation"]["image_path"], "frames/1-measurement.png")
        self.assertEqual(visible["message"], "Isaac image capture failed: missing frames/2.png")

    def test_model_visible_rewrites_the_run_folder_itself(self):
        run_dir = Path("/runs/studio/20261009-120000-gravity-gpt-abcdef")
        result = {"message": f"saved under {run_dir}", "note": f"path={run_dir}/a.png", "root": f"{run_dir}/"}
        visible = model_visible(result, run_dir)
        self.assertEqual(visible, {"message": "saved under .", "note": "path=a.png", "root": "."})
        self.assertEqual(model_visible(f"done: {run_dir}.", run_dir), "done: ..")

    def test_model_visible_is_fast_on_long_strings(self):
        run_dir = Path("/runs/studio/20261009-120000-gravity-gpt-abcdef")
        text = "x" * 200_000 + run_dir.name
        started = time.monotonic()
        model_visible(text, run_dir)
        self.assertLess(time.monotonic() - started, 0.5)

    def test_model_visible_strips_windows_and_mixed_separators(self):
        run_dir = Path('/runs/studio/session-gravity')
        for root in ('C:\\runs\\studio\\session-gravity', 'C:/runs/studio/session-gravity'):
            self.assertEqual(model_visible(root + '\\frames\\1.png', run_dir), 'frames/1.png')

    def test_help_is_the_same_at_every_level(self):
        for task_id, task in _ready():
            levels = [row["id"] for row in task.difficulties]
            if len(levels) < 2:
                continue
            with self.subTest(task=task_id), tempfile.TemporaryDirectory() as directory:
                plugin = get_robot_free_plugin(task_id)
                texts = set()
                for level in levels:
                    run_dir = Path(directory) / level
                    lab = plugin.create_visual_lab(seed=3, output_dir=run_dir, difficulty=level)
                    texts.add(json.dumps(lab.help(), sort_keys=True, default=str))
                self.assertEqual(len(texts), 1)

    def test_tool_results_carry_no_level_at_any_level(self):
        for task_id, task in _ready():
            for level in [row["id"] for row in task.difficulties] or [None]:
                with self.subTest(task=task_id, level=level), tempfile.TemporaryDirectory() as directory:
                    run_dir = Path(directory) / run_dir_name(task_id, "fake-model", "abcdef")
                    inputs = _model_inputs(task_id, level, run_dir)
                    self.assertTrue(inputs)
                    for result in inputs:
                        self.assertFalse(LEVEL_KEYS & set(_keys(result)), result)
                        for text in _strings(result):
                            self.assertIsNone(LEVEL_TEXT.search(text), text)
                            self.assertNotIn(run_dir.name, text)
                            self.assertFalse(text.startswith("/"), text)


if __name__ == "__main__":
    unittest.main()
