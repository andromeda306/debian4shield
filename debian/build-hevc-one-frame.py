#!/usr/bin/env python3
"""Build an embedded-input, one-job HEVC executable. Never run on hardware here."""
import argparse,hashlib,json,shutil,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def replace(source,old,new):
 if source.count(old)!=1:raise ValueError('Source anchor changed: '+old[:100])
 return source.replace(old,new)
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for key in ('picture','syntax','output'):p.add_argument('--'+key,type=Path,required=True)
 a=p.parse_args();picture=a.picture.resolve(strict=True);syntax=a.syntax.resolve(strict=True);out=a.output.resolve()
 if any(not x.is_relative_to(ROOT/'build') for x in (picture,syntax,out)) or out.exists():p.error('Build inputs and fresh output required')
 parent=ROOT/'build/vic-research/session-20261116/driver-long';receipt=json.loads((parent/'BUILD.json').read_text())
 for name,sha in receipt['sha256'].items():
  if digest(ROOT/name)!=sha:raise ValueError('Parent changed: '+name)
 audit=json.loads((picture/'TRANSLATION.json').read_text());config=(picture/'arm64.bin').read_bytes();payload=(syntax/'slice.bin').read_bytes()
 assert audit['status']=='PASS_HOST_TRANSLATION_ONLY' and digest(picture/'arm64.bin')==audit['rows'][1]['sha256']
 assert len(config)==276 and len(payload)==7510 and hashlib.sha256(payload).hexdigest()=='37eda539e9ea462e17bfebbd862424b83d4e6df2e8445bb08caa9d35c847f303'
 out.mkdir(parents=True);shutil.copytree(parent/'src',out/'src')
 embedded='// Embedded host-reviewed one-IDR inputs. No general HEVC support.\n#pragma once\n'
 for name,data in [('hevc_picture',config),('hevc_slice',payload)]:embedded+='static const unsigned char '+name+'[]={'+','.join(map(str,data))+'};\n'
 (out/'src/hevc-known-inputs.h').write_text(embedded)
 h=out/'src/engines/nvdec.h';s=h.read_text();s=replace(s,'    H264\n','    H264,\n    HEVC\n');s=replace(s,'    MPEG2 &mpeg2() {','    std::array<uint8_t,276> &hevcConfig() { return _hevc_config; }\n\n    MPEG2 &mpeg2() {');s=replace(s,'    MPEG2 _mpeg2;','    std::array<uint8_t,276> _hevc_config{};\n    MPEG2 _mpeg2;');s=replace(s,'    unsigned _h264_test_count = 0;','    unsigned _h264_test_count = 0;\n    unsigned _hevc_test_count = 0;\n    std::unique_ptr<GemBuffer> _hevc_scratch, _hevc_aux;');h.write_text(s)
 cpp=out/'src/engines/nvdec.cpp';s=cpp.read_text();s='#include "../hevc-known-inputs.h"\n'+s
 s=replace(s,'    } else if (op.codec()==NvdecCodec::MPEG2) {','''    } else if (op.codec()==NvdecCodec::HEVC) {
        const char *flag=std::getenv("SHIELD_HEVC_ONE_IDR_TEST");
        if (!flag || std::strcmp(flag,"1") || _hevc_test_count++ ||
            op.numSlices()!=1 || op.sliceDataLength()!=sizeof(hevc_slice) ||
            op.output().width!=192 || op.output().height!=192 || op.output().pitch!=256 ||
            !op.output().bo || op.output().bo->size()<73728 || !op.sliceData() ||
            op.sliceData()->size()<sizeof(hevc_slice) ||
            std::memcmp(op.hevcConfig().data(),hevc_picture,sizeof(hevc_picture))) return -EOPNOTSUPP;
        void *input=op.sliceData()->map();
        if (!input || std::memcmp(input,hevc_slice,sizeof(hevc_slice))) return -EINVAL;
        _hevc_scratch=std::make_unique<GemBuffer>(_dev);
        _hevc_aux=std::make_unique<GemBuffer>(_dev);
        if (_hevc_scratch->allocate(880640) || _hevc_aux->allocate(4096)) return -ENOMEM;
        void *scratch=_hevc_scratch->map();void *aux=_hevc_aux->map();
        if (!scratch || !aux) return -EFAULT;
        std::memset(scratch,0,880640);std::memset(aux,0,4096);
        static_cast<uint16_t*>(aux)[0]=6;static_cast<uint16_t*>(aux)[1]=6;
        expected=0; // HEVC reference validates error fields, not H264 block counters.
    } else if (op.codec()==NvdecCodec::MPEG2) {''')
 s=replace(s,'    case NvdecCodec::H264:\n        application_id', '''    case NvdecCodec::HEVC:
        application_id=NVC5B0_SET_APPLICATION_ID_ID_HEVC;
        codec_type=NVC5B0_SET_CONTROL_PARAMS_CODEC_TYPE_HEVC;
        std::memset(c,0,_config_bo.size());std::memcpy(c,hevc_picture,sizeof(hevc_picture));
        surfaces.assign(17,op.output().bo);
        break;
    case NvdecCodec::H264:
        application_id''')
 s=replace(s,'    M(NVC5B0_SET_SLICE_OFFSETS_BUF_OFFSET, 0xdeadbeef);\n    BO(op.sliceDataOffsets(), 0, false);','''    if(op.codec()!=NvdecCodec::HEVC) {
        M(NVC5B0_SET_SLICE_OFFSETS_BUF_OFFSET, 0xdeadbeef);
        BO(op.sliceDataOffsets(), 0, false);
    }''')
 s=replace(s,'    M(NVC5B0_SET_NVDEC_STATUS_OFFSET, 0xdeadbeef);','''    if(op.codec()==NvdecCodec::HEVC) {
        M(0x580,0xdeadbeef);BO(_hevc_aux.get(),0x900,false); // scaling list (disabled)
        M(0x584,0xdeadbeef);BO(_hevc_aux.get(),0,false); // tile sizes
        M(0x588,0xdeadbeef);BO(_hevc_scratch.get(),39168,true); // filter
        M(NVC5B0_SET_COLOC_DATA_OFFSET,0xdeadbeef);BO(_hevc_scratch.get(),0,true);
    }
    M(NVC5B0_SET_NVDEC_STATUS_OFFSET, 0xdeadbeef);''')
 s=replace(s,'    const bool valid = shield_decoder_status_ok(snapshot.mbs_correctly_decoded,\n        snapshot.mbs_in_error, snapshot.error_status, snapshot.slice_header_error_code, expected);','''    const bool valid = op.codec()==NvdecCodec::HEVC ?
        (target[2]>0 /* byte8 is cycle_count in the pinned NVIDIA header */ &&
         !snapshot.mbs_in_error && !snapshot.error_status && !snapshot.slice_header_error_code) :
        shield_decoder_status_ok(snapshot.mbs_correctly_decoded,
        snapshot.mbs_in_error, snapshot.error_status, snapshot.slice_header_error_code, expected);
    if(op.codec()==NvdecCodec::HEVC) {
        fprintf(stderr,"HEVC_STATUS");
        for(unsigned word=0;word<sizeof(snapshot)/4;++word)fprintf(stderr," %08x",target[word]);
        fprintf(stderr,"\\n");
    }''');s=replace(s,'    if (!valid || (trace && !std::strcmp(trace, "1")))','    if (op.codec()!=NvdecCodec::HEVC && (!valid || (trace && !std::strcmp(trace, "1"))))');cpp.write_text(s)
 headers=ROOT/'build/decoder-research/sysroot/root/usr/include';drm=ROOT/'build/gpu-arm64-sysroot/root/usr'
 command=['aarch64-linux-gnu-g++','-std=c++17','-O2','-pthread','-I'+str(out/'src'),'-I'+str(ROOT/'debian'),'-I'+str(headers),'-I'+str(drm/'include'),'-I'+str(drm/'include/libdrm'),str(ROOT/'debian/hevc/one-frame.cpp'),str(out/'src/gem.cpp'),str(cpp),'-L'+str(drm/'lib/aarch64-linux-gnu'),'-Wl,-rpath-link,'+str(drm/'lib/aarch64-linux-gnu'),'-ldrm','-o',str(out/'hevc-one-frame')]
 subprocess.run(command,check=True,capture_output=True,timeout=60)
 run=['qemu-aarch64','-L','/usr/aarch64-linux-gnu','-E','LD_LIBRARY_PATH='+str(drm/'lib/aarch64-linux-gnu'),str(out/'hevc-one-frame'),'--describe']
 description=subprocess.check_output(run,text=True,timeout=10)
 (out/'BUILD.json').write_text(json.dumps(dict(scope='compiled embedded-input Main8 one-job only; hardware untested',description=description,sha256={str(x.relative_to(ROOT)):digest(x) for x in [out/'hevc-one-frame']+list((out/'src').rglob('*')) if x.is_file()},hardware_jobs=False),indent=2)+'\n');print(description.strip())
if __name__=='__main__':main()
