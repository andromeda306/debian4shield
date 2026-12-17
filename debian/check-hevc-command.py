#!/usr/bin/env python3
"""Compile actual HEVC candidate commands with fake memory objects; no devices."""
import argparse,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--build',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--first-ip',action='store_true');p.add_argument('--reference-sequence',action='store_true');p.add_argument('--main10',action='store_true');p.add_argument('--four-k',action='store_true');a=p.parse_args();base=a.build.resolve(strict=True);out=a.output.resolve()
 if not base.is_relative_to(ROOT/'build') or not out.is_relative_to(ROOT/'build') or out.exists():p.error('Build input and fresh output required')
 out.mkdir(parents=True);drm=ROOT/'build/gpu-arm64-sysroot/root/usr';headers=ROOT/'build/decoder-research/sysroot/root/usr/include';rows=[]
 for name,compiler in [('native','g++'),('arm64','aarch64-linux-gnu-g++')]:
  binary=out/name;command=[compiler,'-std=c++17','-O2','-pthread']+(['-DSHIELD_HEVC_IP_MOCK=1'] if a.first_ip or a.reference_sequence else [])+(['-DSHIELD_HEVC_SEQUENCE_MOCK=1'] if a.reference_sequence else [])+(['-DSHIELD_HEVC_MAIN10_MOCK=1'] if a.main10 else [])+(['-DSHIELD_HEVC_4K_MOCK=1'] if a.four_k else [])+['-I'+str(x) for x in (base/'src',ROOT/'debian',headers,drm/'include',drm/'include/libdrm')]+[str(ROOT/'debian/hevc/command-check.cpp'),str(base/'src/engines/nvdec.cpp'),'-o',str(binary)]
  subprocess.run(command,check=True,capture_output=True,timeout=30)
  run=(['qemu-aarch64','-L','/usr/aarch64-linux-gnu'] if name=='arm64' else [])+[str(binary)]
  for fault in range(5):
   result=subprocess.run(run+[str(fault)],capture_output=True,text=True,timeout=10)
   (out/(name+'-'+str(fault)+'.log')).write_text(result.stdout+result.stderr)
   if result.returncode:raise RuntimeError('Command mock failed: '+name+' fault='+str(fault))
   rows.append(dict(platform=name,fault_case=fault,result=result.stdout.strip()))
 (out/'COMMAND.json').write_text(json.dumps(dict(status='PASS_MOCK_COMMAND_ONLY',rows=rows,hardware_jobs=False),indent=2)+'\n');print('PASS_MOCK_COMMAND_ONLY')
if __name__=='__main__':main()
