#!/usr/bin/env python3
"""Build a separate two-frame reference test from the proven one-IDR candidate."""
import argparse,hashlib,json,shutil,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def replace(s,old,new):
 if s.count(old)!=1:raise ValueError('Changed anchor: '+old[:80])
 return s.replace(old,new)
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for key in ('parent','plan','output'):p.add_argument('--'+key,type=Path,required=True)
 a=p.parse_args();parent=a.parent.resolve(strict=True);plan=a.plan.resolve(strict=True);out=a.output.resolve()
 if any(not x.is_relative_to(ROOT/'build') for x in (parent,plan,out)) or out.exists():p.error('Build inputs and fresh output required')
 r=json.loads((parent/'BUILD.json').read_text());ip=json.loads((plan/'IP.json').read_text())
 assert digest(parent/'hevc-one-frame')=='d8e6a379bc141278e33737934fb1f2e6bb6d71ca72bad5f66c062dc2d82de60f'
 for name,sha in r['sha256'].items():assert digest(ROOT/name)==sha,name
 for name,sha in ip['files'].items():assert digest(plan/name)==sha,name
 assert ip['frames']==2 and ip['reference_slots']==[[],[0]] and ip['skip_lengths']==[0,15]
 out.mkdir(parents=True);shutil.copytree(parent/'src',out/'src')
 header='// Fixed two-frame bring-up data; no generic HEVC support.\n#pragma once\n'
 for index in range(2):
  for kind in ('picture','slice'):
   data=(plan/f'{kind}-{index}.bin').read_bytes();header+='static const unsigned char hevc_'+kind+str(index)+'[]={'+','.join(map(str,data))+'};\n'
 header+='static const unsigned char *hevc_picture_for(unsigned i){return i?hevc_picture1:hevc_picture0;}\nstatic const unsigned char *hevc_slice_for(unsigned i){return i?hevc_slice1:hevc_slice0;}\nstatic unsigned hevc_slice_size(unsigned i){return i?sizeof(hevc_slice1):sizeof(hevc_slice0);}\n'
 (out/'src/hevc-known-inputs.h').write_text(header)
 h=out/'src/engines/nvdec.h';s=h.read_text();s=replace(s,'    unsigned _hevc_test_count = 0;','    unsigned _hevc_test_count = 0;\n    GemBuffer *_hevc_previous = nullptr;');h.write_text(s)
 cpp=out/'src/engines/nvdec.cpp';s=cpp.read_text();s=s.replace('SHIELD_HEVC_ONE_IDR_TEST','SHIELD_HEVC_FIRST_IP_TEST')
 s=replace(s,'_hevc_test_count++ ||','_hevc_test_count>=2 ||')
 s=replace(s,'op.sliceDataLength()!=sizeof(hevc_slice)','op.sliceDataLength()!=hevc_slice_size(_hevc_test_count)')
 s=replace(s,'op.sliceData()->size()<sizeof(hevc_slice)','op.sliceData()->size()<hevc_slice_size(_hevc_test_count)')
 s=replace(s,'op.hevcConfig().data(),hevc_picture,sizeof(hevc_picture)','op.hevcConfig().data(),hevc_picture_for(_hevc_test_count),276')
 s=replace(s,'std::memcmp(input,hevc_slice,sizeof(hevc_slice))','std::memcmp(input,hevc_slice_for(_hevc_test_count),hevc_slice_size(_hevc_test_count))')
 s=replace(s,'        _hevc_scratch=std::make_unique<GemBuffer>(_dev);','        ++_hevc_test_count;\n        if (!_hevc_scratch) {\n        _hevc_scratch=std::make_unique<GemBuffer>(_dev);')
 s=replace(s,'        expected=0;','        }\n        expected=0;')
 s=replace(s,'std::memcpy(c,hevc_picture,sizeof(hevc_picture))','std::memcpy(c,hevc_picture_for(_hevc_test_count-1),276)')
 s=replace(s,'        surfaces.assign(17,op.output().bo);','''        if(_hevc_test_count==2 && (!_hevc_previous || _hevc_previous==op.output().bo))return -EINVAL;
        surfaces.assign(17,_hevc_previous?_hevc_previous:op.output().bo);
        surfaces[_hevc_test_count-1]=op.output().bo;''')
 position=s.rindex('    return 0;\n}');s=s[:position]+'    if(op.codec()==NvdecCodec::HEVC)_hevc_previous=op.output().bo;\n'+s[position:];cpp.write_text(s)
 drm=ROOT/'build/gpu-arm64-sysroot/root/usr';headers=ROOT/'build/decoder-research/sysroot/root/usr/include'
 command=['aarch64-linux-gnu-g++','-std=c++17','-O2','-pthread']+['-I'+str(x) for x in (out/'src',ROOT/'debian',headers,drm/'include',drm/'include/libdrm')]+[str(ROOT/'debian/hevc/first-ip.cpp'),str(out/'src/gem.cpp'),str(cpp),'-L'+str(drm/'lib/aarch64-linux-gnu'),'-Wl,-rpath-link,'+str(drm/'lib/aarch64-linux-gnu'),'-ldrm','-o',str(out/'hevc-one-frame')]
 subprocess.run(command,check=True,capture_output=True,timeout=60)
 description=subprocess.check_output(['qemu-aarch64','-L','/usr/aarch64-linux-gnu','-E','LD_LIBRARY_PATH='+str(drm/'lib/aarch64-linux-gnu'),str(out/'hevc-one-frame'),'--describe'],text=True,timeout=10)
 files=[out/'hevc-one-frame']+list((out/'src').rglob('*'))
 (out/'BUILD.json').write_text(json.dumps(dict(scope='two embedded Main8 frames only; first P reference experiment',hardware_jobs=False,sha256={str(x.relative_to(ROOT)):digest(x) for x in files if x.is_file()},description=description),indent=2)+'\n');print(description.strip())
if __name__=='__main__':main()
