"""Verify the local entry point cannot silently select the trusted oracle."""
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("numerical_local", ROOT / "tools/evaluation/run_numerical_local.py")
local = importlib.util.module_from_spec(spec)
spec.loader.exec_module(local)


class LocalNumericalEntryTests(unittest.TestCase):
    def test_candidate_is_required(self):
        with self.assertRaises(SystemExit) as raised:
            local.main(["--task", "circuit"])
        self.assertEqual(raised.exception.code, 2)

    def test_native_windows_is_rejected(self):
        with patch.object(local.sys, "platform", "win32"), self.assertRaises(SystemExit) as raised:
            local.main(["--task", "circuit", "--candidate", "unused.py"])
        self.assertEqual(raised.exception.code, 2)

    @unittest.skipUnless(sys.platform == "linux", "local entry requires Linux")
    def test_output_boundary_snapshot_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            candidate = root / "submission.py"
            content = b"def solve(lab): return {}\n"
            candidate.write_bytes(content)
            output = root / "runs" / "episode"
            args = ["--task", "circuit", "--candidate", str(candidate), "--output", str(output)]
            result = {"status": "failed", "valid": False, "passed": False,
                      "execution_mode": "isolated-candidate"}
            with patch.object(local, "ROOT", root), patch("phybench.robot_free.runner.run_episode", return_value=result) as run:
                self.assertEqual(local.main(args), 2)
                self.assertEqual(Path(run.call_args.kwargs["candidate_path"]).read_bytes(), content)
                self.assertEqual(run.call_args.kwargs["output_dir"], output)
                config = json.loads((output / "local-config.json").read_text())
                self.assertEqual(config["execution_mode"], "isolated-candidate")
                with self.assertRaises(FileExistsError):
                    local.main(args)
                with self.assertRaises(SystemExit):
                    local.main(args[:-1] + [str(root / "outside-runs")])
                self.assertEqual(run.call_count, 1)


if __name__ == "__main__":
    unittest.main()
