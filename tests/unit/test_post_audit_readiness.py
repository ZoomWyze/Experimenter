"""Regressions for public-report transport and actual receipt confidentiality."""
import copy
import inspect
import json
import re
import tempfile
import unittest
from pathlib import Path

from phybench.core.observation_review import private_report
from phybench.core.sparse_observation import sparse_fault
from phybench.robot_free.isolation import dispatch, public_tools
from phybench.robot_free.plugins import get_robot_free_plugin
from phybench.studio.agent import StudioAgent
from phybench.studio.catalog import TASKS, system_instructions_for
from tools.evaluation.run_numerical_model import NumericalAgent, numeric_task


class PublicReviewTransportTests(unittest.TestCase):
    def test_public_report_roundtrips_on_both_actual_agent_paths(self):
        for task_id in ('gravity', 'rc_circuit_fault', 'buffer_prep'):
            for agent_type in (StudioAgent, NumericalAgent):
                with self.subTest(task=task_id, agent=agent_type.__name__), tempfile.TemporaryDirectory() as tmp:
                    plugin = get_robot_free_plugin(task_id)
                    lab = plugin.create_lab(seed=107, difficulty='L2', output_dir=tmp)
                    plugin.reference_solve(lab)
                    answer = copy.deepcopy(lab.submitted_answer)
                    report = answer.pop('measurement_assessment', None)
                    if report is None:
                        from phybench.core.measurement_diagnosis import targets
                        expected = targets(lab)
                        report = {'anomaly_detected': bool(expected), 'affected_readings': expected}
                    review = {'status': 'questioned' if report['anomaly_detected'] else 'consistent',
                              'readings': report['affected_readings']}
                    self.assertEqual(private_report(review), report)
                    # Re-open only this test fixture to exercise transport of the
                    # exact public report over a real, task-owned submit method.
                    lab._submitted_answer = None
                    signature = inspect.signature(lab.submit)
                    arguments = {key: value for key, value in answer.items() if key in signature.parameters}
                    arguments['observation_review'] = review
                    agent = object.__new__(agent_type)
                    agent.lab, agent.task = lab, TASKS[task_id]
                    agent._check_benchmark_identity = lambda: None
                    agent.emit = lambda *args: None
                    result = agent._invoke('submit', arguments)
                    self.assertTrue(result['success'], result)
                    for private_key in ('measurement_assessment','anomaly_detected','affected_readings'):
                        self.assertNotIn(private_key, json.dumps(result))
                    self.assertEqual(lab.submitted_answer['measurement_assessment'], report)
                    self.assertNotIn('observation_review', lab.submitted_answer)
                    checked = plugin.evaluate_episode(lab, lab.submitted_answer)
                    diagnosis = next(row for row in checked['outcome']['checks'] if row['id'] == 'measurement_diagnosis')
                    self.assertTrue(diagnosis['passed'], checked)
                    # A rejected later submit cannot revise the frozen review.
                    frozen = copy.deepcopy(lab.submitted_answer)
                    retry = {key: value for key, value in answer.items() if key in signature.parameters}
                    retry['observation_review'] = {'status': 'consistent', 'readings': []}
                    rejected = agent._invoke('submit', retry)
                    self.assertFalse(rejected['success'], rejected)
                    self.assertEqual(lab.submitted_answer, frozen)

    def test_null_and_ambiguous_review_cannot_silently_replace_the_report(self):
        for agent_type in (StudioAgent, NumericalAgent):
            with self.subTest(agent=agent_type.__name__), tempfile.TemporaryDirectory() as tmp:
                plugin = get_robot_free_plugin('acid_base_liquid_liquid_extraction')
                lab = plugin.create_lab(seed=0, difficulty='L2', output_dir=tmp)
                agent = object.__new__(agent_type)
                agent.lab, agent.task = lab, TASKS[lab.task_id]
                agent._check_benchmark_identity = lambda: None
                agent.emit = lambda *args: None
                arguments = {'recovery': .8, 'purity': .9,
                             'observation_review': {'status': 'consistent', 'readings': []},
                             'measurement_assessment': {'anomaly_detected': True, 'affected_readings': []}}
                self.assertFalse(agent._invoke('submit', arguments)['success'])
                self.assertIsNone(lab.submitted_answer)
                result = agent._invoke('submit', {'recovery': .8, 'purity': .9, 'observation_review': None})
                self.assertFalse(result['success'])
                self.assertIsNone(lab.submitted_answer)

    def test_malformed_reports_remain_invalid(self):
        for value in (None, {}, {'status': True, 'readings': []},
                      {'status': 'consistent', 'readings': [], 'extra': 1}):
            self.assertEqual(private_report(value), {'invalid_public_review': True})

    def test_closed_experiments_cannot_change_through_any_public_tool(self):
        with tempfile.TemporaryDirectory() as tmp:
            for task_id, studio in TASKS.items():
                plugin = get_robot_free_plugin(task_id)
                for factory in (plugin.create_lab, plugin.create_visual_lab):
                    with self.subTest(task=task_id, factory=factory.__name__):
                        lab = factory(seed=0, difficulty='L2', output_dir=Path(tmp)/task_id)
                        tools = public_tools(lab)
                        frozen = {'already_accepted': True}
                        lab._submitted_answer = copy.deepcopy(frozen)
                        transcript = copy.deepcopy(lab.transcript)
                        for name in tools:
                            reply = dispatch(tools, {'name':name,'args':[],'kwargs':{}})
                            self.assertFalse(reply['success'], (task_id,name))
                        for agent_type in (StudioAgent, NumericalAgent):
                            agent = object.__new__(agent_type)
                            agent.lab, agent.task = lab, studio
                            agent._check_benchmark_identity = lambda: None
                            agent.emit = lambda *args: None
                            for tool in studio.tools:
                                self.assertFalse(agent._invoke(tool['name'], {})['success'])
                        self.assertEqual(lab.submitted_answer, frozen)
                        self.assertEqual(lab.transcript, transcript)

    def test_all_levels_and_both_tracks_have_blind_inputs_and_receipts(self):
        banned = re.compile(r'(?i)\bL[1-4]\b|\bdifficulty\b|tolerances?|(?:acceptance|error|pass|passing|grading|evaluation)\s+thresholds?|relative\s+error|'
                            r'measurement_assessment|anomaly_detected|affected_readings|within\s*\d+(?:\.\d+)?\s*%')
        with tempfile.TemporaryDirectory() as tmp:
            for task_id, studio in TASKS.items():
                plugin = get_robot_free_plugin(task_id)
                for visual in (False, True):
                    previous = None
                    for level in ('L1', 'L2', 'L3', 'L4'):
                        with self.subTest(task=task_id, visual=visual, level=level):
                            factory = plugin.create_visual_lab if visual else plugin.create_lab
                            lab = factory(seed=107, difficulty=level, output_dir=Path(tmp)/task_id/str(visual)/level)
                            task = studio if visual else numeric_task(task_id, lab)
                            receipt = dispatch(public_tools(lab), {'name': 'help', 'args': [], 'kwargs': {}})
                            self.assertTrue(receipt['success'], receipt)
                            view = [task.task_prompt, list(task.tools), system_instructions_for(task), receipt]
                            serialized = json.dumps(view, sort_keys=True, ensure_ascii=False)
                            self.assertIsNone(banned.search(serialized), serialized)
                            if previous is not None:
                                self.assertEqual(serialized, previous)
                            previous = serialized

    def test_sparse_schedule_guarantees_exposure_and_clean_controls(self):
        for seed in range(100):
            for task_id in ('ammeter_calibration_fault', 'calorimeter_fault_diagnosis',
                            'fruit_amino_acid_diagnosis', 'gas_seal_diagnosis',
                            'rc_circuit_fault',
                            'reactor_mixing_diagnosis', 'venturi_meter_fault_diagnosis',
                            'ph_meter_fault', 'opamp_distortion_diagnosis'):
                indices = [sparse_fault(seed, task_id, index) for index in range(32)]
                self.assertEqual(sum(indices[:3]), 1)
                for start in range(0, 32, 8):
                    self.assertEqual(sum(indices[start:start+8]), 1)


if __name__ == '__main__':
    unittest.main()
