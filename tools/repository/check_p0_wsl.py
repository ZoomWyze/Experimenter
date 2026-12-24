"""Run only the eight WSL2-only checks. Refuse partial success or unisolated fallback."""
from __future__ import annotations

import os
from pathlib import Path
import platform
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]


def main():
    if sys.platform == "win32":
        # WSL maps the current project directory, including paths with Unicode.
        command = """
python_bin="${PHYBENCH_LOCAL_PYTHON:-}"
if [ -z "$python_bin" ]; then
    for candidate in "$HOME/.local/share/ai4s-experimenter/venv/bin/python" "$HOME/venvs/phybench/bin/python"; do
        if [ -x "$candidate" ]; then python_bin="$candidate"; break; fi
    done
fi
if [ ! -x "$python_bin" ]; then
    echo 'Set PHYBENCH_LOCAL_PYTHON to the project interpreter inside WSL2.' >&2
    exit 1
fi
exec "$python_bin" -B tools/repository/check_p0_wsl.py
"""
        distribution = os.environ.get("PHYBENCH_WSL_DISTRO", "Ubuntu-22.04")
        result = subprocess.run(["wsl.exe", "-d", distribution, "--cd", str(ROOT),
                                 "--exec", "bash", "-lc", command], cwd=ROOT,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        # WSL startup warnings may be UTF-16LE followed by UTF-8 test output.
        data = result.stdout
        while data.startswith(b"w\x00s\x00l\x00") and b"\n\x00" in data:
            warning, _, data = data.partition(b"\n\x00")
            print(warning.decode("utf-16le", errors="replace").strip())
        encoding = "utf-16le" if b"\x00" in data else "utf-8"
        print(data.decode(encoding, errors="replace").strip())
        return int(result.returncode != 0)
    if sys.platform != "linux" or "wsl2" not in platform.release().lower():
        raise SystemExit("WSL2 required")
    os.chdir(ROOT)
    sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tests/v2"), str(ROOT)]
    if sys.version_info < (3, 10):
        raise SystemExit("Python >= 3.10 required")
    import test_rc_diagnosis_contract_fixture as rc
    import test_v2_candidate_isolation as isolated
    loader = unittest.defaultTestLoader
    suite = loader.loadTestsFromTestCase(isolated.TestV2CandidateIsolation)
    suite.addTest(rc.TestRCDiagnosisContractFixture("test_registered_single_fault_repair_transition_parity"))
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    return int(not result.wasSuccessful() or bool(result.skipped) or result.testsRun < 8)


if __name__ == "__main__":
    sys.exit(main())
