import os
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch


with patch.dict(os.environ, {"PHYBENCH_STUDIO_ACCESS_TOKEN": "test-token-" + "x" * 32}):
    from phybench.studio import server  # noqa: E402


class StudioServerTests(unittest.TestCase):
    def manager(self):
        manager = server.SessionManager.__new__(server.SessionManager)
        manager.sessions = {}
        manager.lock = threading.RLock()
        manager.base_config = server.OpenAIConfig(
            base_url="http://example.invalid/openai/v1",
            api_key="test-key",
            model="fake-model",
        )
        manager.allowed_models = (
            "fake-model",
            "gpt-5.6-sol",
            "gpt-5.6-terra",
            "gpt-5.6-luna",
        )
        manager.client = SimpleNamespace(config=SimpleNamespace(model="fake-model"))
        return manager

    def test_create_titration_session_applies_and_audits_difficulty(self):
        with tempfile.TemporaryDirectory() as directory:
            with (
                patch.object(server, "RUN_ROOT", Path(directory)),
                patch.object(server, "_post_json", return_value={"accepted": True}),
            ):
                session = self.manager().create("titration", 7, "l3", session_mode="interactive")

            self.assertEqual(session.benchmark_difficulty, "L3")
            self.assertEqual(session.lab.difficulty, "L3")
            # The level must not reach the model through file paths.
            self.assertNotRegex(session.output_dir.name, r"(?i)(^|-)l[1-4](-|$)")
            self.assertEqual(session.events[0]["benchmark_difficulty"], "L3")
            self.assertNotIn("L3", str(session.events[0]["agent_input"]))

    def test_unknown_difficulty_is_rejected(self):
        with self.assertRaises(ValueError):
            self.manager().create("circuit", 0, "L5", session_mode="interactive")

    def test_create_refraction_session_uses_task_owned_visual_lab(self):
        with tempfile.TemporaryDirectory() as directory:
            with (
                patch.object(server, "RUN_ROOT", Path(directory)),
                patch.object(server, "_post_json", return_value={"accepted": True}),
            ):
                session = self.manager().create("refraction", 9, "l2", session_mode="interactive")

        self.assertEqual(session.benchmark_difficulty, "L2")
        self.assertEqual(session.lab.task_id, "refraction")
        self.assertTrue(session.lab.visual_only)
        self.assertNotIn("L2", str(session.events[0]["agent_input"]))

    def test_model_selection_is_validated_and_persisted_per_session(self):
        with tempfile.TemporaryDirectory() as directory:
            selected_client = SimpleNamespace(
                config=SimpleNamespace(model="gpt-5.6-terra")
            )
            manager = self.manager()
            with (
                patch.object(server, "RUN_ROOT", Path(directory)),
                patch.object(server, "_post_json", return_value={"accepted": True}),
                patch.object(manager, "client_for_model", return_value=selected_client),
            ):
                session = manager.create("titration", 3, "L2", "gpt-5.6-terra", session_mode="interactive")

            self.assertIs(session.client, selected_client)
            self.assertEqual(session.events[0]["model"], "gpt-5.6-terra")
            self.assertIn("-gpt-5.6-terra-", session.output_dir.name)

        with self.assertRaises(ValueError):
            self.manager().create("titration", 0, "L1", "untrusted-model", session_mode="interactive")

    def test_captures_wait_for_the_configured_isaac_timeout(self):
        with tempfile.TemporaryDirectory() as directory:
            with (
                patch.object(server, "RUN_ROOT", Path(directory)),
                patch.object(server, "_post_json", return_value={"accepted": True}),
            ):
                session = self.manager().create("gravity", 0, "L1", session_mode="interactive")
            lab = session.lab
            lab.state_hypothesis("constant g", "same g at every height")
            lab.set_drop_height(1.0)
            lab.release_apple()
            arguments = {"view": "measurement", "capture_mode": "sequence", "frame_count": 36, "fps": 30}
            result = lab.observe(**arguments)
            with (
                patch.object(server, "CAPTURE_TIMEOUT_S", 300.0),
                patch.object(server, "_post_json", return_value={"accepted": True,
                             "observation": {"image_path": str(Path(directory) / "capture.png")}}) as post,
            ):
                session.send_scene("observe", arguments, result)
                session.send_scene("set_drop_height", {"height_m": 1.2}, lab.set_drop_height(1.2))
        timeouts = [call.kwargs["timeout"] for call in post.call_args_list]
        # Studio outwaits Isaac's own limit for a capture; other commands stay short.
        self.assertEqual(timeouts, [315.0, 3.0])

    def test_formal_admission_rejects_before_scene_session_or_disk_side_effects(self):
        manager = self.manager()
        with tempfile.TemporaryDirectory() as directory:
            with (patch.object(server, "RUN_ROOT", Path(directory)),
                  patch.object(server, "_recover_stale_scene") as recover,
                  patch.object(server, "get_robot_free_plugin") as factory,
                  patch.object(server, "_post_json") as post):
                with self.assertRaisesRegex(ValueError, "seed >= 1000"):
                    manager.create("titration", 7, "L3", session_mode="benchmark")
                recover.assert_not_called()
                factory.assert_not_called()
                post.assert_not_called()
                self.assertEqual(list(Path(directory).iterdir()), [])
                self.assertEqual(manager.sessions, {})

    def _run_start_chat_with_switch_error(self, error):
        with tempfile.TemporaryDirectory() as directory:
            with (
                patch.object(server, "RUN_ROOT", Path(directory)),
                patch.object(server, "_post_json", return_value={"accepted": True}),
            ):
                session = self.manager().create("titration", 7, "l1", session_mode="interactive")
            done = threading.Event()
            original_fail = session.agent.fail
            recorded = []

            def spy_fail(*args, **kwargs):
                recorded.append((args, kwargs))
                try:
                    return original_fail(*args, **kwargs)
                finally:
                    done.set()

            with (
                patch.object(session, "switch_scene", side_effect=error),
                patch.object(session.agent, "fail", side_effect=spy_fail),
                patch.object(server, "_post_json", return_value={"accepted": True}),
            ):
                session.start_chat("hello")
                self.assertTrue(done.wait(timeout=5.0))
                while session.busy:
                    threading.Event().wait(0.01)
            return session, recorded

    def test_start_chat_classifies_scene_transport_errors_as_image_transport(self):
        import urllib.error
        for exc in (
            TimeoutError("isaac timeout"),
            urllib.error.URLError("connection refused"),
            server.InfrastructureError("Isaac scene switch rejected"),
        ):
            with self.subTest(exc=type(exc).__name__):
                session, recorded = self._run_start_chat_with_switch_error(exc)
                self.assertEqual(len(recorded), 1)
                self.assertEqual(recorded[0][1].get("failure_class"), "image_transport")
                self.assertEqual(session.agent.failure_class, "image_transport")

    def test_start_chat_keeps_deterministic_scene_errors_non_retryable(self):
        for exc in (ValueError("bad scene_state"), RuntimeError("unexpected state")):
            with self.subTest(exc=type(exc).__name__):
                session, recorded = self._run_start_chat_with_switch_error(exc)
                self.assertEqual(len(recorded), 1)
                self.assertIsNone(recorded[0][1].get("failure_class"))
                self.assertEqual(session.agent.failure_class, "unclassified_environment")


if __name__ == "__main__":
    unittest.main()
