# Isolated FFmpeg VIC integration — 2026-11-16

PASS actual FFmpeg CLI integration on existing7.3.3-shield-vic-test. The new
scale_shield filter bridges the reviewed experimental driver extension into a
real libavfilter graph:NVDEC H2644K -> VIC bilinear1080p -> two-worker CPU download
-> optional CPU x264. It is a minimal diagnostic FFmpeg8.1.3 build,not a drop-in
replacement for Jellyfin's FFmpeg. No kernel,firmware,installed FFmpeg,global VAAPI
backend or Jellyfin setting was changed. Temporary files were removed.

## Verified outcomes

Actual FFmpeg filter output for8frames matched the earlier diagnostic byte-for-
byte:24,883,200bytes,SHA25695c48e77ed6d92dc0221e0359675f25df72942765c3e0ecceff1b611a549e967.
The separate ARM64 mock graph checks actual pixel copies,timestamps,colour range,
software-frame output,disabled flags,wrong vendor,interlacing,crop,short layouts
and image/map cleanup without any GPU access.

A real96-frame Matroska output independently decoded as H2641920x1080,
24000/1001fps,all96frames present;6,071,326bytes. End-to-end31.321fps at x264
ultrafast CRF23. This is valid lossy software H264 encoding,not hardware NVENC.
The test does not establish a low target bitrate or subjective visual quality.

A matched480-frame comparison on the nonrepeated section near40s:

| Path | Overall fps | Child CPU seconds | Wall seconds |
|---|---:|---:|---:|
|NVDEC+VIC+download, no encode|37.889|8.326|12.668|
|NVDEC+VIC+download+CPU x264|37.121|31.473|12.931|
|CPU decode+area scale+CPU x264|20.852|88.114|23.019|

Both encoding paths used4x264 threads,ultrafast CRF23;filter threads2 and input
rate24000/1001. CPU decode used4threads,GPU decode1. CPU area and VIC bilinear
pixels are close but not identical (earlier54.1dB comparison). These are configured
controls,not a claim that every software preset was exhaustively optimized.
Benchmark packets went to the null muxer;the separate96-frame file test validates
real output. No network/disk-I/O throughput or movie-length reliability claim.
GPU runs had482 correct32400-macroblock submissions each,no new kernel faults;
peak56C across the comparison. Postcheck44C,guardsactive,zero failed units,
2.5GiB rootfree,/tmpempty,VICidle gated,installed8a705db0... driverunchanged.

## Implementation and limits

`debian/ffmpeg/vf_scale_shield.c` accepts only progressive,crop-free3840x2160 VAAPI
NV12 frames from the exact Tegra driver vendor. Output is1920x1080 software NV12.
It uses the previously tested GetImage extension,not standard VAAPI VideoProc.
It preserves frame properties and removes dimension-dependent side data. Mapping
is held until at most2FFmpeg slice workers finish;image lifetime holds a hardware
frame context reference. Its per-instance output ceiling remains2304frames.
All existing driver codec,resource,status,fault and2400-submission caps remain.

The filter requires SHIELD_VIC_FFMPEG_TEST=1,SHIELD_VIC_HALF_TEST=1 and
SHIELD_VIC_BILINEAR_TEST=1. H264 additionally uses the existing diagnostic flags
and the separately reviewed non-IDR-I candidate;no production enablement occurs.
The minimal binary omits normal Jellyfin audio/subtitle functionality. The stock
Jellyfin-generated scale_vaapi chain does not automatically use scale_shield.
A standard VPP/shared-surface interface and full Jellyfin-compatible integration
are separate next gates. Hardware NVENC also still lacks its enabled kernel
client and verified command submission;installing libraries cannot fix that.

## Build inputs and dependency updates

Signed FFmpeg8.1.3 archive/header prerequisites are in VIC_SCALING.md. Matching
ARM64 libx264-dev2:0.164.3108+git31e19f9-2+b1 was fetched from Debian,not NVIDIA.
Package SHA2561b2d0aaa0dd32bc6b7b1aa97fd244892e824fabab7c9217b5f8d6fc809009542.
The cached Debian13 InRelease signatures were verified with gpgv,and its signed
Packages hash checked before using the package's SHA256. Exact metadata and GPG
receipt are private build inputs under ffmpeg-20261116. Header extraction is
private to each build. Runtime x264 and VA/DRM libraries already exist on Shield.

The builder consumes the cached development package as
build/vic-research/ffmpeg-20261116/libx264-dev-arm64.deb. It never downloads or
installs dependencies automatically. From repository root:

```bash
bash debian/build-ffmpeg-vic.sh "$PWD/build/vic-research/<fresh-ffmpeg-output>"
```

FFmpeg internal filter API is version-specific. Update the pinned source/hash
only after signature verification and review of registration/query/lifecycle
APIs;rerun the actual ARM64 graph/CPU-encode tests and hardware pixel/encode gates.
Do not replace Jellyfin's binary with this restricted build. Source registration
checks fail if expected anchors change. GPL-enabled build links x264;the filter
source itself is LGPL-2.1-or-later.

## Explicit hardware reproduction

First activate the existing reviewed diagnostic DRM path and verify host identity.
All hardware commands require explicit target/key/known-hosts arguments and
--run-on-shield. No test contacts hardware implicitly:

```bash
python3 debian/test-ffmpeg-vic-ssh.py --run-on-shield \
 --host shield@<address> --identity <private-key-path> \
 --known-hosts <authenticated-known-hosts> \
 --ffmpeg build/vic-research/ffmpeg-20261116/candidate-final/build/ffmpeg \
 --driver build/vic-research/profile-20261116/driver-nonidr-final/tegra_drv_video.so \
 --clip build/vic-research/profile-20261116/section40.h264 \
 --stage encode --output build/vic-research/<fresh-encode-receipt>
```

Use --stage benchmark for the480-frame comparison. Tests use temporary RAM,
32MiB child file caps,frame checks,90s child deadlines,300s outer timeout,
thermal/storage guards and2s temperature checks with a70C stop threshold.
Encoded smoke output is independently read by installed ffprobe and removed.
No SSH login/private keys are embedded in source or reusable images.

PASS167 local tests36.496s,including actual ARM64 mocked filter graph and CPU
encoder. Early local failures caught declaration placement,hardware-frame source
initialization order,and a missing wrapped_avframe decoder in the minimal build;
all corrected before the final successful hardware test. An initial benchmark's
CPU control failed only at dynamic loading of libva;the CPU environment now has
the same required library path while clearing test flags/preload and forcing
-hwaccel none. A fresh complete comparison PASS followed.

Private evidence:build/vic-research/ffmpeg-20261116/SUMMARY.json,candidate-final/
BUILD.json,encode-smoke/RESULT.json,benchmark-final/RESULT.json,hardware.log,
local-tests-final.log and postcheck.log. No active workload remains.
