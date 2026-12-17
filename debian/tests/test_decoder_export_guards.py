import hashlib
import json
import os
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


class DecoderExportTests(unittest.TestCase):
    def test_actual_arm64_export_refusal_has_no_fd_or_output_side_effect(self):
        folder = ROOT / 'build/decoder-research/vaapi-export-guarded'
        parent = ROOT / 'build/decoder-research/vaapi-reference-guarded'
        if not (folder/'BUILD.json').is_file() or not shutil.which('qemu-aarch64'):
            self.skipTest('Export candidate/QEMU not built')
        receipt = json.loads((folder/'BUILD.json').read_text())
        for name, path in {
            'binary': folder/'tegra_drv_video.so',
            'parent_binary': parent/'tegra_drv_video.so',
            'export_patch': ROOT/'debian/patches/vaapi-tegra/0014-refuse-unverified-surface-export.patch',
            'export_test': ROOT/'debian/decoder-export-api-check.cpp',
            'main': folder/'src/main.cpp',
        }.items():
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), receipt['sha256'][name])
        run = subprocess.run([
            'qemu-aarch64', '-L', '/usr/aarch64-linux-gnu', '-E',
            'LD_LIBRARY_PATH='+str(ROOT/'build/gpu-arm64-sysroot/root/usr/lib/aarch64-linux-gnu'),
            '-E', 'LD_PRELOAD='+str(parent/'test-only-image-mock.so'),
            str(folder/'check-export-api'), str(folder/'tegra_drv_video.so'),
        ], env=os.environ, capture_output=True, text=True, timeout=20)
        self.assertEqual(run.returncode, 0, run.stdout+run.stderr)
        self.assertIn('output untouched, no FD or engine request', run.stdout)
