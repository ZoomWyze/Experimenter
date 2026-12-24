import importlib.util
import io
import json
import tarfile
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("prepare_release", Path(__file__).resolve().parents[2] / "tools/repository/prepare_release.py")
release = importlib.util.module_from_spec(spec)
spec.loader.exec_module(release)


class ReleasePreparationTests(unittest.TestCase):
    def fixture(self, root):
        for name, data in {"src/phybench/__init__.py": "", "scripts/run.sh": "echo test\n",
                           "src/phybench_v2/registry.py": "# native registry",
                           ".secrets/key.env": "SECRET", ".env": "SECRET", "runs/old/data.json": "{}",
                           "assets/task/layout.usda": "#usda 1.0", "README.md": "example"}.items():
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(data, encoding="utf-8")

    def test_complete_snapshot_roundtrip_excludes_private_files_and_rejects_drift(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "root"
            self.fixture(root)
            output = Path(directory) / "release"
            release.create(root, output)
            manifest = release.manifest_at(output / "manifest.json")
            with tarfile.open(output / "snapshot.tar.gz") as archive:
                self.assertEqual(archive.getmember("scripts/run.sh").mode, 0o755)
            self.assertIn("scripts/run.sh", manifest["files"])
            self.assertIn("src/phybench_v2/registry.py", manifest["files"])
            self.assertFalse(any(name.startswith((".secrets", ".env", "runs")) for name in manifest["files"]))
            restored = Path(directory) / "restored"
            release.unpack(output / "snapshot.tar.gz", output / "manifest.json", restored)
            self.assertEqual(release.verify(restored, manifest)["verified_files"], 5)
            with self.assertRaises(FileExistsError):
                release.unpack(output / "snapshot.tar.gz", output / "manifest.json", restored)
            (restored / "scripts/run.sh").write_text("changed")
            with self.assertRaises(ValueError):
                release.verify(restored, manifest)

    def test_archive_cannot_escape_output_or_supply_links(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name, link in (("../escape", False), ("file", True)):
                archive = root / "bad.tar"
                info = tarfile.TarInfo(name)
                if link:
                    info.type, info.linkname = tarfile.SYMTYPE, "../escape"
                with tarfile.open(archive, "w") as stream:
                    stream.addfile(info, None if link else io.BytesIO())
                files = {name: release.digest(b"")}
                manifest = {"schema": release.SCHEMA, "files": files, "release_id": release.release_id(files)}
                (root / "manifest.json").write_text(json.dumps(manifest))
                with self.assertRaises(ValueError):
                    release.unpack(archive, root / "manifest.json", root / "output")
                self.assertFalse((root / "escape").exists())

    def test_output_inside_source_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.fixture(root)
            with self.assertRaises(ValueError):
                release.create(root, root / "src/release")

    def test_legacy_manifest_is_readable_without_rewriting_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            files = {"README.md": release.digest(b"historical evidence")}
            record = {"schema": "benchtop.release.v1", "files": files,
                      "release_id": release.release_id(files)}
            path = root / "manifest.json"
            path.write_text(json.dumps(record), encoding="utf-8")
            before = path.read_bytes()
            self.assertEqual(release.manifest_at(path), record)
            self.assertEqual(path.read_bytes(), before)
            record["schema"] = "unknown.release.v1"
            path.write_text(json.dumps(record), encoding="utf-8")
            with self.assertRaises(ValueError):
                release.manifest_at(path)
