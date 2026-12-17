#!/usr/bin/env python3
"""Build the separate, opt-in standard VAAPI VPP candidate; no device access."""
import argparse,hashlib,json,shutil,subprocess
from pathlib import Path
from shield_build.vpp_source import adapt
ROOT=Path(__file__).resolve().parents[1]
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('output',type=Path);p.add_argument('--quiet-proof',action='store_true',help='Make successful per-frame H264 proof logging opt-in');p.add_argument('--long-test',action='store_true',help='Separate bounded diagnostic build; runtime opt-in still required');a=p.parse_args()
 out=a.output.resolve()
 if not out.is_relative_to(ROOT/'build') or out.exists():p.error('Fresh output under build required')
 base=ROOT/'build/vic-research/profile-20261116/driver-nonidr-final'
 r=json.loads((base/'BUILD.json').read_text())
 assert digest(base/'tegra_drv_video.so')=='929174e3adfe065438b291bf5b5d7f24b2cbf1b10665e2850e995320f75ebe87'
 for name,sha in r['sha256'].items():assert digest(ROOT/name)==sha,name
 out.mkdir(parents=True);shutil.copytree(base/'src',out/'src');shutil.copytree(base/'include',out/'include')
 for name,s in adapt({n:(out/'src'/n).read_text() for n in ('main.cpp','context.h','objects.h')}).items():(out/'src'/name).write_text(s)
 if a.long_test:
  nv=out/'src/engines/nvdec.cpp';source=nv.read_text()
  old='shield_vic_sustained_enabled()?2400u:'
  assert source.count(old)==1,'NVDEC sustained-limit anchor changed'
  source=source.replace(old,'shield_vic_sustained_enabled()?shield_nvdec_sustained_limit():')
  source='#include "decoder-vic-session.h"\n'+source
  nv.write_text(source)
 if a.quiet_proof:
  nv=out/'src/engines/nvdec.cpp';source=nv.read_text()
  anchor='        fprintf(stderr,"H264_PROOF frame='
  assert source.count(anchor)==1,'H264 proof trace anchor changed'
  source=source.replace(anchor,'        const char *proof_trace=std::getenv("SHIELD_NVDEC_STATUS_TRACE");\n        if(proof_trace && !std::strcmp(proof_trace,"1")) fprintf(stderr,"H264_PROOF frame=')
  nv.write_text(source)
 headers=ROOT/'build/decoder-research/sysroot/root/usr/include';drm=ROOT/'build/gpu-arm64-sysroot/root/usr'
 cmd=['aarch64-linux-gnu-g++','-std=c++17','-O2','-pthread','-fPIC','-shared','-Wl,-z,defs']
 if a.long_test:cmd+=['-DSHIELD_VIC_LONG_BUILD=1']
 cmd+=['-I'+str(x) for x in (out/'include',ROOT/'debian',headers,drm/'include',drm/'include/libdrm')]
 cmd+=[str(out/'src'/x) for x in ('main.cpp','objects.cpp','gem.cpp','engines/vic.cpp','engines/nvdec.cpp')]
 cmd+=['-L'+str(drm/'lib/aarch64-linux-gnu'),'-Wl,-rpath-link,'+str(drm/'lib/aarch64-linux-gnu'),'-ldrm','-o',str(out/'tegra_drv_video.so')]
 subprocess.run(cmd,check=True)
 files=[out/'tegra_drv_video.so']+list((out/'src').rglob('*'))+list((out/'include').rglob('*'))+list((ROOT/'debian').glob('decoder-*.h'))
 (out/'BUILD.json').write_text(json.dumps({'long_test_build':a.long_test,'quiet_proof_build':a.quiet_proof,'scope':'isolated standard VPP candidate; compilation only until hardware receipt','sha256':{str(x.relative_to(ROOT)):digest(x) for x in files if x.is_file()}},indent=2)+'\n')
if __name__=='__main__':main()
