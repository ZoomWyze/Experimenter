"""H01 development-only interface checks. No live calls."""
import unittest

from phybench_v2.core.candidate_runner import _tools
from phybench_v2.labs import ElectricalLab, open_task_lab
from tools.repository import h01_circuit as h
from tools.repository.h01_renderer import FrozenPanel


class H01Tests(unittest.TestCase):
    def test_only_reduced_development_pair(self):
        plan = h.reduced_plan()
        self.assertFalse(plan["dispatch_allowed"] or plan["formal_evaluation"] or plan["h02_authorized"])
        self.assertEqual(len(plan["planned"]), 2)
        self.assertEqual({r["track"] for r in plan["planned"]}, {"numeric-model", "visual"})
        for r in plan["planned"]:
            self.assertEqual((r["model"], r["task"], r["level"], r["seed"], r["max_output_tokens"]),
                             ("micius-plus", "circuit", "L1", 7, 8192))

    def test_no_internal_methods_from_catalog_or_dispatch(self):
        private = {"physics_truth", "true_pair", "evaluate_submission", "submit_and_grade", "voltage"}
        for task in ElectricalLab.task_ids():
            with self.subTest(task=task), open_task_lab(task, seed=7, difficulty="L1") as ep:
                tools = ep.available_tools()["task_tools"]
                self.assertIn("submit", tools)
                self.assertFalse(private.intersection(tools))
                for name in private:
                    self.assertFalse(ep.dispatch(name)["success"])
                    if hasattr(ep.underlying, name):
                        with self.assertRaises(ValueError):
                            _tools({"alias": getattr(ep.underlying, name)})

    def test_grade_is_private_and_submission_frozen(self):
        answer = dict(emf_v=1.5, internal_resistance_ohm=1., polarization_ohm_per_a=0.)
        with open_task_lab("circuit", seed=7, difficulty="L1") as ep:
            self.assertFalse(ep.dispatch("submit", args=[answer])["success"])
            self.assertIsNone(ep.host_grade)
            answer["observation_review"] = {"status": "consistent", "readings": []}
            ack = ep.dispatch("submit", kwargs={"payload": answer})
            self.assertEqual(ack, {"success": True, "result": {"submitted": True}})
            grade = ep.host_grade
            self.assertTrue(grade["valid"])
            self.assertFalse(ep.dispatch("submit", args=[answer])["success"])
            self.assertIs(grade, ep.host_grade)

    def test_projection_and_views(self):
        data = h.render_input(h.controls())
        self.assertEqual(len(set(r["event"] for r in data["checks"])), 12)
        self.assertEqual(data["checks"][0]["display"]["current_a"], .102)
        panel = FrozenPanel()
        for view in h.VIEWS:
            req = panel.capture_request("observe", {"view": view}, {})
            self.assertEqual(h.f03.views_for(req), list(h.METERS) if view == "meters" else [view])
