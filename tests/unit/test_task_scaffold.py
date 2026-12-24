import importlib.util
import importlib
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch


SCRIPT = Path(__file__).parents[2] / "tools/tasks/scaffold_experiment.py"
SPEC = importlib.util.spec_from_file_location("scaffold_experiment", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class TaskScaffoldTests(unittest.TestCase):
    def test_generated_four_level_model_and_required_review_execute(self):
        from phybench.robot_free.isolation import dispatch, public_tools
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            MODULE.scaffold(root, 'policy_probe', 'Policy probe')
            task_dir = root / 'src/phybench/tasks/policy_probe'
            name = 'phybench.tasks.policy_probe'
            spec = importlib.util.spec_from_file_location(name, task_dir / '__init__.py', submodule_search_locations=[str(task_dir)])
            package = importlib.util.module_from_spec(spec)
            sys.modules[name] = package
            self.addCleanup(lambda: [sys.modules.pop(key, None) for key in list(sys.modules) if key == name or key.startswith(name + '.')])
            spec.loader.exec_module(package)
            model = importlib.import_module(name + '.model')
            task = importlib.import_module(name + '.spec').TASK
            labs = importlib.import_module(name + '.robot_free')
            studio = importlib.import_module(name + '.studio').STUDIO
            self.assertEqual(tuple(row['id'] for row in studio.difficulties), ('L1', 'L2', 'L3', 'L4'))
            self.assertEqual(tuple(task.metadata['difficulties']), ('L1', 'L2', 'L3', 'L4'))
            self.assertEqual(task.metadata['public_precision_policy'], 'hidden-evaluation-precision-v1')
            for level in task.metadata['difficulties']:
                self.assertEqual(model.normalize_difficulty(level), level)
                for factory in (labs.create_lab, labs.create_visual_lab):
                    with patch('phybench.tasks.get_task', return_value=task):
                        lab = factory(seed=7, difficulty=level, output_dir=root / 'run')
                        tools = public_tools(lab)
                        self.assertFalse(dispatch(tools, dict(name='submit', args=[], kwargs={}))['success'])
                        self.assertIsNone(lab.submitted_answer)
                        review = dict(status='consistent', readings=[])
                        reply = dispatch(tools, dict(name='submit', args=[], kwargs={'observation_review': review}))
                        self.assertTrue(reply['success'], reply)
                        self.assertEqual(lab.submitted_answer['measurement_assessment'], dict(anomaly_detected=False, affected_readings=[]))
                        self.assertFalse(dispatch(tools, dict(name='help', args=[], kwargs={}))['success'])

            # Fill the developer contract and freeze the generated task through the
            # real inventory builder, with only registry lookup supplied locally.
            contract = importlib.import_module(name + '.contract')
            contract.PROMPT = 'Determine the value displayed by the instrument.'
            contract.INSTRUMENT_HELP = 'The instrument displays a value in volts.'
            contract.SUBMIT_CONTRACT = {'value': {'type': 'number'}}
            (task_dir / 'contract.py').write_text(
                "PROMPT = 'Determine the value displayed by the instrument.'\n"
                "INSTRUMENT_HELP = 'The instrument displays a value in volts.'\n"
                "HELP = INSTRUMENT_HELP\n"
                "SUBMIT_CONTRACT = {'value': {'type': 'number'}}\n", encoding='utf-8')
            from tools.evaluation.freeze_result_only_contracts import build_contract
            plugin = SimpleNamespace(create_lab=labs.create_lab, create_visual_lab=labs.create_visual_lab)
            numeric = SimpleNamespace(task_prompt='Read the instrument.', tools=[])
            with patch('phybench.tasks.get_task', return_value=task), \
                 patch('phybench.studio.catalog.get_task_config', return_value=studio), \
                 patch('phybench.studio.catalog.system_instructions_for', return_value='Read the instrument.'), \
                 patch('phybench.robot_free.plugins.get_robot_free_plugin', return_value=plugin), \
                 patch('tools.evaluation.run_numerical_model.numeric_task', return_value=numeric):
                frozen = build_contract('policy_probe', root=root)
            self.assertEqual(frozen['developer_private_task_contract']['prompt'], contract.PROMPT)
            self.assertIn('scientific_result', frozen['final_result_acceptance']['literal_scientific_check_ids'])
            self.assertIn('src/phybench/tasks/policy_probe/contract.py', frozen['source_manifest'])

    def test_scaffold_creates_task_first_layout_without_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            created = MODULE.scaffold(root, "inclined_plane", "Inclined plane")
            self.assertTrue(root.joinpath("src/phybench/tasks/inclined_plane/spec.py").is_file())
            self.assertTrue(root.joinpath("src/phybench/tasks/inclined_plane/README.md").is_file())
            self.assertTrue(root.joinpath("src/phybench/tasks/inclined_plane/starters/cli/starter/solution.py").is_file())
            task_dir = root.joinpath("src/phybench/tasks/inclined_plane")
            self.assertTrue(task_dir.joinpath("assets.py").is_file())
            self.assertIn("from .assets import InclinedPlaneBench", task_dir.joinpath("isaac_scene.py").read_text(encoding="utf-8"))
            layout = root.joinpath("assets/inclined_plane/layouts/inclined_plane_scene_layout.usda").read_text(encoding="utf-8")
            self.assertIn(MODULE.PLACEHOLDER_LAYOUT_MARKER, layout)
            self.assertIn('stage_path="assets/inclined_plane/layouts/inclined_plane_scene_layout.usda"', task_dir.joinpath("spec.py").read_text(encoding="utf-8"))
            self.assertIn("def scene_state(self)", task_dir.joinpath("robot_free.py").read_text(encoding="utf-8"))
            self.assertFalse(root.joinpath("experiments").exists())
            self.assertFalse(root.joinpath("benchmarks").exists())
            self.assertEqual(len(created), 16)
            self.assertTrue(task_dir.joinpath('contract.py').is_file())
            for path in created:
                text = path.read_text(encoding="utf-8")
                self.assertNotIn("$", text.replace("{1,63}$", ""), path)
                if path.suffix == ".py":
                    compile(text, str(path), "exec")
            spec = root.joinpath("src/phybench/tasks/inclined_plane/spec.py").read_text(encoding="utf-8")
            self.assertIn('"version": "1.0"', spec)
            studio = root.joinpath("src/phybench/tasks/inclined_plane/studio.py").read_text(encoding="utf-8")
            self.assertIn("class InclinedPlane", root.joinpath("src/phybench/tasks/inclined_plane/robot_free.py").read_text(encoding="utf-8"))
            self.assertIn('task_id="inclined_plane"', studio)
            with self.assertRaises(FileExistsError):
                MODULE.scaffold(root, "inclined_plane", "Inclined plane")

    def test_scaffold_can_reuse_an_existing_bench(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            created = MODULE.scaffold(root, "acid_strength", "Acid strength", bench="titration")
            task_dir = root.joinpath("src/phybench/tasks/acid_strength")
            scene = task_dir.joinpath("isaac_scene.py").read_text(encoding="utf-8")
            self.assertIn("from phybench.tasks.titration.isaac_scene import TitrationIsaacScene", scene)
            self.assertIn("class AcidStrengthIsaacScene(TitrationIsaacScene):", scene)
            self.assertIn('task_id = "acid_strength"', scene)
            spec = task_dir.joinpath("spec.py").read_text(encoding="utf-8")
            self.assertIn('stage_path="assets/titration/layouts/titration_scene_layout.usda"', spec)
            self.assertIn('assets_dir="assets/titration"', spec)
            self.assertFalse(task_dir.joinpath("assets.py").exists())
            self.assertFalse(root.joinpath("assets/acid_strength").exists())
            self.assertEqual(len(created), 13)
            self.assertTrue(task_dir.joinpath('contract.py').is_file())
            for path in created:
                text = path.read_text(encoding="utf-8")
                self.assertNotIn("$", text.replace("{1,63}$", ""), path)
                if path.suffix == ".py":
                    compile(text, str(path), "exec")

    def test_layout_exporter_recognises_the_scaffold_placeholder(self):
        exporter = Path(__file__).parents[2] / "tools/assets/export_bench_layout.py"
        spec = importlib.util.spec_from_file_location("export_bench_layout", exporter)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)  # pxr is imported only inside export()
        self.assertEqual(module.PLACEHOLDER_LAYOUT_MARKER, MODULE.PLACEHOLDER_LAYOUT_MARKER)
        with tempfile.TemporaryDirectory() as directory:
            MODULE.scaffold(Path(directory), "inclined_plane", "Inclined plane")
            layout = Path(directory) / "assets/inclined_plane/layouts/inclined_plane_scene_layout.usda"
            self.assertTrue(module.replaceable(layout))
            layout.write_text('#usda 1.0\n( doc = "BenchTop placeholder layout" )\n')
            self.assertTrue(module.replaceable(layout))
            layout.write_text("#usda 1.0\n")
            self.assertFalse(module.replaceable(layout))

    def test_reusing_a_bench_preserves_its_current_scene_and_layout(self):
        values = MODULE.bench_values("buffer_prep")
        self.assertEqual(values["bench_scene"], "BufferPrepIsaacScene")
        self.assertEqual(values["stage_path"], "assets/buffer_prep/layouts/buffer_prep_scene_layout.usda")


if __name__ == "__main__":
    unittest.main()
