import hashlib,json,os,shutil,subprocess,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
class DecoderTiledLayoutTests(unittest.TestCase):
    def test_each_plane_reserves_full_two_gob_blocks(self):
        source=r'''
#include "decoder-tiled-surface-layout.h"
#include <cassert>
#include <initializer_list>
int main() {
 ShieldNv12Layout result{1,2,3};
 for(uint32_t w:{0u,1u,128u,130u,176u,716u,1920u,3840u,7680u,65280u,65535u,0xffffffffu})
  for(uint32_t h:{0u,1u,72u,74u,96u,236u,1080u,2160u,65535u,0xffffffffu})
   for(uint32_t n:{0u,1u,5u,6u,8u,64u,65u,0xffffffffu}) {
    uint64_t pitch=((uint64_t(w)+255)/256)*256;
    uint64_t luma_rows=((uint64_t(h)+15)/16)*16;
    uint64_t chroma_blocks=((luma_rows/2)+15)/16;
    uint64_t bytes=pitch*(luma_rows+16*chroma_blocks);
    bool expected=w&&h&&w<=65535&&h<=65535&&pitch<=65535&&n&&n<=64&&
                  bytes<=64ull*1024*1024&&bytes*n<=128ull*1024*1024;
    auto before=result;
    assert(shield_decoder_tiled_surface_layout(w,h,n,result)==expected);
    if(expected) assert(result.bytes==bytes&&result.chroma_offset==pitch*luma_rows);
    else assert(result.bytes==before.bytes&&result.chroma_offset==before.chroma_offset);
   }
 //4K Main10 is7680 byte-wide: five retained/current surfaces fit the
 //existing128MiB budget; a sixth must refuse without changing output.
 assert(shield_decoder_tiled_surface_layout(7680,2160,5,result));
 assert(result.bytes==24944640 && uint64_t(result.bytes)*5==124723200);
 auto safe=result;assert(!shield_decoder_tiled_surface_layout(7680,2160,6,result));
 assert(result.bytes==safe.bytes);
 assert(shield_decoder_tiled_surface_layout(716,236,1,result));
 assert(result.bytes==282624);
 assert(((276480+4095)/4096)*4096<result.bytes); // Even page rounding was short.
}
'''
        with tempfile.TemporaryDirectory() as temporary:
            p=Path(temporary);(p/'test.cpp').write_text(source)
            subprocess.run(['c++','-std=c++17','-Wall','-Wextra','-Werror','-I',str(ROOT/'debian'),str(p/'test.cpp'),'-o',str(p/'test')],check=True,capture_output=True)
            subprocess.run([str(p/'test')],check=True,timeout=5)

    def test_actual_arm64_allocations_distinguish_tiled_and_linear(self):
        p=ROOT/'build/decoder-research/vaapi-tiled-guarded'
        if not (p/'BUILD.json').is_file() or not shutil.which('qemu-aarch64'):
            self.skipTest('Tiled candidate/QEMU not built')
        receipt=json.loads((p/'BUILD.json').read_text())
        for name,path in {'binary':p/'tegra_drv_video.so','tiled_helper':ROOT/'debian/decoder-tiled-surface-layout.h','tiled_patch':ROOT/'debian/patches/vaapi-tegra/0010-size-tiled-chroma-blocks.patch','tiled_api_test':ROOT/'debian/decoder-tiled-api-check.cpp','tiled_observer':ROOT/'debian/decoder-tiled-observer.cpp'}.items():
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),receipt['sha256'][name])
        run=subprocess.run(['qemu-aarch64','-L','/usr/aarch64-linux-gnu','-E','LD_LIBRARY_PATH='+str(ROOT/'build/gpu-arm64-sysroot/root/usr/lib/aarch64-linux-gnu'),'-E','LD_PRELOAD='+str(p/'test-only-tiled-observer.so')+':'+str(p/'test-only-image-mock.so'),str(p/'check-tiled-api'),str(p/'tegra_drv_video.so')],env=os.environ,capture_output=True,text=True,timeout=20)
        self.assertEqual(run.returncode,0,run.stdout+run.stderr)
        self.assertIn('linear images unchanged; no engine accessed',run.stdout)
