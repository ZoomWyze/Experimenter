import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from phybench.studio.catalog import TASKS
from phybench.studio.isaac_plugins import IsaacSceneContext, discover_isaac_scenes


class PluginBoundaryTests(unittest.TestCase):
    def test_refraction_owns_complete_studio_contract(self):
        from phybench.core.observation_review import schema as review_schema
        from phybench.core.public_precision import require_private_precision
        task = TASKS["refraction"]
        names = [tool["name"] for tool in task.tools]
        self.assertEqual(len(names), len(set(names)))
        self.assertNotIn("record_prediction", names)
        self.assertIn("observe", names)
        submission = next(tool for tool in task.tools if tool["name"] == "submit")["parameters"]
        self.assertEqual(set(submission["required"]) - {"decision_summary"}, {"response_model", "observation_review"})
        self.assertEqual(submission['properties']['observation_review'], review_schema('refraction'))
        self.assertNotIn("n_constant", submission["properties"])
        self.assertNotIn("read_ray_points", names)
        self.assertEqual([row["id"] for row in task.difficulties], ["L1", "L2", "L3", "L4"])
        require_private_precision({'prompt': task.task_prompt, 'tools': task.tools})

    def test_isaac_scene_discovery_validates_plugin_identity(self):
        scene = SimpleNamespace(task_id="demo", overview_camera=([], []))
        module = SimpleNamespace(create_scene=lambda context: scene)
        context = IsaacSceneContext(None, None, lambda value: value, None, None, None, None)
        with patch("phybench.studio.isaac_plugins.importlib.import_module", return_value=module):
            discovered = discover_isaac_scenes(("demo",), context)
        self.assertIs(discovered["demo"], scene)

        scene.task_id = "wrong"
        with (
            patch("phybench.studio.isaac_plugins.importlib.import_module", return_value=module),
            self.assertRaises(ValueError),
        ):
            discover_isaac_scenes(("demo",), context)

    def test_central_isaac_runtime_contains_no_task_routing_branches(self):
        runtime = Path(__file__).resolve().parents[2] / "src/phybench/studio/isaac_runtime.py"
        source = runtime.read_text()
        for task_id in TASKS:
            self.assertNotIn(f'task == "{task_id}"', source)
        self.assertIn("discover_isaac_scenes", source)

    def test_refraction_isaac_prim_paths_do_not_start_with_numeric_segments(self):
        task_dir = Path(__file__).resolve().parents[2] / "src/phybench/tasks/refraction"
        source = (task_dir / 'isaac_scene.py').read_text()
        self.assertNotIn('Rays/{wavelength}', source)
        self.assertIn('Rays/W{wavelength}', source)
        replay = (task_dir / 'isaac_replay.py').read_text()
        self.assertIn('from .isaac_scene import RefractionIsaacScene', replay)
        self.assertIn('RefractionIsaacScene(_ReplayContext(recorder))', replay)


if __name__ == "__main__":
    unittest.main()
