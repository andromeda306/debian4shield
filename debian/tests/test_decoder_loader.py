from pathlib import Path
import os
import shutil
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[2]


class DecoderLoaderTests(unittest.TestCase):
    def test_arm64_plugin_resolves_and_rejects_invalid_displays(self):
        directory = ROOT / 'build/decoder-research/vaapi-headless'
        if not (directory / 'check-loader').is_file() or not shutil.which('qemu-aarch64'):
            self.skipTest('Optional decoder host build/QEMU unavailable')
        result = subprocess.run(['qemu-aarch64', '-L', '/usr/aarch64-linux-gnu',
            '-E', 'LD_LIBRARY_PATH='+str(ROOT/'build/gpu-arm64-sysroot/root/usr/lib/aarch64-linux-gnu'),
            str(directory/'check-loader'), str(directory/'tegra_drv_video.so')],
            env=os.environ, capture_output=True, text=True, timeout=20)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('invalid DRM displays rejected', result.stdout)

    def test_mocked_headless_profiles_and_descriptor_ownership(self):
        directory = ROOT / 'build/decoder-research/vaapi-headless'
        if not (directory / 'check-api').is_file() or not shutil.which('qemu-aarch64'):
            self.skipTest('Optional mocked decoder API build unavailable')
        result = subprocess.run(['qemu-aarch64', '-L', '/usr/aarch64-linux-gnu',
            '-E', 'LD_LIBRARY_PATH='+str(ROOT/'build/gpu-arm64-sysroot/root/usr/lib/aarch64-linux-gnu'),
            '-E', 'LD_PRELOAD='+str(directory/'test-only-mock-drm.so'),
            str(directory/'check-api'), str(directory/'tegra_drv_video.so')],
            env=os.environ, capture_output=True, text=True, timeout=20)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('hardware decode NOT tested', result.stdout)


if __name__ == '__main__':
    unittest.main()
