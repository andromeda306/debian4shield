# Isolated VIC downscale checkpoint — 2026-11-16

Hardware result: H264 3840×2160 decode -> VIC 1920×1080 -> CPU NV12 download
works in the separate diagnostic. It is not installed globally or integrated
with Jellyfin. The existing installed H264 library remains unchanged.

## Correctness and performance

Eight output frames compared against CPU scaling: luma is byte-exact to nearest
neighbour, chroma PSNR is 55.90/50.48 dB, aggregate PSNR 57.16 dB. It is NOT a
filtered-quality scaler. Comparisons to bilinear/area give 38.17/39.00 dB; those
filters intentionally produce different pixels. Do not call all planes exact.

Three short 48-frame trials on the same compressed input, medians:

| Decode/scale/download path | End-to-end fps | CPU seconds per 48 frames |
|---|---:|---:|
| CPU decode + nearest scale | 25.68 | 5.014 |
| NVDEC full download + CPU scale | 11.10 | 4.101 |
| NVDEC + VIC half-scale + small download | 20.47 | 1.115 |

The last path's processing phase, excluding setup, is 24.81 fps. Startup is
included in the end-to-end number. These short clips do not establish sustained
24-fps operation or leave demonstrated encoding headroom. CPU-only is still
faster overall; the GPU path saves about 78% of the measured child CPU time.
No encoding, HEVC, multi-stream or production VPP support is established.

All decoder macroblock/status checks passed, with no new kernel faults or
temporary-file residue. Thermal/storage guards stayed active; sampled peak was
48 C. Hardware kernel is 7.3.3-shield-vic-test with VIC parent PLL_P at 408 MHz.

## Implementation and safety

Patch 0024 permits only the full-frame 3840×2160 -> 1920×1080 geometry when
SHIELD_VIC_HALF_TEST=1. Default equal-size GetImage behavior is retained; other
resizes/crops and mixed CPU-detile flags are refused. Source and target capacity
checks are separate. This diagnostic use of GetImage is not general VAAPI VPP.
No processing capabilities are advertised to Jellyfin or FFmpeg scale_vaapi.

vic-half-decode-probe.cpp uses the public FFmpeg/VAAPI APIs to retain the decoded
GPU surface and request a smaller VAImage. Its null-output benchmark still
copies visible NV12 rows into CPU memory; a compiler barrier prevents dead-store
elimination. It has a 48-frame input budget. Runtime tests add process timeouts,
file-size limits, temperature gates and tmpfs-only temporary staging. Do not run
the test-only allocation shim on hardware.

The ARM64 allocation-only API test verifies rejected options before any mapping
or GPU submission. Actual scaling quality is a separate hardware test. Raw
receipts remain private under build/vic-research/scale-20261116/{hardware,benchmark}.

## Rebuild prerequisites

Matching FFmpeg 8.1.3 headers were obtained from:

- https://ffmpeg.org/releases/ffmpeg-8.1.3.tar.xz
- https://ffmpeg.org/releases/ffmpeg-8.1.3.tar.xz.asc
- https://ffmpeg.org/ffmpeg-devel.asc

Archive SHA256:
7138d28c96d9d3e3af4ee3d8cad72741f8ffb40da90c1112235dea3ecd3178a3.
Detached signature verified against the official HTTPS-distributed release key,
fingerprint FCF986EA15E6E293A5644F10B4322F04D67658D8. GPG owner trust remains
undefined; this is signature/key-fingerprint checking, not a new CA assertion.
Sources, key and signature are ignored build inputs, never deployed firmware.

Place them under build/vic-research/scale-20261116/downloads, verify hash/signature,
extract the archive into the parent directory, then configure headers only:

```bash
cd build/vic-research/scale-20261116/ffmpeg-8.1.3
./configure --arch=aarch64 --target-os=linux --enable-cross-compile \
  --cross-prefix=aarch64-linux-gnu- --disable-all --disable-programs \
  --disable-doc --disable-autodetect --disable-asm
```

No FFmpeg library is built or installed. Link against the existing ARM64
Jellyfin library sysroot. From the repository root:

```bash
bash debian/build-decoder-vic-scale.sh
bash debian/build-vic-half-probe.sh
```

Fresh outputs are required; preserve earlier receipts before rebuilding. The
second script reproduced the tested final executable byte-for-byte.

Next useful work is filtered scaling and proper processing/encoding integration,
with representative content and longer conformance tests. Keep this opt-in;
do not remove codec/job guards to make an unattended transcoder appear ready.

## Filtered and sustained checkpoint — 2026-11-16

PASS isolated built-in bilinear filtering. User-provided Tegra X1 TRM v1.3p,
section15.3.13 (page707), FILTER_LENGTH table65 and SlotConfig (page729)
specify two-tap bilinear as value1 for FilterLengthX/Y. Unlike five/ten-tap
filters, it does not require programmable FilterStruct coefficients. The manual
SHA256 is d92d9f41be6318234be21d2abc02e0539abc0224dbb7eabd4f8e3d74667aac78.
The PDF remains an external local research input, not a committed artifact.

`build-decoder-vic-sustained.sh` creates a separate temporary candidate with
`decoder-vic-filter.h` and `decoder-vic-sustained.h`. Bilinear requires
SHIELD_VIC_BILINEAR_TEST=1 and the existing exact half-scale geometry opt-in.
Default filtering is unchanged. Its extended job cap2400 requires three explicit
flags; all other codec/geometry/allocation/status/fault guards remain. This
candidate is not installed into the reusable image or Jellyfin. The separate
sustained probe has a2400-frame ceiling, requires an additional explicit flag,
and discards output while retaining the actual GPU-to-CPU copy.

Eight-frame comparison (actual GPU NV12 output):

| CPU reference | Bilinear VIC aggregate PSNR | Earlier nearest VIC |
|---|---:|---:|
| Nearest |38.948 dB|57.163 dB|
| Bilinear |45.366 dB|38.166 dB|
| Area |54.111 dB|39.004 dB|

The area reference is close to the intended low-pass result for exactly2:1
reduction. Different phase/chroma conventions prevent byte-exact equality.
This is numerical similarity on one sample, not subjective conformance or a
claim of five/ten-tap quality. Full-frame equal-size behavior remains unchanged;
allocation-only ARM64 geometry/mixed-flag rejection checks PASS for this DSO.

Sustained measurement retains one decoder session across2,304 frames from the
same48-frame H264 clip repeated in a bounded input. There were2,306 successful
NVDEC submissions because of decoder buffering. Each240-frame window includes
normal decode/scale/download work; full-run timing also includes setup/teardown.
Nearest:91.672s,25.133fps overall,25.247fps processing; windows24.891–25.476fps.
First bilinear run:90.971s,25.327fps overall,25.443fps processing;
windows24.955–27.466fps;32.808 child CPU seconds. No encoding or network stream
is included. Peak temperatures48C/46C respectively, zero new kernel faults or
decode-status errors, temporary RAM-only input/output removed. This establishes
>24fps for this repeated sample for about90seconds, not arbitrary-content
throughput, long-term stability,30fps support or production transcoding headroom.
Independent bilinear repeat:91.518s,25.175fps overall,25.288fps processing;
windows25.183–25.453fps,33.410 child CPU seconds,peak45C. Active clock samples
all408MHz. Postcheck:zero failedunits,guardsactive,/tmpempty,CPU44C,VICidle
enable_count0,installed8a705db0... driverunchanged. No remaining workload.

Build only (fresh output directories required):

```bash
bash debian/build-decoder-vic-sustained.sh
bash debian/build-vic-sustained-probe.sh
```

Explicit hardware harness (only on an authorized attended Shield; no default
host or embedded login keys):

```bash
python3 debian/test-vic-sustained-ssh.py --run-on-shield \
  --host shield@<address> --identity <private-key-path> \
  --known-hosts <independently-authenticated-known-hosts> \
  --driver build/vic-research/sustained-20261116/driver-filtered/tegra_drv_video.so \
  --probe build/vic-research/sustained-20261116/probe \
  --clip build/vic-research/scale-20261116/benchmark/4k.h264 \
  --bilinear --output build/vic-research/<fresh-receipt>
```

Harness refuses implicit hardware execution, uses strict SSH host-key checking,
manual boot-local DRM activation and a bounded render-node readiness wait.
The remote check limits work by frame count,170s per child and210s total;
requires active thermal/storage guards, checks temperatures every2s against70C,
checks decode statuses/new kernel faults, and uses temporary RAM with input and
file-size limits. It never changes firmware,clocks,boot slots or global drivers.
Private evidence: build/vic-research/sustained-20261116 including quality-RESULT,
nearest-RESULT,bilinear-RESULT and bilinear-repeat/RESULT.json. Original installed
H264 DSO and production acceleration settings remain unchanged.

Latest2026-11-16:two-worker download,exclusive profiling and a narrow non-IDR-I
userspace candidate passed varied-section checks. See VIC_DOWNLOAD_PROFILE.md
for32–34fps results,pixel comparisons and exact acceptance limits. Earlier
measurements above remain their original serial-copy/repeated-sample scope.
