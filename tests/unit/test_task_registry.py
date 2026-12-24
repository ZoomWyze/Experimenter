import tempfile
import unittest
from pathlib import Path

from phybench.core.registry import TaskRegistry
from phybench.core.task import TaskSpec, TrackSpec, validate_task_id
from phybench.tasks import get_task


class TaskRegistryTests(unittest.TestCase):
    def test_titration_task_is_discoverable_and_task_first(self):
        task = get_task("titration")
        self.assertEqual(task.package_dir, "src/phybench/tasks/titration")
        self.assertEqual(task.stage_path, "assets/titration/layouts/titration_scene_layout.usda")
        self.assertEqual(task.benchmark_dir, task.package_dir)
        self.assertEqual(task.config_dir, f"{task.package_dir}/configs")
        self.assertFalse(task.track("cli").rendered)
        self.assertTrue(task.track("visual").rendered)

    def test_layout_validation_reports_only_missing_paths(self):
        task = TaskSpec(
            id="pendulum",
            title="Pendulum",
            summary="Estimate g.",
            stage_path="assets/pendulum/layouts/scene.usda",
            assets_dir="assets/pendulum",
            benchmark_dir="src/phybench/tasks/pendulum",
            config_dir="src/phybench/tasks/pendulum/configs",
            evaluator="phybench.tasks.pendulum.evaluator:evaluate",
            tracks=(
                TrackSpec(
                    id="cli",
                    title="CLI",
                    runner="src/phybench/robot_free/runner.py",
                    description="Headless.",
                    rendered=False,
                ),
            ),
        )
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "assets/pendulum/layouts").mkdir(parents=True)
            (root / task.stage_path).touch()
            missing = task.validate_layout(root)
        self.assertNotIn(task.stage_path, missing)
        self.assertIn("src/phybench/tasks/pendulum", missing)

    def test_duplicate_registration_and_invalid_ids_are_rejected(self):
        titration = get_task("titration")
        registry = TaskRegistry((titration,))
        with self.assertRaises(ValueError):
            registry.register(titration)
        with self.assertRaises(ValueError):
            validate_task_id("../escape")


if __name__ == "__main__":
    unittest.main()
