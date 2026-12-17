# HDR playback and experimental HDR10 tone mapping

Current Main10 GPU scaling is SDR only. It deliberately discards low2bits before
VIC scaling to8-bit output. Never remove the HDR admission guard and treat that
as tone mapping. PQ/HLG transfer conversion, BT.2020->BT.709 gamut conversion,
highlight compression, output range/metadata and dithering are separate stages.

## Verified starting point — 2026-11-17

- Installed Jellyfin FFmpeg advertises CPU `tonemapx`, `tonemap` and `zscale`.
  A filter listing establishes compilation only, not quality or real-time speed.
- The current private HEVC binary does not compile these filters. Unsupported
  HDR jobs retain the installed FFmpeg fallback; global HDR processing stays off.
- User-supplied X1 TRM, VIC Table64, documents none/sRGB/Rec.709 and a reserved
  Rec.2020 gamma mode. No PQ/HLG gamma entry was found. Rec.2020 gamma is not
  ST2084/PQ; current byte-plane bridge has not established HDR processing.
- Compiled libplacebo/OpenCL/CUDA/VAAPI filters do not establish an operational
  compute backend on this headless profile. Do not load a different GPU stack
  or alter clocks/firmware to make a filter listing look usable.

## Implementation sequence

1. CPU reference: deterministic10-bit PQ neutral ramp/patches with known nits,
   proper BT.2020/range metadata; run native `tonemapx` and independently inspect
   SDR black/neutrality/highlights, monotonicity, format and BT.709 metadata.
2. Real HDR10 samples: actual mastering/MaxCLL metadata, varied dark/bright/color
   content, CPU reference output and bounded whole-job speed/memory. Synthetic
   patches are mathematical smoke, not visual/HDR conformance acceptance.
3. Preserve10-bit data through an evidenced pre-scaling bridge. Assess current
   full-precision NVDEC download first; current SDR high-byte VIC path is ineligible.
   Benchmark CPU SIMD tone mapping before considering a shader/compute dependency.
4. If a GPU pipeline is justified, prove its driver/compute/precision support in
   an isolated profile and compare output to the reference. Include gamut,
   transfer, highlight and banding checks rather than only average PSNR.
5. Add explicit HDR10 admission, output SDR metadata, cancellation/fallback,
   Jellyfin actual-client validation and persistent image packaging. HLG/Dolby
   Vision have independent gates. Keep Direct Play for compatible HDR clients.

Primary source for the installed-family thumbnail/HDR filtering design:
https://github.com/jellyfin/jellyfin/blob/master/MediaBrowser.MediaEncoding/Encoder/MediaEncoder.cs
Current built-in filter support was queried read-only over authorized SSH;
no HDR/GPU command or global tone-mapping setting was enabled by that inventory.

## Initial CPU neutral-ramp results

`probe-hdr-cpu-ssh.py` accepts explicit verified SSH inputs and `--run-on-shield`.
It uses a192x192 ten-bit limited-range neutral PQ patch frame (0,1,10,100,1000,
10000nit code points), a CPU-only transient256MiB/15s job and no GPU requests.
Default zscale/linear-float/Hable/BT.709 path PASS:8-bit full-range luma
[0,23,60,142,230,255], chroma128 throughout, unchanged kernel. This is a neutral
smoke only, not color/HDR conformance or real-time throughput acceptance.

`--implementation tonemapx` FAILS this smoke on the installed build: luma
[0,28,73,179,255,177]. Highest patch becomes darker. Both peak10 and peak100
trials gave the same output; changing peak alone did not resolve the anomaly.
Do not declare a filter bug yet: isolate metadata/options/implementation behavior
against a wider reference and real HDR input first. Keep this negative receipt,
use the independent zscale path as the initial reference, and do not enable
Jellyfin HDR or route HDR into the SDR scaler as a workaround.
Receipts:build/reliability-20261117/{hdr-reference-final,hdr-tonemapx-final}.

## HDR10 throughput and highlight investigation — 2026-11-23

A software ramp exercised every nominal limited-range 10-bit PQ luma code
(64–940), with BT.2020 metadata and neutral chroma. On ARM64 Jellyfin FFmpeg
under QEMU, the zscale reference and `tonemapx` Hable were monotonic. BT.2390
reached 255 then fell to 177 in full range, and reached 235 then fell to 168
in limited range. Results repeated at signal peak overrides 10 and 100.
This isolates the failure to the tested BT.2390 configuration. It does not
identify the code-level cause or establish general BT.2390 behavior.
`probe-hdr-cpu-ssh.py --implementation tonemapx-hable` reproduced a monotonic
[0, 21, 54, 135, 255, 255] in the six-patch Shield test, with chroma 128.
The last two patches clip to the same level, so preserve zscale as the
reference for highlight and color comparisons.

**Shield benchmark.** Jellyfin FFmpeg ran three threads with a 300% CPU quota
and 512 MiB memory limit. Synthetic 4K30 downscale alone reached 86.46 fps.
Downscale in 10-bit followed by Hable to 1080p SDR reached 38.24 fps.
Using the first 90 frames of Jellyfin's 4K60 HEVC Main 10 HDR10 test clip
(40 Mbps, PQ, BT.2020, limited range) gave these rates:

| Pipeline | Frames per second |
| --- | ---: |
| CPU HEVC decode only | 15.77 |
| CPU HEVC decode, 1080p scale and Hable | 13.63 |
| CPU HEVC decode, 1080p scale, Hable and x264 ultrafast | 11.52 |

The last run emitted 1920×1080 H.264, yuv420p, limited-range BT.709 primaries,
transfer and matrix. Peak sampled temperature was 38.5°C and dmesg was unchanged.
Results exclude audio, HLS, client playback and sustained load. They screen out
real-time 4K60 for this software path and leave 4K24 unproven. The clip's
published SHA256 verified before the local 5-second remux. Source SHA256
`da108da499153ae4816b6cd50296a6dc56996ae3d30a08c7a14a1108b25a4221`.
[Jellyfin test media](https://tor1.mirror.jellyfin.org/test-videos/)

The installed NVDEC runtime rejected the unmodified clip with ENOSYS and
produced zero frames. The CPU control decoded all 24 requested frames.
FFmpeg's `trace_headers` showed `scaling_list_enabled_flag=1` and
`tiles_enabled_flag=0`. The private decoder rejects enabled scaling lists
in its admission predicate. This clip exposes an independent decoder coverage
gap. Any scaling-list support must implement or prove correct matrix handling,
and validate non-default matrices against an independent CPU decode.

Receipts under `build/hdr-investigation/` include the benchmark, PQ smoke and
input header trace. Naked synthetic filter speed is insufficient to enable
global Jellyfin HDR. HDR still bypasses the SDR VIC path in the appliance.

**Full-precision HDR decode works on a constrained stream.** The original
sample signals the default scaling matrices (neither SPS nor PPS carries custom
matrix data). A separate 24-frame Main 10 PQ re-encode with scaling lists off,
one slice and no B-frames was decoded on the installed Shield profile. NVDEC
and CPU produced identical hashes for all 24 unscaled 3840×2160
`yuv420p10le` frames. The runtime measured 395 ms in NVDEC, 722 ms in download
and 280 ms in planar conversion, with zero VIC work. The hash runs delivered
8.87 fps on NVDEC versus 6.38 fps on a single CPU decode thread, including
raw frame output and hashing. These are validation timings. The separate
three-thread CPU throughput above used the original encode and omitted hashing.
Both runs ended at or below 39.5°C with unchanged kernel logs.

The same constrained clip completed a 24-frame NVDEC → full-precision raw
pipe → CPU Hable → x264 smoke at 9.75 fps. The filter input was explicitly
tagged from the verified source metadata because raw video carries no color
tags. This exercised the filters and encoder with a null output sink. The
two-process prototype has no sustained-throughput, timestamp, or output-quality
acceptance.
Download and planar conversion took 978 ms and 395 ms respectively, versus
412 ms for NVDEC. Prioritize avoiding those copies before adding this path
to Jellyfin.

The posted nvtegra HEVC patch provides a serializer for the NVDEC matrix
layout. It selects PPS matrices when present and otherwise uses SPS matrices
populated by the parser. Its 32×32 luma entries use source indices 0 and 3,
including their DC values. Adapt that layout to our existing `SCALING`
binding at method `0x580`, then compare every output plane against software
decode on the original clip. Custom matrices need their own validation.
[FFmpeg-devel Tegra HEVC patch](https://ffmpeg.org/pipermail/ffmpeg-devel/2024-May/328564.html)

Benchmark a 10-bit scale/tone-map path with fewer frame copies. Keep PQ/BT.2020 signaling
through the bridge and compare the filtered SDR result to the zscale reference
before considering Jellyfin admission. The experiment establishes 10-bit
decoding, with tone mapping and hardware encoding still separate gates.

## Scaling matrices and 10-bit 1080p candidate

The pinned FFmpeg parser now serializes HEVC scaling matrices, and the paired
ABI 3 runtime copies the 1 KiB block into the existing 256-byte-aligned NVDEC
auxiliary region. CPU parsing remains responsible for resolving PPS versus SPS
matrices. The first 24 frames of the original Jellyfin HDR10 clip now match the
unscaled software decode byte for byte. This clip exercises default matrices.
Broader custom-matrix and HEVC conformance coverage remains open.

`-shield_scale1080 2` is explicit and restricted to limited-range 3840×2160
Main 10 PQ/BT.2020 NCL. It produces 1080p 10-bit PQ, preserving the verified
color tags. Its exact CPU 2×2 box path fuses detiling, area averaging, and
planar output. Twenty-four frames matched the independent CPU downscale byte
for byte. The CPU path can use two workers.

With `--vic-main10` and `SHIELD_HEVC_PQ_VIC_TEST=1`, two VIC jobs scale
the low and high bytes together as documented L8A8 and R8G8B8A8 formats.
Source-stream alpha fill preserves the byte otherwise overwritten by opaque
fill. Four standalone plane probes verified exact native-size round trips and
a maximum error of three 10-bit codes after downscale. The independent byte
rounding is approximate. On eight frames of the original HDR sample, max
Y/U/V errors were 3/2/2 codes with PSNR 69.21/69.51/68.42 dB against the
exact box reference, with unchanged kernel logs. Separately, 24 Main8 and 24
Main10 SDR VIC frames matched the installed runtime.

The same original 4K60 clip and 90-frame test yielded:

| Pipeline | fps |
| --- | ---: |
| CPU decode, scale, Hable, x264 | 11.52 |
| NVDEC, exact half-size 10-bit, CPU Hable, x264 | 17.45 |
| NVDEC, both-byte VIC, CPU Hable, x264 with two-worker readback | 21.78 |

The last run produced 1080p limited-range BT.709 video. The isolated pipe is a
constant-frame-rate video-only diagnostic, with verified PQ tags reapplied at
the raw boundary. Its performance is below real-time 24 fps on this source.
Use the probe only for experimental or offline work. Jellyfin keeps its SDR
admission rules. Client-visible color and highlights, audio/subtitle timing,
long-run speed, and real Jellyfin playback remain pending. A direct GEM
read alternative peaked at 22.40 fps under different CPU thread settings in
one run and was discarded in favor of the simpler measured buffered path.

Build with `python3 debian/build-ffmpeg-hevc.py OUTPUT --vic-main10 --no-promote`.
Test `benchmark-hevc-ssh.py --build OUTPUT --mode pq-half --profile
--hash-frames --run-on-shield` with explicit input and SSH arguments. Add
`--pq-vic` to test the approximate hardware scaler. The opt-in add-on is
packaged under `build/hdr-investigation/pq-final-addon/`.

## Single-process 24 fps candidate

The optional `--tonemapx-dir` build mode adds Jellyfin FFmpeg v8.1.3-2's
ARM64 SIMD software filter and shared color helpers. It verifies the digests
of the full upstream patches, applies only the needed sections without fuzz,
and includes the original input files and adapter in the build receipt.
Source inputs are the
[shared colorspace patch](https://github.com/jellyfin/jellyfin-ffmpeg/blob/v8.1.3-2/debian/patches/0004-add-cuda-tonemap-impl.patch)
and [tonemapx patch](https://github.com/jellyfin/jellyfin-ffmpeg/blob/v8.1.3-2/debian/patches/0053-add-simd-optimized-tonemapx-filter.patch).
Keep their original basenames in one directory under `build/`.

```bash
python3 debian/build-ffmpeg-hevc.py build/hdr-candidate \
  --vic-main10 --no-promote --tonemapx-dir build/hdr-investigation
python3 debian/prepare-hevc-runtime-addon.py \
  --build build/hdr-candidate --output build/hdr-addon
```

After separately deploying the candidate add-on on the supported profile,
an offline, limited-range 4K HDR10 to 1080p SDR job can run in one process.
This example requires an AAC-compatible source audio track and a media-volume
output path. Supply a new output path for each test.

```bash
SHIELD_HEVC_PQ_VIC_TEST=1 /opt/shield-hevc/bin/ffmpeg-direct \
  -threads 1 -shield_nvdec 1 -shield_scale1080 2 -i INPUT.mp4 \
  -map 0:v:0 -map '0:a:0?' -filter_threads 2 \
  -vf 'tonemapx=tonemap=hable:desat=0:peak=100:t=bt709:m=bt709:p=bt709:format=yuv420p:range=limited:apply_dovi=0' \
  -fps_mode passthrough -c:v libx264 -threads 2 -preset ultrafast \
  -b:v 6M -maxrate 6M -bufsize 12M -c:a aac -b:a 96k /srv/media/OUTPUT.mp4
```

The single-process run reached 24.44 fps on the initial 90 frames of the
original 60 fps test clip. The reproducible build then processed all 300
frames of the same source retimed to nominal 24 fps with a synthetic AAC
track. It delivered 26.73 fps, 300 1080p limited-range BT.709 H.264 frames and
564 AAC packets. All input/output video timestamps were within 0.1 ms.
The retime preserved the HEVC frame descriptions and changed their timing.
This is bounded 24 fps acceptance on one clip, with sustained throughput on
other sources, 30/60 fps and Android TV visual checks still open.

Verified package: `build/hdr-investigation/pq-tonemapx-addon/`.

The same retimed clip also passed an isolated 2-second HLS segment run at
26.57 fps. FFprobe confirmed the 300-frame 1080p24 H.264 stream, AAC and
matching relative video timestamps across seven MPEG-TS segments.
Installed Jellyfin FFmpeg independently decoded the playlist without errors.
Peak sampled temperature was 38.5°C and the kernel log stayed unchanged.
This is CLI HLS acceptance. Jellyfin routing and Android TV visual validation
still require their own checks.

## Experimental Jellyfin profile

Use `debian/appliance/full-hdr.json` with the pinned
`build/hdr-investigation/pq-tonemapx-addon/shield-hevc-runtime.tar.gz`
as the media input. The remaining inputs are the usual full appliance
inputs. The profile includes the dashboard uploader and surround routing.
The current local bootstrap kit is `build/nested-media/hdr/bootstrap-input/`.

The launcher offers the hybrid path when Jellyfin requests Hable tone
mapping with desaturation 0, peak 100, and Auto or TV range, on a simple
1080p H.264 HLS job. Set `TonemappingAlgorithm` to `hable` in the
Jellyfin encoding settings for this trial. The profile accepts limited-range
4K HEVC Main 10 with PQ and BT.2020 signaling at up to nominal 24 fps.
NVDEC decodes, VIC scales at 10 bits, and the CPU maps to limited-range
BT.709 and encodes H.264. The launcher preflights the actual filter at the
requested seek. Unsupported jobs retain the installed Jellyfin FFmpeg.

The standard image profile retains its accepted SDR acceleration. HDR
Direct Play serves the unmodified file when the client and display support
it. HLG, Dolby Vision, HDR10+ dynamic metadata, HDR output on transcoding,
and general 30/60 fps tone mapping have separate acceptance requirements.
[Jellyfin transcoding documentation](https://jellyfin.org/docs/general/post-install/transcoding/).
