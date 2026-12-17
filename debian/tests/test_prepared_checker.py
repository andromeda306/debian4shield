"""Factory identity checks must survive optimized Python; no VM/device access."""
import io
from pathlib import Path
import subprocess
import tarfile
import tempfile
import unittest
ROOT = Path(__file__).resolve().parents[2]

class PreparedCheckerTests(unittest.TestCase):
    def test_optimized_checker_rejects_factory_identity(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'build') as temporary:
            directory = Path(temporary)
            with tarfile.open(directory/'rootfs.tar', 'w') as archive:
                info = tarfile.TarInfo('./etc/machine-id')
                content = b'copied-live-machine-id\n'
                info.size = len(content)
                archive.addfile(info, io.BytesIO(content))
            result = subprocess.run(['python3','-O',str(ROOT/'debian/check-prepared-image.py'),str(directory)],
                                    capture_output=True,text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('Factory machine identity present',result.stderr)
            self.assertFalse((directory/'OFFLINE-CHECK.json').exists())
