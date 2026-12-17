#!/usr/bin/env python3
"""Build the opt-in stream-driven HEVC FFmpeg and Tegra runtime."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from shield_build.integrity import digest, verify_hashes

ROOT = Path(__file__).resolve().parents[1]
FFMPEG_SOURCE = "build/vic-research/scale-20261116/downloads/ffmpeg-8.1.3.tar.xz"
NVDEC_HEADER = "build/hevc-20261116/source/nvdec_drv.h"
X264_DEV = "build/vic-research/ffmpeg-20261116/libx264-dev-arm64.deb"
DRIVER = "build/vic-research/session-20261116/driver-long"
DRM = "build/gpu-arm64-sysroot/root/usr"
STAGE = "build/vic-research/image/stage"
RUNTIME = "debian/hevc/runtime.cpp"
ABI = "debian/hevc/runtime.h"
PARSER = "debian/ffmpeg/hevc_shield.inc"
VIC_PATCH = "debian/shield_build/vic_byte_planes.py"
PINNED_INPUTS = {
    FFMPEG_SOURCE: "7138d28c96d9d3e3af4ee3d8cad72741f8ffb40da90c1112235dea3ecd3178a3",
    NVDEC_HEADER: "6211a3cf07e381374d81cee0b7745ebcbad8b6ef7e8fed8d903945a0a8878a73",
    X264_DEV: "1b2d0aaa0dd32bc6b7b1aa97fd244892e824fabab7c9217b5f8d6fc809009542",
}


def replace(text, old, new):
    if text.count(old) != 1:
        raise ValueError("FFmpeg source changed: " + old[:100])
    return text.replace(old, new, 1)


def checked_reuse(path):
    base = path.resolve(strict=True)
    if not base.is_relative_to(ROOT / "build"):
        raise ValueError("Reuse must stay under build/")
    receipt = json.loads((base / "BUILD.json").read_text())
    if receipt.get("tonemapx"):
        raise ValueError("Tone-mapping candidates require an explicit full rebuild")
    hashes = receipt["sha256"]
    binary = str((base / "build/ffmpeg").relative_to(ROOT))
    if not isinstance(hashes, dict) or not {binary, ABI, PARSER}.issubset(hashes):
        raise ValueError("Missing ABI/parser/binary identity in reuse receipt")
    rebuilt = {RUNTIME, VIC_PATCH}
    rebuilt.update(str(p.relative_to(ROOT)) for p in (ROOT / "debian/hevc").glob("*.h")
                   if p != ROOT / ABI)
    verify_hashes(ROOT, hashes, rebuilt=rebuilt, label="Reuse input")
    return base


def publish_receipt(output, reused, main10_vic, tonemapx_inputs, promote):
    paths = [output / "build/ffmpeg", output / "lib/libshield-hevc.so",
             *(ROOT / name for name in (RUNTIME, PARSER, FFMPEG_SOURCE, NVDEC_HEADER))]
    paths += sorted((ROOT / "debian/hevc").glob("*.h"))
    paths += tonemapx_inputs
    if main10_vic:
        paths += [ROOT / VIC_PATCH, output / "drm-source/engines/vic.cpp",
                  output / "drm-source/engines/vic.h"]
    receipt = {
        "main10_vic_scaling": main10_vic,
        "pq_half_mode": True,
        "tonemapx": bool(tonemapx_inputs),
        "scope": "stream-driven optional HEVC FFmpeg/runtime; hardware acceptance separate",
        "reused_ffmpeg_from": str(reused.relative_to(ROOT)) if reused else None,
        "sha256": {str(path.relative_to(ROOT)): digest(path) for path in paths},
    }
    (output / "BUILD.json").write_text(json.dumps(receipt, indent=2) + "\n")
    if promote:
        current = ROOT / "build/hevc-current-product"
        if current.exists() and not current.is_symlink():
            raise ValueError("Refusing an unmanaged current-build path")
        if current.is_symlink() and not current.resolve().is_relative_to(ROOT / "build"):
            raise ValueError("Current build redirects outside build/")
        with tempfile.TemporaryDirectory(prefix=".hevc-current-", dir=current.parent) as temporary:
            link = Path(temporary) / "next"
            link.symlink_to(output.relative_to(current.parent))
            link.replace(current)


def build_runtime(output, main10_vic):
    driver = output / "drm-source"
    shutil.copytree(ROOT / DRIVER / "src", driver)
    if main10_vic:
        from shield_build.vic_byte_planes import apply
        apply(driver)
    for name in ("nvdec_drv.h", "shield_nvdec_drv.h"):
        shutil.copy(ROOT / NVDEC_HEADER, output / "include" / name)
    shutil.copy(ROOT / ABI, output / "include/shield_hevc_runtime.h")
    headers = ROOT / "build/decoder-research/sysroot/root/usr/include"
    drm = ROOT / DRM
    drm_lib = drm / "lib/aarch64-linux-gnu"
    command = ["aarch64-linux-gnu-g++", "-std=c++17", "-O2", "-fPIC", "-shared",
               "-fvisibility=hidden", "-pthread", "-Wl,-z,defs"]
    if main10_vic:
        command.append("-DSHIELD_HEVC_VIC_MAIN10=1")
    command.extend(f"-I{path}" for path in (output / "include", driver, ROOT / "debian",
                                            headers, drm / "include", drm / "include/libdrm"))
    command.extend([str(ROOT / RUNTIME), str(driver / "gem.cpp"), str(driver / "engines/vic.cpp"),
                    f"-L{drm_lib}", f"-Wl,-rpath-link,{drm_lib}", "-ldrm",
                    "-o", str(output / "lib/libshield-hevc.so")])
    with (output / "runtime-compile.log").open("w") as log:
        subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, timeout=60, check=True)


def patch_decoder(source):
    codec = source / "libavcodec/hevc"
    header = codec / "hevcdec.h"
    text = replace(header.read_text(), "    enum HEVCSliceType slice_type;",
                   "    enum HEVCSliceType slice_type;\n    unsigned shield_skip_length;")
    text = replace(text, "    int film_grain_warning_shown;",
                   "    int shield_nvdec;\n    int shield_scale1080;\n    int shield_max_frames;\n"
                   "    struct ShieldHevcRuntime *shield_runtime;\n    int film_grain_warning_shown;")
    header.write_text(text)

    decoder = codec / "hevcdec.c"
    text = decoder.read_text()
    start = text.index("static int hls_slice_header(")
    end = text.index("\nstatic ", start + 10)
    slice_header = text[start:end]
    slice_header = replace(slice_header, "    int i, ret;",
                           "    int i, ret;\n    unsigned shield_skip_start=0;\n    sh->shield_skip_length=0;")
    slice_header = replace(slice_header, "        // when flag is not present, picture is inferred to be output",
                           "        shield_skip_start=get_bits_left(gb);\n"
                           "        // when flag is not present, picture is inferred to be output")
    slice_header = replace(slice_header, "            if (sps->temporal_mvp_enabled)",
                           "            sh->shield_skip_length=shield_skip_start-get_bits_left(gb);\n"
                           "            if (sps->temporal_mvp_enabled)")
    slice_header = replace(slice_header, "        sh->inter_layer_pred = 0;",
                           "        if(IS_IDR(s))sh->shield_skip_length=shield_skip_start-get_bits_left(gb);\n"
                           "        sh->inter_layer_pred = 0;")
    text = text[:start] + slice_header + text[end:]

    point = text.index("static int decode_slice_data(")
    text = text[:point] + '#include "shield_hevc.inc"\n\n' + text[point:]
    text = replace(text, "    if (s->avctx->profile == AV_PROFILE_HEVC_SCC) {",
                   "    if(s->shield_nvdec)return ff_shield_hevc_slice(s,nal);\n\n"
                   "    if (s->avctx->profile == AV_PROFILE_HEVC_SCC) {")
    for function in ("static av_cold int hevc_decode_free(", "static av_cold void hevc_decode_flush("):
        start = text.index(function)
        context = text.index("    HEVCContext", start)
        point = text.index("\n", context) + 1
        text = text[:point] + "    shield_hevc_destroy(s->shield_runtime);s->shield_runtime=NULL;\n" + text[point:]
    text = replace(text, "static const AVOption options[] = {", """static const AVOption options[] = {
    { "shield_nvdec", "Opt-in Tegra210 HEVC DRM decoding (single slice, Main/Main10)", OFFSET(shield_nvdec),AV_OPT_TYPE_BOOL,{.i64=0},0,1,PAR },
    { "shield_scale1080", "4K to 1080p (0 disabled, 1 VIC SDR, 2 P010 PQ box)", OFFSET(shield_scale1080),AV_OPT_TYPE_INT,{.i64=0},0,2,PAR },
    { "shield_max_frames", "Optional HEVC frame limit;0 uses bounded per-job resources", OFFSET(shield_max_frames),AV_OPT_TYPE_INT,{.i64=0},0,INT_MAX,PAR },""")
    output_frames = "    ret = ff_hevc_output_frames(s, s->layers_active_decode, s->layers_active_output,"
    text = replace(text, output_frames,
                   "    if(s->shield_scale1080 && (ret=ff_shield_hevc_output_shape(s))<0)goto fail;\n" + output_frames)
    text = replace(text, "            s->sei.picture_hash.is_md5) {",
                   "            s->sei.picture_hash.is_md5 && !s->shield_scale1080) {")
    # The flush and free paths use the runtime declaration even before the first slice.
    text = replace(text, '#include "hwaccel_internal.h"',
                   '#include "hwaccel_internal.h"\n#include "shield_hevc_runtime.h"')
    decoder.write_text(text)
    shutil.copy(ROOT / PARSER, codec / "shield_hevc.inc")


def build_ffmpeg(output, tonemapx_dir):
    source = output / "source"
    subprocess.run(["tar", "-xf", str(ROOT / FFMPEG_SOURCE), "--strip-components=1",
                    "-C", str(source)], check=True)
    tonemapx_inputs = []
    if tonemapx_dir:
        from shield_build.tonemapx import apply
        tonemapx_inputs = apply(source, tonemapx_dir)
        tonemapx_inputs.append(ROOT / "debian/shield_build/tonemapx.py")
    patch_decoder(source)

    stage_lib = ROOT / STAGE / "usr/lib/aarch64-linux-gnu"
    drm_lib = ROOT / DRM / "lib/aarch64-linux-gnu"
    subprocess.run(["dpkg-deb", "-x", str(ROOT / X264_DEV), str(output / "x264-dev")], check=True)
    (output / "link/libx264.so").symlink_to(stage_lib / "libx264.so.164")
    (output / "pkgconfig/x264.pc").write_text(
        "Name: x264\nDescription: pinned ARM64 x264\nVersion: 0.164.3108\n"
        f"Cflags: -I{output / 'x264-dev/usr/include'}\nLibs: -L{output / 'link'} -lx264\n"
    )
    tools = ROOT / "build/gpu-build-tools/root/usr"
    env = dict(os.environ, PKG_CONFIG_LIBDIR=str(output / "pkgconfig"), PKG_CONFIG_PATH="",
               LD_LIBRARY_PATH=str(tools / "lib/x86_64-linux-gnu"))
    command = [
        str(source / "configure"), "--arch=aarch64", "--target-os=linux", "--enable-cross-compile",
        "--cross-prefix=aarch64-linux-gnu-", f"--pkg-config={tools / 'bin/pkgconf'}",
        "--disable-autodetect", "--disable-everything", "--disable-doc", "--disable-debug",
        "--disable-shared", "--enable-static", "--enable-gpl", "--enable-libx264", "--enable-pthreads",
        "--enable-ffmpeg", "--disable-ffplay", "--disable-ffprobe",
        "--enable-decoder=hevc,h264,rawvideo,wrapped_avframe,aac,ac3,eac3,flac,mp3,opus",
        "--enable-parser=hevc,h264,aac,ac3,flac,mpegaudio,opus",
        "--enable-demuxer=hevc,h264,mov,matroska,mpegts,rawvideo",
        "--enable-muxer=null,rawvideo,mp4,matroska,h264,hevc,hls,mpegts", "--enable-protocol=file,pipe",
        "--enable-filter=scale,format,buffer,buffersink,null,setparams,setsar,fps,trim,setpts,"
        "aresample,anull,volume,aformat,asetpts,apad,atrim",
        "--enable-encoder=libx264,rawvideo,wrapped_avframe,aac,ac3,flac,pcm_s16le",
        f"--extra-cflags=-I{output / 'include'}",
        f"--extra-ldflags=-L{output / 'lib'} -L{drm_lib} -Wl,-rpath-link,{drm_lib}:{stage_lib}",
        "--extra-libs=-lshield-hevc -lstdc++ -ldrm",
    ]
    if tonemapx_inputs:
        command.append("--enable-filter=tonemapx")
    for args, filename in ((command, "configure.log"), (["make", "-j4", "ffmpeg"], "make.log")):
        with (output / filename).open("w") as log:
            subprocess.run(args, cwd=output / "build", env=env, stdout=log,
                           stderr=subprocess.STDOUT, check=True)
    return tonemapx_inputs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--vic-main10", action="store_true", help="Enable VIC byte-plane SDR scaling")
    parser.add_argument("--runtime-only-from", type=Path, help="Reuse hash-checked FFmpeg with matching ABI and parser")
    parser.add_argument("--no-promote", action="store_true", help="Leave the current-build symlink unchanged")
    parser.add_argument("--tonemapx-dir", type=Path, help="Use the pinned Jellyfin ARM64 tone-mapping patches")
    args = parser.parse_args()
    output = args.output.resolve()
    if not output.is_relative_to(ROOT / "build") or output.exists():
        parser.error("Fresh build output required")
    tone_dir = args.tonemapx_dir
    if tone_dir:
        tone_dir = tone_dir.resolve(strict=True)
        if not tone_dir.is_relative_to(ROOT / "build") or args.runtime_only_from:
            parser.error("Tone-mapping inputs require a full build and a patch directory under build/")

    try:
        reused = checked_reuse(args.runtime_only_from) if args.runtime_only_from else None
        pins = {name: expected for name, expected in PINNED_INPUTS.items() if name != X264_DEV or not reused}
        verify_hashes(ROOT, pins)
        driver_receipt = json.loads((ROOT / DRIVER / "BUILD.json").read_text())
        verify_hashes(ROOT, driver_receipt["sha256"], label="VIC driver input")
    except (OSError, ValueError, KeyError) as error:
        parser.error(str(error))

    output.mkdir(parents=True)
    for directory in ("source", "build", "include", "lib", "pkgconfig", "link"):
        (output / directory).mkdir()
    build_runtime(output, args.vic_main10)
    tonemapx_inputs = []
    if reused:
        shutil.copy2(reused / "build/ffmpeg", output / "build/ffmpeg")
    else:
        tonemapx_inputs = build_ffmpeg(output, tone_dir)
    publish_receipt(output, reused, args.vic_main10, tonemapx_inputs, not args.no_promote)
    print("BUILT_HEVC_RUNTIME_WITH_VERIFIED_FFMPEG_REUSE" if reused else "BUILT_STREAM_DRIVEN_HEVC_FFMPEG")


if __name__ == "__main__":
    main()
