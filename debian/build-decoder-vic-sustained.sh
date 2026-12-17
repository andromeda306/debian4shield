#!/usr/bin/env bash
# Separate opt-in userspace experiment; never installs or opens a GPU device.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
base="$root/build/decoder-research/vaapi-cpu-detile-parallel-final"
out=${DEBIAN_VIC_DRIVER_OUTPUT:-"$root/build/vic-research/sustained-20261116/driver-filtered"}
[[ $out == "$root"/build/* && $(realpath -m "$out") == "$out" ]] || { echo 'Output must remain under build/' >&2; exit 1; }
case ${DEBIAN_VIC_NONIDR_I_TEST_BUILD:-0} in 0|1) ;; *) echo 'Invalid experiment build flag' >&2; exit 1;; esac
[[ ! -e $out ]] || { echo 'Preserve prior output; fresh directory required' >&2; exit 1; }
python3 - "$root" "$base" <<'PY'
from pathlib import Path
import hashlib, json, sys
root, base = map(Path,sys.argv[1:])
r=json.loads((base/'BUILD.json').read_text())
assert hashlib.sha256((base/'tegra_drv_video.so').read_bytes()).hexdigest()=='8a705db0fdf170807d3219498f9c711aba258703c62642f2acbed09602e5704f'
for name, digest in r['sha256'].items():
    if name.startswith(str(base.relative_to(root))+'/src/'):
        assert hashlib.sha256((root/name).read_bytes()).hexdigest()==digest, name
PY
mkdir -p "$out"
cp -a "$base/src" "$out/src"
patch -d "$out/src" -p1 --batch --fuzz=0 -i "$root/debian/patches/vaapi-tegra/0024-opt-in-vic-half-scale.patch"
python3 - "$out/src/engines/nvdec.cpp" <<'EDIT'
from pathlib import Path
import sys
p=Path(sys.argv[1]);s=p.read_text()
s=s.replace('#include <vector>', '#include <vector>\n#include "decoder-vic-sustained.h"',1)
old='shield_h264_benchmark_enabled()?48u:'
assert s.count(old)==1
s=s.replace(old,'shield_vic_sustained_enabled()?2400u:shield_h264_benchmark_enabled()?48u:')
p.write_text(s)
EDIT
python3 - "$out/src/engines/vic.cpp" <<'FILTER'
from pathlib import Path
import sys
p=Path(sys.argv[1]);s=p.read_text()
s=s.replace('#include <vector>','#include <vector>\n#include "decoder-vic-filter.h"',1)
needle='        slot.SoftClampHigh = 1023;'
assert s.count(needle)==1
s=s.replace(needle,needle+'\n        if (shield_vic_bilinear_enabled(in0.width,in0.height,op.output().width,op.output().height)) {\n            slot.FilterLengthX = 1; // Tegra X1 TRM table65: built-in 2-tap.\n            slot.FilterLengthY = 1;\n        }')
p.write_text(s)
FILTER
mkdir "$out/include"
if [[ ${DEBIAN_VIC_NONIDR_I_TEST_BUILD:-0} == 1 ]]; then
 python3 - "$root" "$out" <<'NONIDR'
from pathlib import Path
import sys
root,out=map(Path,sys.argv[1:])
s=(root/'debian/decoder-h264-idr-test.h').read_text()
s=s.replace('#include <algorithm>','#include <algorithm>\n#include "decoder-h264-nonidr-i.h"')
old='s.slice_type%5==2 && (refs || p.frame_num)'
assert s.count(old)==1
s=s.replace(old,'s.slice_type%5==2 && (refs || p.frame_num) && !shield_h264_nonidr_i_picture(p,refs)')
(out/'include/decoder-h264-idr-test.h').write_text(s)
p=out/'src/main.cpp';s=p.read_text()
old='(bytes[3]&0x80) || (h.slice_parameters.slice_type%5==2 && !(bytes[3]&0x60)) || (bytes[3]&31)!=(h.slice_parameters.slice_type%5==2?5:1)'
assert s.count(old)==1
s=s.replace(old,'!shield_h264_nal_contract(bytes[3],h.slice_parameters.slice_type,h.picture_parameters)')
p.write_text(s)
NONIDR
fi
headers="$root/build/decoder-research/sysroot/root/usr/include"
drm="$root/build/gpu-arm64-sysroot/root/usr"
aarch64-linux-gnu-g++ -std=c++17 -O2 -pthread -fPIC -shared -Wl,-z,defs \
 -I"$out/include" -I"$root/debian" -I"$headers" -I"$drm/include" -I"$drm/include/libdrm" \
 "$out/src/main.cpp" "$out/src/objects.cpp" "$out/src/gem.cpp" \
 "$out/src/engines/vic.cpp" "$out/src/engines/nvdec.cpp" \
 -L"$drm/lib/aarch64-linux-gnu" -Wl,-rpath-link,"$drm/lib/aarch64-linux-gnu" \
 -ldrm -o "$out/tegra_drv_video.so"
python3 - "$root" "$out" <<'PY'
from pathlib import Path
import hashlib,json,sys
root,out=map(Path,sys.argv[1:])
files=[out/'tegra_drv_video.so',root/'debian/decoder-vic-scale.h',root/'debian/decoder-vic-sustained.h',root/'debian/decoder-vic-filter.h',out/'src/engines/vic.cpp',out/'src/engines/nvdec.cpp',
       root/'debian/patches/vaapi-tegra/0024-opt-in-vic-half-scale.patch',out/'src/main.cpp']
if (out/'include/decoder-h264-idr-test.h').exists():
    files += [out/'include/decoder-h264-idr-test.h',root/'debian/decoder-h264-nonidr-i.h']
(out/'BUILD.json').write_text(json.dumps({'scope':'Build only; explicit 4K to 1080p diagnostic, not production VPP',
 'sustained_limit':2400,'sha256':{str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}},indent=2)+'\n')
PY
