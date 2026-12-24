"""Synthetic checks for the offline G11 harness. No task labs are run here."""
import unittest
from types import SimpleNamespace

from tools.repository.recheck_g11 import delivered, draft, isolated_failure, trial, variants


class FakeLab:
    submitted_answer = None

    def submit(self, **kwargs):
        if self.submitted_answer is not None or "readings" not in kwargs.get("observation_review", {}):
            return {"success": False}
        self.submitted_answer = kwargs
        return {"success": True}


def dispatch(tools, request):
    return tools[request["name"]](**request["kwargs"])


class ContrastTests(unittest.TestCase):
    def setUp(self):
        self.item = {"observation": {"reading_id": "abc"}, "quantity": "x"}
        self.payload = {"answer": 1, "observation_review": {"status": "consistent", "readings": []}}
        self.receipts = set(delivered({"readings": [{"reading_id": "abc", "instrument": "x", "value": 0}]}))

    def test_requires_public_receipt(self):
        self.assertEqual(self.receipts, {("abc", "x")})
        with self.assertRaises(ValueError):
            list(variants("L1", self.payload, set(), "x"))
        with self.assertRaises(ValueError):
            list(variants("L2", self.payload, self.receipts, "x"))

    def test_duplicate_preserves_localized_control(self):
        self.payload["observation_review"] = {"status": "questioned", "readings": [self.item]}
        contrast, = variants("L2", self.payload, self.receipts, "x")
        self.assertEqual(contrast[0], "duplicate")
        self.assertEqual(contrast[1]["observation_review"]["readings"], [self.item, self.item])
        self.assertEqual(self.payload["observation_review"]["readings"], [self.item])

    def test_other_failures_are_not_evidence(self):
        ev = dict(dispatch=True, valid=True, passed=False, failed_gates=["measurement_diagnosis"])
        self.assertTrue(isolated_failure(ev))
        ev["failed_gates"].append("repair")
        self.assertFalse(isolated_failure(ev))

    def test_intercept_restores_dispatch_and_trials_are_independent(self):
        lab = FakeLab()
        api = SimpleNamespace(dispatch=dispatch, public_tools=lambda l: {"submit": l.submit})
        mod = SimpleNamespace(
            reference_solve=lambda l: api.dispatch(api.public_tools(l),
                {"name": "submit", "args": [], "kwargs": self.payload}),
            evaluate_episode=lambda l, a: dict(valid=True, passed=a == self.payload,
                failed_gates=[] if a == self.payload else ["measurement_diagnosis"]))
        original = draft(mod, lab, api)
        self.assertIs(api.dispatch, dispatch)
        self.assertTrue(trial(mod, api, lab, original, "control")["ok"])
        for name, payload in variants("L1", original, self.receipts, "x"):
            self.assertTrue(trial(mod, api, lab, payload, name)["ok"])
        self.assertIsNone(lab.submitted_answer)
