"""Every experiment follows docs/experiment-spec.md.

Experiments under construction are listed in tests/unit/task_status.py and skipped.
"""

import json
import os
import re
import tempfile
import unittest
from pathlib import Path


from phybench.core import scoring  # noqa: E402
from phybench.robot_free.plugins import get_robot_free_plugin  # noqa: E402
from phybench.studio.catalog import BENCHMARK_USER_MESSAGE, SYSTEM_INSTRUCTIONS, TASKS  # noqa: E402
from phybench.tasks import get_task  # noqa: E402
from tests.unit.task_status import IN_PROGRESS  # noqa: E402


REFERENCE_SEEDS = range(20)
SETUP_SEEDS = range(5)
CJK = re.compile(r"[　-〿一-鿿＀-￯]")
RESULT_KEYS = {
    "valid", "passed", "score", "status", "reason", "version", "difficulty", "score_components",
    "score_weights", "hard_gates", "failed_gates", "details", "candidate_answer", "truth",
    "seed", "evaluator", "evaluator_sha256", "task_sha256", "evaluator_version",
}


def _migrated():
    # PHYBENCH_CONFORMANCE_TASKS=a,b checks only those tasks, in progress or not.
    only = [item for item in os.environ.get("PHYBENCH_CONFORMANCE_TASKS", "").split(",") if item]
    if only:
        return sorted(only)
    return [task_id for task_id in sorted(TASKS) if task_id not in IN_PROGRESS]


def _levels(task_id):
    return [row["id"] for row in TASKS[task_id].difficulties] or [None]


def _json(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)


class SharedContractTests(unittest.TestCase):
    def test_system_prompt_and_user_message_are_english_and_neutral(self):
        for text in (SYSTEM_INSTRUCTIONS, BENCHMARK_USER_MESSAGE):
            self.assertIsNone(CJK.search(text))
            self.assertNotRegex(text, r"(?i)gpt|claude|tier|difficulty|level")

    def test_in_progress_list_only_names_real_tasks(self):
        self.assertLessEqual(IN_PROGRESS, set(TASKS))


class TaskConformanceTests(unittest.TestCase):
    def test_task_cards_declare_all_sections_and_current_comparison_version(self):
        from tools.repository.update_current_status import validate_task_card
        legacy = ['类型', '科学问题', '仪器与工具', '视角', '关键读数', '难度', '评分', '硬门槛', '可比性说明']
        current = ['类型', '科学问题', '仪器与工具', '视角', '题面', '难度', '通过要求', '可比性说明']
        root = Path(__file__).resolve().parents[2]
        for task_id in _migrated():
            with self.subTest(task=task_id):
                task = get_task(task_id)
                expected = current if task.metadata.get('evaluation_protocol') in ('scientific-outcome-v1','scientific-result-only-v1') else legacy
                card = (root/task.package_dir/'README.md').read_text(encoding='utf-8')
                validate_task_card(task, card)
                self.assertEqual(re.findall(r'^## (.+)$', card, flags=re.M), expected)
                comparison = card.split('## 可比性说明\n', 1)[1]
                self.assertIn('`'+task.metadata['version']+'`', comparison)

    def test_model_facing_text_is_english(self):
        for task_id in _migrated():
            task = TASKS[task_id]
            for level in _levels(task_id):
                with self.subTest(task=task_id, level=level), tempfile.TemporaryDirectory() as directory:
                    plugin = get_robot_free_plugin(task_id)
                    lab = plugin.create_visual_lab(seed=0, output_dir=Path(directory), difficulty=level)
                    lab.help()
                    plugin.reference_solve(lab)
                    # Every tool result of the reference run, help included.
                    results = [row for row in lab.transcript if row.get("type") == "tool_result"]
                    text = _json([task.title, task.subtitle, task.task_prompt, task.tools, task.difficulties, results])
                    self.assertIsNone(CJK.search(text), CJK.search(text))

    def test_standard_tools_and_submission(self):
        for task_id in _migrated():
            tools = {tool["name"]: tool for tool in TASKS[task_id].tools}
            with self.subTest(task=task_id):
                self.assertLessEqual({"help", "state_hypothesis", "submit"}, set(tools))
                self.assertTrue([name for name in tools if name.startswith("observe")])
                self.assertFalse([name for name in tools if name.startswith("read_")])
                submit = tools["submit"]["parameters"]["properties"]
                if get_task(task_id).metadata.get("evaluation_protocol") == "scientific-result-only-v1":
                    self.assertNotIn("measurements", tools["submit"]["parameters"].get("required", []))
                else:
                    self.assertEqual(submit["measurements"]["type"], "array")

    def test_event_instrument_contract_is_declared(self):
        from phybench.robot_free.measured_lab import MeasuredLab
        for task_id in _migrated():
            with self.subTest(task=task_id), tempfile.TemporaryDirectory() as directory:
                lab = get_robot_free_plugin(task_id).create_lab(seed=0, output_dir=Path(directory))
                if not isinstance(lab, MeasuredLab):
                    continue
                submit = next(t for t in TASKS[task_id].tools if t['name'] == 'submit')
                if get_task(task_id).metadata.get('evaluation_protocol') == 'scientific-result-only-v1':
                    # Instrument units remain a public invariant; optional notes
                    # deliberately carry no required reading/identity schema.
                    setup = lab.help()['observation']
                    self.assertEqual(set(setup['measurement_units']), set(lab.measurement_units))
                    self.assertNotIn('measurements', submit['parameters']['required'])
                    continue
                names = submit['parameters']['properties']['measurements']['items']['properties']['instrument']['enum']
                self.assertEqual(set(names), set(lab.measurement_units))
                for name in names:
                    contract = (submit['description'] if get_task(task_id).metadata.get('evidence_protocol')
                                else TASKS[task_id].task_prompt)
                    if get_task(task_id).metadata.get('evaluation_protocol') != 'scientific-result-only-v1':
                        self.assertIn(name, contract)

    def test_version_is_declared_once(self):
        for task_id in _migrated():
            with self.subTest(task=task_id):
                version = get_task(task_id).metadata.get("version")
                self.assertRegex(str(version), r"^\d+\.\d+$")

    def test_public_setup_does_not_depend_on_the_level(self):
        for task_id in _migrated():
            levels = _levels(task_id)
            plugin = get_robot_free_plugin(task_id)
            for seed in SETUP_SEEDS:
                with self.subTest(task=task_id, seed=seed), tempfile.TemporaryDirectory() as directory:
                    setups = {
                        _json(plugin.create_lab(seed=seed, output_dir=Path(directory) / str(level), difficulty=level).public_setup())
                        for level in levels
                    }
                    self.assertEqual(len(setups), 1)

    def test_reference_passes_every_level_on_both_tracks(self):
        for task_id in _migrated():
            plugin = get_robot_free_plugin(task_id)
            for factory in (plugin.create_lab, plugin.create_visual_lab):
                for level in _levels(task_id):
                    for seed in REFERENCE_SEEDS:
                        with (
                            self.subTest(task=task_id, track=factory.__name__, level=level, seed=seed),
                            tempfile.TemporaryDirectory() as directory,
                        ):
                            lab = factory(seed=seed, output_dir=Path(directory), difficulty=level)
                            plugin.reference_solve(lab)
                            result = plugin.evaluate_episode(lab, lab.submitted_answer)
                            self.assertTrue(result["passed"], result["reason"])
                            self.assertLessEqual(len(scoring.tool_calls(lab)), 200, "reference exceeds the shared budget")

    def test_result_follows_the_standard_structure(self):
        for task_id in _migrated():
            plugin = get_robot_free_plugin(task_id)
            with self.subTest(task=task_id), tempfile.TemporaryDirectory() as directory:
                lab = plugin.create_lab(seed=0, output_dir=Path(directory), difficulty=_levels(task_id)[-1])
                plugin.reference_solve(lab)
                result = plugin.evaluate_episode(lab, lab.submitted_answer)
                expected_keys = RESULT_KEYS | ({"evidence_channels"} if task_id == "collision_1d" and get_task(task_id).metadata.get('evaluation_protocol') != 'scientific-result-only-v1' else set())
                outcome_protocol = task_id and get_task(task_id).metadata.get('evaluation_protocol') in ('scientific-outcome-v1','scientific-result-only-v1')
                if outcome_protocol:
                    expected_keys |= {'evaluation_protocol','condition_protocol','outcome','diagnostics'}
                self.assertEqual(set(result), expected_keys)
                self.assertEqual(result["seed"], lab.seed)
                self.assertRegex(result["evaluator_sha256"], r"^[a-f0-9]{64}$")
                self.assertEqual(result["evaluator_sha256"], result["evaluator"]["sha256"])
                self.assertLessEqual(set(result["score_weights"]), set(scoring.COMPONENT_KEYS))
                kinds = {row["kind"] for row in result["hard_gates"]}
                if outcome_protocol:
                    self.assertEqual(kinds, set())
                    self.assertEqual(result['score_weights'], {})
                    self.assertEqual(result['passed'], result['outcome']['success'])
                else:
                    self.assertLessEqual(set(scoring.REQUIRED_GATE_KINDS), kinds)
                self.assertEqual(result["version"], get_task(task_id).metadata["version"])
                empty = plugin.evaluate_episode(lab, None)
                self.assertEqual(set(empty), expected_keys)
                self.assertEqual(empty["status"], "invalid")


if __name__ == "__main__":
    unittest.main()
