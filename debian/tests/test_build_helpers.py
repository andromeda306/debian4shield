from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from shield_build.debian_repository import package_index
from shield_build.fdt import properties

ROOT = Path(__file__).resolve().parents[2]


class BuildHelpersTests(unittest.TestCase):
    def test_verification_cannot_be_disabled_by_python_optimization(self):
        result = subprocess.run([sys.executable, '-O', '-c',
            'from shield_build.integrity import require; require(False, "rejected")'],
            capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('rejected', result.stderr)

    def test_truncated_or_out_of_bounds_fdt_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            file = Path(directory) / 'bad.dtb'
            file.write_bytes(b'\xd0\x0d\xfe\xed')
            with self.assertRaises(ValueError): properties(file)
            file.write_bytes(struct.pack('>10I', 0xd00dfeed, 40, 40, 40, 0, 17, 16, 0, 0, 1024))
            with self.assertRaises(ValueError): properties(file)

    @unittest.skipUnless((ROOT / 'build/gpu-firmware/InRelease').exists(), 'requires cached signed Debian firmware index')
    def test_cached_signed_index_verifies_offline(self):
        with patch('shield_build.debian_repository.download'):
            packages, digest = package_index(ROOT / 'build/gpu-firmware', 'non-free-firmware')
        self.assertEqual(len(digest), 64)
        self.assertEqual(packages['firmware-nvidia-graphics']['Architecture'], 'all')
