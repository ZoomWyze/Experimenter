"""Reproducible CPU review of every registered diagnosis task.

This does not call a model, launch Isaac, publish, or modify historical runs.
Use a new output directory for each review. All thresholds remain task-owned.
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import importlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]
from phybench.tasks import BUILTIN_TASKS


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf8")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inventory(tasks, out):
    if (out / "before").exists():
        raise FileExistsError("Use a new output directory; before/ is immutable")
    files = set()
    rows = []
    for task in tasks:
        folder = ROOT / task.package_dir
        owned = [p for base in (folder, ROOT / task.assets_dir)
                 for p in base.rglob("*") if p.is_file() and "__pycache__" not in p.parts]
        files.update(owned)
        files.add(ROOT / "docs/scientific-contracts" / (task.id + ".json"))
        rows.append(dict(task=task.id, metadata=task.metadata, stage=task.stage_path,
                         package=task.package_dir, assets=task.assets_dir,
                         source_files=[p.relative_to(ROOT).as_posix() for p in owned]))
    files.update(p for p in (ROOT / "docs").glob("*.md"))
    files.update(p for namespace in ("core", "robot_free", "studio")
                 for p in (ROOT / "src/phybench" / namespace).rglob("*")
                 if p.is_file() and p.suffix in (".py", ".json"))
    manifest = {}
    for source in sorted(files):
        if not source.is_file():
            continue
        relative = source.relative_to(ROOT)
        dest = out / "before" / relative
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, dest)
        manifest[relative.as_posix()] = digest(source)
    write(out / "before-manifest.json", manifest)
    write(out / "inventory.json", rows)
    (out / "git-status-before.txt").write_bytes(subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT))
    print("inventoried", len(tasks), "tasks; preserved", len(manifest), "files", flush=True)


def reference(tasks, out, seeds):
    rows = []
    for task in tasks:
        api = importlib.import_module(f"phybench.tasks.{task.id}.robot_free")
        for level in task.metadata["difficulties"]:
            for track, factory in (("cli", api.create_lab), ("visual-display-oracle", api.create_visual_lab)):
                for seed in seeds:
                    row = dict(task=task.id, version=task.metadata["version"], level=level, track=track, seed=seed)
                    try:
                        with tempfile.TemporaryDirectory() as tmp:
                            lab = factory(seed=seed, difficulty=level, output_dir=tmp)
                            api.reference_solve(lab)
                            result = api.evaluate_episode(lab, lab.submitted_answer)
                            row.update(success=result["passed"], outcome=result["outcome"],
                                       calls=lab._calls, truth=lab.truth(), answer=lab.submitted_answer,
                                       anomalies=list(lab._model.anomalies), infra_error=None)
                    except Exception:
                        row.update(success=False, exception=traceback.format_exc())
                    rows.append(row)
            print(task.id, level, sum(r["success"] for r in rows if r["task"] == task.id and r["level"] == level), flush=True)
            write(out / "reference-matrix.json", rows)
    return all(r["success"] for r in rows)


CERTIFICATES = {
    "ammeter_calibration_fault": ("first_two", "ammeter_exclusion"),
    "gas_seal_diagnosis": ("next_two", "gas_exclusion"),
    "venturi_meter_fault_diagnosis": ("next_two", "venturi_exclusion"),
    "ph_meter_fault": ("third_two", "ph_certificate"),
    "rc_circuit_fault": ("third_two", "rc_certificate"),
    "calorimeter_fault_diagnosis": ("fourth_two", "calorimeter"),
    "opamp_distortion_diagnosis": ("fourth_two", "opamp"),
    "coupled_assay_diagnosis": ("fifth_two", "assay_certificate"),
    "reactor_mixing_diagnosis": ("fifth_two", "reactor_certificate"),
    "fruit_amino_acid_diagnosis": ("last", "certificate"),
}
ERROR_KEYS = dict(ph_meter_fault="response_ph", rc_circuit_fault="leakage_ua",
                  calorimeter_fault_diagnosis="heat_loss_w", opamp_distortion_diagnosis="gain_relative",
                  coupled_assay_diagnosis="reporter_relative", reactor_mixing_diagnosis="pocket_relative",
                  fruit_amino_acid_diagnosis="matrix_relative")


def science(tasks, out, seeds):
    rows = []
    for task in tasks:
        group, name = CERTIFICATES[task.id]
        certificate = getattr(importlib.import_module(f"tools.evaluation.diagnosis_{group}_science"), name)
        api = importlib.import_module(f"phybench.tasks.{task.id}.robot_free")
        for level in ("L3", "L4"):
            for seed in seeds:
                row = dict(task=task.id, level=level, seed=seed)
                try:
                    with tempfile.TemporaryDirectory() as tmp:
                        lab = api.create_lab(seed=seed, difficulty=level, output_dir=tmp)
                        api.reference_solve(lab)
                        result = api.evaluate_episode(lab, lab.submitted_answer)
                        row.update(certificate(seed, level) if group == "last" else certificate(lab))
                        if task.id == 'opamp_distortion_diagnosis':
                            # The public answer is now a response program. Its
                            # per-output errors are normalized by current limits,
                            # not the retired native gain_relative metric.
                            row['corrected_domain_error'] = max(result['outcome']['errors'].values())
                            row['corrected_gate'] = 1.0
                            row['corrected_error_metric'] = 'current public maximum normalized response error'
                        elif task.id in ERROR_KEYS:
                            row["corrected_domain_error"] = result["outcome"]["errors"][ERROR_KEYS[task.id]]
                        row.setdefault("corrected_gate", .08)
                        row["reference_success"] = result["passed"]
                        row["passed"] = bool(result["passed"] and
                            row.get("baseline_certified_lower_bound", row["baseline_minimax_error"]) > row["baseline_gate"] and
                            row["corrected_domain_error"] <= row["corrected_gate"] and
                            row.get("corrected_normal_prediction_error", 0) <= row.get("normal_quantization_halfwidth", 0) + 1e-8)
                except Exception:
                    row.update(passed=False, exception=traceback.format_exc())
                rows.append(row)
            print(task.id, level, "certificates", sum(r["passed"] for r in rows if r["task"] == task.id and r["level"] == level), flush=True)
            write(out / "science-matrix.json", rows)
    return all(r["passed"] for r in rows)


def tests(tasks, out, seeds):
    names = ["tests.unit." + p.stem for p in sorted((ROOT / "tests/unit").glob("test_diagnosis*.py"))]
    names += ["tests.unit.test_task_conformance", "tests.unit.test_difficulty_blinding",
              "tests.unit.test_task_registry"]
    names = [n for n in names if (ROOT / (n.replace(".", "/") + ".py")).exists()]
    suite = unittest.defaultTestLoader.loadTestsFromNames(names)
    # The separate reference phase records the full task x level x track x seed
    # matrix. Avoid rerunning that matrix inside one aggregated TestCase.
    def selected(test):
        if isinstance(test, unittest.TestSuite):
            return unittest.TestSuite(x for item in test if (x := selected(item)) is not None)
        return None if test.id().endswith("TaskConformanceTests.test_reference_passes_every_level_on_both_tracks") else test
    suite = selected(suite)
    from tools.evaluation.run_identification_audit_tests import flatten
    ids = list(flatten(suite))
    write(out / "test-selection.json", dict(modules=names, test_ids=ids, unique_test_ids=sorted(set(ids)), excluded_redundant_matrix="TaskConformanceTests.test_reference_passes_every_level_on_both_tracks; covered by reference phase"))
    coverage = []
    def wrap(task_id, name, original):
        def factory(*args, **kwargs):
            lab = original(*args, **kwargs)
            coverage.append(dict(task=task_id, factory=name, level=lab.difficulty, seed=lab.seed))
            return lab
        return factory
    with contextlib.ExitStack() as stack:
        for task in tasks:
            api = importlib.import_module(f"phybench.tasks.{task.id}.robot_free")
            for name in ("create_lab", "create_visual_lab"):
                stack.enter_context(patch.object(api, name, wrap(task.id, name, getattr(api, name))))
        with (out / "unittest.log").open("w", encoding="utf8") as log:
            result = unittest.TextTestRunner(stream=log, verbosity=2).run(suite)
    write(out / "test-coverage.json", coverage)
    write(out / "test-results.json", dict(executions=result.testsRun, unique_test_ids=len(set(ids)),
          failures=[dict(id=t.id(), traceback=e) for t, e in result.failures],
          errors=[dict(id=t.id(), traceback=e) for t, e in result.errors],
          skipped=[dict(id=t.id(), reason=e) for t, e in result.skipped]))
    print("tests", result.testsRun, "failures", len(result.failures), "errors", len(result.errors), flush=True)
    return result.wasSuccessful()


def assets(tasks, out, seeds):
    # Reuse the task-owned scene builder audit, with diagnosis evaluation adapter.
    from tools.evaluation import identification_scene_audit as scene_audit
    from tools.evaluation import audit_identification_result_only as identification
    rows = []
    for task in tasks:
        api = importlib.import_module(f"phybench.tasks.{task.id}.robot_free")
        try:
            with patch.object(identification, "evaluate", api.evaluate_episode):
                row = scene_audit.audit(task, seeds[0], out)
        except Exception:
            row = dict(task=task.id, passed=False, exception=traceback.format_exc())
        rows.append(row)
        print(task.id, "scene", row["passed"], flush=True)
        write(out / "asset-matrix.json", rows)
    return all(r["passed"] for r in rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("inventory", "reference", "science", "tests", "assets"))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seeds", nargs="+", type=int, default=list(range(20)) + [71, 137, 503, 917])
    parser.add_argument("--tasks", nargs="+")
    args = parser.parse_args()
    tasks = [t for t in BUILTIN_TASKS.values() if t.metadata.get("task_type") == "diagnosis"]
    if args.tasks:
        assert set(args.tasks) <= {t.id for t in tasks}
        tasks = [t for t in tasks if t.id in args.tasks]
    assert all(0 <= seed < 1000 for seed in args.seeds), "Developer seeds must be 0..999"
    os.environ["PHYBENCH_CONFORMANCE_TASKS"] = ",".join(t.id for t in tasks)
    os.environ["PHYBENCH_ENABLED_TASKS"] = ",".join(t.id for t in tasks)
    os.environ.setdefault("PHYBENCH_STUDIO_ACCESS_TOKEN", "local-audit-" + "x" * 32)
    args.output.mkdir(parents=True, exist_ok=True)
    command_path = args.output / (args.phase + "-command.json")
    if command_path.exists():
        raise FileExistsError("Do not overwrite an existing phase invocation")
    record = dict(argv=sys.argv, cwd=str(Path.cwd()), interpreter=sys.executable,
                  tasks=[t.id for t in tasks], seeds=args.seeds, started_unix=time.time(),
                  tool_sha256=digest(Path(__file__)), no_model_calls=True, no_rtx=True)
    write(command_path, record)
    try:
        if args.phase == "inventory":
            inventory(tasks, args.output)
            ok = True
        else:
            ok = globals()[args.phase](tasks, args.output, args.seeds)
    except Exception:
        record["exception"] = traceback.format_exc()
        raise
    finally:
        record.update(elapsed_seconds=time.time() - record["started_unix"], exit_code=int(not locals().get("ok", False)))
        write(command_path, record)
    return record["exit_code"]


if __name__ == "__main__":
    raise SystemExit(main())
