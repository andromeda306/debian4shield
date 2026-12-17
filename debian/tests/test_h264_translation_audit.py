"""Compile actual dormant translation bodies against pure data-model stubs.

No DRM, kernel, firmware, channels, mappings or hardware codec is invoked.
Cross-ABI agreement is not proof of the Tegra firmware ABI.
"""
import json
import hashlib
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
PREFIX=r'''
#include <array>
#include <vector>
#include <cassert>
#include <cerrno>
#include <cstdio>
#include <cstring>
#include <cstddef>
#include <new>
#include <va/va.h>
#include "engine_headers/nvdec.h"
struct GemBuffer { size_t bytes=32768;size_t size()const{return bytes;} };
struct NvdecOp {
    struct H264 {
        VAPictureParameterBufferH264 picture_parameters{};
        VASliceParameterBufferH264 slice_parameters{};
        VAIQMatrixBufferH264 iq_matrix{};GemBuffer *references[16]{};
    } data;
    struct Surface {GemBuffer *bo=nullptr;unsigned width=128,height=80,pitch=256;} out;
    H264& h264(){return data;} const Surface& output()const{return out;}
    unsigned sliceDataLength()const{return 32;} unsigned numSlices()const{return 1;}
};
class NvdecDevice {
public:
    struct SlotManager {
        std::array<VASurfaceID,17> slots;
        SlotManager();void clean(const VAPictureH264*,size_t);int get(VASurfaceID,bool);
    } _slots;
    GemBuffer _history_bo{256*1024},_mbhist_bo{32768};
    int runH264(void*,NvdecOp&,std::vector<GemBuffer*>&);
};
'''
SLOT_MAIN=r'''
int main() {
    NvdecDevice::SlotManager table;
    assert(table.get(10,true)==0&&table.get(20,true)==1&&table.get(30,true)==2);
    VAPictureH264 refs[16]{};
    for(auto &r:refs){r.picture_id=VA_INVALID_SURFACE;r.flags=VA_PICTURE_H264_INVALID;}
    refs[0].picture_id=30;refs[0].flags=VA_PICTURE_H264_SHORT_TERM_REFERENCE;
    table.clean(refs,1);
    // Old bug compares reference[0] against slots[0] while visiting slot2.
    if(table.get(30,false)!=2)return 3;
    assert(table.get(10,false)==-1&&table.get(20,false)==-1);
    refs[0].flags=VA_PICTURE_H264_INVALID;table.clean(refs,1);
    assert(table.get(30,false)==-1);
    assert(table.get(VA_INVALID_SURFACE,true)==-1);
    for(unsigned i=0;i<17;++i)assert(table.get(100+i,true)==int(i));
    auto previous=table.slots;assert(table.get(999,true)==-1&&table.slots==previous);
    table.clean(nullptr,17);
    for(auto id:table.slots)assert(id==VA_INVALID_SURFACE);
}
'''
TRANSLATION_MAIN=r'''
int main() {
    NvdecDevice device;NvdecOp op;GemBuffer pictures[40];
    std::vector<GemBuffer*> surfaces;nvdec_h264_pic_s result{};
    auto &p=op.h264().picture_parameters;
    p.seq_fields.bits.chroma_format_idc=1;p.seq_fields.bits.frame_mbs_only_flag=1;
    p.picture_width_in_mbs_minus1=7;p.picture_height_in_mbs_minus1=4;
    p.pic_fields.bits.reference_pic_flag=1;
    for(unsigned i=0;i<96;++i)reinterpret_cast<uint8_t*>(op.h264().iq_matrix.ScalingList4x4)[i]=i+1;
    for(unsigned i=0;i<128;++i)reinterpret_cast<uint8_t*>(op.h264().iq_matrix.ScalingList8x8)[i]=i+1;
    for(unsigned frame=0;frame<40;++frame) {
        for(auto &ref:p.ReferenceFrames){ref={};ref.picture_id=VA_INVALID_SURFACE;ref.flags=VA_PICTURE_H264_INVALID;}
        p.CurrPic.picture_id=100+frame;p.CurrPic.flags=0;p.frame_num=frame;
        p.seq_fields.bits.direct_8x8_inference_flag=frame&1;
        p.num_ref_frames=frame?1:0;
        if(frame){p.ReferenceFrames[0].picture_id=99+frame;p.ReferenceFrames[0].flags=VA_PICTURE_H264_SHORT_TERM_REFERENCE;op.h264().references[0]=&pictures[frame-1];}
        op.out.bo=&pictures[frame];
        assert(device.runH264(&result,op,surfaces)==0);
        assert(result.CurrPicIdx<17&&result.CurrColIdx<17);
        assert(result.direct_8x8_inference_flag==(frame&1));
        assert(result.frame_mbs_only_flag==1);
        assert(surfaces.size()==17&&surfaces[result.CurrPicIdx]==&pictures[frame]);
        unsigned active=0;for(auto bo:surfaces)if(bo)++active;
        assert(active==(frame?2u:1u));
        if(frame)assert(surfaces[result.dpb[0].index]==&pictures[frame-1]);
        assert(!memcmp(result.WeightScale,op.h264().iq_matrix.ScalingList4x4,sizeof(result.WeightScale)));
        assert(!memcmp(result.WeightScale8x8,op.h264().iq_matrix.ScalingList8x8,sizeof(result.WeightScale8x8)));
    }
    auto slots=device._slots.slots;auto before=result;auto output=surfaces;
    p.num_ref_frames=17;
    assert(device.runH264(&result,op,surfaces)==-EINVAL);
    assert(!memcmp(&before,&result,sizeof(result))&&device._slots.slots==slots&&surfaces==output);
    p.num_ref_frames=1;p.ReferenceFrames[0].picture_id=999;
    assert(device.runH264(&result,op,surfaces)==-EINVAL);
    assert(!memcmp(&before,&result,sizeof(result))&&device._slots.slots==slots&&surfaces==output);
    p.num_ref_frames=0;p.bit_depth_luma_minus8=2;
    assert(device.runH264(&result,op,surfaces)==-EOPNOTSUPP);
    p.bit_depth_luma_minus8=0;p.pic_fields.bits.field_pic_flag=1;
    assert(device.runH264(&result,op,surfaces)==-EOPNOTSUPP);
    p.pic_fields.bits.field_pic_flag=0;p.CurrPic.picture_id=VA_INVALID_SURFACE;
    assert(device.runH264(&result,op,surfaces)==-EINVAL);
    assert(device.runH264(nullptr,op,surfaces)==-EINVAL);
    assert(sizeof(result)<=4096);
    uint64_t checksum=1469598103934665603ull;
    for(auto value:std::array<unsigned,3>{unsigned(sizeof(result)),unsigned(offsetof(nvdec_h264_pic_s,dpb)),unsigned(offsetof(nvdec_h264_pic_s,WeightScale))}) {
        checksum^=value;checksum*=1099511628211ull;
    }
    for(size_t i=0;i<sizeof(result);++i){checksum^=reinterpret_cast<const uint8_t*>(&result)[i];checksum*=1099511628211ull;}
    printf("{\"size\":%zu,\"dpb_offset\":%zu,\"scaling_offset\":%zu,\"checksum\":%llu}\n",
        sizeof(result),offsetof(nvdec_h264_pic_s,dpb),offsetof(nvdec_h264_pic_s,WeightScale),
        static_cast<unsigned long long>(checksum));
}
'''


class H264TranslationAuditTests(unittest.TestCase):
    def folder(self):
        p=ROOT/'build/decoder-research/vaapi-h264-audited'
        if not (p/'BUILD.json').is_file():self.skipTest('H264 audit candidate not built')
        receipt=json.loads((p/'BUILD.json').read_text())
        for name,path in {
            'binary':p/'tegra_drv_video.so','nvdec':p/'src/engines/nvdec.cpp',
            'nvdec_header':p/'src/engines/nvdec.h',
            'h264_patch':ROOT/'debian/patches/vaapi-tegra/0019-repair-disabled-h264-translation.patch',
        }.items():
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),receipt['sha256'][name])
        return p

    def code(self,folder,translation):
        text=(folder/'src/engines/nvdec.cpp').read_text()
        start=text.index('NvdecDevice::SlotManager::SlotManager()')
        stop=text.index('int NvdecDevice::runH264(',start) if translation is False else text.index('int NvdecDevice::run(NvdecOp& op)',start)
        return PREFIX+text[start:stop]+(TRANSLATION_MAIN if translation else SLOT_MAIN)

    def compile(self,code,folder,out,arm=False,legacy=False):
        source=out.with_suffix('.cpp');source.write_text(code)
        result=subprocess.run(['aarch64-linux-gnu-g++' if arm else 'c++','-std=c++17','-O2',
            '-Wall','-Wextra','-Werror',*(['-Wno-error=format'] if legacy else []),
            '-I',str(ROOT/'build/decoder-research/sysroot/root/usr/include'),
            '-I',str(folder/'src'),str(source),'-o',str(out)],capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stderr)

    def test_slot_regression_old_fails_and_new_retains_correct_slot(self):
        folder=self.folder()
        with tempfile.TemporaryDirectory(dir=ROOT/'build') as directory:
            directory=Path(directory)
            old=ROOT/'build/decoder-research/vaapi-contract-guarded'
            text=(old/'src/engines/nvdec.cpp').read_text()
            begin=text.index('NvdecDevice::SlotManager::SlotManager()')
            finish=text.index('void NvdecDevice::runH264(',begin)
            # Return3 before any old invalid-ID/array edge case can execute.
            # Old dormant diagnostics also have a size_t printf mismatch. Allow
            # that existing warning only for the red algorithm reproduction.
            self.compile(PREFIX+text[begin:finish]+SLOT_MAIN,old,directory/'old',legacy=True)
            red=subprocess.run([str(directory/'old')],capture_output=True,text=True,timeout=10)
            self.assertEqual(red.returncode,3)
            self.compile(self.code(folder,False),folder,directory/'new')
            subprocess.run([str(directory/'new')],check=True,capture_output=True,timeout=10)

    def test_native_and_arm64_translation_and_structure_agree(self):
        folder=self.folder()
        if not shutil.which('qemu-aarch64') or not shutil.which('aarch64-linux-gnu-g++'):
            self.skipTest('Optional ARM64 compiler/QEMU unavailable')
        with tempfile.TemporaryDirectory(dir=ROOT/'build') as directory:
            directory=Path(directory);code=self.code(folder,True)
            self.compile(code,folder,directory/'native')
            self.compile(code,folder,directory/'arm64',True)
            native=subprocess.run([str(directory/'native')],capture_output=True,text=True,timeout=10)
            arm=subprocess.run(['qemu-aarch64','-L','/usr/aarch64-linux-gnu',str(directory/'arm64')],capture_output=True,text=True,timeout=10)
            self.assertEqual(native.returncode,0,native.stderr)
            self.assertEqual(arm.returncode,0,arm.stderr)
            self.assertEqual(json.loads(native.stdout),json.loads(arm.stdout))

    def test_h264_engine_execution_gates_remain_in_place(self):
        folder=self.folder()
        main=(folder/'src/main.cpp').read_text()
        start=main.index('FUNC(EndPicture,');end=main.index('FUNC(SyncSurface,',start)
        self.assertLess(main.index('return VA_STATUS_ERROR_UNSUPPORTED_PROFILE;',start,end),
                        main.index('DRIVER_DATA->nvdec->open()',start,end))
        engine=(folder/'src/engines/nvdec.cpp').read_text()
        start=engine.index('int NvdecDevice::run(NvdecOp& op)')
        self.assertIn('if (op.codec() != NvdecCodec::MPEG2) return -EOPNOTSUPP;',engine[start:])

    def test_public_nvidia_packet_layout_matches_project_header(self):
        folder=self.folder()
        mesa=ROOT/'vendor/mesa-26.2.5'
        header=mesa/'src/nouveau/headers/nvidia/video/nvdec_drv.h'
        if not header.is_file():self.skipTest('Optional public NVIDIA header checkout unavailable')
        if not shutil.which('qemu-aarch64') or not shutil.which('aarch64-linux-gnu-g++'):
            self.skipTest('Optional ARM64 compiler/QEMU unavailable')
        with tempfile.TemporaryDirectory(dir=ROOT/'build') as directory:
            directory=Path(directory)
            code=self.code(folder,True)
            self.compile(code,folder,directory/'project')
            reference=subprocess.check_output([str(directory/'project')],text=True,timeout=10)
            # The separately maintained NVIDIA header gives semantic names to
            # the project's reserved encryption fields. Our clear-stream test
            # leaves them zero; it neither enables encryption nor claims T210
            # firmware compatibility from generic header agreement.
            code=code.replace('#include "engine_headers/nvdec.h"',
                              '#include "'+str(header)+'"')
            for arm in (False,True):
                out=directory/('public-arm64' if arm else 'public-native')
                self.compile(code,folder,out,arm)
                cmd=['qemu-aarch64','-L','/usr/aarch64-linux-gnu',str(out)] if arm else [str(out)]
                result=subprocess.run(cmd,capture_output=True,text=True,timeout=10)
                self.assertEqual(result.returncode,0,result.stderr)
                self.assertEqual(json.loads(reference),json.loads(result.stdout))
