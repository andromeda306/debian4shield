#!/usr/bin/env bash
# Local build of the RAM-only Falcon readiness kernel.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
base="$root/build/vic-research/kernel-candidate"
out=$(realpath -m "${1:-$root/build/nvenc-research/readiness-kernel-final}")
[[ $out == "$root/build/"* && ! -e $out ]]
[[ -f $base/BUILD.json ]]
python3 - "$base" <<'PY'
import hashlib, json, sys
from pathlib import Path
base = Path(sys.argv[1])
for name, expected in json.loads((base / 'BUILD.json').read_text())['files'].items():
    with (base / name).open('rb') as source:
        if hashlib.file_digest(source, 'sha256').hexdigest() != expected:
            raise SystemExit(f'Baseline kernel artifact changed: {name}')
PY

mkdir -p "$out/source" "$out/build"
python3 "$root/debian/prepare-nvenc-bootstrap.py" --output "$out/bootstrap"
cp -a --reflink=auto "$base/source/." "$out/source/"
cp -a --reflink=auto "$base/build/." "$out/build/"
python3 - "$base" "$out" <<'PY'
import sys
from pathlib import Path
base, output = map(Path, sys.argv[1:])
aliases = {base}
legacy = base.parents[2].with_name('omarchy-shield') / base.relative_to(base.parents[2])
if legacy.resolve() == base:
    aliases.add(legacy)
for path in (output / 'build').rglob('*.cmd'):
    old = updated = path.read_text()
    for alias in aliases:
        for folder in ('source', 'build'):
            updated = updated.replace(str(alias / folder), str(output / folder))
    if old != updated:
        path.write_text(updated)
PY
patch -d "$out/source" -p1 --batch --fuzz=0 -i "$out/bootstrap/bootstrap-only.patch"
"$out/source/scripts/config" --file "$out/build/.config" \
    --set-str LOCALVERSION -shield-nvenc-readiness --disable LOCALVERSION_AUTO \
    --enable TEGRA_HOST1X --enable DRM_TEGRA --enable DRM_TEGRA_STAGING \
    --enable DRM_TEGRA_NVENC_EXPERIMENTAL
kmake=(make -C "$out/source" O="$out/build" ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu-)
"${kmake[@]}" -s olddefconfig
for symbol in TEGRA_HOST1X DRM_TEGRA DRM_TEGRA_NVENC_EXPERIMENTAL; do
    grep -qx "CONFIG_${symbol}=y" "$out/build/.config"
done
jobs=$(nproc)
((jobs <= 8)) || jobs=8
"${kmake[@]}" -s -j"$jobs" Image.gz
"${kmake[@]}" -s kernelrelease > "$out/KERNEL-RELEASE"
sha256sum "$out/build/.config" "$out/build/arch/arm64/boot/Image.gz" \
    "$out/bootstrap/bootstrap-only.patch" > "$out/SHA256SUMS"
