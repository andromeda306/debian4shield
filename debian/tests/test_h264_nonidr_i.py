"""Narrow non-IDR-I opt-in and NAL/VA parameter agreement, without GPU access."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
class NonIdrITests(unittest.TestCase):
    @unittest.skipUnless(shutil.which('aarch64-linux-gnu-g++') and shutil.which('qemu-aarch64'),'ARM64 tools required')
    def test_nal_and_picture_guard(self):
        src=r'''
#include <cassert>
#include "decoder-h264-nonidr-i.h"
int main() {
 VAPictureParameterBufferH264 p{};
 for(auto &r:p.ReferenceFrames){r.picture_id=VA_INVALID_SURFACE;r.flags=VA_PICTURE_H264_INVALID;}
 assert(shield_h264_nal_contract(0x65,2,p));
 p.frame_num=9;p.pic_fields.bits.reference_pic_flag=1;p.CurrPic.flags=VA_PICTURE_H264_SHORT_TERM_REFERENCE;
 p.ReferenceFrames[0].picture_id=7;p.ReferenceFrames[0].flags=VA_PICTURE_H264_SHORT_TERM_REFERENCE;
 unsetenv("SHIELD_H264_NONIDR_I_TEST");
 assert(!shield_h264_nal_contract(0x61,2,p));
 setenv("SHIELD_H264_NONIDR_I_TEST","1",1);
 assert(!shield_h264_nal_contract(0x61,2,p));
 setenv("SHIELD_H264_HD_TEST","1",1);setenv("SHIELD_H264_BENCH_TEST","1",1);
 assert(shield_h264_nal_contract(0x61,2,p));
 assert(!shield_h264_nal_contract(0x65,2,p)); // IDR cannot retain prior references/frame number.
 assert(!shield_h264_nal_contract(0xe1,2,p)); // forbidden_zero_bit
 assert(!shield_h264_nal_contract(0x01,2,p)); // only the reviewed reference-I case
 p.pic_fields.bits.reference_pic_flag=0;assert(!shield_h264_nal_contract(0x61,2,p));
 p.pic_fields.bits.reference_pic_flag=1;p.frame_num=0;assert(!shield_h264_nal_contract(0x61,2,p));
 assert(shield_h264_nal_contract(0x01,1,p)); // existing non-reference B
 assert(!shield_h264_nal_contract(0x65,0,p));
}'''
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);(p/'check.cpp').write_text(src)
            subprocess.run(['aarch64-linux-gnu-g++','-std=c++17','-O2','-Wall','-Wextra','-Werror',
                            '-I'+str(ROOT/'debian'),'-I'+str(ROOT/'build/decoder-research/sysroot/root/usr/include'),
                            str(p/'check.cpp'),'-o',str(p/'check')],check=True,capture_output=True)
            subprocess.run(['qemu-aarch64','-L','/usr/aarch64-linux-gnu',str(p/'check')],check=True,capture_output=True)
