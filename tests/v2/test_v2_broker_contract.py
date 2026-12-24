"""Offline broker contract tests. These do not certify Linux confinement."""
import unittest
from unittest.mock import patch
from phybench_v2.core import candidate_runner as broker
from phybench_v2.tasks.circuit import CircuitV2Lab
from phybench_v2.tasks.isolated import run_prototype


class BrokerContractTests(unittest.TestCase):
    def test_unavailable_isolation_never_launches(self):
        with patch.object(broker.sys, "platform", "win32"), patch.object(broker.subprocess, "Popen") as start:
            result = broker.run_isolated_candidate("pass", tools={})
            start.assert_not_called()
        self.assertFalse(result["ok"] or result["isolation_ready"])
        self.assertEqual(result["execution_mode"], "isolation-unavailable")

    def test_strict_json(self):
        for msg in (b'[]', b'{"v":1,"v":2}', b'{"v":NaN}', b'{"v":1e999}', b'\xff'):
            with self.assertRaises(broker._Stop):
                broker._decode(msg)

    def test_configuration_fails_closed(self):
        lab = CircuitV2Lab(seed=0)
        for methods in ({"x": lab.physics_truth}, {"submit": lab.submit_and_grade},
                        {"_internal": lab.open_switch}):
            with self.assertRaises(ValueError):
                broker.run_isolated_candidate("", tools=methods)
        for limit in (True, -1, 201, 1.5):
            with self.assertRaises(ValueError):
                broker.run_isolated_candidate("", tools={}, max_calls=limit)

    def test_reject_malformed_request_and_private_output(self):
        request = {"type":"call", "name":"read", "args":[], "kwargs":{}}
        def read():
            return {"success":True, "result":{"hidden_value":1}}
        for key, value in (("args", False), ("kwargs", []), ("name", "private")):
            self.assertFalse(broker._dispatch({"read":read}, {**request,key:value})["success"])
        with self.assertRaisesRegex(broker._Stop, "^host tool failed$"):
            broker._dispatch({"read":read}, request)

    def test_candidate_return_cannot_set_grade(self):
        lab = CircuitV2Lab(seed=0)
        with patch("phybench_v2.tasks.isolated.run_isolated_candidate",
                   return_value={"ok":True, "result":{"passed":True}}):
            result = run_prototype(lab, "")
        self.assertIsNone(result["host_grade"])
        self.assertFalse(result["formal_task_eligible"])

    def test_submit_surface_hides_grade(self):
        lab = CircuitV2Lab(seed=0)
        def worker(source, *, tools, timeout_s):
            self.assertNotIn("submit_and_grade", tools)
            self.assertNotIn("physics_truth", tools)
            request = {"type":"call", "name":"submit", "args":[{}], "kwargs":{}}
            return broker._dispatch(tools, request)
        with patch.object(lab, "submit_and_grade", return_value={"valid": True, "passed":False}), \
             patch("phybench_v2.tasks.isolated.run_isolated_candidate", worker):
            result = run_prototype(lab, "")
        self.assertEqual(result["transport"], {"success":True, "result":{"submitted":True}})
        self.assertFalse(result["host_grade"]["passed"])
