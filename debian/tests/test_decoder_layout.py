import subprocess
import tempfile
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]


class DecoderLayoutTests(unittest.TestCase):
    def test_image_allocation_covers_every_advertised_plane_and_rejects_overflow(self):
        source = r'''
#include "decoder-nv12-layout.h"
#include <cassert>
int main() {
    ShieldNv12Layout layout;
    assert(shield_nv12_layout(128,72,layout));
    assert(layout.pitch==256 && layout.chroma_offset==20480 && layout.bytes==30720);
    // These are the last visible bytes read by an NV12 download. The old
    // width*height*3 allocation falls short of the chroma read for 128x72.
    for (unsigned w=1;w<=1025;w+=17) {
        for (unsigned h=1;h<=1081;h+=13) {
            assert(shield_nv12_layout(w,h,layout));
            assert(layout.pitch>=w && layout.pitch%256==0);
            assert(layout.chroma_offset>=layout.pitch*h);
            auto uv_rows=(h+1)/2, uv_bytes=((w+1)/2)*2;
            assert(layout.bytes>=uint64_t(layout.chroma_offset)+
                                uint64_t(layout.pitch)*(uv_rows-1)+uv_bytes);
        }
    }
    assert(!shield_nv12_layout(0,72,layout));
    assert(!shield_nv12_layout(128,0,layout));
    assert(!shield_nv12_layout(65536,72,layout));
    assert(!shield_nv12_layout(65535,65535,layout));
    assert(!shield_nv12_layout(0xffffffffu,0xffffffffu,layout));
}
'''
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary)
            (path/'check.cpp').write_text(source)
            subprocess.run(['c++','-std=c++17','-Wall','-Wextra','-Werror','-I',str(ROOT/'debian'),str(path/'check.cpp'),'-o',str(path/'check')],check=True,capture_output=True)
            subprocess.run([str(path/'check')],check=True,timeout=5)
