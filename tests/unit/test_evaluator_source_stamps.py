"""Source enumeration must retain live-change protection for evaluations."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from phybench.core import evaluator_freeze as freeze


class SourceStampsTests(unittest.TestCase):
    def test_same_sources_and_metadata_as_legacy_enumeration(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in ('b.py', 'a/values.json', 'a/ignored.txt',
                         'a/__pycache__/ignored.py', 'z/nested/source.py'):
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text('{}', encoding='utf8')
            expected = tuple((p.relative_to(root).as_posix(), p.stat().st_size,
                              p.stat().st_mtime_ns)
                             for p in sorted(root.rglob('*')) if p.is_file()
                             and p.suffix in {'.py', '.json'} and '__pycache__' not in p.parts)
            with patch.object(freeze, 'ROOT', root):
                self.assertEqual(freeze._source_stamps(), expected)

    def test_added_edited_and_deleted_sources_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'source.py'
            source.write_text('x=1', encoding='utf8')
            with patch.object(freeze, 'ROOT', root):
                loaded = freeze._manifest(freeze._sources())
                with patch.object(freeze, 'LOADED_MANIFEST', loaded):
                    freeze._stamped_manifest.cache_clear()
                    freeze.evaluator_identity('circuit')
                    original = source.stat()
                    source.write_text('x=2', encoding='utf8')
                    os.utime(source, ns=(original.st_atime_ns, original.st_mtime_ns + 10_000_000))
                    with self.assertRaisesRegex(RuntimeError, 'restart'):
                        freeze.evaluator_identity('circuit')
                    source.write_text('x=1', encoding='utf8')
                    freeze.evaluator_identity('circuit')
                    added = root / 'new.json'
                    added.write_text('{}', encoding='utf8')
                    with self.assertRaisesRegex(RuntimeError, 'restart'):
                        freeze.evaluator_identity('circuit')
                    added.unlink()
                    source.unlink()
                    with self.assertRaisesRegex(RuntimeError, 'restart'):
                        freeze.evaluator_identity('circuit')
            freeze._stamped_manifest.cache_clear()
