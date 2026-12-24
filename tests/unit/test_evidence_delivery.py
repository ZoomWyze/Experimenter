"""Regression checks for evidence delivery and the two event-indexed tasks."""
import copy
import importlib
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from phybench.studio.catalog import TASKS
from phybench.robot_free.isolation import dispatch, public_tools
from phybench.core.execution import InfrastructureError
with patch.dict(os.environ, {"PHYBENCH_STUDIO_ACCESS_TOKEN": "test-token-" + "x" * 32}):
    from phybench.studio import server

TASK_IDS = ('ammeter_calibration_fault',)


class EvidenceDeliveryTests(unittest.TestCase):
    def test_every_acquired_reference_reading_requests_its_camera_after_twenty_calls(self):
        for task in TASK_IDS:
            module = importlib.import_module('phybench.tasks.' + task + '.robot_free')
            for level in ('L1', 'L2', 'L3'):
                with self.subTest(task=task, level=level), tempfile.TemporaryDirectory() as directory:
                    lab = module.create_visual_lab(seed=0, output_dir=directory, difficulty=level)
                    module.reference_solve(lab)
                    captures = 0
                    arguments = {}
                    for event in lab.transcript:
                        if event['type'] == 'tool_call':
                            arguments = event['arguments']
                            continue
                        if event['type'] != 'tool_result':
                            continue
                        request = lab.capture_request(event['name'], arguments, event)
                        rows = event.get('observation', {}).get('readings', [])
                        if rows:
                            self.assertIsNotNone(request)
                            views = request.get('views', [request['view']])
                            self.assertTrue({lab.measurement_views[r['instrument']] for r in rows} <= set(views))
                            self.assertTrue(all('value' not in r for r in rows))
                        captures += request is not None
                    self.assertGreater(captures, 20)
                    for view in lab.views:
                        request = lab.capture_request('observe', {'view': view}, {'success': True})
                        expected = list(lab.instrument_views) if view == 'instruments' else [view]
                        self.assertEqual(request.get('views', [request['view']]), expected)

    def test_schema_help_and_runtime_use_same_instruments(self):
        for task in TASK_IDS:
            module = importlib.import_module('phybench.tasks.' + task + '.robot_free')
            with self.subTest(task=task), tempfile.TemporaryDirectory() as directory:
                lab = module.create_lab(seed=0, output_dir=directory)
                schema = next(t for t in TASKS[task].tools if t['name'] == 'submit')['parameters']
                instruments = schema['properties']['measurements']['items']['properties']['instrument']['enum']
                self.assertEqual(set(instruments), set(lab.measurement_units))
                self.assertEqual(lab.help()['observation']['measurement_units'], lab.measurement_units)
                for name in instruments:
                    self.assertIn(name, TASKS[task].task_prompt)

    def test_bad_measurement_can_be_corrected_before_submission_in_broker(self):
        for task in TASK_IDS:
            module = importlib.import_module('phybench.tasks.' + task + '.robot_free')
            with self.subTest(task=task), tempfile.TemporaryDirectory() as directory:
                reference = module.create_lab(seed=0, output_dir=Path(directory) / 'reference')
                module.reference_solve(reference)
                answer = reference.submitted_answer
                lab = module.create_lab(seed=0, output_dir=Path(directory) / 'candidate')
                tools = public_tools(lab)
                for change in ({'instrument': 'invented'}, {'value': True}, {'value': float('nan')},
                               {'reading_id': 2}, {'unit': 'invented'}):
                    altered = copy.deepcopy(answer)
                    altered['measurements'][0].update(change)
                    result = dispatch(tools, {'name': 'submit', 'args': [], 'kwargs': altered})
                    self.assertFalse(result['success'])
                    self.assertIsNone(lab.submitted_answer)
                result = dispatch(tools, {'name': 'submit', 'args': [], 'kwargs': answer})
                self.assertTrue(result['success'])

    def test_incomplete_multiview_capture_is_infrastructure_failure(self):
        module = importlib.import_module('phybench.tasks.ammeter_calibration_fault.robot_free')
        with tempfile.TemporaryDirectory() as directory:
            lab = module.create_visual_lab(seed=0, output_dir=directory)
            result = lab.select_range('low')
            original = copy.deepcopy(result)
            session = SimpleNamespace(lab=lab, task_id=lab.task_id, session_id='test',
                                      output_dir=Path(directory), emit=lambda *args: None)
            response = {'accepted': True, 'observation': {'frames': [
                {'view': 'ammeter', 'image_path': 'ammeter.png'}]}}
            with patch.object(server, '_post_json', return_value=response):
                with self.assertRaises(InfrastructureError):
                    server.Session.send_scene(session, 'select_range', {'range_name': 'low'}, result)
            self.assertEqual(result, original)
            response['observation']['frames'].append({'view': 'reference_meter', 'image_path': 'voltage.png'})
            with patch.object(server, '_post_json', return_value=response):
                server.Session.send_scene(session, 'select_range', {'range_name': 'low'}, result)
            self.assertEqual(len(result['observation']['frames']), 2)

class KeyEvidenceTests(unittest.TestCase):
    def solve(self, task, level='L1'):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        module = importlib.import_module('phybench.tasks.' + task + '.robot_free')
        lab = module.create_lab(seed=0, output_dir=directory.name, difficulty=level)
        module.reference_solve(lab)
        return module, lab, lab.submitted_answer

    def test_redundant_ammeter_zero_readings_can_be_omitted(self):
        module, lab, answer = self.solve('ammeter_calibration_fault')
        keep = set()
        zero_ranges = set()
        for row in lab.records:
            if row['source_setting'] > 0 or (row['phase'] == 'calibration' and row['range_name'] not in zero_ranges):
                keep.update((row['deflection_id'], row['voltage_id']))
                if row['source_setting'] == 0:
                    zero_ranges.add(row['range_name'])
        answer['measurements'] = [r for r in answer['measurements'] if r['reading_id'] in keep]
        result = module.evaluate_episode(lab, answer)
        self.assertTrue(result['passed'], result['failed_gates'])
        self.assertEqual(result['score_components']['reading_accuracy'], 1)
        answer['measurements'] = [r for r in answer['measurements'] if r['instrument'] != 'reference_v']
        self.assertFalse(module.evaluate_episode(lab, answer)['passed'])


    def test_unused_extra_calibration_does_not_create_coverage_debt(self):
        for task in ('friction', 'collision_1d'):
            with self.subTest(task=task):
                module, lab, answer = self.solve(task)
                # Inject one extra acquired display event; it is not part of the submitted evidence.
                records = lab._angle_readings if task == 'friction' else lab._mass_calibrations
                extra = copy.deepcopy(records[-1])
                extra['reading_id'] = 9999
                records.append(extra)
                result = module.evaluate_episode(lab, answer)
                self.assertTrue(result['passed'], result['failed_gates'])
                # A complete event sequence cannot be replaced by a single correctly copied value.
                instrument = 'motion' if task == 'friction' else 'photogates'
                selected = [r for r in answer['measurements'] if r['instrument'] == instrument]
                answer['measurements'] = [r for r in answer['measurements'] if r['instrument'] != instrument] + selected[:1]
                self.assertFalse(module.evaluate_episode(lab, answer)['passed'])

    def test_anomaly_cannot_be_dropped_as_exploration(self):
        for task in (*TASK_IDS, 'friction', 'collision_1d'):
            with self.subTest(task=task):
                module, lab, answer = self.solve(task, 'L2')
                if task == 'friction':
                    is_suspect = lambda r: r['instrument'] == 'static' and r['reading_id'] == lab._static_observations[0]['reading_id']
                elif task == 'collision_1d':
                    event_id = lab.evaluation_truth()['anomaly_event_id']
                    is_suspect = lambda r: r['instrument'] == 'photogates' and r['reading_id'].startswith(event_id + ':')
                else:
                    anomaly_id = lab.truth()['anomaly_id']
                    is_suspect = lambda r: r['reading_id'] == anomaly_id
                answer['measurements'] = [r for r in answer['measurements'] if not is_suspect(r)]
                result = module.evaluate_episode(lab, answer)
                self.assertFalse(result['passed'])
                if task=='friction':
                    self.assertFalse(result['outcome']['evidence_sufficient'])
                    self.assertTrue(result['outcome']['scientific_result_correct'])
                elif task != 'collision_1d':
                    self.assertTrue(any(g['kind'] in ('repeat', 'reading') and not g['passed'] for g in result['hard_gates']))
