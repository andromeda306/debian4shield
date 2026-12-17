import hashlib
import json
import os
import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


class DecoderOwnershipTests(unittest.TestCase):
    def candidate(self):
        folder = ROOT/'build/decoder-research/vaapi-ownership-guarded'
        if not (folder/'BUILD.json').is_file() or not shutil.which('qemu-aarch64'):
            self.skipTest('Ownership candidate/QEMU not built')
        return folder

    def test_actual_arm64_picture_ownership_and_threaded_retirement(self):
        folder = self.candidate()
        parent = ROOT/'build/decoder-research/vaapi-export-guarded'
        receipt = json.loads((folder/'BUILD.json').read_text())
        for name,path in {
            'binary': folder/'tegra_drv_video.so',
            'parent_binary': parent/'tegra_drv_video.so',
            'ownership_patch': ROOT/'debian/patches/vaapi-tegra/0015-own-picture-storage-and-serialize-api.patch',
            'ownership_test': ROOT/'debian/decoder-ownership-api-check.cpp',
            'serialization_mock': ROOT/'debian/decoder-serialization-mock.cpp',
            'main': folder/'src/main.cpp',
            'buffer': folder/'src/buffer.h',
            'context': folder/'src/context.h',
        }.items():
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),receipt['sha256'][name])
        preload = str(folder/'test-only-serialization-mock.so')+':'+str(
            ROOT/'build/decoder-research/vaapi-reference-guarded/test-only-image-mock.so')
        run = subprocess.run([
            'qemu-aarch64','-L','/usr/aarch64-linux-gnu','-E',
            'LD_LIBRARY_PATH='+str(ROOT/'build/gpu-arm64-sysroot/root/usr/lib/aarch64-linux-gnu'),
            '-E','LD_PRELOAD='+preload,
            str(folder/'check-ownership-api'),str(folder/'tegra_drv_video.so'),
        ],env=os.environ,capture_output=True,text=True,timeout=30)
        self.assertEqual(run.returncode,0,run.stdout+run.stderr)
        self.assertIn('picture storage ownership, replacement, teardown and threaded API retirement',run.stdout)
        self.assertIn('no engine opened',run.stdout)

    def test_every_entrypoint_participates_in_serialization(self):
        source = (self.candidate()/'src/main.cpp').read_text()
        entrypoints = re.findall(r'^FUNC\((\w+),?[^\{]*\n\{\n([^\n]*)',source,re.M)
        self.assertEqual(len(entrypoints),47)
        for name,first in entrypoints:
            self.assertEqual(first.strip(),'SHIELD_API_GUARD;',name)
        self.assertIn('std::recursive_mutex shield_api_mutex',source)
        init = source.split('extern "C" VAStatus __vaDriverInit_1_0',1)[1]
        self.assertIn('std::lock_guard<std::recursive_mutex> api_guard(shield_api_mutex);',init)
