"""Actual ARM64 CPU-copy correctness with guards; no GPU or network access."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
ROOT=Path(__file__).resolve().parents[2]
class VicCopyRowsTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which('qemu-aarch64') and shutil.which('aarch64-linux-gnu-g++'),'ARM64 test tools required')
    def test_padded_planes_parallel_ranges_bounds_and_guards(self):
        with tempfile.TemporaryDirectory() as tmp:
            exe=Path(tmp)/'check'
            subprocess.run(['aarch64-linux-gnu-g++','-std=c++17','-O2','-pthread','-Wall','-Wextra','-Werror',
                            '-I'+str(ROOT/'debian'),str(ROOT/'debian/vic-copy-api-check.cpp'),'-o',str(exe)],check=True,capture_output=True)
            subprocess.run(['qemu-aarch64','-L','/usr/aarch64-linux-gnu',str(exe)],check=True,capture_output=True,timeout=15)
