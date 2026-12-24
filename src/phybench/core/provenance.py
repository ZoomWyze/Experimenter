"""Non-secret input fingerprints for private benchmark audit artifacts."""
from __future__ import annotations

import hashlib
import importlib.metadata
import json
import os
import platform
from functools import lru_cache
from pathlib import Path


TEXT_HASH_SUFFIXES = frozenset({
    ".py", ".json", ".usda", ".md", ".txt", ".yaml", ".yml", ".toml", ".cfg", ".ini", ".sh",
})


def normalized_bytes(raw: bytes, suffix: str) -> bytes:
    """Normalize CRLF -> LF for text sources so Windows and Linux hashes match."""
    if suffix.lower() in TEXT_HASH_SUFFIXES:
        return raw.replace(b"\r\n", b"\n")
    return raw


def file_sha256(path: Path) -> str:
    return hashlib.sha256(normalized_bytes(path.read_bytes(), path.suffix)).hexdigest()


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                     ensure_ascii=False).encode("utf-8")).hexdigest()


@lru_cache(maxsize=8)
def _tree_digest(root, stamps):
    return fingerprint({name: file_sha256(Path(root) / name)
                        for name, _, _ in stamps})


def tree_digest(root):
    if not root.is_dir():
        return None
    stamps = tuple((path.relative_to(root).as_posix(), path.stat().st_size, path.stat().st_mtime_ns)
                   for path in sorted(root.rglob("*")) if path.is_file()
                   and "__pycache__" not in path.parts and path.suffix != ".pyc")
    return _tree_digest(str(root), stamps)


def capture_provenance(contract=None):
    package = Path(__file__).resolve().parents[1]
    root = package.parent.parent
    versions = {}
    for name in ("numpy", "scipy", "Pillow", "usd-core"):
        try:
            versions[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            versions[name] = None
    overrides = {}
    for name in ("PHYBENCH_FRICTION_CONFIG", "PHYBENCH_COLLISION_CONFIG"):
        value = os.environ.get(name)
        if value:
            overrides[name] = hashlib.sha256(Path(value).read_bytes()).hexdigest()
    configured_manifest = os.environ.get("PHYBENCH_RELEASE_MANIFEST")
    manifest = Path(configured_manifest) if configured_manifest else root / "release-manifest.json"
    if configured_manifest and not manifest.is_file():
        raise FileNotFoundError("Configured release manifest is unavailable")
    return {"source_sha256": tree_digest(package), "assets_sha256": tree_digest(root / "assets"),
            "contract_sha256": fingerprint(contract) if contract is not None else None,
            "release_manifest_sha256": hashlib.sha256(manifest.read_bytes()).hexdigest() if manifest.is_file() else None,
            "image_digest": os.environ.get("PHYBENCH_IMAGE_DIGEST"),
            "python": platform.python_version(), "dependencies": versions,
            "config_overrides_sha256": overrides}
