"""Capture must preserve suspicious existing files, using only host fixtures."""
from pathlib import Path
import subprocess
import tempfile
import unittest
ROOT = Path(__file__).resolve().parents[2]

class ShutdownCaptureTests(unittest.TestCase):
    def test_oversized_or_wrong_mode_capture_is_preserved(self):
        for mode, size in ((0o640, 16), (0o600, 2097153)):
            with tempfile.TemporaryDirectory() as temporary:
                directory = Path(temporary)
                capture = directory / 'latest.log'
                with capture.open('wb') as stream:
                    stream.truncate(size)
                capture.chmod(mode)
                script = (ROOT / 'debian/shutdown/shield-shutdown-capture').read_text()
                script = script.replace('directory=/var/lib/shield-shutdown', 'directory=' + str(directory))
                result = subprocess.run(['bash', '-c', script], capture_output=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(b'anomalous shutdown capture', result.stderr)
                self.assertEqual(capture.stat().st_size, size)
                self.assertEqual(capture.stat().st_mode & 0o777, mode)
                self.assertFalse(list(directory.glob('.capture.*')))
