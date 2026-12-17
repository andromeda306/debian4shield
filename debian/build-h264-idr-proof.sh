#!/usr/bin/env bash
# Separate diagnostic DSO; no live installation, device opens or engine tests.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
base="$root/build/decoder-research/vaapi-h264-audited"
mocks="$root/build/decoder-research/vaapi-reference-guarded"
out="$root/build/decoder-research/vaapi-h264-bench-proof"
[[ -f $base/BUILD.json && ! -e $out ]] || { echo 'Need preserved parent and fresh output' >&2; exit 1; }
python3 - "$base" <<'PY'
from pathlib import Path
import hashlib,json,sys
p=Path(sys.argv[1])
receipt=json.loads((p/'BUILD.json').read_text())
for name,path in {'binary':p/'tegra_drv_video.so','main':p/'src/main.cpp'}.items():
    if hashlib.sha256(path.read_bytes()).hexdigest()!=receipt['sha256'][name]:
        raise ValueError('Parent input changed: '+name)
PY
mkdir -p "$out"
cp -a "$base/src" "$out/src"
patch -d "$out/src" -p1 --batch --fuzz=0 -i "$root/debian/patches/vaapi-tegra/0020-opt-in-single-h264-idr-proof.patch"
headers="$root/build/decoder-research/sysroot/root/usr/include"
drm="$root/build/gpu-arm64-sysroot/root/usr"
aarch64-linux-gnu-g++ -std=c++17 -O2 -pthread -fPIC -shared -Wl,-z,defs \
  -I"$root/debian" -I"$headers" -I"$drm/include" -I"$drm/include/libdrm" \
  "$out/src/main.cpp" "$out/src/objects.cpp" "$out/src/gem.cpp" \
  "$out/src/engines/vic.cpp" "$out/src/engines/nvdec.cpp" \
  -L"$drm/lib/aarch64-linux-gnu" -Wl,-rpath-link,"$drm/lib/aarch64-linux-gnu" \
  -ldrm -o "$out/tegra_drv_video.so"
checks="$root/build/decoder-research/vaapi-headless"
timeout 20s qemu-aarch64 -L /usr/aarch64-linux-gnu \
  -E LD_LIBRARY_PATH="$drm/lib/aarch64-linux-gnu" \
  "$checks/check-loader" "$out/tegra_drv_video.so" > "$out/loader-check.log" 2>&1
timeout 20s qemu-aarch64 -L /usr/aarch64-linux-gnu \
  -E LD_LIBRARY_PATH="$drm/lib/aarch64-linux-gnu" \
  -E LD_PRELOAD="$checks/test-only-mock-drm.so" \
  "$checks/check-api" "$out/tegra_drv_video.so" > "$out/mock-api-check.log" 2>&1
python3 - "$out" <<'END'
from pathlib import Path
import hashlib,json,sys
p=Path(sys.argv[1]);(p/'BUILD.json').write_text(json.dumps(dict(scope='Bounded opt-in H264 diagnostic including48-frame HD benchmark; not production',sha256={'binary':hashlib.sha256((p/'tegra_drv_video.so').read_bytes()).hexdigest()}),indent=2)+'\n')
END
