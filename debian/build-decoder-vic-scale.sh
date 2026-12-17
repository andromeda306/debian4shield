#!/usr/bin/env bash
# Separate opt-in userspace experiment; never installs or opens a GPU device.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
base="$root/build/decoder-research/vaapi-cpu-detile-parallel-final"
out="$root/build/vic-research/scale-20261116/driver"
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
headers="$root/build/decoder-research/sysroot/root/usr/include"
drm="$root/build/gpu-arm64-sysroot/root/usr"
aarch64-linux-gnu-g++ -std=c++17 -O2 -pthread -fPIC -shared -Wl,-z,defs \
 -I"$root/debian" -I"$headers" -I"$drm/include" -I"$drm/include/libdrm" \
 "$out/src/main.cpp" "$out/src/objects.cpp" "$out/src/gem.cpp" \
 "$out/src/engines/vic.cpp" "$out/src/engines/nvdec.cpp" \
 -L"$drm/lib/aarch64-linux-gnu" -Wl,-rpath-link,"$drm/lib/aarch64-linux-gnu" \
 -ldrm -o "$out/tegra_drv_video.so"
python3 - "$root" "$out" <<'PY'
from pathlib import Path
import hashlib,json,sys
root,out=map(Path,sys.argv[1:])
files=[out/'tegra_drv_video.so',root/'debian/decoder-vic-scale.h',
       root/'debian/patches/vaapi-tegra/0024-opt-in-vic-half-scale.patch']
(out/'BUILD.json').write_text(json.dumps({'scope':'Build only; explicit 4K to 1080p diagnostic, not production VPP',
 'sha256':{str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}},indent=2)+'\n')
PY
