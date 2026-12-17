#!/usr/bin/env bash
# Separate diagnostic DSO; no live installation, device opens or engine tests.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
base="$root/build/decoder-research/vaapi-contract-guarded"
mocks="$root/build/decoder-research/vaapi-reference-guarded"
out="$root/build/decoder-research/vaapi-h264-audited"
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
patch -d "$out/src" -p1 --batch --fuzz=0 -i "$root/debian/patches/vaapi-tegra/0019-repair-disabled-h264-translation.patch"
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
for check in image buffer surface lifetime handle mapping tiled reference export ownership; do
  preload="$mocks/test-only-image-mock.so"
  checkdir="$mocks"
  if [[ $check == tiled ]]; then preload="$mocks/test-only-tiled-observer.so:$preload"; fi
  if [[ $check == export ]]; then checkdir="$root/build/decoder-research/vaapi-export-guarded"; fi
  if [[ $check == ownership ]]; then checkdir="$root/build/decoder-research/vaapi-ownership-guarded"; preload="$checkdir/test-only-serialization-mock.so:$preload"; fi
  timeout 30s qemu-aarch64 -L /usr/aarch64-linux-gnu \
    -E LD_LIBRARY_PATH="$drm/lib/aarch64-linux-gnu" -E LD_PRELOAD="$preload" \
    "$checkdir/check-$check-api" "$out/tegra_drv_video.so" > "$out/$check-api-check.log" 2>&1
done
aarch64-linux-gnu-g++ -std=c++17 -O2 -pthread -I"$headers" \
  "$root/debian/decoder-budget-api-check.cpp" -ldl -o "$out/check-budget-api"
timeout 30s qemu-aarch64 -L /usr/aarch64-linux-gnu \
  -E LD_LIBRARY_PATH="$drm/lib/aarch64-linux-gnu" \
  -E LD_PRELOAD="$mocks/test-only-image-mock.so" \
  "$out/check-budget-api" "$out/tegra_drv_video.so" > "$out/budget-api-check.log" 2>&1
aarch64-linux-gnu-g++ -std=c++17 -O2 -fPIC -shared \
  -I"$out/src" -I"$drm/include" -I"$drm/include/libdrm" \
  "$root/debian/decoder-budget-mock.cpp" -o "$out/test-only-budget-mock.so"
aarch64-linux-gnu-g++ -std=c++17 -O2 -pthread \
  -I"$out/src" -I"$root/debian" -I"$headers" -I"$drm/include" \
  "$root/debian/decoder-gem-budget-check.cpp" -L"$out" -l:tegra_drv_video.so \
  -L"$drm/lib/aarch64-linux-gnu" -Wl,-rpath-link,"$drm/lib/aarch64-linux-gnu" \
  -ldrm -ldl -o "$out/check-gem-budget"
timeout 20s qemu-aarch64 -L /usr/aarch64-linux-gnu \
  -E LD_LIBRARY_PATH="$out:$drm/lib/aarch64-linux-gnu" \
  -E LD_PRELOAD="$out/test-only-budget-mock.so" \
  "$out/check-gem-budget" > "$out/gem-budget-check.log" 2>&1
aarch64-linux-gnu-g++ -std=c++17 -O2 -fPIC -shared \
  -I"$out/src" -I"$drm/include" -I"$drm/include/libdrm" \
  "$root/debian/decoder-mock-drm.cpp" "$root/debian/decoder-fault-mock.cpp" \
  -o "$out/test-only-fault-mock.so"
aarch64-linux-gnu-g++ -std=c++17 -O2 -pthread \
  -I"$out/src" -I"$root/debian" -I"$headers" -I"$drm/include" -I"$drm/include/libdrm" \
  "$root/debian/decoder-fault-api-check.cpp" -L"$out" -l:tegra_drv_video.so \
  -L"$drm/lib/aarch64-linux-gnu" -Wl,-rpath-link,"$drm/lib/aarch64-linux-gnu" \
  -ldrm -ldl -o "$out/check-fault-api"
for mode in wait submit-new submit-legacy status; do
  timeout 20s qemu-aarch64 -L /usr/aarch64-linux-gnu \
    -E LD_LIBRARY_PATH="$out:$drm/lib/aarch64-linux-gnu" \
    -E LD_PRELOAD="$out/test-only-fault-mock.so" \
    "$out/check-fault-api" "$mode" > "$out/fault-$mode-check.log" 2>&1
done
aarch64-linux-gnu-g++ -std=c++17 -O2 -fPIC -shared \
  -I"$out/src" -I"$root/debian" -I"$headers" -I"$drm/include" -I"$drm/include/libdrm" \
  "$root/debian/decoder-mock-drm.cpp" "$root/debian/decoder-contract-mock.cpp" \
  -ldl -o "$out/test-only-contract-mock.so"
aarch64-linux-gnu-g++ -std=c++17 -O2 -I"$headers" \
  "$root/debian/decoder-contract-api-check.cpp" -ldl -o "$out/check-contract-api"
timeout 20s qemu-aarch64 -L /usr/aarch64-linux-gnu \
  -E LD_LIBRARY_PATH="$out:$drm/lib/aarch64-linux-gnu" \
  -E LD_PRELOAD="$out/test-only-contract-mock.so" \
  "$out/check-contract-api" "$out/tegra_drv_video.so" > "$out/contract-api-check.log" 2>&1
python3 - "$root" "$base" "$out" <<'PY'
from pathlib import Path
import hashlib,json,sys
root,base,out=map(Path,sys.argv[1:])
paths={'binary':out/'tegra_drv_video.so','parent_binary':base/'tegra_drv_video.so',
       'h264_patch':root/'debian/patches/vaapi-tegra/0019-repair-disabled-h264-translation.patch',
       'budget_test':root/'debian/decoder-budget-api-check.cpp',
       'resource_helper':root/'debian/decoder-resource-budget.h',
       'fault_helper':root/'debian/decoder-fault-state.h',
       'contract_helper':root/'debian/decoder-mpeg2-contract.h',
       'h264_audit_test':root/'debian/tests/test_h264_translation_audit.py',
       'contract_test':root/'debian/decoder-contract-api-check.cpp',
       'contract_mock':root/'debian/decoder-contract-mock.cpp',
       'fault_test':root/'debian/decoder-fault-api-check.cpp',
       'fault_mock':root/'debian/decoder-fault-mock.cpp',
       'nvdec':out/'src/engines/nvdec.cpp','nvdec_header':out/'src/engines/nvdec.h','vic':out/'src/engines/vic.cpp',
       'gem_budget_test':root/'debian/decoder-gem-budget-check.cpp',
       'budget_mock':root/'debian/decoder-budget-mock.cpp',
       'main':out/'src/main.cpp','buffer':out/'src/buffer.h','context':out/'src/context.h','gem_header':out/'src/gem.h','gem_source':out/'src/gem.cpp'}
(out/'BUILD.json').write_text(json.dumps(dict(
    scope='Disabled H264 source-audit candidate; compile/mocks only, no hardware result',
    sha256={name:hashlib.sha256(path.read_bytes()).hexdigest() for name,path in paths.items()},
    mock_budget='PASS',mock_faults='PASS',mock_contract='PASS',prior_mock_apis='PASS',installed_driver_changed=False),indent=2)+'\n')
PY
echo "$out"
