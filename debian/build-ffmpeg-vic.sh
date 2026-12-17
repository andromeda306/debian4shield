#!/usr/bin/env bash
# Build an isolated diagnostic FFmpeg; no host/device installation.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
work="$root/build/vic-research/ffmpeg-20261116"
out=${1:-"$work/candidate"}
[[ $out == "$root"/build/* && $(realpath -m "$out") == "$out" && ! -e $out ]] || {
 echo 'Need a fresh normalized absolute output under build/' >&2; exit 1;
}
archive="$root/build/vic-research/scale-20261116/downloads/ffmpeg-8.1.3.tar.xz"
echo "7138d28c96d9d3e3af4ee3d8cad72741f8ffb40da90c1112235dea3ecd3178a3  $archive" | sha256sum -c --status
echo "1b2d0aaa0dd32bc6b7b1aa97fd244892e824fabab7c9217b5f8d6fc809009542  $work/libx264-dev-arm64.deb" | sha256sum -c --status
mkdir -p "$out/source" "$out/build" "$out/pkgconfig" "$out/link"
tar -xf "$archive" --strip-components=1 -C "$out/source"
dpkg-deb -x "$work/libx264-dev-arm64.deb" "$out/x264-dev"
cp "$root/debian/ffmpeg/vf_scale_shield.c" "$out/source/libavfilter/"
python3 - "$root" "$work" "$out" <<'PY'
from pathlib import Path
import sys
root,work,out=map(Path,sys.argv[1:])
src=out/'source'
p=src/'libavfilter/Makefile';p.write_text(p.read_text()+'\nOBJS-$(CONFIG_SCALE_SHIELD_FILTER) += vf_scale_shield.o\n')
p=src/'libavfilter/allfilters.c';s=p.read_text();needle='#include "libavfilter/filter_list.c"';assert needle in s;p.write_text(s.replace(needle,'extern const FFFilter ff_vf_scale_shield;\n'+needle))
p=src/'configure';s=p.read_text();needle='scale_vaapi_filter_deps="vaapi"';assert s.count(needle)==1;p.write_text(s.replace(needle,needle+'\nscale_shield_filter_deps="vaapi"'))
va=root/'build/decoder-research/sysroot/root/usr/include'
drm=root/'build/gpu-arm64-sysroot/root/usr'
libs=root/'build/vic-research/image/stage/usr/lib/jellyfin-ffmpeg/lib'
system=root/'build/vic-research/image/stage/usr/lib/aarch64-linux-gnu'
(out/'link/libx264.so').symlink_to(system/'libx264.so.164')
for name,version,cflags,ldflags in [
 ('libva','1.22.0','-I'+str(va),'-L'+str(libs)+' -lva'),
 ('libva-drm','1.22.0','-I'+str(va),'-L'+str(libs)+' -lva-drm -lva'),
 ('libdrm','2.4.124','-I'+str(drm/'include')+' -I'+str(drm/'include/libdrm'),'-L'+str(drm/'lib/aarch64-linux-gnu')+' -ldrm'),
 ('x264','0.164.3108','-I'+str(out/'x264-dev/usr/include'),'-L'+str(out/'link')+' -lx264')]:
 (out/'pkgconfig'/f'{name}.pc').write_text(f'Name: {name}\nDescription: isolated cross build input\nVersion: {version}\nCflags: {cflags}\nLibs: {ldflags}\n')
PY
export PKG_CONFIG_LIBDIR="$out/pkgconfig"
export PKG_CONFIG_PATH=
export LD_LIBRARY_PATH="$root/build/gpu-build-tools/root/usr/lib/x86_64-linux-gnu"
cd "$out/build"
"$out/source/configure" --arch=aarch64 --target-os=linux --enable-cross-compile \
 --cross-prefix=aarch64-linux-gnu- --pkg-config="$root/build/gpu-build-tools/root/usr/bin/pkgconf" \
 --disable-autodetect --disable-everything --disable-doc --disable-debug --disable-shared --enable-static \
 --enable-gpl --enable-libx264 --enable-vaapi --enable-libdrm --disable-xlib --enable-pthreads \
 --enable-ffmpeg --disable-ffplay --disable-ffprobe \
 --enable-decoder=h264,rawvideo,wrapped_avframe --enable-hwaccel=h264_vaapi --enable-parser=h264 \
 --enable-demuxer=h264,mov,rawvideo --enable-muxer=null,rawvideo,mp4,matroska,h264 \
 --enable-protocol=file,pipe --enable-indev=lavfi \
 --enable-filter=scale_shield,format,hwdownload,scale,buffer,buffersink,null,psnr,color \
 --enable-encoder=libx264,rawvideo,wrapped_avframe \
 --extra-ldflags="-Wl,-rpath-link,$root/build/vic-research/image/stage/usr/lib/aarch64-linux-gnu:$root/build/vic-research/image/stage/usr/lib/jellyfin-ffmpeg/lib"
make -j4 ffmpeg
python3 - "$root" "$out" "$archive" <<'PY'
from pathlib import Path
import hashlib,json,sys
root,out,archive=map(Path,sys.argv[1:])
files=[out/'build/ffmpeg',out/'build/config.h',root/'debian/ffmpeg/vf_scale_shield.c',archive]
(out/'BUILD.json').write_text(json.dumps({'scope':'isolated diagnostic FFmpeg with scale_shield and software x264; no NVENC or install','sha256':{str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}},indent=2)+'\n')
PY
