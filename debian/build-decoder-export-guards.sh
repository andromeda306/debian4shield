#!/usr/bin/env bash
# Isolated candidate. No installation, physical devices or engine commands.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
base="$root/build/decoder-research/vaapi-reference-guarded"
out="$root/build/decoder-research/vaapi-export-guarded"
[[ -f $base/BUILD.json && ! -e $out ]] || { echo 'Need preserved parent and fresh output' >&2; exit 1; }
python3 - "$base" <<'PY'
from pathlib import Path
import hashlib,json,sys
p=Path(sys.argv[1])
if hashlib.sha256((p/'tegra_drv_video.so').read_bytes()).hexdigest()!=json.loads((p/'BUILD.json').read_text())['sha256']['binary']:
    raise ValueError('Parent binary changed')
PY
mkdir -p "$out"
cp -a "$base/src" "$out/src"
patch -d "$out/src" -p1 --batch --fuzz=0 -i "$root/debian/patches/vaapi-tegra/0014-refuse-unverified-surface-export.patch"
headers="$root/build/decoder-research/sysroot/root/usr/include"
drm="$root/build/gpu-arm64-sysroot/root/usr"
aarch64-linux-gnu-g++ -std=c++17 -O2 -fPIC -shared -Wl,-z,defs \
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
for check in image buffer surface lifetime handle mapping tiled reference; do
  preload="$base/test-only-image-mock.so"
  if [[ $check == tiled ]]; then preload="$base/test-only-tiled-observer.so:$preload"; fi
  timeout 30s qemu-aarch64 -L /usr/aarch64-linux-gnu \
    -E LD_LIBRARY_PATH="$drm/lib/aarch64-linux-gnu" -E LD_PRELOAD="$preload" \
    "$base/check-$check-api" "$out/tegra_drv_video.so" > "$out/$check-api-check.log" 2>&1
done
aarch64-linux-gnu-g++ -std=c++17 -O2 -I"$headers" \
  "$root/debian/decoder-export-api-check.cpp" -ldl -o "$out/check-export-api"
timeout 20s qemu-aarch64 -L /usr/aarch64-linux-gnu \
  -E LD_LIBRARY_PATH="$drm/lib/aarch64-linux-gnu" \
  -E LD_PRELOAD="$base/test-only-image-mock.so" \
  "$out/check-export-api" "$out/tegra_drv_video.so" > "$out/export-api-check.log" 2>&1
python3 - "$root" "$base" "$out" <<'PY'
from pathlib import Path
import hashlib,json,sys
root,base,out=map(Path,sys.argv[1:])
paths={'binary':out/'tegra_drv_video.so','parent_binary':base/'tegra_drv_video.so',
       'export_patch':root/'debian/patches/vaapi-tegra/0014-refuse-unverified-surface-export.patch',
       'export_test':root/'debian/decoder-export-api-check.cpp',
       'main':out/'src/main.cpp'}
(out/'BUILD.json').write_text(json.dumps(dict(
    scope='Export refusal candidate; compile/mock only, no hardware result',
    sha256={name:hashlib.sha256(path.read_bytes()).hexdigest() for name,path in paths.items()},
    mock_export='PASS',prior_mock_apis='PASS',installed_driver_changed=False),indent=2)+'\n')
PY
echo "$out"
