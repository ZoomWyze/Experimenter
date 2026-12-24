"""Prepare and verify complete releases without touching active services."""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import tarfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

DIRECTORIES = ("src/phybench", "src/phybench_v2", "tests", "tools", "deploy", "scripts", "assets", "docs", "videos", ".github")
TOP_FILES = ("README.md", "Makefile", "pyproject.toml", "uv.lock", ".gitignore", ".env.example")
SCHEMA = "ai4s-experimenter.release.v1"
# Old manifests are immutable evidence and remain readable after the rename.
READABLE_SCHEMAS = {SCHEMA, "benchtop.release.v1"}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def safe_name(name):
    path = PurePosixPath(name)
    if path.is_absolute() or ".." in path.parts or "\\" in name or ":" in name or path.as_posix() != name:
        raise ValueError("unsafe release path")


def release_id(files):
    return digest(json.dumps(files, sort_keys=True, separators=(",", ":")).encode())


def manifest_at(path):
    manifest = json.loads(Path(path).read_text(encoding="utf-8"))
    if manifest.get("schema") not in READABLE_SCHEMAS or not manifest.get("files"):
        raise ValueError("invalid release manifest")
    for name, expected in manifest["files"].items():
        safe_name(name)
        if not isinstance(expected, str) or len(expected) != 64:
            raise ValueError("invalid release digest")
    if manifest.get("release_id") != release_id(manifest["files"]):
        raise ValueError("release manifest digest mismatch")
    return manifest


def verify(source, manifest):
    actual = {}
    for path in sorted(source.rglob("*")):
        if path.is_symlink():
            raise ValueError("release contains a symlink")
        if path.is_file():
            actual[path.relative_to(source).as_posix()] = digest(path.read_bytes())
    if actual != manifest["files"]:
        raise ValueError("release files are missing, changed, or unlisted")
    return {"release_id": manifest["release_id"], "verified_files": len(actual)}


def create(root, output, *, kernel_only=False):
    root, output = root.resolve(), output.resolve()
    if output == root or (output.is_relative_to(root) and output.relative_to(root).parts[0] != "runs"):
        raise ValueError("release output must be outside source inputs, for example runs/releases/<id>")
    output.mkdir(parents=True, exist_ok=False)
    snapshot = output / "snapshot"
    snapshot.mkdir()
    paths = []
    for name in (("src/phybench", "src/phybench_v2") if kernel_only else DIRECTORIES):
        directory = root / name
        if directory.is_symlink():
            raise ValueError("release source directory is a symlink")
        paths.extend(path for path in directory.rglob("*")
                     if not any(part == "__pycache__" or part.endswith(".egg-info") for part in path.parts)
                     and path.suffix != ".pyc")
    if kernel_only:
        paths = [p for p in paths if p.suffix in {".py", ".json"}]
        paths.extend(root / name for name in (
            "tools/repository/prepare_release.py", "tools/repository/j_kernel_server.py",
            "tools/repository/j_native_check.py", "tools/repository/j_controls.json",
            "tools/evaluation/formal_50_tasks.json", "src/phybench_v2/registry.py"))
        if any(not p.is_file() for p in paths):
            raise ValueError("incomplete native kernel source")
    else:
        paths.extend(root / name for name in TOP_FILES if (root / name).is_file())
    files = {}
    for path in sorted(set(paths)):
        if path.is_symlink():
            raise ValueError("release source contains a symlink")
        if not path.is_file():
            continue
        relative = path.relative_to(root)
        if any(part in {".secrets", ".env", ".runtime", "runs"} for part in relative.parts):
            raise ValueError("private or generated directory in release inputs")
        if path.suffix in {".key", ".pem"}:
            raise ValueError("private key file in release inputs")
        data = path.read_bytes()
        target = snapshot / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        files[relative.as_posix()] = digest(data)
    for name, expected in files.items():
        if digest((root / name).read_bytes()) != expected:
            raise ValueError("source changed during preparation; create a fresh release")
    try:
        commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, stderr=subprocess.DEVNULL, text=True).strip()
        dirty = bool(subprocess.check_output(["git", "status", "--porcelain"], cwd=root, text=True))
    except (OSError, subprocess.CalledProcessError):
        commit, dirty = None, None
    manifest = {"schema": SCHEMA, "release_id": release_id(files), "files": files,
                "created_at": datetime.now(timezone.utc).isoformat(), "git_commit": commit, "git_dirty": dirty}
    if kernel_only:
        manifest["scope"] = "development-native-kernel"
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    verify(snapshot, manifest)
    with tarfile.open(output / "snapshot.tar.gz", "w:gz") as archive:
        for name in files:
            info = archive.gettarinfo(str(snapshot / name), arcname=name)
            info.mode = 0o755 if name.endswith(".sh") else 0o644
            with (snapshot / name).open("rb") as stream:
                archive.addfile(info, stream)
    return {**verify(snapshot, manifest), "output": str(output), "git_commit": commit}


def unpack(archive_path, manifest_path, output):
    manifest = manifest_at(manifest_path)
    output = output.resolve()
    if output.exists():
        raise FileExistsError("release destination already exists")
    with tarfile.open(archive_path) as archive:
        members = archive.getmembers()
        names = [member.name for member in members]
        if len(set(names)) != len(names) or set(names) != set(manifest["files"]):
            raise ValueError("archive membership differs from manifest")
        if sum(member.size for member in members) > 2 * 1024**3:
            raise ValueError("release archive exceeds size limit")
        for member in members:
            safe_name(member.name)
            if not member.isfile() or member.size > 256 * 1024**2:
                raise ValueError("release archive contains unsupported entry")
        output.mkdir(parents=True, exist_ok=False)
        for member in members:
            target = output / member.name
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.extractfile(member) as source, target.open("xb") as destination:
                shutil.copyfileobj(source, destination)
            target.chmod(member.mode & 0o777 & ~0o022)
    return verify(output, manifest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    build = sub.add_parser("create")
    build.add_argument("--root", type=Path, default=Path.cwd())
    build.add_argument("--output", type=Path, required=True)
    build.add_argument("--kernel-only", action="store_true", help="Native V2 development service only")
    check = sub.add_parser("verify")
    check.add_argument("--source", type=Path, required=True)
    check.add_argument("--manifest", type=Path, required=True)
    extract = sub.add_parser("unpack")
    extract.add_argument("--archive", type=Path, required=True)
    extract.add_argument("--manifest", type=Path, required=True)
    extract.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "create":
        result = create(args.root, args.output, kernel_only=args.kernel_only)
    elif args.command == "verify":
        result = verify(args.source, manifest_at(args.manifest))
    else:
        result = unpack(args.archive, args.manifest, args.output)
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
