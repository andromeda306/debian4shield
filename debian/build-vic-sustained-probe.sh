#!/usr/bin/env bash
# Compile against matching public FFmpeg headers and existing ARM64 libraries.
# Source preparation/verification is documented in VIC_SCALING.md; no installs.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
work="$root/build/vic-research/scale-20261116"
out=$(realpath -m "${1:-$root/build/vic-research/sustained-20261116/probe}")
[[ $out == "$root"/build/* && ! -e $out ]] || { echo 'Need a fresh output path under build/' >&2; exit 1; }
echo "7138d28c96d9d3e3af4ee3d8cad72741f8ffb40da90c1112235dea3ecd3178a3  $work/downloads/ffmpeg-8.1.3.tar.xz" | sha256sum --check --status
[[ -f $work/ffmpeg-8.1.3/libavutil/avconfig.h ]] || {
    echo 'Prepare the signed FFmpeg headers as described in VIC_SCALING.md' >&2; exit 1;
}
headers="$root/build/decoder-research/sysroot/root/usr/include"
drm="$root/build/gpu-arm64-sysroot/root/usr"
libs="$root/build/vic-research/image/stage/usr/lib/jellyfin-ffmpeg/lib"
systemlibs="$root/build/vic-research/image/stage/usr/lib/aarch64-linux-gnu"
aarch64-linux-gnu-g++ -std=c++17 -O2 -pthread -Wall -Wextra -Werror \
    -I"$root/debian" -I"$work/ffmpeg-8.1.3" -I"$headers" "$root/debian/vic-half-sustained-probe.cpp" \
    -L"$libs" -L"$drm/lib/aarch64-linux-gnu" \
    -Wl,-rpath-link,"$libs:$systemlibs:$drm/lib/aarch64-linux-gnu" \
    -lavformat -lavcodec -lavutil -lva -o "$out"
sha256sum "$out"
