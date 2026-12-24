import unittest

from tools.evaluation.process_health import assess, episode_metrics, probe_passes, summarize


class ProcessHealthTests(unittest.TestCase):
    def test_episode_metrics_and_aggregate(self):
        events = [
            {"type": "model_response", "usage": {"output_tokens_details": {"reasoning_tokens": 80}}},
            {"type": "model_response", "usage": {"output_tokens_details": {"reasoning_tokens": 20}}},
        ]
        row = episode_metrics({"tool_requests": 9, "termination_reason": "submitted", "status": "passed"}, events)
        self.assertEqual(row["reasoning_tokens"], 100)
        self.assertEqual(row["reasoning_usage_status"], "complete")
        self.assertFalse(row["reasoning_zero"])
        metrics = summarize([row])
        self.assertEqual(metrics["schema_version"], 2)
        self.assertEqual(metrics["reasoning_usage_status"], "complete")
        self.assertEqual(metrics["mean_reasoning_tokens_per_response"], 50)
        self.assertEqual(metrics["mean_reasoning_tokens_per_episode"], 100)
        self.assertEqual(metrics["mean_tool_requests"], 9)
        self.assertEqual(metrics["model_stopped_without_submitting_ratio"], 0)

    def test_missing_usage_is_incomplete_and_not_silently_zero(self):
        row = episode_metrics({}, [{"type": "model_response", "usage": {}}])
        self.assertIsNone(row["reasoning_tokens"])
        self.assertIsNone(row["reasoning_zero"])
        self.assertFalse(row["reasoning_usage_complete"])
        self.assertEqual(row["reasoning_usage_status"], "incomplete")

    def test_unsupported_provider_usage_is_distinguished_from_incomplete(self):
        anthropic_events = [
            {"type": "model_response", "usage": {"input_tokens": 120, "output_tokens": 45}},
            {"type": "model_response", "usage": {"input_tokens": 140, "output_tokens": 30}},
        ]
        row = episode_metrics({"tool_requests": 8, "termination_reason": "submitted", "status": "passed"}, anthropic_events)
        self.assertEqual(row["reasoning_usage_status"], "unsupported")
        self.assertFalse(row["reasoning_usage_complete"])
        self.assertIsNone(row["reasoning_tokens"])

        partial_events = [
            {"type": "model_response", "usage": {"output_tokens_details": {"reasoning_tokens": 50}}},
            {"type": "model_response", "usage": {"input_tokens": 100, "output_tokens": 20}},
        ]
        partial_row = episode_metrics({"tool_requests": 8, "termination_reason": "submitted", "status": "passed"}, partial_events)
        self.assertEqual(partial_row["reasoning_usage_status"], "incomplete")

    def test_zero_reasoning_and_stopped_episodes_trip_circuit_breaker(self):
        rows = [
            {"reasoning_tokens": 0, "reasoning_usage_complete": True, "reasoning_usage_status": "complete",
             "reasoning_zero": True, "reasoning_response_count": 1,
             "tool_requests": 1, "termination_reason": "Model stopped without submitting",
             "stopped_without_submitting": True},
        ] * 3
        baseline = {"schema_version": 2, "mean_reasoning_tokens_per_episode": 500, "mean_tool_requests": 10}
        alert = assess(rows, baseline)
        self.assertEqual(alert["status"], "pause_and_alert")
        self.assertIn("many_zero_reasoning_episodes", alert["alerts"])
        self.assertIn("many_model_stops_without_submit", alert["alerts"])

    def test_healthy_early_batch_continues(self):
        rows = [
            {"reasoning_tokens": 400, "reasoning_usage_complete": True, "reasoning_usage_status": "complete",
             "reasoning_zero": False, "reasoning_response_count": 1,
             "tool_requests": 11, "termination_reason": "submitted", "stopped_without_submitting": False},
        ] * 3
        baseline = {"schema_version": 2, "mean_reasoning_tokens_per_episode": 500, "mean_tool_requests": 10}
        self.assertEqual(assess(rows, baseline)["status"], "continue")

    def test_multistep_small_per_response_reasoning_uses_per_episode_floor(self):
        # 5 responses x 40 tokens = 200 tokens/episode (>= 100 floor), even though per-response is 40 (< 100).
        rows = [
            {"reasoning_tokens": 200, "reasoning_usage_complete": True, "reasoning_usage_status": "complete",
             "reasoning_zero": False, "reasoning_response_count": 5,
             "tool_requests": 10, "termination_reason": "submitted", "stopped_without_submitting": False},
        ] * 3
        baseline = {"schema_version": 2, "mean_reasoning_tokens_per_episode": 250, "mean_tool_requests": 10}
        alert = assess(rows, baseline)
        self.assertEqual(alert["status"], "continue")
        self.assertEqual(alert["metrics"]["mean_reasoning_tokens_per_response"], 40)
        self.assertEqual(alert["metrics"]["mean_reasoning_tokens_per_episode"], 200)

    def test_legacy_baseline_is_rejected_with_clear_error(self):
        rows = [
            {"reasoning_tokens": 400, "reasoning_usage_complete": True, "reasoning_usage_status": "complete",
             "reasoning_zero": False, "reasoning_response_count": 1,
             "tool_requests": 10, "termination_reason": "submitted", "stopped_without_submitting": False},
        ] * 3
        with self.assertRaisesRegex(ValueError, "legacy process-health baseline"):
            assess(rows, {"mean_reasoning_tokens": 500, "mean_tool_requests": 10})

    def test_unsupported_reasoning_skips_floor_alert_with_warning_but_keeps_tool_gate(self):
        rows = [
            {"reasoning_tokens": None, "reasoning_usage_complete": False, "reasoning_usage_status": "unsupported",
             "reasoning_zero": None, "reasoning_response_count": 3,
             "tool_requests": 10, "termination_reason": "submitted", "stopped_without_submitting": False},
        ] * 3
        baseline = {"schema_version": 2, "reasoning_usage_status": "unsupported",
                    "mean_reasoning_tokens_per_episode": None, "mean_tool_requests": 10}
        alert = assess(rows, baseline)
        self.assertEqual(alert["status"], "continue")
        self.assertEqual(alert["alerts"], [])
        self.assertIn("reasoning_usage_unsupported", alert["warnings"])

        # Tool drop still trips circuit breaker even when reasoning is unsupported.
        dropped_rows = [{**rows[0], "tool_requests": 2}] * 3
        dropped_alert = assess(dropped_rows, baseline)
        self.assertEqual(dropped_alert["status"], "pause_and_alert")
        self.assertIn("tool_requests_dropped_from_probe", dropped_alert["alerts"])

    def test_anchor_gate_requires_scientific_and_review_success(self):
        rows = [{"complete_task_success": True, "observation_review_correct": True,
                 "process_metrics": {"reasoning_usage_complete": True, "reasoning_tokens": 300,
                    "reasoning_response_count": 1, "tool_requests": 12,
                    "termination_reason": "submitted", "stopped_without_submitting": False}}
                for _ in range(3)]
        self.assertEqual(probe_passes(rows), (True, []))
        rows[1]["complete_task_success"] = False
        passed, reasons = probe_passes(rows)
        self.assertFalse(passed)
        self.assertIn("probe_scientific_result_failed", reasons)

    def test_baseline_builder_requires_the_declared_anchor_strata(self):
        from tools.evaluation.build_process_baseline import build
        from pathlib import Path
        import json
        import tempfile
        rows = []
        for task, level in (("buffer_prep", "L1"), ("buffer_prep", "L3"),
                            ("venturi_meter_fault_diagnosis", "L1")):
            rows.append({"task": task, "difficulty": level, "complete_task_success": True,
                         "observation_review_correct": True,
                         "process_metrics": {"reasoning_tokens": 300, "reasoning_usage_complete": True,
                             "reasoning_response_count": 1, "reasoning_zero": False, "tool_requests": 12,
                             "termination_reason": "submitted", "stopped_without_submitting": False}})
        with tempfile.TemporaryDirectory() as folder:
            paths=[]
            for index,row in enumerate(rows):
                path=Path(folder)/f'{index}.json'
                path.write_text(json.dumps(row),encoding='utf-8')
                paths.append(path)
            baseline=build(paths)
        self.assertTrue(baseline["probe_passed"])
        self.assertEqual(baseline["schema_version"], 2)
        self.assertEqual(baseline["mean_reasoning_tokens_per_response"], 300)
        self.assertEqual(baseline["mean_reasoning_tokens_per_episode"], 300)


if __name__ == "__main__":
    unittest.main()
