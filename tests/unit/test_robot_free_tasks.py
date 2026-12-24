import ast
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

from phybench.robot_free.runner import run_episode
from phybench.tasks import BUILTIN_TASKS, get_task
from tests.unit.task_status import IN_PROGRESS
from tools.tasks.scaffold_experiment import PLACEHOLDER_LAYOUT_MARKER, bench_values
from tools.dashboard.build_robot_free_dashboard import main as build_robot_free_dashboard


class RobotFreeTaskTests(unittest.TestCase):
    def test_finished_tasks_have_an_isaac_scene_and_an_exported_layout(self):
        registered = set(BUILTIN_TASKS.ids())
        self.assertLessEqual(IN_PROGRESS, registered, "IN_PROGRESS names tasks that do not exist")
        finished = registered - IN_PROGRESS
        self.assertTrue(finished)
        root = Path(__file__).resolve().parents[2]
        for task_id in sorted(finished):
            with self.subTest(task=task_id):
                task = get_task(task_id)
                self.assertEqual(task.validate_layout(root), [])
                # The Isaac runtime builds every scene at start-up; a scene that fails to load stops it for all tasks.
                scene = root / task.benchmark_dir / "isaac_scene.py"
                self.assertTrue(scene.is_file())
                functions = {node.name for node in ast.parse(scene.read_text(encoding="utf-8")).body if isinstance(node, ast.FunctionDef)}
                self.assertIn("create_scene", functions)
                self.assertTrue(bench_values(task_id)["bench_scene"])  # a class declares task_id = "<id>"
                layout = (root / task.stage_path).read_text(errors="replace")
                self.assertNotIn(PLACEHOLDER_LAYOUT_MARKER, layout, "run make task-layout")

    def test_reference_agents_pass_across_tasks_and_seeds(self):
        cases = [
            ("titration", 1, None),
            ("refraction", 1, "L1"),
            ("refraction", 1, "L2"),
            ("refraction", 1, "L3"),
            ("gravity", 2, "L1"),
            ("gravity", 2, "L2"),
            ("gravity", 2, "L3"),
            ("titration", 3, "L1"),
            ("titration", 3, "L2"),
            ("titration", 3, "L3"),
            ("buffer_prep", 5, "L1"),
            ("ph_meter_fault", 6, "L1"),
            ("circuit", 7, "L1"),
            ("calorimetry", 8, "L1"),
        ]
        for task_id, seed, difficulty in cases:
            with self.subTest(task=task_id, seed=seed, difficulty=difficulty), tempfile.TemporaryDirectory() as directory:
                result = run_episode(
                    task_id=task_id,
                    seed=seed,
                    output_dir=Path(directory),
                    difficulty=difficulty,
                )
                self.assertTrue(result["passed"])
                self.assertFalse(result["robot_present"])
                self.assertTrue(result["direct_interventions"])

    def test_robot_free_plugin_discovery_has_no_central_task_list(self):
        from phybench.robot_free.plugins import ROBOT_FREE_PLUGINS

        self.assertEqual(set(ROBOT_FREE_PLUGINS), set(BUILTIN_TASKS.ids()))

    def test_hidden_truth_is_not_exposed_in_tool_transcript(self):
        from phybench.tasks.titration.robot_free import create_lab
        with tempfile.TemporaryDirectory() as directory:
            lab = create_lab(seed=3, output_dir=directory)
            lab.help(); lab.prepare_sample(); lab.add_titrant(1.0)
            truth = lab.truth()
            transcript_text = repr(lab.transcript)
        self.assertNotIn("ground_truth", transcript_text)
        self.assertNotIn("composition", transcript_text)
        self.assertNotIn(repr(truth["acid_concentration_M"]), transcript_text)
        self.assertNotIn(repr(truth["equivalence_volumes_ml"][0]), transcript_text)

    def test_gravity_visual_track_returns_no_numeric_trajectory(self):
        from phybench.tasks.gravity.robot_free import create_visual_lab

        with tempfile.TemporaryDirectory() as directory:
            lab = create_visual_lab(seed=0, output_dir=directory)
            lab.set_drop_height(1.2)
            drop = lab.release_apple()
            self.assertTrue(drop["success"])
            self.assertFalse(drop["observation"]["numeric_trajectory_available"])
            self.assertFalse(lab.read_trajectory()["success"])
            observed = lab.observe(view="measurement", capture_mode="sequence", frame_count=36)
            self.assertTrue(observed["success"])
            self.assertTrue(observed["observation"]["visual_measurement_only"])
            # The release height is an Agent-authored input and may remain in
            # the transcript. The hidden sampled trajectory may not.
            serialized = repr(lab.transcript)
            self.assertNotIn("'t_s'", serialized)
            self.assertNotIn("'trajectory'", serialized)

    def test_refraction_cli_track_keeps_numeric_ray_tool(self):
        from phybench.tasks.refraction.robot_free import create_lab

        with tempfile.TemporaryDirectory() as directory:
            lab = create_lab(seed=0, output_dir=directory)
            lab.emit_laser()
            result = lab.read_ray_points()
        self.assertTrue(result["success"])
        self.assertTrue(result["observation"]["incident_points"])
        self.assertEqual(lab.measurements[0]["source"], "numeric_ray_coordinates")

    def test_robot_free_dashboard_embeds_optional_isaac_video(self):
        with tempfile.TemporaryDirectory() as directory:
            run_dir = Path(directory)
            (run_dir / "frames").mkdir()
            (run_dir / "result.json").write_text(
                '{"task":"titration","passed":true,"seed":0}'
            )
            (run_dir / "full_result.json").write_text('{"transcript":[]}')
            (run_dir / "isaac-overview.mp4").write_bytes(b"placeholder")
            with patch("sys.argv", ["build_robot_free_dashboard.py", str(run_dir)]):
                self.assertEqual(build_robot_free_dashboard(), 0)
            dashboard = (run_dir / "dashboard.html").read_text()
        self.assertIn('<video controls preload="metadata" src="isaac-overview.mp4">', dashboard)
        self.assertIn("replays this exact tool transcript without a robot", dashboard)


if __name__ == "__main__":
    unittest.main()
