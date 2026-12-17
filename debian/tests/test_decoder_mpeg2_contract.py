import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]


class DecoderMpeg2ContractTests(unittest.TestCase):
    def test_picture_geometry_modes_references_and_matrices(self):
        self.compile_run(r'''
#include "decoder-mpeg2-contract.h"
#include <cassert>
int main() {
    VAPictureParameterBufferMPEG2 p{};VAIQMatrixBufferMPEG2 iq{};
    p.horizontal_size=128;p.vertical_size=80;p.f_code=0xffff;p.picture_coding_type=1;
    p.forward_reference_picture=VA_INVALID_SURFACE;p.backward_reference_picture=VA_INVALID_SURFACE;
    p.picture_coding_extension.bits.picture_structure=3;
    p.picture_coding_extension.bits.progressive_frame=1;
    p.picture_coding_extension.bits.frame_pred_frame_dct=1;
    p.picture_coding_extension.bits.is_first_field=1;
    auto valid=p;int output=0,ref=0,back=0;
    ShieldNv12Layout layout{};
    assert(shield_decoder_tiled_surface_layout(128,80,1,layout));
    auto check=[&](const void *forward=nullptr,const void *backward=nullptr) {
        return shield_mpeg2_picture_contract(p,iq,128,80,layout.pitch,layout.bytes,
            &output,forward,backward,layout.bytes,layout.bytes);
    };
    assert(check()==VA_STATUS_SUCCESS);
    for(unsigned type:{0u,4u,255u}) {p.picture_coding_type=type;assert(check()==VA_STATUS_ERROR_INVALID_PARAMETER);}
    p=valid;p.horizontal_size=130;assert(check()==VA_STATUS_ERROR_INVALID_PARAMETER);
    p=valid;p.horizontal_size=127;assert(check()==VA_STATUS_ERROR_INVALID_PARAMETER);
    p=valid;p.vertical_size=0;assert(check()==VA_STATUS_ERROR_INVALID_PARAMETER);
    p=valid;p.picture_coding_extension.bits.picture_structure=2;assert(check()==VA_STATUS_ERROR_UNIMPLEMENTED);
    p=valid;p.picture_coding_extension.bits.progressive_frame=0;assert(check()==VA_STATUS_ERROR_UNIMPLEMENTED);
    p=valid;p.picture_coding_extension.bits.frame_pred_frame_dct=0;assert(check()==VA_STATUS_ERROR_UNIMPLEMENTED);
    p=valid;p.picture_coding_extension.bits.concealment_motion_vectors=1;assert(check()==VA_STATUS_ERROR_UNIMPLEMENTED);
    p=valid;p.picture_coding_extension.bits.repeat_first_field=1;assert(check()==VA_STATUS_ERROR_UNIMPLEMENTED);
    p=valid;p.picture_coding_extension.value|=1u<<31;assert(check()==VA_STATUS_ERROR_INVALID_PARAMETER);
    p=valid;p.picture_coding_type=2;p.f_code=0x11ff;p.forward_reference_picture=7;
    assert(check(&ref)==VA_STATUS_SUCCESS);
    assert(check(&output)==VA_STATUS_ERROR_INVALID_SURFACE);
    assert(check()==VA_STATUS_ERROR_INVALID_SURFACE);
    p.f_code=0x10ff;assert(check(&ref)==VA_STATUS_ERROR_INVALID_PARAMETER);
    p.f_code=0x11ff;p.picture_coding_type=3;p.backward_reference_picture=8;
    p.f_code=0x1111;assert(check(&ref,&back)==VA_STATUS_SUCCESS);
    assert(check(&ref)==VA_STATUS_ERROR_INVALID_SURFACE);
    p=valid;iq.load_intra_quantiser_matrix=1;
    assert(check()==VA_STATUS_ERROR_INVALID_PARAMETER);
    memset(iq.intra_quantiser_matrix,8,64);assert(check()==VA_STATUS_SUCCESS);
    iq.load_chroma_intra_quantiser_matrix=1;memset(iq.chroma_intra_quantiser_matrix,9,64);
    assert(check()==VA_STATUS_ERROR_UNIMPLEMENTED);
    memset(iq.chroma_intra_quantiser_matrix,8,64);assert(check()==VA_STATUS_SUCCESS);
    iq.load_intra_quantiser_matrix=-1;assert(check()==VA_STATUS_ERROR_INVALID_PARAMETER);
    // FFmpeg may allocate to MB boundaries; coded716x236 fits720x240.
    iq={};p=valid;p.horizontal_size=716;p.vertical_size=236;
    assert(shield_decoder_tiled_surface_layout(720,240,1,layout));
    assert(shield_mpeg2_picture_contract(p,iq,720,240,layout.pitch,layout.bytes,
        &output,nullptr,nullptr,0,0)==VA_STATUS_SUCCESS);
}
''')

    def test_slice_metadata_and_start_code_bounds(self):
        self.compile_run(r'''
#include "decoder-mpeg2-contract.h"
#include <cassert>
int main() {
    uint8_t data[8]={0,0,1,1,8,0,0,0};
    VASliceParameterBufferMPEG2 p{};p.slice_data_size=8;
    p.slice_data_flag=VA_SLICE_DATA_FLAG_ALL;p.macroblock_offset=38;p.quantiser_scale_code=1;
    auto valid=p;
    auto check=[&] { return shield_mpeg2_slice_contract(p,data,8,128,80); };
    assert(check()==VA_STATUS_SUCCESS);
    for(int code:{-1,0,32,255}){p.quantiser_scale_code=code;assert(check()==VA_STATUS_ERROR_INVALID_PARAMETER);}
    p=valid;p.macroblock_offset=UINT32_MAX;assert(check()==VA_STATUS_ERROR_INVALID_PARAMETER);
    p=valid;p.slice_horizontal_position=8;assert(check()==VA_STATUS_ERROR_INVALID_PARAMETER);
    p=valid;p.slice_vertical_position=5;assert(check()==VA_STATUS_ERROR_INVALID_PARAMETER);
    p=valid;data[2]=0;assert(check()==VA_STATUS_ERROR_INVALID_PARAMETER);
    data[2]=1;data[3]=0xb3;assert(check()==VA_STATUS_ERROR_INVALID_PARAMETER);
    data[3]=1;data[4]=0;assert(check()==VA_STATUS_ERROR_INVALID_PARAMETER);
    data[4]=12;p.intra_slice_flag=1;p.macroblock_offset=47;assert(check()==VA_STATUS_ERROR_UNIMPLEMENTED);
    p=valid;data[4]=8;
    assert(shield_mpeg2_slice_contract(p,nullptr,8,128,80)==VA_STATUS_ERROR_INVALID_PARAMETER);
    assert(shield_mpeg2_slice_contract(p,data,4,128,80)==VA_STATUS_ERROR_INVALID_PARAMETER);
    assert(shield_mpeg2_slice_contract(p,data,UINT64_MAX,128,80)==VA_STATUS_ERROR_INVALID_PARAMETER);
}
''')

    def compile_run(self,code):
        with tempfile.TemporaryDirectory() as directory:
            p=Path(directory);(p/'test.cpp').write_text(code)
            result=subprocess.run(['c++','-std=c++17','-O2','-Wall','-Wextra','-Werror',
                '-I',str(ROOT/'debian'),'-I',str(ROOT/'build/decoder-research/sysroot/root/usr/include'),
                str(p/'test.cpp'),'-o',str(p/'test')],capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)
            subprocess.run([str(p/'test')],check=True,timeout=10)

    def test_actual_arm64_final_gate_before_engine_open(self):
        p=ROOT/'build/decoder-research/vaapi-contract-guarded'
        if not (p/'BUILD.json').is_file() or not shutil.which('qemu-aarch64'):
            self.skipTest('Contract candidate/QEMU not built')
        receipt=json.loads((p/'BUILD.json').read_text())
        for key,path in {
            'binary':p/'tegra_drv_video.so','contract_helper':ROOT/'debian/decoder-mpeg2-contract.h',
            'contract_test':ROOT/'debian/decoder-contract-api-check.cpp',
            'contract_mock':ROOT/'debian/decoder-contract-mock.cpp',
            'contract_patch':ROOT/'debian/patches/vaapi-tegra/0018-preflight-mpeg2-before-engine-open.patch',
            'main':p/'src/main.cpp','context':p/'src/context.h',
        }.items():
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),receipt['sha256'][key])
        run=subprocess.run(['qemu-aarch64','-L','/usr/aarch64-linux-gnu','-E',
            'LD_LIBRARY_PATH='+str(p)+':'+str(ROOT/'build/gpu-arm64-sysroot/root/usr/lib/aarch64-linux-gnu'),
            '-E','LD_PRELOAD='+str(p/'test-only-contract-mock.so'),str(p/'check-contract-api'),
            str(p/'tegra_drv_video.so')],env=os.environ,capture_output=True,text=True,timeout=20)
        self.assertEqual(run.returncode,0,run.stdout+run.stderr)
        self.assertIn('checked before stub engine open; malformed layouts stay host-only',run.stdout)
