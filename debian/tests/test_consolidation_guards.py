"""Build/update entrypoints must refuse the host before making changes."""
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


class ConsolidationGuards(unittest.TestCase):
    def test_package_refresher_refuses_host(self):
        result = subprocess.run(['python3', str(ROOT/'debian/vm-refresh-packages.py')],
                                capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Disposable ARM64 QEMU guest required', result.stderr)

    def test_decoder_staging_refuses_non_build_root(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root/'etc').mkdir()
            (root/'etc/debian_version').write_text('13\n')
            result = subprocess.run(['python3', str(ROOT/'debian/stage-decoder-checkpoint.py'),
                                     str(root), str(root/'not-read.json'),str(root/'not-written.json')],
                                    capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('Offline build root required', result.stderr)
            self.assertFalse((root/'opt').exists())
            self.assertFalse((root/'not-written.json').exists())
