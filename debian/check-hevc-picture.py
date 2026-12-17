#!/usr/bin/env python3
"""Native/ARM64 HEVC translation agreement and refusal checks, no device access."""
import argparse,hashlib,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('--input',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 source=a.input.resolve(strict=True);out=a.output.resolve()
 if not source.is_relative_to(ROOT/'build') or not out.is_relative_to(ROOT/'build') or out.exists():p.error('Build input and fresh output required')
 syntax=json.loads((source/'SYNTAX.json').read_text())
 if syntax['status']!='PASS_HOST_TRACE_ONLY' or syntax['firmware_skip_length']!=0:p.error('Reviewed first-IDR syntax required')
 header=ROOT/'build/hevc-20261116/source/nvdec_drv.h'
 if hashlib.sha256(header.read_bytes()).hexdigest()!='6211a3cf07e381374d81cee0b7745ebcbad8b6ef7e8fed8d903945a0a8878a73':p.error('Pinned NVIDIA header required')
 out.mkdir(parents=True);rows=[]
 for name,compiler in [('native','g++'),('arm64','aarch64-linux-gnu-g++')]:
  binary=out/name;packet=out/(name+'.bin')
  command=[compiler,'-std=c++17','-O2','-I'+str(ROOT/'debian/hevc'),'-I'+str(ROOT/'build/decoder-research/sysroot/root/usr/include'),'-DSHIELD_HEVC_HEADER="'+str(header)+'"','-DSHIELD_HEVC_FIXTURE="'+str(source/'fixture-picture.h')+'"',str(ROOT/'debian/hevc/picture-check.cpp'),'-o',str(binary)]
  subprocess.run(command,check=True,capture_output=True,timeout=30)
  command=(['qemu-aarch64','-L','/usr/aarch64-linux-gnu'] if name=='arm64' else [])+[str(binary),str(packet)]
  result=subprocess.run(command,check=True,capture_output=True,text=True,timeout=10)
  rows.append(dict(platform=name,message=result.stdout.strip(),sha256=hashlib.sha256(packet.read_bytes()).hexdigest()))
 assert rows[0]['sha256']==rows[1]['sha256']
 (out/'TRANSLATION.json').write_text(json.dumps(dict(status='PASS_HOST_TRANSLATION_ONLY',rows=rows,hardware_jobs=False),indent=2)+'\n');print('PASS_HOST_TRANSLATION_ONLY')
if __name__=='__main__':main()
