#!/usr/bin/env python3
"""Connect the proven one-frame 4K decoder to the unchanged reviewed VIC scaler."""
import argparse,hashlib,json,shutil,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--parent',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();parent=a.parent.resolve(strict=True);out=a.output.resolve()
 if not parent.is_relative_to(ROOT/'build') or not out.is_relative_to(ROOT/'build') or out.exists():p.error('Build parent and fresh output required')
 receipt=json.loads((parent/'BUILD.json').read_text());assert digest(parent/'hevc-one-frame')=='6520de20fa21da54ab53b0e90cedaee44e84bacf3415e936ed7cf9655b0e7679'
 for name,sha in receipt['sha256'].items():assert digest(ROOT/name)==sha,name
 out.mkdir(parents=True);shutil.copytree(parent/'src',out/'src');program=(parent/'program.cpp').read_text()
 program=program.replace('#include "engines/nvdec.h"','#include "engines/nvdec.h"\n#include "engines/vic.h"\n#include <drm_fourcc.h>')
 start=program.index('    std::vector<uint8_t> linear(');end=program.index('    return fflush(stdout)',start)
 program=program[:start]+'''    GemBuffer scaled(device);if(scaled.allocate(3342336))return 74;
    void *mapped=scaled.map();if(!mapped)return 75;memset(mapped,0,scaled.size());
    VicDevice vic(device);VicOp operation;VicOp::Surface source,destination;
    source.bo=&output;source.width=3840;source.height=2160;source.pitch=3840;
    source.fourcc=DRM_FORMAT_NV12;source.format=DRM_FORMAT_MOD_NVIDIA_16BX2_BLOCK_TWO_GOB;
    destination.bo=&scaled;destination.width=1920;destination.height=1080;destination.pitch=2048;
    destination.fourcc=DRM_FORMAT_NV12;destination.format=DRM_FORMAT_MOD_LINEAR;
    operation.setSurface(0,source);operation.setOutput(destination);
    if(vic.open()||vic.run(operation))return 76;
    auto *linear=static_cast<unsigned char*>(mapped);
    for(unsigned plane=0;plane<2;++plane)for(unsigned y=0;y<(plane?540u:1080u);++y)
        if(fwrite(linear+(plane?2228224:0)+y*2048,1,1920,stdout)!=1920)return 77;
'''+program[end:]
 (out/'program.cpp').write_text(program);drm=ROOT/'build/gpu-arm64-sysroot/root/usr';headers=ROOT/'build/decoder-research/sysroot/root/usr/include'
 command=['aarch64-linux-gnu-g++','-std=c++17','-O2','-pthread']+['-I'+str(x) for x in (out/'src',ROOT/'debian',headers,drm/'include',drm/'include/libdrm')]+[str(out/'program.cpp'),str(out/'src/gem.cpp'),str(out/'src/engines/nvdec.cpp'),str(out/'src/engines/vic.cpp'),'-L'+str(drm/'lib/aarch64-linux-gnu'),'-Wl,-rpath-link,'+str(drm/'lib/aarch64-linux-gnu'),'-ldrm','-o',str(out/'hevc-one-frame')]
 compiled=subprocess.run(command,capture_output=True,text=True,timeout=90);(out/'compile.log').write_text(compiled.stdout+compiled.stderr);compiled.check_returncode()
 files=[out/'hevc-one-frame',out/'program.cpp']+list((out/'src').rglob('*'));(out/'BUILD.json').write_text(json.dumps(dict(scope='one embedded 4K Main8 IDR then reviewed VIC 1080p; no throughput claim',hardware_jobs=False,sha256={str(x.relative_to(ROOT)):digest(x) for x in files if x.is_file()}),indent=2)+'\n');print('BUILT_HEVC_VIC_ONE_FRAME')
if __name__=='__main__':main()
