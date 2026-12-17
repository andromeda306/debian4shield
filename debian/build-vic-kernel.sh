#!/usr/bin/env bash
# Host files only. Pair decoder support with the existing PMIC experiment.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
base="$root/build/shutdown-research/kernel-candidate"
output="$root/build/vic-research/kernel-candidate"
[[ -f $base/build/vmlinux && ! -e $output ]] || {
    echo 'Need preserved poweroff baseline and fresh VIC output' >&2; exit 1;
}
mkdir -p "$output/source" "$output/build"
cp -a --reflink=auto "$base/source/." "$output/source/"
cp -a --reflink=auto "$base/build/." "$output/build/"
python3 - "$base" "$output" <<'PY'
from pathlib import Path
import sys
base, output = map(Path, sys.argv[1:])
for path in (output/'build').rglob('*.cmd'):
    text = path.read_text()
    new = text.replace(str(base/'source'), str(output/'source')).replace(str(base/'build'), str(output/'build'))
    if new != text:
        path.write_text(new)
PY
for patch_file in "$root"/debian/patches/decoder-kernel/*.patch; do
    patch -d "$output/source" -p1 --batch --fuzz=0 -i "$patch_file"
done
"$output/source/scripts/config" --file "$output/build/.config" \
    --enable DRM_TEGRA_STAGING --set-str LOCALVERSION -shield-vic-test --disable LOCALVERSION_AUTO
kmake=(make -C "$output/source" O="$output/build" ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu-)
"${kmake[@]}" -s olddefconfig
jobs=$(nproc); ((jobs <= 8)) || jobs=8
"${kmake[@]}" -s -j"$jobs" Image.gz modules
"${kmake[@]}" -s kernelrelease > "$output/KERNEL-RELEASE"
python3 - "$output" <<'PY'
from pathlib import Path
import hashlib, json, sys
p = Path(sys.argv[1])
names = ['build/.config','build/arch/arm64/boot/Image.gz',
         'build/drivers/gpu/drm/tegra/tegra-drm.ko','build/drivers/mfd/max77620.o','KERNEL-RELEASE']
(p/'BUILD.json').write_text(json.dumps({
    'scope':'VIC/decoder + PMIC compile only; hardware unverified',
    'release':(p/'KERNEL-RELEASE').read_text().strip(),
    'files':{n:hashlib.sha256((p/n).read_bytes()).hexdigest() for n in names},
    'global_car_patch_applied':False,'installed_or_flashed':False},indent=2)+'\n')
PY
