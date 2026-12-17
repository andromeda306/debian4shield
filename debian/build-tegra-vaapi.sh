#!/usr/bin/env bash
# Host-only experimental mainline decoder build. Never installs/loads on Shield.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
source_dir="$root/build/decoder-research/vaapi-tegra-driver"
output="$root/build/decoder-research/vaapi-headless"
revision=49a56d392a21ef3ff9ed848b6b98293572d14eba
[[ $(git -C "$source_dir" rev-parse HEAD) == "$revision" ]] || {
    echo 'Need the reviewed pinned VA-API source checkout' >&2; exit 1;
}
[[ ! -e $output ]] || { echo 'Preserve previous experimental output first' >&2; exit 1; }
mkdir -p "$output/src"
git -C "$source_dir" archive "$revision" | tar -x -C "$output/src"
patch -d "$output/src" -p1 --batch --fuzz=0 -i "$root/debian/patches/vaapi-tegra/0001-headless-explicit-drm-fd.patch"
headers="$root/build/decoder-research/sysroot/root/usr/include"
drm="$root/build/gpu-arm64-sysroot/root/usr"
aarch64-linux-gnu-g++ -std=c++17 -O2 -fPIC -shared -Wl,-z,defs \
    -I"$headers" -I"$drm/include" -I"$drm/include/libdrm" \
    "$output/src/main.cpp" "$output/src/objects.cpp" "$output/src/gem.cpp" \
    "$output/src/engines/vic.cpp" "$output/src/engines/nvdec.cpp" \
    -L"$drm/lib/aarch64-linux-gnu" -Wl,-rpath-link,"$drm/lib/aarch64-linux-gnu" \
    -ldrm -o "$output/tegra_drv_video.so"
aarch64-linux-gnu-g++ -std=c++17 -O2 -I"$headers" \
    "$root/debian/decoder-loader-check.cpp" -ldl -o "$output/check-loader"
qemu-aarch64 -L /usr/aarch64-linux-gnu \
    -E LD_LIBRARY_PATH="$drm/lib/aarch64-linux-gnu" \
    "$output/check-loader" "$output/tegra_drv_video.so" > "$output/loader-check.log" 2>&1
for variant in driver kernel; do
    header="$output/src/uapi_headers/tegra_drm.h"
    if [[ $variant == kernel ]]; then
        header="$root/build/update-review/kernel/linux-7.3.3/include/uapi/drm/tegra_drm.h"
    fi
    # __user is normally removed by headers_install; it has no userspace ABI.
    aarch64-linux-gnu-g++ -D__user= -I"$drm/include/libdrm" -include "$header" \
        "$root/debian/decoder-uapi-check.cpp" -o "$output/check-uapi-$variant"
    qemu-aarch64 -L /usr/aarch64-linux-gnu "$output/check-uapi-$variant" > "$output/uapi-$variant.txt"
done
diff -u "$output/uapi-driver.txt" "$output/uapi-kernel.txt" > "$output/uapi-diff.txt"
aarch64-linux-gnu-g++ -std=c++17 -O2 -fPIC -shared -I"$drm/include" -I"$drm/include/libdrm" \
    "$root/debian/decoder-mock-drm.cpp" -o "$output/test-only-mock-drm.so"
aarch64-linux-gnu-g++ -std=c++17 -O2 -I"$headers" \
    "$root/debian/decoder-api-check.cpp" -ldl -o "$output/check-api"
qemu-aarch64 -L /usr/aarch64-linux-gnu \
    -E LD_LIBRARY_PATH="$drm/lib/aarch64-linux-gnu" \
    -E LD_PRELOAD="$output/test-only-mock-drm.so" \
    "$output/check-api" "$output/tegra_drv_video.so" > "$output/mock-api-check.log" 2>&1
python3 - "$root" "$output" "$revision" <<'PY'
import hashlib, json, struct, sys
from pathlib import Path
root, output, revision = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
binary = (output / 'tegra_drv_video.so').read_bytes()
if struct.unpack_from('<H', binary, 18)[0] != 183:
    raise ValueError('Expected AArch64 ELF')
patch = root / 'debian/patches/vaapi-tegra/0001-headless-explicit-drm-fd.patch'
(output / 'BUILD.json').write_text(json.dumps({
    'scope': 'experimental host cross-build only; no decoder hardware execution',
    'upstream': 'https://github.com/cyndis/vaapi-tegra-driver', 'revision': revision,
    'binary_sha256': hashlib.sha256(binary).hexdigest(),
    'patch_sha256': hashlib.sha256(patch.read_bytes()).hexdigest(),
    'headless': True, 'explicit_libva_drm_fd': True,
    'undefined_link_symbols_rejected': True,
    'qemu_invalid_display_loader_check': 'PASS',
    'selected_host1x_ioctl_numbers_and_sizes': 'MATCH',
    'qemu_mocked_headless_api_check': 'PASS; no hardware IOCTLs',
    'hardware_decoding_verified': False}, indent=2) + '\n')
PY
echo "$output"
