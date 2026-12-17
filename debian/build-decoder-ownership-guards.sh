#!/usr/bin/env bash
# Separate diagnostic DSO; no live installation, device opens or engine tests.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
base="$root/build/decoder-research/vaapi-export-guarded"
mocks="$root/build/decoder-research/vaapi-reference-guarded"
out="$root/build/decoder-research/vaapi-ownership-guarded"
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
patch -d "$out/src" -p1 --batch --fuzz=0 -i "$root/debian/patches/vaapi-tegra/0015-own-picture-storage-and-serialize-api.patch"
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
for check in image buffer surface lifetime handle mapping tiled reference export; do
  preload="$mocks/test-only-image-mock.so"
  checkdir="$mocks"
  if [[ $check == tiled ]]; then preload="$mocks/test-only-tiled-observer.so:$preload"; fi
  if [[ $check == export ]]; then checkdir="$base"; fi
  timeout 30s qemu-aarch64 -L /usr/aarch64-linux-gnu \
    -E LD_LIBRARY_PATH="$drm/lib/aarch64-linux-gnu" -E LD_PRELOAD="$preload" \
    "$checkdir/check-$check-api" "$out/tegra_drv_video.so" > "$out/$check-api-check.log" 2>&1
done
aarch64-linux-gnu-g++ -std=c++17 -O2 -pthread -I"$headers" \
  "$root/debian/decoder-ownership-api-check.cpp" -ldl -o "$out/check-ownership-api"
aarch64-linux-gnu-g++ -std=c++17 -O2 -pthread -fPIC -shared \
  -I"$out/src" -I"$drm/include/libdrm" \
  "$root/debian/decoder-serialization-mock.cpp" -ldl -o "$out/test-only-serialization-mock.so"
timeout 30s qemu-aarch64 -L /usr/aarch64-linux-gnu \
  -E LD_LIBRARY_PATH="$drm/lib/aarch64-linux-gnu" \
  -E LD_PRELOAD="$out/test-only-serialization-mock.so:$mocks/test-only-image-mock.so" \
  "$out/check-ownership-api" "$out/tegra_drv_video.so" > "$out/ownership-api-check.log" 2>&1
python3 - "$root" "$base" "$out" <<'PY'
from pathlib import Path
import hashlib,json,sys
root,base,out=map(Path,sys.argv[1:])
paths={'binary':out/'tegra_drv_video.so','parent_binary':base/'tegra_drv_video.so',
       'ownership_patch':root/'debian/patches/vaapi-tegra/0015-own-picture-storage-and-serialize-api.patch',
       'ownership_test':root/'debian/decoder-ownership-api-check.cpp',
       'serialization_mock':root/'debian/decoder-serialization-mock.cpp',
       'main':out/'src/main.cpp','buffer':out/'src/buffer.h','context':out/'src/context.h'}
(out/'BUILD.json').write_text(json.dumps(dict(
    scope='Picture ownership/API serialization candidate; compile/mocks only, no hardware result',
    sha256={name:hashlib.sha256(path.read_bytes()).hexdigest() for name,path in paths.items()},
    mock_ownership='PASS',prior_mock_apis='PASS',installed_driver_changed=False),indent=2)+'\n')
PY
echo "$out"
