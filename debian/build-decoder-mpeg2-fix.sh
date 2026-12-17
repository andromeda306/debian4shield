#!/usr/bin/env bash
# Separate userspace diagnostic candidate; no live installation/driver loading.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
base="$root/build/decoder-research/vaapi-headless"
out="$root/build/decoder-research/vaapi-mpeg2-fixed"
[[ ! -e $out && -f $base/BUILD.json ]] || { echo 'Need preserved base and fresh candidate output' >&2; exit 1; }
python3 - "$base" <<'PY'
from pathlib import Path
import hashlib,json,sys
p=Path(sys.argv[1]);meta=json.loads((p/'BUILD.json').read_text())
if hashlib.sha256((p/'tegra_drv_video.so').read_bytes()).hexdigest()!=meta['binary_sha256']:
    raise ValueError('Baseline driver changed')
PY
mkdir -p "$out"
cp -a "$base/src" "$out/src"
patch -d "$out/src" -p1 --batch --fuzz=0 -i "$root/debian/patches/vaapi-tegra/0002-mpeg2-raster-matrix.patch"
patch -d "$out/src" -p1 --batch --fuzz=0 -i "$root/debian/patches/vaapi-tegra/0003-size-nv12-download-image.patch"
headers="$root/build/decoder-research/sysroot/root/usr/include"
drm="$root/build/gpu-arm64-sysroot/root/usr"
aarch64-linux-gnu-g++ -std=c++17 -O2 -fPIC -shared -Wl,-z,defs \
  -I"$root/debian" -I"$headers" -I"$drm/include" -I"$drm/include/libdrm" \
  "$out/src/main.cpp" "$out/src/objects.cpp" "$out/src/gem.cpp" \
  "$out/src/engines/vic.cpp" "$out/src/engines/nvdec.cpp" \
  -L"$drm/lib/aarch64-linux-gnu" -Wl,-rpath-link,"$drm/lib/aarch64-linux-gnu" \
  -ldrm -o "$out/tegra_drv_video.so"
qemu-aarch64 -L /usr/aarch64-linux-gnu -E LD_LIBRARY_PATH="$drm/lib/aarch64-linux-gnu" \
  "$base/check-loader" "$out/tegra_drv_video.so" > "$out/loader-check.log" 2>&1
qemu-aarch64 -L /usr/aarch64-linux-gnu -E LD_LIBRARY_PATH="$drm/lib/aarch64-linux-gnu" \
  -E LD_PRELOAD="$base/test-only-mock-drm.so" "$base/check-api" "$out/tegra_drv_video.so" > "$out/mock-api-check.log" 2>&1
python3 - "$root" "$out" <<'PY'
from pathlib import Path
import hashlib,json,sys
root,out=map(Path,sys.argv[1:])
paths={'binary':out/'tegra_drv_video.so','matrix_helper':root/'debian/decoder-mpeg2-matrix.h',
       'layout_helper':root/'debian/decoder-nv12-layout.h',
       'matrix_patch':root/'debian/patches/vaapi-tegra/0002-mpeg2-raster-matrix.patch',
       'layout_patch':root/'debian/patches/vaapi-tegra/0003-size-nv12-download-image.patch'}
(out/'BUILD.json').write_text(json.dumps({'scope':'isolated userspace MPEG2 diagnostic; no hardware result',
    'sha256':{name:hashlib.sha256(p.read_bytes()).hexdigest() for name,p in paths.items()},
    'invalid_display_loader':'PASS','mock_lifecycle':'PASS','installed_driver_changed':False},indent=2)+'\n')
PY
echo "$out"
