"""A transient artifact-reader lock must not erase an experiment's result."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from phybench.core.durable import atomic_bytes

@unittest.skipUnless(os.name=='nt','Windows sharing violations only')
class DurableWindowsRetryTests(unittest.TestCase):
    def locked(self):
        error=PermissionError('sharing violation');error.winerror=32
        return error

    def test_transient_lock_publishes_same_bytes_and_cleans_temporary_file(self):
        with tempfile.TemporaryDirectory() as folder:
            target=Path(folder)/'usage.json';target.write_bytes(b'old')
            replace=os.replace;attempts=[]
            def publish(source,destination):
                attempts.append(Path(source).read_bytes())
                if len(attempts)<3:raise self.locked()
                replace(source,destination)
            with patch('phybench.core.durable.os.replace',side_effect=publish),patch('phybench.core.durable.time.sleep'):
                atomic_bytes(target,b'complete')
            self.assertEqual(attempts,[b'complete']*3)
            self.assertEqual(target.read_bytes(),b'complete')
            self.assertEqual(list(Path(folder).iterdir()),[target])

    def test_persistent_lock_is_bounded_and_preserves_prior_artifact(self):
        with tempfile.TemporaryDirectory() as folder:
            target=Path(folder)/'usage.json';target.write_bytes(b'old')
            with patch('phybench.core.durable.os.replace',side_effect=self.locked()) as replace,patch('phybench.core.durable.time.sleep'):
                with self.assertRaises(PermissionError):atomic_bytes(target,b'new')
            self.assertEqual(replace.call_count,6)
            self.assertEqual(target.read_bytes(),b'old')
            self.assertEqual(list(Path(folder).iterdir()),[target])

    def test_other_permission_error_is_not_hidden(self):
        with tempfile.TemporaryDirectory() as folder:
            with patch('phybench.core.durable.os.replace',side_effect=PermissionError('not a sharing violation')) as replace:
                with self.assertRaises(PermissionError):atomic_bytes(Path(folder)/'usage.json',b'new')
            self.assertEqual(replace.call_count,1)
