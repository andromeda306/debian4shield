#!/usr/bin/env python3
"""Check pinned NVIDIA HEVC header layout on host/ARM64; never open hardware."""
import argparse,hashlib,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
HEADER_SHA='6211a3cf07e381374d81cee0b7745ebcbad8b6ef7e8fed8d903945a0a8878a73'
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--header',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 header=a.header.resolve(strict=True);out=a.output.resolve();legacy=ROOT/'build/vic-research/session-20261116/driver-long/src/engine_headers/nvdec.h'
 if not header.is_relative_to(ROOT/'build') or not out.is_relative_to(ROOT/'build') or out.exists():p.error('Build input and fresh output required')
 if hashlib.sha256(header.read_bytes()).hexdigest()!=HEADER_SHA:p.error('Unverified NVIDIA header')
 out.mkdir(parents=True);results={}
 for name,compiler,include,hevc in [('native','g++',header,True),('arm64','aarch64-linux-gnu-g++',header,True),('legacy','g++',legacy,False)]:
  binary=out/('layout-'+name)
  command=[compiler,'-std=c++17','-O2','-DSHIELD_NVDEC_HEADER="'+str(include)+'"']+(['-DSHIELD_HEVC_HEADER=1'] if hevc else [])+[str(ROOT/'debian/hevc-layout-check.cpp'),'-o',str(binary)]
  subprocess.run(command,check=True,capture_output=True,timeout=30)
  run=['qemu-aarch64','-L','/usr/aarch64-linux-gnu',str(binary)] if name=='arm64' else [str(binary)]
  results[name]=json.loads(subprocess.check_output(run,text=True,timeout=10))
 assert results['native']==results['arm64'] and results['native']['h264']==results['legacy']['h264']
 receipt={'status':'PASS_HOST_ABI_ONLY','header_sha256':HEADER_SHA,'results':results,'firmware_jobs_executed':False,'scope':'Compiler/header agreement and selected H264 offsets; not HEVC firmware compatibility'}
 (out/'LAYOUT.json').write_text(json.dumps(receipt,indent=2)+'\n');print(receipt['status'])
if __name__=='__main__':main()
