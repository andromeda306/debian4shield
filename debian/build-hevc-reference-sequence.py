#!/usr/bin/env python3
"""Separate fixed eight-frame Main8 reference-state proof; never runs hardware."""
import argparse,hashlib,json,shutil,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def replace(s,old,new):
 if s.count(old)!=1:raise ValueError('Changed source anchor: '+old[:80])
 return s.replace(old,new)
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for key in ('parent','plan','output'):p.add_argument('--'+key,type=Path,required=True)
 a=p.parse_args();parent=a.parent.resolve(strict=True);plan=a.plan.resolve(strict=True);out=a.output.resolve()
 if any(not x.is_relative_to(ROOT/'build') for x in (parent,plan,out)) or out.exists():p.error('Build inputs and fresh output required')
 receipt=json.loads((parent/'BUILD.json').read_text());r=json.loads((plan/'SEQUENCE.json').read_text())
 assert digest(parent/'hevc-one-frame')=='43cc50ddb4cf0e0d5a624283b520bdbed12f6002a330b00c83ceb792eb08a44d'
 for name,sha in receipt['sha256'].items():assert digest(ROOT/name)==sha,name
 for name,sha in r['files'].items():assert digest(plan/name)==sha,name
 assert r['frames']==8 and len(r['metadata'])==8
 out.mkdir(parents=True);shutil.copytree(parent/'src',out/'src')
 header='// Eight fixed, reviewed Main8 pictures; no generic HEVC API.\n#pragma once\n'
 for i in range(8):
  for kind in ('picture','slice'):
   data=(plan/f'{kind}-{i}.bin').read_bytes();header+='static const unsigned char hevc_'+kind+str(i)+'[]={'+','.join(map(str,data))+'};\n'
 for kind in ('picture','slice'):
  header+='static const unsigned char *hevc_'+kind+'_for(unsigned i){static const unsigned char *data[]={'+','.join('hevc_'+kind+str(i) for i in range(8))+'};return data[i];}\n'
 header+='static unsigned hevc_slice_size(unsigned i){static const unsigned data[]={'+','.join(str((plan/f'slice-{i}.bin').stat().st_size) for i in range(8))+'};return data[i];}\n'
 for name,values in [('slot',[x['current_slot'] for x in r['metadata']]),('mask',[sum(1<<j for j in x['reference_slots']) for x in r['metadata']]),('scratch',[min(x['reference_slots']) if x['reference_slots'] else x['current_slot'] for x in r['metadata']])]:
  header+='static unsigned hevc_'+name+'_for(unsigned i){static const unsigned data[]={'+','.join(map(str,values))+'};return data[i];}\n'
 (out/'src/hevc-known-inputs.h').write_text(header)
 h=out/'src/engines/nvdec.h';s=h.read_text();s=replace(s,'    GemBuffer *_hevc_previous = nullptr;','    std::array<GemBuffer*,3> _hevc_refs{};');h.write_text(s)
 cpp=out/'src/engines/nvdec.cpp';s=cpp.read_text();s=replace(s,'_hevc_test_count>=2 ||','_hevc_test_count>=8 ||')
 s=replace(s,'''        if(_hevc_test_count==2 && (!_hevc_previous || _hevc_previous==op.output().bo))return -EINVAL;
        surfaces.assign(17,_hevc_previous?_hevc_previous:op.output().bo);
        surfaces[_hevc_test_count-1]=op.output().bo;''','''        {
        unsigned frame=_hevc_test_count-1,slot=hevc_slot_for(frame),mask=hevc_mask_for(frame),scratch=hevc_scratch_for(frame);
        GemBuffer *fallback=mask?_hevc_refs[scratch]:op.output().bo;
        if(!fallback)return -EINVAL;
        surfaces.assign(17,fallback);
        for(unsigned ref=0;ref<3;++ref)if(mask&(1u<<ref)){
            if(!_hevc_refs[ref] || _hevc_refs[ref]==op.output().bo)return -EINVAL;
            surfaces[ref]=_hevc_refs[ref];
        }
        surfaces[slot]=op.output().bo;
        }''')
 s=replace(s,'if(op.codec()==NvdecCodec::HEVC)_hevc_previous=op.output().bo;','if(op.codec()==NvdecCodec::HEVC)_hevc_refs[hevc_slot_for(_hevc_test_count-1)]=op.output().bo;');cpp.write_text(s)
 program=(ROOT/'debian/hevc/first-ip.cpp').read_text().replace('frames=2','frames=8').replace('first P picture','seven P pictures').replace('GemBuffer first(dev),second(dev),input(dev);GemBuffer *outputs[]={&first,&second};','GemBuffer first(dev),second(dev),third(dev),input(dev);GemBuffer *outputs[]={&first,&second,&third};').replace('second.allocate(73728)||input','second.allocate(73728)||third.allocate(73728)||input').replace('frame<2','frame<8').replace('outputs[frame]','outputs[frame%3]')
 (out/'program.cpp').write_text(program)
 drm=ROOT/'build/gpu-arm64-sysroot/root/usr';headers=ROOT/'build/decoder-research/sysroot/root/usr/include'
 command=['aarch64-linux-gnu-g++','-std=c++17','-O2','-pthread']+['-I'+str(x) for x in (out/'src',ROOT/'debian',headers,drm/'include',drm/'include/libdrm')]+[str(out/'program.cpp'),str(out/'src/gem.cpp'),str(cpp),'-L'+str(drm/'lib/aarch64-linux-gnu'),'-Wl,-rpath-link,'+str(drm/'lib/aarch64-linux-gnu'),'-ldrm','-o',str(out/'hevc-one-frame')]
 subprocess.run(command,check=True,capture_output=True,timeout=60)
 files=[out/'hevc-one-frame',out/'program.cpp']+list((out/'src').rglob('*'))
 (out/'BUILD.json').write_text(json.dumps(dict(scope='eight embedded Main8 I/P pictures only; two retained RPS references',hardware_jobs=False,sha256={str(x.relative_to(ROOT)):digest(x) for x in files if x.is_file()}),indent=2)+'\n');print('BUILT_EIGHT_FRAME_REFERENCE_TEST')
if __name__=='__main__':main()
