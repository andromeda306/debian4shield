#!/usr/bin/env python3
"""Prepare a separate one-job 4K Main8 IDR executable, without device access."""
import argparse,hashlib,json,shutil,subprocess,sys
from pathlib import Path
from hevc.plan import workspace
ROOT=Path(__file__).resolve().parents[1]
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def replace(s,old,new):
 if s.count(old)!=1:raise ValueError('Changed source anchor: '+old[:80])
 return s.replace(old,new)
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for key in ('parent','base-picture','base-syntax','syntax','output'):p.add_argument('--'+key,type=Path,required=True)
 a=p.parse_args();parent=a.parent.resolve(strict=True);picture=a.base_picture.resolve(strict=True);base_syntax=a.base_syntax.resolve(strict=True);syntax=a.syntax.resolve(strict=True);out=a.output.resolve()
 if any(not x.is_relative_to(ROOT/'build') for x in (parent,picture,base_syntax,syntax,out)) or out.exists():p.error('Build inputs and fresh output required')
 receipt=json.loads((parent/'BUILD.json').read_text());assert digest(parent/'hevc-one-frame')=='d8e6a379bc141278e33737934fb1f2e6bb6d71ca72bad5f66c062dc2d82de60f'
 for name,sha in receipt['sha256'].items():assert digest(ROOT/name)==sha,name
 base=json.loads((base_syntax/'SYNTAX.json').read_text());new=json.loads((syntax/'SYNTAX.json').read_text());fields=new['fields'];assert new['fixture_sha256']=='984a3b17622ffa0f935564d93ac505c50b53f71b95087426b6b5abd98be198ab'
 differences={key:(base['fields'][key],value) for key,value in fields.items() if base['fields'][key]!=value}
 assert differences=={'p.pic_width_in_luma_samples':(192,3840),'p.pic_height_in_luma_samples':(192,2160),'s.slice_data_size':(7506,1340208)}
 assert digest(picture)=='53afae21a71ae62c4eb9d492af6e982e8a1700e2a4255588245f8efb1e4c513a'
 payload=(syntax/'slice.bin').read_bytes();assert hashlib.sha256(payload).hexdigest()=='ea486be12b43b460c90a53203af328fe8a297ae0cfc9cccdcfd3e98f82c83179'
 plan=workspace(3840,2160);out.mkdir(parents=True);shutil.copytree(parent/'src',out/'src');header=ROOT/'build/hevc-20261116/source/nvdec_drv.h'
 code='#include <cassert>\n#include <cstdio>\n#include "'+str(header)+'"\nint main(int argc,char **argv){nvdec_hevc_pic_s c{};FILE *f=fopen(argv[1],"rb");assert(f&&fread(&c,1,sizeof(c),f)==sizeof(c));fclose(f);c.stream_len=1340212;c.pic_width_in_luma_samples=3840;c.pic_height_in_luma_samples=2160;c.framestride[0]=c.framestride[1]=3840;c.colMvBuffersize=2040;c.HevcSaoBufferOffset=4080;c.HevcBsdCtrlOffset=36720;f=fopen(argv[2],"wb");assert(f&&fwrite(&c,1,sizeof(c),f)==sizeof(c));fclose(f);}\n'
 (out/'prepare.cpp').write_text(code)
 for name,compiler in [('native','g++'),('arm64','aarch64-linux-gnu-g++')]:
  binary=out/('prepare-'+name);subprocess.run([compiler,str(out/'prepare.cpp'),'-o',str(binary)],check=True,capture_output=True,timeout=30)
  run=(['qemu-aarch64','-L','/usr/aarch64-linux-gnu'] if name=='arm64' else [])+[str(binary),str(picture),str(out/(name+'.bin'))];subprocess.run(run,check=True,timeout=10)
 assert (out/'native.bin').read_bytes()==(out/'arm64.bin').read_bytes()
 embedded='// One fixed 4K Main8 IDR diagnostic; not a generic HEVC decoder.\n#pragma once\n'
 for kind,data in [('picture',(out/'arm64.bin').read_bytes()),('slice',payload)]:embedded+='static const unsigned char hevc_'+kind+'[]={'+','.join(map(str,data))+'};\n'
 (out/'src/hevc-known-inputs.h').write_text(embedded)
 cpp=out/'src/engines/nvdec.cpp';s=cpp.read_text().replace('SHIELD_HEVC_ONE_IDR_TEST','SHIELD_HEVC_4K_IDR_TEST');s=replace(s,'op.output().width!=192 || op.output().height!=192 || op.output().pitch!=256','op.output().width!=3840 || op.output().height!=2160 || op.output().pitch!=3840');s=replace(s,'op.output().bo->size()<73728','op.output().bo->size()<12472320');s=s.replace('allocate(880640)','allocate(18411520)').replace('memset(scratch,0,880640)','memset(scratch,0,18411520)').replace('aux)[0]=6;static_cast<uint16_t*>(aux)[1]=6','aux)[0]=120;static_cast<uint16_t*>(aux)[1]=68').replace('39168,true','8878080,true');cpp.write_text(s)
 program=(ROOT/'debian/hevc/one-frame.cpp').read_text().replace('SHIELD_HEVC_ONE_IDR_TEST','SHIELD_HEVC_4K_IDR_TEST').replace('--run-one-main8','--run-one-4k').replace('HEVC_MAIN8','HEVC_4K_MAIN8').replace('scratch=880640','scratch=18411520').replace('width=192 height=192','width=3840 height=2160').replace('Exactly 55296','Exactly 12441600').replace('output.allocate(73728)','output.allocate(12472320)').replace('input.allocate(8192)','input.allocate(1343488)').replace('surface.width=surface.height=192;surface.pitch=256','surface.width=3840;surface.height=2160;surface.pitch=3840').replace('linear(73728)','linear(12441600)').replace('192,192,256','3840,2160,3840').replace('plane?96u:192u','plane?1080u:2160u').replace('plane?49152:0','plane?8294400:0').replace('y*256','y*3840').replace(',1,192,stdout)!=192',',1,3840,stdout)!=3840');(out/'program.cpp').write_text(program)
 drm=ROOT/'build/gpu-arm64-sysroot/root/usr';headers=ROOT/'build/decoder-research/sysroot/root/usr/include'
 command=['aarch64-linux-gnu-g++','-std=c++17','-O2','-pthread']+['-I'+str(x) for x in (out/'src',ROOT/'debian',headers,drm/'include',drm/'include/libdrm')]+[str(out/'program.cpp'),str(out/'src/gem.cpp'),str(cpp),'-L'+str(drm/'lib/aarch64-linux-gnu'),'-Wl,-rpath-link,'+str(drm/'lib/aarch64-linux-gnu'),'-ldrm','-o',str(out/'hevc-one-frame')]
 compiled=subprocess.run(command,capture_output=True,text=True,timeout=90);(out/'compile.log').write_text(compiled.stdout+compiled.stderr);compiled.check_returncode()
 files=[out/'hevc-one-frame',out/'program.cpp',out/'arm64.bin']+list((out/'src').rglob('*'))
 (out/'BUILD.json').write_text(json.dumps(dict(scope='one embedded 3840x2160 Main8 IDR only; no throughput claim',hardware_jobs=False,workspace=plan,sha256={str(x.relative_to(ROOT)):digest(x) for x in files if x.is_file()}),indent=2)+'\n');print('BUILT_4K_MAIN8_ONE_IDR_ONLY')
if __name__=='__main__':main()
