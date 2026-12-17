#!/usr/bin/env bash
# Separate userspace diagnostic candidate; no live installation/driver loading.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
base="$root/build/decoder-research/vaapi-status-guarded"
checks="$root/build/decoder-research/vaapi-headless"
out="$root/build/decoder-research/vaapi-reference-guarded"
[[ ! -e $out && -f $base/BUILD.json ]] || { echo 'Need preserved base and fresh candidate output' >&2; exit 1; }
python3 - "$base" <<'PY'
from pathlib import Path
import hashlib,json,sys
p=Path(sys.argv[1]);meta=json.loads((p/'BUILD.json').read_text())
if hashlib.sha256((p/'tegra_drv_video.so').read_bytes()).hexdigest()!=meta['sha256']['binary']:
    raise ValueError('Baseline driver changed')
PY
mkdir -p "$out"
cp -a "$base/src" "$out/src"
patch -d "$out/src" -p1 --batch --fuzz=0 -i "$root/debian/patches/vaapi-tegra/0013-validate-picture-references.patch"
headers="$root/build/decoder-research/sysroot/root/usr/include"
drm="$root/build/gpu-arm64-sysroot/root/usr"
aarch64-linux-gnu-g++ -std=c++17 -O2 -fPIC -shared -Wl,-z,defs \
  -I"$root/debian" -I"$headers" -I"$drm/include" -I"$drm/include/libdrm" \
  "$out/src/main.cpp" "$out/src/objects.cpp" "$out/src/gem.cpp" \
  "$out/src/engines/vic.cpp" "$out/src/engines/nvdec.cpp" \
  -L"$drm/lib/aarch64-linux-gnu" -Wl,-rpath-link,"$drm/lib/aarch64-linux-gnu" \
  -ldrm -o "$out/tegra_drv_video.so"
qemu-aarch64 -L /usr/aarch64-linux-gnu -E LD_LIBRARY_PATH="$drm/lib/aarch64-linux-gnu" \
  "$checks/check-loader" "$out/tegra_drv_video.so" > "$out/loader-check.log" 2>&1
qemu-aarch64 -L /usr/aarch64-linux-gnu -E LD_LIBRARY_PATH="$drm/lib/aarch64-linux-gnu" \
  -E LD_PRELOAD="$checks/test-only-mock-drm.so" "$checks/check-api" "$out/tegra_drv_video.so" > "$out/mock-api-check.log" 2>&1
aarch64-linux-gnu-g++ -std=c++17 -O2 -fPIC -shared \
  -I"$out/src" -I"$drm/include" -I"$drm/include/libdrm" \
  "$root/debian/decoder-mock-drm.cpp" "$root/debian/decoder-mapping-mock.cpp" \
  -o "$out/test-only-image-mock.so"
aarch64-linux-gnu-g++ -std=c++17 -O2 -I"$headers" \
  "$root/debian/decoder-image-api-check.cpp" -ldl -o "$out/check-image-api"
timeout 20s qemu-aarch64 -L /usr/aarch64-linux-gnu \
  -E LD_LIBRARY_PATH="$drm/lib/aarch64-linux-gnu" \
  -E LD_PRELOAD="$out/test-only-image-mock.so" \
  "$out/check-image-api" "$out/tegra_drv_video.so" > "$out/image-api-check.log" 2>&1
aarch64-linux-gnu-g++ -std=c++17 -O2 -I"$headers" \
  "$root/debian/decoder-buffer-api-check.cpp" -ldl -o "$out/check-buffer-api"
timeout 20s qemu-aarch64 -L /usr/aarch64-linux-gnu \
  -E LD_LIBRARY_PATH="$drm/lib/aarch64-linux-gnu" \
  -E LD_PRELOAD="$out/test-only-image-mock.so" \
  "$out/check-buffer-api" "$out/tegra_drv_video.so" > "$out/buffer-api-check.log" 2>&1
aarch64-linux-gnu-g++ -std=c++17 -O2 -I"$headers" \
  "$root/debian/decoder-surface-api-check.cpp" -ldl -o "$out/check-surface-api"
timeout 20s qemu-aarch64 -L /usr/aarch64-linux-gnu \
  -E LD_LIBRARY_PATH="$drm/lib/aarch64-linux-gnu" \
  -E LD_PRELOAD="$out/test-only-image-mock.so" \
  "$out/check-surface-api" "$out/tegra_drv_video.so" > "$out/surface-api-check.log" 2>&1
aarch64-linux-gnu-g++ -std=c++17 -O2 -I"$headers" \
  "$root/debian/decoder-lifetime-api-check.cpp" -ldl -o "$out/check-lifetime-api"
timeout 20s qemu-aarch64 -L /usr/aarch64-linux-gnu \
  -E LD_LIBRARY_PATH="$drm/lib/aarch64-linux-gnu" \
  -E LD_PRELOAD="$out/test-only-image-mock.so" \
  "$out/check-lifetime-api" "$out/tegra_drv_video.so" > "$out/lifetime-api-check.log" 2>&1
aarch64-linux-gnu-g++ -std=c++17 -O2 -I"$headers" \
  "$root/debian/decoder-handle-api-check.cpp" -ldl -o "$out/check-handle-api"
timeout 30s qemu-aarch64 -L /usr/aarch64-linux-gnu \
  -E LD_LIBRARY_PATH="$drm/lib/aarch64-linux-gnu" \
  -E LD_PRELOAD="$out/test-only-image-mock.so" \
  "$out/check-handle-api" "$out/tegra_drv_video.so" > "$out/handle-api-check.log" 2>&1
aarch64-linux-gnu-g++ -std=c++17 -O2 -I"$headers" \
  "$root/debian/decoder-mapping-api-check.cpp" -ldl -o "$out/check-mapping-api"
timeout 20s qemu-aarch64 -L /usr/aarch64-linux-gnu \
  -E LD_LIBRARY_PATH="$drm/lib/aarch64-linux-gnu" \
  -E LD_PRELOAD="$out/test-only-image-mock.so" \
  "$out/check-mapping-api" "$out/tegra_drv_video.so" > "$out/mapping-api-check.log" 2>&1
aarch64-linux-gnu-g++ -std=c++17 -O2 -shared -fPIC -I"$out/src" -I"$drm/include/libdrm" \
  "$root/debian/decoder-tiled-observer.cpp" -ldl -o "$out/test-only-tiled-observer.so"
aarch64-linux-gnu-g++ -std=c++17 -O2 -I"$headers" \
  "$root/debian/decoder-tiled-api-check.cpp" -ldl -o "$out/check-tiled-api"
timeout 20s qemu-aarch64 -L /usr/aarch64-linux-gnu \
  -E LD_LIBRARY_PATH="$drm/lib/aarch64-linux-gnu" \
  -E LD_PRELOAD="$out/test-only-tiled-observer.so:$out/test-only-image-mock.so" \
  "$out/check-tiled-api" "$out/tegra_drv_video.so" > "$out/tiled-api-check.log" 2>&1
aarch64-linux-gnu-g++ -std=c++17 -O2 -I"$headers" \
  "$root/debian/decoder-reference-api-check.cpp" -ldl -o "$out/check-reference-api"
timeout 20s qemu-aarch64 -L /usr/aarch64-linux-gnu \
  -E LD_LIBRARY_PATH="$drm/lib/aarch64-linux-gnu" \
  -E LD_PRELOAD="$out/test-only-image-mock.so" \
  "$out/check-reference-api" "$out/tegra_drv_video.so" > "$out/reference-api-check.log" 2>&1
python3 - "$root" "$out" <<'PY'
from pathlib import Path
import hashlib,json,sys
root,out=map(Path,sys.argv[1:])
paths={'binary':out/'tegra_drv_video.so','matrix_helper':root/'debian/decoder-mpeg2-matrix.h',
       'layout_helper':root/'debian/decoder-nv12-layout.h',
       'matrix_patch':root/'debian/patches/vaapi-tegra/0002-mpeg2-raster-matrix.patch',
       'layout_patch':root/'debian/patches/vaapi-tegra/0003-size-nv12-download-image.patch',
       'image_guard_patch':root/'debian/patches/vaapi-tegra/0004-guard-image-downloads.patch',
       'image_api_test':root/'debian/decoder-image-api-check.cpp',
       'image_mock':root/'debian/decoder-image-mock.cpp',
       'buffer_patch':root/'debian/patches/vaapi-tegra/0005-bound-render-buffers.patch',
       'buffer_helper':root/'debian/decoder-buffer-bounds.h',
       'buffer_api_test':root/'debian/decoder-buffer-api-check.cpp',
       'surface_patch':root/'debian/patches/vaapi-tegra/0006-bound-surface-allocations.patch',
       'surface_helper':root/'debian/decoder-surface-bounds.h',
       'surface_api_test':root/'debian/decoder-surface-api-check.cpp',
       'surface_mock':root/'debian/decoder-surface-mock.cpp',
       'lifetime_patch':root/'debian/patches/vaapi-tegra/0007-retire-contexts-and-buffers.patch',
       'lifetime_api_test':root/'debian/decoder-lifetime-api-check.cpp',
       'handle_patch':root/'debian/patches/vaapi-tegra/0008-bound-handle-index.patch',
       'handle_helper':root/'debian/decoder-handle-table.h',
       'handle_api_test':root/'debian/decoder-handle-api-check.cpp',
       'mapping_patch':root/'debian/patches/vaapi-tegra/0009-guard-mapped-images.patch',
       'mapping_mock':root/'debian/decoder-mapping-mock.cpp',
       'mapping_api_test':root/'debian/decoder-mapping-api-check.cpp',
       'tiled_patch':root/'debian/patches/vaapi-tegra/0010-size-tiled-chroma-blocks.patch',
       'tiled_helper':root/'debian/decoder-tiled-surface-layout.h',
       'tiled_api_test':root/'debian/decoder-tiled-api-check.cpp',
       'tiled_observer':root/'debian/decoder-tiled-observer.cpp',
       'status_audit_patch':root/'debian/patches/vaapi-tegra/0011-audit-firmware-status.patch',
       'status_patch':root/'debian/patches/vaapi-tegra/0012-check-firmware-status.patch',
       'status_helper':root/'debian/decoder-status-check.h',
       'reference_patch':root/'debian/patches/vaapi-tegra/0013-validate-picture-references.patch',
       'reference_api_test':root/'debian/decoder-reference-api-check.cpp'}
(out/'BUILD.json').write_text(json.dumps({'scope':'isolated reference-picture preflight candidate; no hardware result',
    'sha256':{name:hashlib.sha256(p.read_bytes()).hexdigest() for name,p in paths.items()},
    'invalid_display_loader':'PASS','mock_lifecycle':'PASS','mock_image_api':'PASS','mock_buffer_api':'PASS','mock_surface_api':'PASS','mock_lifetime_api':'PASS','mock_handle_api':'PASS','mock_mapping_api':'PASS','mock_tiled_api':'PASS','mock_reference_api':'PASS','installed_driver_changed':False},indent=2)+'\n')
PY
echo "$out"
