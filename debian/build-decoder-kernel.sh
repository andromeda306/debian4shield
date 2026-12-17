#!/usr/bin/env bash
# Isolated host experiment: no module installation, payload creation or flashing.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
base_source="$root/build/update-review/kernel/linux-7.3.3"
base_output="$root/build/linux-candidate-7.3.3"
output="$root/build/decoder-research/kernel-candidate"
[[ -f $base_output/.config && -f $base_output/vmlinux && ! -e $output ]] || {
    echo 'Need the preserved 7.3.3 candidate and a fresh decoder output directory' >&2; exit 1;
}
mkdir -p "$output/source" "$output/build"
cp -a --reflink=auto "$base_source/." "$output/source/"
cp -a --reflink=auto "$base_output/." "$output/build/"
for patch_file in "$root"/debian/patches/decoder-kernel/*.patch; do
    patch -d "$output/source" -p1 --batch --fuzz=0 -i "$patch_file"
done
"$output/source/scripts/config" --file "$output/build/.config" \
    --enable DRM_TEGRA_STAGING --set-str LOCALVERSION -shield-decoder --disable LOCALVERSION_AUTO
kmake=(make -C "$output/source" O="$output/build" ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu-)
"${kmake[@]}" -s olddefconfig
jobs=$(nproc)
((jobs <= 8)) || jobs=8
"${kmake[@]}" -s -j"$jobs" Image.gz modules
"${kmake[@]}" -s kernelrelease > "$output/KERNEL-RELEASE"
python3 - "$root" "$output" <<'PY'
import hashlib, json, sys
from pathlib import Path
root, output = Path(sys.argv[1]), Path(sys.argv[2])
files = ['build/.config', 'build/arch/arm64/boot/Image.gz',
         'build/drivers/gpu/drm/tegra/tegra-drm.ko', 'KERNEL-RELEASE']
(output / 'BUILD.json').write_text(json.dumps({
    'scope': 'isolated decoder kernel build only; not boot/hardware verified',
    'release': (output / 'KERNEL-RELEASE').read_text().strip(),
    'files': {name: hashlib.sha256((output/name).read_bytes()).hexdigest() for name in files},
    'patches': {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                for p in (root/'debian/patches/decoder-kernel').glob('*.patch')},
    'installed_or_flashed': False}, indent=2)+'\n')
PY
echo 'Compile only. No payload or live module replacement. Next: isolated validation.'
