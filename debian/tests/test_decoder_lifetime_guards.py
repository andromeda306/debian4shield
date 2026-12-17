import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import unittest
ROOT=Path(__file__).resolve().parents[2]

class DecoderLifetimeTests(unittest.TestCase):
    def test_actual_arm64_context_and_buffer_retirement(self):
        p=ROOT/'build/decoder-research/vaapi-lifetime-guarded'
        if not (p/'BUILD.json').is_file() or not shutil.which('qemu-aarch64'):
            self.skipTest('Lifetime candidate/QEMU not built')
        receipt=json.loads((p/'BUILD.json').read_text())
        for name,path in {'binary':p/'tegra_drv_video.so',
                          'lifetime_patch':ROOT/'debian/patches/vaapi-tegra/0007-retire-contexts-and-buffers.patch',
                          'lifetime_api_test':ROOT/'debian/decoder-lifetime-api-check.cpp'}.items():
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),receipt['sha256'][name])
        result=subprocess.run(['qemu-aarch64','-L','/usr/aarch64-linux-gnu',
            '-E','LD_LIBRARY_PATH='+str(ROOT/'build/gpu-arm64-sysroot/root/usr/lib/aarch64-linux-gnu'),
            '-E','LD_PRELOAD='+str(p/'test-only-image-mock.so'),str(p/'check-lifetime-api'),str(p/'tegra_drv_video.so')],
            env=os.environ,capture_output=True,text=True,timeout=20)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        self.assertIn('512 context/buffer retirement cycles',result.stdout)
        self.assertIn('no engine accessed',result.stdout)
