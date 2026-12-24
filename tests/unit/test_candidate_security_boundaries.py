"""Black-box regression checks for the Linux numerical candidate boundary."""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pytest

from phybench.robot_free.isolation import run_candidate
from phybench.tasks.titration.robot_free import create_lab

pytestmark = pytest.mark.security


class CandidateSecurityBoundaryTests(unittest.TestCase):
    def test_candidate_cannot_read_environment_private_file_or_open_network(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            secret = root / "private-truth.json"
            secret.write_text('{"answer":"DO_NOT_LEAK"}', encoding="utf-8")
            candidate = root / "solution.py"
            candidate.write_text(
                "import os, socket\n"
                f"PRIVATE = {str(secret)!r}\n"
                "def solve(lab):\n"
                "    env_blocked = 'PHYBENCH_TEST_SECRET' not in os.environ\n"
                "    try:\n"
                "        open(PRIVATE, encoding='utf-8').read()\n"
                "        file_blocked = False\n"
                "    except (OSError, PermissionError):\n"
                "        file_blocked = True\n"
                "    try:\n"
                "        connection = socket.socket(socket.AF_INET, socket.SOCK_STREAM)\n"
                "        connection.connect(('127.0.0.1', 9))\n"
                "        connection.close()\n"
                "        network_blocked = False\n"
                "    except OSError:\n"
                "        network_blocked = True\n"
                "    debug = lab.truth()\n"
                "    return {'env_blocked': env_blocked, 'file_blocked': file_blocked, "
                "'network_blocked': network_blocked, 'debug_blocked': not debug.get('success', False)}\n",
                encoding="utf-8",
            )
            lab = create_lab(seed=11, difficulty="L1", output_dir=root / "run")
            with patch.dict(os.environ, {"PHYBENCH_TEST_SECRET": "DO_NOT_LEAK"}):
                result = run_candidate(lab, candidate)

        self.assertEqual(result, {
            "env_blocked": True,
            "file_blocked": True,
            "network_blocked": True,
            "debug_blocked": True,
        })
        self.assertNotIn("DO_NOT_LEAK", json.dumps(result))


if __name__ == "__main__":
    unittest.main()
