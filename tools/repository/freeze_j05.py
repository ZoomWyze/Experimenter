"""Rebuild the private J technical baseline from archived, non-formal evidence.

Run from the repository root with PYTHONPATH=src:. and python -m tools.repository.freeze_j05.
"""
from collections import Counter
import argparse
import csv
from hashlib import sha256
from io import StringIO
import itertools
import json
from pathlib import Path

from tools.repository import prepare_release, verify_j_kernel, verify_j01_render
from tools.repository.verify_j_kernel import require
from tools.repository.f03_capture import RELEASE, LEVELS

RECHECK = ("buffer_prep", "conductometric_kinetics")
INPUTS = [
    "tools/repository/" + name for name in (
        "freeze_j05.py", "verify_j_kernel.py", "verify_j01_render.py", "j01_render.py",
        "j01_native_scene.py", "f03_capture.py", "update_current_status.py")
] + ["tools/repository/check_capabilities.py", "tools/evaluation/formal_matrix.py",
     "tools/evaluation/formal_tasks.py", "tools/evaluation/run_scope.py",
     "tools/evaluation/run_numerical_model.py", "tools/evaluation/run_studio_benchmark.py",
     "tools/evaluation/freeze_result_only_contracts.py",
     "tests/v2/test_j_development.py", "tests/unit/test_release_preparation.py", "tests/unit/test_j_evidence.py",
     "docs/current-status.md", "docs/v2_design/J_stage_v2_deployment.md", "pyproject.toml"]
RENDER_MANIFEST = Path("runs/release-staging/shanghai-current-20261223/manifest.json")


def read(path):
    return json.loads(path.read_bytes())


def encode(obj):
    return (json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n").encode()


def digest(path):
    h = sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def registry_recheck(root, task, version):
    count = 0
    for seed, level in itertools.product((0, 20), LEVELS):
        base = root / "registered-recheck" / task / str(seed) / level
        d = read(base / "private-result.json")
        assessment = read(base / "submission.json")["measurement_assessment"]
        flag = level in ("L2", "L4")
        require(d["version"] == version and d["seed"] == seed and d["difficulty"] == level
                and d["valid"] is True and d["passed"] is True
                and d["diagnostics"]["measurement_diagnosis_assessed"] is True
                and assessment["anomaly_detected"] is flag and bool(assessment["affected_readings"]) == flag,
                "registered recheck mismatch: " + str(base))
        count += 1
    return count


def check_render(root):
    archive = prepare_release.manifest_at(RENDER_MANIFEST)
    require(archive["release_id"] == RELEASE, "renderer version drift")
    assets = {p.as_posix(): digest(p) for p in Path("assets").rglob("*") if p.is_file()}
    require(assets and assets == {k: v for k, v in archive["files"].items() if k.startswith("assets/")},
            "asset drift")
    for receipt in root.glob("j01-*/worker*.sha256"):
        directory = receipt.with_suffix("")
        actual = {"./" + p.relative_to(directory).as_posix(): digest(p)
                  for p in directory.rglob("*") if p.is_file()}
        require(actual and directory.with_suffix(".tar").is_file(), "missing original capture")
        expected = {name: h for h, name in (line.split(None, 1) for line in receipt.read_text().splitlines())}
        require(actual == expected, "capture checksum mismatch: " + str(directory))
    capture = verify_j01_render.inspect(root)
    require(capture == read(root / "render-index.json"), "render index drift")
    return assets, capture


def inputs(root):
    release = prepare_release.manifest_at(root / "kernel/manifest.json")
    files = release["files"]
    require(release["scope"] == "development-native-kernel", "unexpected scope")
    prepare_release.verify(root / "kernel/snapshot", release)
    sources = {p.as_posix() for folder in ("src/phybench", "src/phybench_v2")
               for p in Path(folder).rglob("*") if p.is_file() and p.suffix in (".py", ".json")
               and "__pycache__" not in p.parts and not any(k.endswith(".egg-info") for k in p.parts)}
    require(sources == {k for k in files if k.startswith("src/")}, "source membership drift")
    comparison = verify_j_kernel.verify(root, all_seeds=True)
    require(comparison == read(root / "comparison-all.json"), "comparison drift")
    runtime = comparison["runtime"]
    live = read(root / "live.json")
    require(live["health"] == runtime == read(root / "server.json")["health"]
            and live["files"] == len(files) and live["interfaces"]["source"] == runtime["source"]
            and live["archive"] == digest(root / "kernel/snapshot.tar.gz"), "deployed version drift")
    for name, num in (("tests.log", 137), ("tests-final.log", 138), ("release-tests.log", 4), ("evidence-tests.log", 2)):
        log = (root / name).read_text(encoding="utf-8-sig")
        require(f"Ran {num} tests" in log and log.rstrip().endswith("OK"), "test log mismatch")
    assets, capture = check_render(root)
    frames = Counter(f["task"] for f in capture["records"])
    tasks = read(Path("tools/evaluation/formal_50_tasks.json"))["tasks"]
    plan = read(Path("tools/repository/j_controls.json"))
    capabilities = read(root / "capabilities.log")
    require(len(capabilities) == 50 and {c["task"] for c in capabilities} == set(tasks)
            and all(c["numeric_tools"] and c["visual_tools"] and c["scene_module"] for c in capabilities),
            "registered capability drift")
    registered = read(root / "registered-plan.json")
    require(registered["purpose"] == "development-fixture" and set(registered["tasks"]) == set(tasks)
            and registered["release_manifest_sha256"] == digest(root / "kernel/manifest.json")
            and len(registered["cells"]) == len({c["cell_id"] for c in registered["cells"]}) == 8000,
            "registered matrix drift")
    views = read(root / "registered-views.json")
    require(set(views) == set(tasks), "camera selection drift")
    for path in root.glob("j01-*/worker*/**/capture.json"):
        record = read(path)
        require(views[record["task"]] == record["views"], "registered views drift")
    summary = read(root / "verified/summary.json")["tasks"]
    native = live["interfaces"]["tasks"]
    checks = (root / "freeze-check.log").read_text(encoding="utf-8-sig").splitlines()
    require(set(checks) == {t + ": current contract verified" for t in tasks}, "contract checks")
    require(set(native) == set(tasks) == set(plan) == {p.stem for p in (root / "registered-contracts").glob("*.json")},
            "task selection drift")
    require(set(frames) == {t for t in tasks if plan[t]["wave"] == "J01"}
            and capture["frames"] == 200, "incomplete J01 coverage")
    index, grid = [], []
    for task in tasks:
        path = root / "registered-contracts" / (task + ".json")
        contract = read(path)
        require(contract["task"] == task and tuple(contract["implemented_levels"]) == LEVELS
                and set(contract["tracks"]) == {"cli", "visual"} and contract["source_manifest"]
                and all(files.get(k) == v for k, v in contract["source_manifest"].items()), "contract drift: " + task)
        impl = native[task]
        source = "src/" + impl["entry"].rsplit(".", 1)[0].replace(".", "/") + ".py"
        methods = impl["operations"]
        require("submit" in methods and all(op in methods for op, _ in plan[task]["actions"]), "tool drift")
        counts = summary[task]["counts"]
        paired = verify_j_kernel.paired_displays(root / "verified" / (task + ".jsonl"))
        require(counts["controls"] == 80 and counts["negative"] == 4
                and counts["L2_exposed"] == counts["L4_exposed"] == 20
                and counts.get("parameter_pairs") in (None, 20)
                and plan[task]["wave"] == summary[task]["wave"], "missing controls: " + task)
        version = contract["task_version"]
        require(version == registered["tasks"][task]["version"], "matrix task version drift")
        review = registry_recheck(root, task, version) if task in RECHECK else 0
        index.append(dict(wave=plan[task]["wave"], task=task, registered_version=version,
                          contract_sha256=digest(path), native_entry=impl["entry"], entry_sha256=files[source],
                          lab=impl["lab"], sc_pending=impl["sc_pending"], native_operations=" ".join(sorted(methods)),
                          server_matching_controls=counts["controls"], review_negatives=counts["negative"],
                          paired_displays=paired["pairs"], channels_compared=paired["channels"],
                          channel_changes=paired["changes"],
                          parameter_pairs=counts.get("parameter_pairs"), registered_rechecks=review,
                          j01_rtx_frames=frames[task], scientific_equivalence="unverified",
                          visual_acceptance="pending", formal_authorized=False))
        for track, level, seed in itertools.product(("cli", "visual"), LEVELS, range(20)):
            grid.append(dict(task=task, release=runtime["release"], track=track, level=level, seed=seed,
                             native_reference="not_run", host_control_matched=track == "cli",
                             render_probe=track == "visual" and seed == 0 and bool(frames[task])))
    require(len(grid) == 8000, "incomplete development plan")
    def key(c):
        return c["task"], c["track"], c["level"], c["seed"]
    require(set(map(key, grid)) == set(map(key, registered["cells"])), "matrix coverage drift")
    return index, grid, assets, comparison, capture


def table(rows):
    buf = StringIO(newline="")
    writer = csv.DictWriter(buf, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue().encode("utf-8-sig")


def build(root):
    index, grid, assets, comparison, capture = inputs(root)
    evidence = {}
    for path in sorted(root.rglob("*")):
        key = path.relative_to(root)
        if key.parts[0] == "j05" or key.parts[:2] == ("kernel", "snapshot") or "__pycache__" in key.parts:
            continue
        require(not path.is_symlink(), "symlink in archive")
        if path.is_file():
            evidence[key.as_posix()] = digest(path)
    products = {"tasks.csv": table(index), "development-plan.csv": table(grid),
                "assets.json": encode(assets), "evidence.json": encode(evidence),
                "native-interfaces.json": encode(read(root / "live.json")["interfaces"])}
    meta = dict(schema="benchtop.j05.development.v1", decision="technical_baseline_only",
                acceptance_prerequisite="waived_by_user_2026-12-23", expert_signatures_added=0,
                wave_review_completed=False, formal_authorized=False, formal_executed=False,
                model_requests=0, reference_policy_runs_native=0, registered_rechecks=16,
                formal_model=None, formal_budget=None, formal_seeds=None, formal_retries=None,
                development=dict(seeds=list(range(20)), max_actions=200, retries="keep_failed_attempts_separate",
                                 analysis="compare identical fixed actions within task, seed and level; normalize opaque IDs only"),
                comparison=comparison, renderer=RELEASE, render_summary={k:v for k,v in capture.items() if k!="records"},
                asset_count=len(assets), inputs={key:digest(Path(key)) for key in INPUTS+[RENDER_MANIFEST.as_posix()]},
                artifacts={k:sha256(v).hexdigest() for k,v in products.items()})
    products["baseline.json"] = encode(meta)
    return products


def freeze(root, check):
    products = build(root)
    target = root / "j05"
    if check:
        require({p.name for p in target.iterdir()} == set(products), "unexpected baseline files")
        for name, blob in products.items():
            require((target / name).read_bytes() == blob, "baseline drift: " + name)
    else:
        target.mkdir(exist_ok=False)
        for name, blob in products.items():
            with (target / name).open("xb") as stream:
                stream.write(blob)
    print("Checked" if check else "Created", sha256(products["baseline.json"]).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    freeze(args.root, args.check)
