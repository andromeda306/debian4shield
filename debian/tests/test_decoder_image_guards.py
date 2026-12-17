import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[2]


class DecoderImageGuardTests(unittest.TestCase):
    def test_actual_arm64_image_api_validation_and_lifetime(self):
        output = ROOT / 'build/decoder-research/vaapi-image-guarded'
        if not (output / 'BUILD.json').is_file() or not shutil.which('qemu-aarch64'):
            self.skipTest('Optional guarded image candidate/QEMU not built')
        receipt = json.loads((output / 'BUILD.json').read_text())
        inputs = {
            'binary': output / 'tegra_drv_video.so',
            'image_guard_patch': ROOT / 'debian/patches/vaapi-tegra/0004-guard-image-downloads.patch',
            'image_api_test': ROOT / 'debian/decoder-image-api-check.cpp',
            'image_mock': ROOT / 'debian/decoder-image-mock.cpp',
        }
        for name, path in inputs.items():
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), receipt['sha256'][name],
                             'Guarded image candidate is stale: ' + name)
        result = subprocess.run([
            'qemu-aarch64', '-L', '/usr/aarch64-linux-gnu',
            '-E', 'LD_LIBRARY_PATH=' + str(ROOT / 'build/gpu-arm64-sysroot/root/usr/lib/aarch64-linux-gnu'),
            '-E', 'LD_PRELOAD=' + str(output / 'test-only-image-mock.so'),
            str(output / 'check-image-api'), str(output / 'tegra_drv_video.so'),
        ], env=os.environ, capture_output=True, text=True, timeout=20)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('handle retirement; hardware NOT tested', result.stdout)
