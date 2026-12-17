"""Flush only bounded regular snapshots; refuse aliases and special files."""
import importlib.util
import os
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('evidence_fsync', ROOT/'debian/overlay/usr/local/lib/shield/fsync_evidence.py')
helper = importlib.util.module_from_spec(spec)
spec.loader.exec_module(helper)


class EvidenceFsyncTests(unittest.TestCase):
    def test_first_boot_with_missing_previous_files_preserves_current(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/'current').write_bytes(b'kernel evidence')
            helper.flush(tmp, ['current', 'previous'])
            self.assertEqual((root/'current').read_bytes(), b'kernel evidence')
            self.assertFalse((root/'previous').exists())

    def test_hardlinks_symlinks_fifo_and_oversized_files_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/'evidence').write_bytes(b'preserve')
            os.link(root/'evidence', root/'hardlink')
            (root/'symlink').symlink_to('evidence')
            os.mkfifo(root/'fifo')
            with (root/'oversized').open('wb') as f:
                f.truncate(2097153)
            for name in ('hardlink', 'symlink', 'fifo', 'oversized'):
                with self.subTest(name=name), self.assertRaises((OSError, ValueError)):
                    helper.flush(tmp, [name])
            self.assertEqual((root/'evidence').read_bytes(), b'preserve')

    def test_path_escape_and_missing_evidence_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            for names in ([], ['../outside'], ['/outside'], ['.'], ['absent']):
                with self.subTest(names=names), self.assertRaises(ValueError):
                    helper.flush(tmp, names)
