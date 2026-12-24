"""Frozen scoring source, bound configuration and canonical result status.

The complete package Python/JSON source is hashed conservatively: this covers
transitive helpers as well as evaluators. A changed helper starts a new identity.
Old runs are never reopened for writing, even when their seed matches.
"""
from __future__ import annotations
import ast
from functools import lru_cache
import hashlib
import json
import math
import os
from pathlib import Path
import zipfile

from .provenance import file_sha256, normalized_bytes

ROOT = Path(__file__).resolve().parents[1]
PROTOCOL = "evaluator-freeze-v2"

def _digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                    separators=(",", ":"), allow_nan=False).encode("utf-8")).hexdigest()

def _sources(root=None):
    root = ROOT if root is None else root
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in sorted(root.rglob("*"))
            if p.is_file() and p.suffix in {".py", ".json"} and "__pycache__" not in p.parts}

def _manifest(sources):
    return {
        name: hashlib.sha256(normalized_bytes(raw, Path(name).suffix)).hexdigest()
        for name, raw in sources.items()
    }

# Captured when scoring is imported; a live process cannot label old loaded
# evaluator functions with the digest of edited source files.
LOADED_MANIFEST = _manifest(_sources())
V2_ROOT = ROOT.with_name("phybench_v2")
LOADED_V2_MANIFEST = _manifest(_sources(V2_ROOT))

def _version(task_id):
    path = ROOT / "tasks" / task_id / "evaluator.py"
    if path.is_file():
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in tree.body:
            if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "EVALUATOR_VERSION" for t in node.targets):
                if isinstance(node.value, ast.Constant):
                    return str(node.value.value)
    return "standard-scoring-v4"

@lru_cache(maxsize=2)
def _stamped_manifest(stamps, root=None):
    root = ROOT if root is None else root
    return {name: file_sha256(root / name) for name, _, _ in stamps}

def _source_stamps(root=None):
    # DirEntry reuses enumeration metadata on Windows, avoiding repeated stat
    # calls for every file on every evaluation. Still enumerate on every call:
    # added, removed and edited sources must invalidate the cached manifest.
    files = []
    pending = [(str(ROOT if root is None else root), ())]
    while pending:
        directory, parts = pending.pop()
        with os.scandir(directory) as entries:
            for entry in entries:
                if entry.name == "__pycache__":
                    continue
                if entry.is_dir(follow_symlinks=False):
                    pending.append((entry.path, parts + (entry.name,)))
                elif entry.name.endswith((".py", ".json")) and entry.is_file():
                    name_parts = parts + (entry.name,)
                    # Match pathlib's platform-specific component ordering.
                    order = tuple(os.path.normcase(part) for part in name_parts)
                    stat = entry.stat()
                    files.append((order, "/".join(name_parts), stat.st_size, stat.st_mtime_ns))
    return tuple((name, size, mtime) for _, name, size, mtime in sorted(files))


def evaluator_identity(task_id, lab=None):
    from phybench.tasks import get_task
    stamps = _source_stamps()
    manifest = _stamped_manifest(stamps)
    shared = _stamped_manifest(_source_stamps(V2_ROOT), V2_ROOT)
    if manifest != LOADED_MANIFEST or shared != LOADED_V2_MANIFEST:
        raise RuntimeError("Scoring source changed in this process; restart before evaluating")
    config = getattr(lab, "_config", None)
    identity = {"schema_version": PROTOCOL, "task": task_id, "evaluator_version": _version(task_id),
                "source_files": manifest, "v2_source_files": shared, "bound_config_sha256": _digest(config),
                "normalization_version": "valid-status-json-v3",
                "shared_scoring_version": get_task(task_id).metadata.get("evaluation_protocol", "standard-scoring-v4"),
                "task_sha256": _digest({name: digest for name, digest in manifest.items()
                                        if name.startswith("tasks/" + task_id + "/")})}
    identity["sha256"] = _digest(identity)
    return identity

def preflight(output_dir):
    root = Path(output_dir)
    if any((root / name).exists() for name in ("result.json", "full_result.json", "evaluator-freeze.json")):
        raise FileExistsError("An existing episode cannot be overwritten or rescored in place; use a new output directory")

class FrozenEvaluator:
    def __init__(self, task_id, lab, output_dir):
        self.root = Path(output_dir)
        preflight(self.root)
        self.task_id, self.lab = task_id, lab
        self.identity = evaluator_identity(task_id, lab)
        self.seed = getattr(lab, "seed", None)
        self.root.mkdir(parents=True, exist_ok=True)
        # Exclusive create is also a cross-process ownership guard.
        with (self.root / "evaluator-freeze.json").open("x", encoding="utf-8") as stream:
            json.dump({**self.identity, "seed": self.seed, "bound_config": getattr(lab, "_config", None)},
                      stream, ensure_ascii=False, indent=2, allow_nan=False)
        with zipfile.ZipFile(self.root / "evaluator-source.zip", "x", compression=zipfile.ZIP_DEFLATED) as archive:
            for package, root, key in (("phybench", ROOT, "source_files"),
                                       ("phybench_v2", V2_ROOT, "v2_source_files")):
                sources = _sources(root)
                if _manifest(sources) != self.identity[key]:
                    raise RuntimeError("Source changed while freezing evaluator")
                for name, raw in sources.items():
                    archive.writestr(package + "/" + name, normalized_bytes(raw, Path(name).suffix))
        lab._frozen_evaluator = self

    def check(self):
        if evaluator_identity(self.task_id, self.lab) != self.identity or getattr(self.lab, "seed", None) != self.seed:
            raise RuntimeError("Frozen evaluator or seed changed; refusing to save a score")
        saved = json.loads((self.root / "evaluator-freeze.json").read_text(encoding="utf-8"))
        if saved["sha256"] != self.identity["sha256"] or saved["seed"] != self.seed:
            raise RuntimeError("Frozen evaluator manifest was changed")
        for name in ("result.json", "full_result.json"):
            path = self.root / name
            if path.is_file():
                previous = json.loads(path.read_text(encoding="utf-8"))
                previous = previous.get("result") if name == "full_result.json" else previous
                if previous is not None and (previous.get("evaluator_sha256") != self.identity["sha256"] or previous.get("seed") != self.seed):
                    raise RuntimeError("Existing result belongs to another evaluator or seed")

    def attach(self, result):
        self.check()
        return attach(result, self.task_id, self.lab, identity=self.identity)

def normalize(result):
    """valid is usability; passed is success; invalid never means a graded failure."""
    result["valid"] = bool(result.get("valid", False))
    result["passed"] = bool(result.get("passed", False)) and result["valid"]
    if result.get("status") in {"infra_error", "configuration_error", "evaluator_error"}:
        result.update(valid=False, passed=False)
    elif not result["valid"]:
        result["status"] = "invalid"
    else:
        result["status"] = "passed" if result["passed"] else "failed"
    if isinstance(result.get("score"), (int, float)) and not math.isfinite(result["score"]):
        raise ValueError("A score must be finite")
    non_finite = []
    def clean(value, path):
        if isinstance(value, float) and not math.isfinite(value):
            non_finite.append({"path": path, "value": str(value),
                               "reason": "Non-finite diagnostic value is represented as null."})
            return None
        if isinstance(value, dict):
            return {key: clean(item, path + "/" + str(key).replace("~", "~0").replace("/", "~1"))
                    for key, item in value.items()}
        if isinstance(value, (list, tuple)):
            return [clean(item, path + "/" + str(index)) for index, item in enumerate(value)]
        return value
    normalized = clean(result, "")
    if non_finite:
        normalized["non_finite_values"] = list(normalized.get("non_finite_values", [])) + non_finite
    # Keep the established top-level normalization contract, without changing
    # nested candidate answers, truth, or diagnostics owned by the caller.
    result.clear()
    result.update(normalized)
    return result

def attach(result, task_id, lab=None, *, identity=None):
    frozen = getattr(lab, "_frozen_evaluator", None)
    if frozen is not None:
        frozen.check()
        identity = frozen.identity
    identity = identity or evaluator_identity(task_id, lab)
    result.update(evaluator=identity, evaluator_sha256=identity["sha256"],
                  task_sha256=identity["task_sha256"],
                  evaluator_version=identity["evaluator_version"], seed=getattr(lab, "seed", None))
    return normalize(result)
