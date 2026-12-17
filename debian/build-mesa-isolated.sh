#!/usr/bin/env bash
# Native build into a private prefix only. No root, ldconfig or system install.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
arch=${MESA_TARGET_ARCH:-$(uname -m)}
[[ $arch == x86_64 || $arch == aarch64 ]] || { echo 'Unsupported build architecture' >&2; exit 1; }
cross=()
if [[ $arch != "$(uname -m)" ]]; then
  [[ -f ${MESA_CROSS_FILE:-} ]] || { echo 'Cross build requires MESA_CROSS_FILE' >&2; exit 1; }
  cross=(--cross-file "$MESA_CROSS_FILE")
fi
out="$root/build/mesa-isolated-$arch"
archive="$root/build/mesa-26.2.5.tar.xz"
[[ ! -e $out ]] || { echo 'Preserve the existing Mesa output before rebuilding' >&2; exit 1; }
printf '%s  %s\n' 794b3d1729075dae7ebd47c7283b7ca0cdb5dec668f7f11cc0a5d82f6138a0a5 "$archive" | sha256sum -c -
mkdir -p "$out/src"
tar -xf "$archive" --strip-components=1 -C "$out/src"
for patch_file in "$root"/patches/mesa/*.patch; do
  patch -d "$out/src" --batch --fuzz=0 -p1 -i "$patch_file"
done
meson setup "$out/build" "$out/src" "${cross[@]}" --prefix="$out/install" --libdir=lib \
  --buildtype=debugoptimized --wrap-mode=nodownload \
  -Dgallium-drivers=nouveau,tegra,softpipe -Dvulkan-drivers= -Dplatforms= \
  -Degl=enabled -Dgbm=enabled -Dgles1=disabled -Dgles2=enabled \
  -Dopengl=true -Dglx=disabled -Dglvnd=disabled -Dllvm=disabled \
  -Dgallium-va=disabled -Dgallium-rusticl=false -Dvideo-codecs= \
  -Dvalgrind=disabled -Dlibunwind=disabled -Dlmsensors=disabled
meson compile -C "$out/build" -j "${MESA_BUILD_JOBS:-4}"
meson install -C "$out/build"
python3 - "$out" "$arch" <<'PY'
import hashlib, json, platform, sys
from pathlib import Path
out = Path(sys.argv[1])
files = {str(p.relative_to(out / 'install')): hashlib.sha256(p.read_bytes()).hexdigest()
         for p in (out / 'install').rglob('*') if p.is_file()}
(out / 'BUILD-METADATA.json').write_text(json.dumps({
    'architecture': sys.argv[2], 'build_host': platform.machine(),
    'mesa': '26.2.5', 'files': files,
    'scope': 'isolated compilation; no Shield GPU execution or video acceleration proof'
}, indent=2) + '\n')
PY
