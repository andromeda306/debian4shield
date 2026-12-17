#!/usr/bin/env bash
# Build optional probes against private Mesa only; never loads a GPU driver.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
arch=${MESA_TARGET_ARCH:-$(uname -m)}
case $arch in
  x86_64) compiler=cc; deps="$root/build/gpu-build-tools/root/usr/lib/x86_64-linux-gnu" ;;
  aarch64) compiler=aarch64-linux-gnu-gcc; deps="$root/build/gpu-arm64-sysroot/root/usr/lib/aarch64-linux-gnu" ;;
  *) echo 'Unsupported probe architecture' >&2; exit 1 ;;
esac
[[ $arch != "$(uname -m)" ]] || compiler=cc
mesa="$root/build/mesa-isolated-$arch/install"
out=${GPU_PROBE_OUTPUT:-"$root/build/gpu-probes/$arch"}
[[ -f $mesa/include/EGL/egl.h && ! -e $out ]] || { echo 'Need private Mesa and a fresh probe output directory' >&2; exit 1; }
mkdir -p "$out"
for name in gpu-headless-check gpu-video-filter; do
  "$compiler" -O2 -Wall -Wextra -Werror -I"$mesa/include" "$root/debian/$name.c" \
    -L"$mesa/lib" -Wl,-rpath-link,"$mesa/lib" -Wl,-rpath-link,"$deps" \
    -lEGL -lGLESv2 -lgbm -lm -o "$out/$name"
done
python3 - "$root" "$arch" "$out" <<'PY'
import hashlib, json, struct, sys
from pathlib import Path
root, arch, out = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
files = {}
for p in out.iterdir():
    data = p.read_bytes()
    if data[:4] != b'\x7fELF' or struct.unpack_from('<H', data, 18)[0] != {'x86_64': 62, 'aarch64': 183}[arch]:
        raise ValueError('Wrong probe architecture')
    files[p.name] = hashlib.sha256(data).hexdigest()
sources = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
           for p in (root / 'debian/gpu-headless-check.c', root / 'debian/gpu-video-filter.c')}
(out / 'MANIFEST.json').write_text(json.dumps({'architecture': arch, 'files': files,
    'sources': sources, 'scope': 'compiled only; no hardware execution'}, indent=2) + '\n')
PY
echo "$out"
