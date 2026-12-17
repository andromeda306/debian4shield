#!/usr/bin/env python3
"""Separate embedded Main10 one-IDR executable; no installation or device access."""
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
 receipt=json.loads((parent/'BUILD.json').read_text());r=json.loads((plan/'MAIN10.json').read_text())
 assert digest(parent/'hevc-one-frame')=='d8e6a379bc141278e33737934fb1f2e6bb6d71ca72bad5f66c062dc2d82de60f'
 for name,sha in receipt['sha256'].items():assert digest(ROOT/name)==sha,name
 for name,sha in r['files'].items():assert digest(plan/name)==sha,name
 out.mkdir(parents=True);shutil.copytree(parent/'src',out/'src')
 header='// Embedded one-frame Main10 P010 diagnostic.\n#pragma once\n'
 for kind in ('picture','slice'):header+='static const unsigned char hevc_'+kind+'[]={'+','.join(map(str,(plan/(kind+'.bin')).read_bytes()))+'};\n'
 (out/'src/hevc-known-inputs.h').write_text(header)
 cpp=out/'src/engines/nvdec.cpp';s=cpp.read_text().replace('SHIELD_HEVC_ONE_IDR_TEST','SHIELD_HEVC_MAIN10_IDR_TEST');s=replace(s,'op.output().pitch!=256','op.output().pitch!=512');s=replace(s,'op.output().bo->size()<73728','op.output().bo->size()<147456');cpp.write_text(s)
 program=(ROOT/'debian/hevc/one-frame.cpp').read_text().replace('SHIELD_HEVC_ONE_IDR_TEST','SHIELD_HEVC_MAIN10_IDR_TEST').replace('--run-one-main8','--run-one-main10').replace('HEVC_MAIN8','HEVC_MAIN10').replace('73728','147456').replace('surface.pitch=256','surface.pitch=512').replace('192,192,256','384,192,512').replace('Exactly 55296','Exactly 110592 P010').replace('plane?49152:0','plane?98304:0').replace('y*256','y*512').replace(',1,192,stdout)!=192',',1,384,stdout)!=384');(out/'program.cpp').write_text(program)
 drm=ROOT/'build/gpu-arm64-sysroot/root/usr';headers=ROOT/'build/decoder-research/sysroot/root/usr/include'
 command=['aarch64-linux-gnu-g++','-std=c++17','-O2','-pthread']+['-I'+str(x) for x in (out/'src',ROOT/'debian',headers,drm/'include',drm/'include/libdrm')]+[str(out/'program.cpp'),str(out/'src/gem.cpp'),str(cpp),'-L'+str(drm/'lib/aarch64-linux-gnu'),'-Wl,-rpath-link,'+str(drm/'lib/aarch64-linux-gnu'),'-ldrm','-o',str(out/'hevc-one-frame')]
 subprocess.run(command,check=True,capture_output=True,timeout=60)
 files=[out/'hevc-one-frame',out/'program.cpp']+list((out/'src').rglob('*'))
 (out/'BUILD.json').write_text(json.dumps(dict(scope='one embedded 192x192 Main10 IDR, P010 output only',hardware_jobs=False,sha256={str(x.relative_to(ROOT)):digest(x) for x in files if x.is_file()}),indent=2)+'\n');print('BUILT_MAIN10_ONE_IDR_ONLY')
if __name__=='__main__':main()
