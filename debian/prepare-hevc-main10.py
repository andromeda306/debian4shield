#!/usr/bin/env python3
"""Derive one reviewed Main10 P010 picture, checking all syntax changes, host only."""
import argparse,hashlib,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for key in ('base-syntax','base-picture','syntax','output'):p.add_argument('--'+key,type=Path,required=True)
 a=p.parse_args();paths={key:getattr(a,key).resolve() for key in ('base_syntax','base_picture','syntax','output')};out=paths['output']
 if any(not x.is_relative_to(ROOT/'build') for x in paths.values()) or out.exists():p.error('Build inputs and fresh output required')
 base=json.loads((paths['base_syntax']/'SYNTAX.json').read_text());new=json.loads((paths['syntax']/'SYNTAX.json').read_text())
 assert new['fixture_sha256']=='ec447e5f157fcaea1dd03c697b92352e910665e4fd984b34cbe9209d1d1e230e'
 differences={key:(base['fields'][key],value) for key,value in new['fields'].items() if base['fields'][key]!=value}
 assert differences=={'p.bit_depth_luma_minus8':(0,2),'p.bit_depth_chroma_minus8':(0,2),'s.slice_data_size':(7506,458)}
 assert hashlib.sha256(paths['base_picture'].read_bytes()).hexdigest()=='53afae21a71ae62c4eb9d492af6e982e8a1700e2a4255588245f8efb1e4c513a'
 payload=(paths['syntax']/'slice.bin').read_bytes();assert hashlib.sha256(payload).hexdigest()=='752c90de7dc8104991d80f3a09619885aa7e2ed707dc3c19234d1d07dd57aa01'
 out.mkdir(parents=True);header=ROOT/'build/hevc-20261116/source/nvdec_drv.h'
 code='#include <cassert>\n#include <cstdio>\n#include "'+str(header)+'"\nint main(int argc,char **argv){nvdec_hevc_pic_s c{};FILE *f=fopen(argv[1],"rb");assert(f&&fread(&c,1,sizeof(c),f)==sizeof(c));fclose(f);c.stream_len=462;c.bit_depth_luma=c.bit_depth_chroma=10;c.disp_output_mode=1;c.init_qp+=12;f=fopen(argv[2],"wb");assert(f&&fwrite(&c,1,sizeof(c),f)==sizeof(c));fclose(f);}\n'
 (out/'prepare.cpp').write_text(code)
 for name,compiler in [('native','g++'),('arm64','aarch64-linux-gnu-g++')]:
  binary=out/name;subprocess.run([compiler,str(out/'prepare.cpp'),'-o',str(binary)],check=True,capture_output=True,timeout=30)
  run=(['qemu-aarch64','-L','/usr/aarch64-linux-gnu'] if name=='arm64' else [])+[str(binary),str(paths['base_picture']),str(out/(name+'.bin'))];subprocess.run(run,check=True,timeout=10)
 assert (out/'native.bin').read_bytes()==(out/'arm64.bin').read_bytes();(out/'picture.bin').write_bytes((out/'arm64.bin').read_bytes());(out/'slice.bin').write_bytes(payload)
 (out/'MAIN10.json').write_text(json.dumps(dict(status='PASS_HOST_MAIN10_PLAN_ONLY',width=192,height=192,byte_pitch=512,firmware_pixel_stride=256,output='P010',hardware_jobs=False,files={name:hashlib.sha256((out/name).read_bytes()).hexdigest() for name in ('picture.bin','slice.bin')}),indent=2)+'\n');print('PASS_HOST_MAIN10_PLAN_ONLY')
if __name__=='__main__':main()
