import unittest
import os
import subprocess
import sys
from types import SimpleNamespace
from pathlib import Path
from unittest.mock import patch

with patch.dict(os.environ, {"PHYBENCH_STUDIO_ACCESS_TOKEN": "unit-test-token-0123456789abcdef0123456789"}):
    from phybench.studio.server import scene_matches_session

class SceneBindingTests(unittest.TestCase):
    def test_studio_test_imports_do_not_leak_access_token_environment(self):
        token_name = "PHYBENCH_STUDIO_ACCESS_TOKEN"
        environment = os.environ.copy()
        environment.pop(token_name, None)
        root = str(Path(__file__).resolve().parents[2])
        python_path = environment.get("PYTHONPATH", "")
        environment["PYTHONPATH"] = root + (os.pathsep + python_path if python_path else "")
        code = (
            "import os; key='PHYBENCH_STUDIO_ACCESS_TOKEN'; assert key not in os.environ; "
            "import tests.unit.test_studio_scene_binding; assert key not in os.environ; "
            "import tests.unit.test_studio_server; assert key not in os.environ"
        )
        result = subprocess.run([sys.executable, "-c", code], env=environment,
                                capture_output=True, text=True, timeout=20)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_only_ready_matching_task_and_session_can_display_video(self):
        session = SimpleNamespace(session_id="current", task_id="buffer_prep")
        valid = dict(ready=True, session_id="current", active_task="buffer_prep")
        self.assertTrue(scene_matches_session(valid, session))
        for changes in ({"ready":False}, {"session_id":"demo"}, {"active_task":"ammeter_calibration_fault"}):
            self.assertFalse(scene_matches_session({**valid, **changes}, session))
        self.assertFalse(scene_matches_session({}, session))
