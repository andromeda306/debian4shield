import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


class DecoderBufferGuardTests(unittest.TestCase):
    def test_checked_product_and_slice_range_against_wide_arithmetic(self):
        source = r'''
#include "decoder-buffer-bounds.h"
#include <cassert>
int main() {
    size_t bytes = 123;
    assert(shield_decoder_buffer_bytes(65536,1024,bytes));
    assert(bytes == 67108864);
    assert(!shield_decoder_buffer_bytes(65536,65536,bytes));
    assert(!shield_decoder_buffer_bytes(0x80000000u,2,bytes));
    assert(!shield_decoder_buffer_bytes(0,1,bytes));
    assert(!shield_decoder_buffer_bytes(1,0,bytes));
    assert(bytes == 67108864);
    for (uint32_t offset : {0u,1u,255u,256u,65535u,0xfffffffeu,0xffffffffu}) {
        for (uint32_t length : {0u,1u,255u,256u,65535u,0xffffffffu}) {
            for (size_t size : {0ull,1ull,255ull,65536ull,4294967296ull}) {
                bool expected = length != 0 && uint64_t(offset)+length <= size;
                assert(shield_decoder_slice_range(offset,length,size) == expected);
            }
        }
    }
}
'''.replace('#include <cassert>', '#include <cassert>\n#include <initializer_list>')
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            (folder / 'test.cpp').write_text(source)
            subprocess.run(['c++', '-std=c++17', '-Wall', '-Wextra', '-Werror',
                            '-I', str(ROOT / 'debian'), str(folder / 'test.cpp'),
                            '-o', str(folder / 'test')], check=True, capture_output=True)
            subprocess.run([str(folder / 'test')], check=True, timeout=5)

    def test_actual_arm64_render_rejections_precede_engine_access(self):
        output = ROOT / 'build/decoder-research/vaapi-buffer-guarded'
        if not (output / 'BUILD.json').is_file() or not shutil.which('qemu-aarch64'):
            self.skipTest('Optional buffer-guarded candidate/QEMU not built')
        receipt = json.loads((output / 'BUILD.json').read_text())
        for name, path in {
            'binary': output / 'tegra_drv_video.so',
            'buffer_patch': ROOT / 'debian/patches/vaapi-tegra/0005-bound-render-buffers.patch',
            'buffer_helper': ROOT / 'debian/decoder-buffer-bounds.h',
            'buffer_api_test': ROOT / 'debian/decoder-buffer-api-check.cpp',
        }.items():
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), receipt['sha256'][name],
                             'Buffer candidate is stale: ' + name)
        result = subprocess.run([
            'qemu-aarch64', '-L', '/usr/aarch64-linux-gnu',
            '-E', 'LD_LIBRARY_PATH=' + str(ROOT / 'build/gpu-arm64-sysroot/root/usr/lib/aarch64-linux-gnu'),
            '-E', 'LD_PRELOAD=' + str(output / 'test-only-image-mock.so'),
            str(output / 'check-buffer-api'), str(output / 'tegra_drv_video.so'),
        ], env=os.environ, capture_output=True, text=True, timeout=20)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('failed-map handling; no engine submission', result.stdout)
