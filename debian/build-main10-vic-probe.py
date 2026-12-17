#!/usr/bin/env python3
"""Build an isolated VIC byte-plane operator probe; never installs or runs hardware."""
import argparse,hashlib,json,shutil,subprocess
from pathlib import Path
from shield_build.vic_byte_planes import apply
ROOT=Path(__file__).resolve().parents[1]
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def replace(text,old,new):
 if text.count(old)!=1:raise ValueError('VIC source anchor changed')
 return text.replace(old,new)
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('output',type=Path);a=p.parse_args();out=a.output.resolve()
 if not out.is_relative_to(ROOT/'build') or out.exists():p.error('Fresh build output required')
 base=ROOT/'build/vic-research/session-20261116/driver-long';receipt=json.loads((base/'BUILD.json').read_text())
 for name,sha in receipt['sha256'].items():assert digest(ROOT/name)==sha,name
 out.mkdir();shutil.copytree(base/'src',out/'src')
 apply(out/'src');h=out/'src/engines/vic.h';c=out/'src/engines/vic.cpp'
 headers=ROOT/'build/decoder-research/sysroot/root/usr/include';drm=ROOT/'build/gpu-arm64-sysroot/root/usr'
 command=['aarch64-linux-gnu-g++','-std=c++17','-O2','-pthread','-Wall','-Wextra','-Wno-unused-parameter']+['-I'+str(x) for x in (ROOT/'debian',ROOT/'debian/hevc',out/'src',headers,drm/'include',drm/'include/libdrm')]+[str(ROOT/'debian/hevc/vic-plane-probe.cpp'),str(out/'src/gem.cpp'),str(c),'-L'+str(drm/'lib/aarch64-linux-gnu'),'-Wl,-rpath-link,'+str(drm/'lib/aarch64-linux-gnu'),'-ldrm','-o',str(out/'vic-plane-probe')]
 result=subprocess.run(command,text=True,capture_output=True,timeout=60);(out/'compile.log').write_text(result.stdout+result.stderr);result.check_returncode()
 descriptions=[]
 for options in ([],['--uv'],['--four-k','--half'],['--four-k','--half','--uv']):
  run=subprocess.run(['qemu-aarch64','-L','/usr/aarch64-linux-gnu','-E','LD_LIBRARY_PATH='+str(drm/'lib/aarch64-linux-gnu'),str(out/'vic-plane-probe'),'--describe',*options],text=True,capture_output=True,timeout=10);run.check_returncode();descriptions.append(json.loads(run.stdout))
 files=[ROOT/'debian/shield_build/vic_byte_planes.py',ROOT/'debian/hevc/vic-plane-probe.cpp',ROOT/'debian/hevc/vic-byte-planes.h',c,h,out/'vic-plane-probe']
 (out/'BUILD.json').write_text(json.dumps(dict(scope='Isolated format/operator probe; no hardware execution or decoder integration',sha256={str(x.relative_to(ROOT)):digest(x) for x in files},descriptions=descriptions),indent=2)+'\n');print('BUILT_ISOLATED_VIC_BYTE_PLANE_PROBE')
if __name__=='__main__':main()
