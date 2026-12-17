#!/usr/bin/env bash
# Build a separate diagnostic library; never installs or opens a physical device.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
mode=${1:?Usage: build-decoder-download-probe.sh profile|cpu|parallel}
case $mode in
 profile) name=vaapi-download-profile; patches=(0021-profile-linear-download.patch) ;;
 cpu) name=vaapi-cpu-detile; patches=(0022-opt-in-cpu-tile-download.patch) ;;
 parallel) name=vaapi-cpu-detile-parallel-final; patches=(0022-opt-in-cpu-tile-download.patch 0023-opt-in-parallel-tile-download.patch) ;;
 *) echo 'Expected profile, cpu or parallel' >&2; exit 1 ;;
esac
base="$root/build/decoder-research/vaapi-h264-bench-proof"
out=$(realpath -m "${2:-$root/build/decoder-research/$name}")
case $out in "$root/build/"*) ;; *) echo "Output must stay under repository build/" >&2; exit 1 ;; esac
[[ ! -e $out ]] || { echo 'Preserve existing results; fresh output required' >&2; exit 1; }
python3 - "$base" <<'PY'
from pathlib import Path
import hashlib,json,sys
p=Path(sys.argv[1]); r=json.loads((p/'BUILD.json').read_text())
assert hashlib.sha256((p/'tegra_drv_video.so').read_bytes()).hexdigest()==r['sha256']['binary']=='6d919afb58bd5fd53b67c82832c05eadf729e38dbc0eb31e2a64e7ab738ea433'
PY
mkdir -p "$out"
cp -a "$base/src" "$out/src"
for patchfile in "${patches[@]}"; do
 patch -d "$out/src" -p1 --batch --fuzz=0 -i "$root/debian/patches/vaapi-tegra/$patchfile"
done
headers="$root/build/decoder-research/sysroot/root/usr/include"
drm="$root/build/gpu-arm64-sysroot/root/usr"
aarch64-linux-gnu-g++ -std=c++17 -O2 -pthread -fPIC -shared -Wl,-z,defs \
 -I"$root/debian" -I"$headers" -I"$drm/include" -I"$drm/include/libdrm" \
 "$out/src/main.cpp" "$out/src/objects.cpp" "$out/src/gem.cpp" \
 "$out/src/engines/vic.cpp" "$out/src/engines/nvdec.cpp" \
 -L"$drm/lib/aarch64-linux-gnu" -Wl,-rpath-link,"$drm/lib/aarch64-linux-gnu" \
 -ldrm -o "$out/tegra_drv_video.so"
python3 - "$root" "$out" "${patches[@]}" <<'PY'
from pathlib import Path
import hashlib,json,sys
root,p=Path(sys.argv[1]),Path(sys.argv[2])
patches=[root/'debian/patches/vaapi-tegra'/s for s in sys.argv[3:]]
inputs=[p/'tegra_drv_video.so',*sorted((p/'src').rglob('*')),root/'debian/decoder-tiled-download.h',*patches]
r={'scope':'Build only; opt-in diagnostic, not production','sha256':{str(f.relative_to(root)):hashlib.sha256(f.read_bytes()).hexdigest() for f in inputs if f.is_file()}}
(p/'BUILD.json').write_text(json.dumps(r,indent=2)+'\n')
PY
