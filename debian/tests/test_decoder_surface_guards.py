import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
ROOT=Path(__file__).resolve().parents[2]

class DecoderSurfaceTests(unittest.TestCase):
    def test_wide_surface_layout_and_batch_budget(self):
        source=r'''
#include "decoder-surface-bounds.h"
#include <cassert>
#include <initializer_list>
int main() {
    ShieldNv12Layout layout{1,2,3};
    for (uint32_t w : {0u,1u,128u,130u,1920u,4096u,65280u,65281u,65535u,0xffffffffu})
      for (uint32_t h : {0u,1u,72u,74u,1080u,2160u,65535u,0xffffffffu})
        for (uint32_t n : {0u,1u,3u,16u,64u,65u,0xffffffffu}) {
          uint64_t pitch=(uint64_t(w)+255)&~255ull;
          uint64_t rows=(uint64_t(h)+15)&~15ull;
          uint64_t bytes=pitch*rows+pitch*(rows/2);
          bool expected=w&&h&&w<=65535&&h<=65535&&n&&n<=64&&pitch<=65535&&
                        bytes<=64ull*1024*1024&&bytes*n<=128ull*1024*1024;
          auto before=layout;
          assert(shield_decoder_surface_layout(w,h,n,layout)==expected);
          if(expected) assert(layout.pitch==pitch&&layout.bytes==bytes);
          else assert(layout.pitch==before.pitch&&layout.bytes==before.bytes);
        }
}
'''
        with tempfile.TemporaryDirectory() as temporary:
            p=Path(temporary)
            (p/'test.cpp').write_text(source)
            subprocess.run(['c++','-std=c++17','-Wall','-Wextra','-Werror','-I',str(ROOT/'debian'),str(p/'test.cpp'),'-o',str(p/'test')],check=True,capture_output=True)
            subprocess.run([str(p/'test')],check=True,timeout=5)

    def test_actual_arm64_surface_allocations_unwind_without_engine_access(self):
        p=ROOT/'build/decoder-research/vaapi-surface-guarded'
        if not (p/'BUILD.json').is_file() or not shutil.which('qemu-aarch64'):
            self.skipTest('Surface candidate/QEMU not built')
        receipt=json.loads((p/'BUILD.json').read_text())
        for name,path in {'binary':p/'tegra_drv_video.so',
                          'surface_patch':ROOT/'debian/patches/vaapi-tegra/0006-bound-surface-allocations.patch',
                          'surface_helper':ROOT/'debian/decoder-surface-bounds.h',
                          'surface_api_test':ROOT/'debian/decoder-surface-api-check.cpp',
                          'surface_mock':ROOT/'debian/decoder-surface-mock.cpp'}.items():
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),receipt['sha256'][name])
        result=subprocess.run(['qemu-aarch64','-L','/usr/aarch64-linux-gnu',
            '-E','LD_LIBRARY_PATH='+str(ROOT/'build/gpu-arm64-sysroot/root/usr/lib/aarch64-linux-gnu'),
            '-E','LD_PRELOAD='+str(p/'test-only-image-mock.so'),str(p/'check-surface-api'),str(p/'tegra_drv_video.so')],
            env=os.environ,capture_output=True,text=True,timeout=20)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        self.assertIn('partial allocation rollback and destruction; no engine accessed',result.stdout)
