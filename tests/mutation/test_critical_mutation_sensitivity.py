"""Run critical regression tests against isolated, deliberately mutated source."""
from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import pytest


ROOT = Path(__file__).resolve().parents[2]


class CriticalMutationSensitivityTests(unittest.TestCase):
    """Ensure high-risk regression tests fail when their guard is removed."""

    pytestmark = pytest.mark.mutation

    CASES = (
        (
            "phybench/core/result_only.py",
            "if valid and not scientific_checks:",
            "if False and valid and not scientific_checks:",
            "tests/unit/test_run_scope_guards.py::RunScopeGuardTests::test_empty_scientific_checks_has_a_distinct_configuration_error",
        ),
        (
            "phybench/core/admission.py",
            "if not development and seed < 1000:",
            "if False and not development and seed < 1000:",
            "tests/unit/test_run_scope_guards.py::RunScopeGuardTests::test_seed_boundaries",
        ),
        (
            "phybench/core/outcomes.py",
            "if self._submitted_answer is not None:",
            "if False and self._submitted_answer is not None:",
            "tests/unit/test_scorer_contracts.py::FreezeTests::test_first_accepted_submission_closes_simple_lab_calls",
        ),
        (
            "phybench/core/measurement_diagnosis.py",
            "return set(normalized)==expected_keys",
            "return set(normalized)!=expected_keys",
            "tests/unit/test_friction_result_only_review.py::FrictionResultOnlyReviewTests::test_reliability_review_matches_exact_fault_localization",
        ),
    )

    def test_critical_mutants_are_killed_by_their_regressions(self):
        for name, original, mutant, test_node in self.CASES:
            with self.subTest(mutant=name), tempfile.TemporaryDirectory(prefix="phybench-mutant-") as folder:
                source_root = Path(folder) / "src"
                shutil.copytree(ROOT / "src", source_root,
                                ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
                source_file = source_root / name
                self.assertTrue(source_file.is_file(), name)
                text = source_file.read_text(encoding="utf-8")
                self.assertEqual(text.count(original), 1, f"mutation target drifted in {source_file}")
                source_file.write_text(text.replace(original, mutant), encoding="utf-8")

                environment = os.environ.copy()
                inherited = environment.get("PYTHONPATH", "")
                environment["PYTHONPATH"] = str(source_root) + (os.pathsep + inherited if inherited else "")
                if name == "phybench/core/measurement_diagnosis.py":
                    probe = subprocess.run(
                        [sys.executable, "-c", "import phybench.core.measurement_diagnosis as m; print(m.__file__); print(open(m.__file__, encoding='utf-8').read().split('return set(normalized)', 1)[1].splitlines()[0])"],
                        cwd=ROOT,
                        env=environment,
                        capture_output=True,
                        text=True,
                        timeout=30,
                    )
                    self.assertEqual(probe.returncode, 0, probe.stderr)
                    self.assertIn(str(source_root), probe.stdout, probe.stdout)
                    self.assertIn("!=expected_keys", probe.stdout, probe.stdout)
                result = subprocess.run(
                    [sys.executable, "-m", "pytest", "-q", str(ROOT / test_node)],
                    cwd=ROOT,
                    env=environment,
                    capture_output=True,
                    text=True,
                    timeout=180,
                )
                output = result.stdout + result.stderr
                self.assertNotEqual(result.returncode, 0, f"regression survived mutant {name}\n{output}")
                self.assertIn(test_node.rsplit("::", 1)[-1], output,
                              f"mutant run did not execute its target regression: {name}\n{output}")
                self.assertRegex(output, r"\b1 failed\b",
                                 f"mutant run had no single targeted test failure: {name}\n{output}")


if __name__ == "__main__":
    unittest.main()
