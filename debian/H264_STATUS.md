# H.264 hardware result — 2026-11-14

**PASS:** Shield NVDEC decoded the user's H.264 High 8-bit 1080p and 4K samples.
First eight decoded frames of each were byte-exact against CPU NV12 output.
The 4K comparison used streaming SHA256 plus equal byte length because the
existing comparison utility deliberately refuses inputs larger than64MiB.
No decoder/status failures or new kernel messages occurred in these runs.

A separate48-frame RAM-input benchmark completed every frame:

| Path |1080p fps|4K fps|
|---|---:|---:|
|CPU,4 threads|92.0|26.4|
|NVDEC, frames retained on device|81.1|27.4|
|NVDEC plus CPU download|23.9|7.3|

Short wall-clock measurements include process startup; these are not sustained
playback or transcoding results. Samples are23.976fps. Moving frames back to CPU
is the practical bottleneck; hardware decoding alone does not make software
encoding faster. Direct Play already works and remains the useful server mode.
No HEVC, hardware encoding, multi-stream or production acceleration claim.

## Implemented

Patch0018 rejects unsupported MPEG2 contracts before engine open. Patch0019
repairs H264 reference-slot cleanup, direct8x8 flag translation and transactional
reference/configuration updates. Patch0020 adds explicitly enabled diagnostic
H264 modes, complete single-slice checks and bounded jobs. Normal operation
continues refusing H264 unless the diagnostic environment flags are supplied.

The inherited512KiB colocated-motion buffer was insufficient for HD references.
A checked helper sizes it from macroblock geometry and SPS reference count,
following Mesa's NVIDIA decoder allocation formula. For4K with4 references this
requires10,444,800 bytes. History and macroblock-history capacities are checked.
Source: Mesa commit684c1b339bddbed6f11af93161da1c1bba77edb1,
`src/nouveau/vulkan/rust/video/decode/h264.rs`, lines49–65.

Build order: `bash debian/build-decoder-contract-guards.sh`,
`bash debian/build-decoder-h264-audit.sh`, then
`bash debian/build-h264-idr-proof.sh`. Scripts inspect preserved parent receipts
and require fresh output directories. The final script's historical name does
not limit it to IDR: SHIELD_H264_HD_TEST=1 enables reviewed HD layouts and
SHIELD_H264_BENCH_TEST=1 extends the job cap to48. No script installs the driver.

Hardware benchmark candidate SHA256:
`6d919afb58bd5fd53b67c82832c05eadf729e38dbc0eb31e2a64e7ab738ea433`.
Private receipts: build/decoder-research/h264-{1080,4k}-hardware-20261114,
`h264-real-benchmark-20261114/RUN.json`. Temporary drivers/inputs removed.
Original installed driver and boot/root images unchanged. Peak benchmark50C.
**PASS152 local tests39.373s**, no skips, regression-h264-final-20261114.log.
Compilation, host/ARM64 mocks and actual hardware evidence remain distinct.

## Remaining practical work

Keep Jellyfin CPU/Direct Play usable. Investigate efficient surface handoff only
if pursuing transcoding; CPU download currently loses badly. Broader streams,
multiple slices/contexts, fault recovery, HEVC and encoding remain separate gates.
Shutdown testing stays paused. No reboot, flash, clock or module/reset action.


## Download bottleneck and direct tiled read — 2026-11-14

PASS: patch0021 isolates VIC conversion and the CPU map/unmap interval.
For48 frames:1080p VIC736.6ms / CPU470.7ms;4K VIC2730.2ms / CPU1690.0ms.
Read-only clock sampling confirms vic03 remains19.2MHz under load (34 samples),
nvdec408MHz, EMC800MHz, host1x136MHz. Initial sampling parser hit continuation
lines and recorded nothing; corrected parser requires at least5 fields. No
clock, voltage, runtime-PM, module, boot or kernel setting was changed.
Matching kernel gem.c maps CPU access write-combined, so uncached reads remain
another cost. Matching vic.c requests maximum rate at probe; why the live clock
is19.2MHz remains unresolved. Do not turn this into an unreviewed clock poke.

PASS: patch0022 + decoder-tiled-download.h bypass VIC with an explicit
SHIELD_CPU_DETILE=1 diagnostic. It converts known TegraColor two-GOB layout into
a budgeted normal-memory shadow; default path unchanged. Source layout review:
local Mesa26.2.5 nouveau/nil/copy.rs CopyGOBTegra. Visible dimensions, source
pitch and whole-plane capacities checked before any copy; padding untouched.
Native and actualARM64 tests cover tiny, cropped,1080p/4K, padding and bad bounds.
Eight frames of each real sample are byte-exact to the previous CPU reference;
no NVDEC status or kernel failures.48-frame download benchmark improves
1080p23.9->30.3fps and4K7.3->8.7fps. This is a short test, not sustained
transcoding;4K remains inadequate. Peak45C in these tests. Temporary files removed.
Candidate SHA2566c9f00d94f18e4e9ca0ad93838f45afd69e01b851041cc5e0fc37e059a59d383.
Build: bash debian/build-decoder-download-probe.sh cpu (or profile), preserved
parent required and fresh output only. Existing directories were built with
identical compiler commands before the reusable script was written; receipts
record actual source and binary hashes. Hardware receipt directories:
`download-profile-20261114`, `cpu-detile-hardware-20261114`,
`cpu-detile-benchmark-20261114` under build/decoder-research.
Next useful change is a source-reviewed VIC clock/power-management fix prepared
for a separately approved kernel deployment, or a proper device-resident encode
path. No new image or global decoder installation from this milestone.


## Wider and parallel tile reads — 2026-11-14

**PASS hardware:**64-byte contiguous NEON reads before scattering to cached
rows improve the one-worker path.128-byte batches were pixel-exact but offered
no meaningful gain, so the simpler64-byte implementation is retained.
Patch0023 adds explicitly selected1/2/4 CPU workers on disjoint16-row blocks;
all threads join before image publication, including thread-creation failure.
Only CPU copying is parallel; no concurrent GPU submissions. Default remains1
worker and CPU detile still requires explicit opt-in. Additional workers are
short-lived per download, with no background worker service.

| Download mode |1080p fps|4K fps|
|---|---:|---:|
|Original VIC download|23.9|7.3|
|Previous16-byte direct read|30.3|8.7|
|64-byte read,1 worker|35.8|10.9|
|128-byte read,1 worker (discarded)|36.0|10.9|
|64-byte read,2 workers|38.4|12.5|
|64-byte read,4 workers|39.8|13.1|

Same48-frame fixtures and wall-time method, including process startup; these
are single short runs, not sustained throughput or confidence intervals.
Both2- and4-worker candidates have exact8-frame CPU comparisons for both real
clips, complete NVDEC status and no new kernel faults. Peak46C across these runs.
Four workers gain only about5% over two; prefer two for shared server resources.
4K is still below23.976fps. This improves CPU download, not hardware encoding.

Final DSO SHA256:
`8a705db0fdf170807d3219498f9c711aba258703c62642f2acbed09602e5704f`.
`bash debian/build-decoder-download-probe.sh parallel` produces the byte-identical
verified build in `build/decoder-research/vaapi-cpu-detile-parallel-final`;
optional second argument supplies a fresh output directory. Use the existing
bounded runner with SHIELD_CPU_DETILE=1 and SHIELD_CPU_DETILE_THREADS=2 or4;
this is not a recommendation to load it globally into Jellyfin.
Expanded native/ARM64 tests compare exact visible pixels and unchanged padding
for partial tiles (2x2,66x18,126x30), tiny, cropped,1080p and4K, with actual
threads and invalid partition/capacity checks.

## VIC parent-clock candidate — local preparation only

**PASS object compile / PENDING hardware:** matching kernel
clk-periph.c delegates rate determination to clk-divider.c, which uses only
best_parent_rate; it does not select a faster parent. Live VIC inherits clk_m
at19.2MHz. Tegra210 init table has no VIC parent entry, unlike Tegra124.
Prepared separate, unapplied experimental patch:
`debian/patches/vic-clock-review/0001-tegra210-select-vic-pllp-parent.patch`.
It chooses existing PLL_P and204MHz initial rate, gate off. VIC probe's existing
maximum-rate request can then choose up to PLL_P's408MHz. No PLL/voltage change.
This changes the default for Tegra210 platforms in that experimental kernel;
board-specific scope and operating-point review remain required before promotion.
No claim that this rate is validated on Shield or that it fixes throughput yet.

Compiled only the modified CAR clock object with the exact decoder-kernel saved
compiler command and generated headers. Receipt, actual command and compile log:
`build/decoder-research/vic-clock-review-20261114`. Not linked into a kernel,
not included by any automatic patch glob, no boot image, flash, reboot, module
replacement, debugfs clock write or power/voltage change. A separately reviewed
kernel deployment is required to measure the effect.

Hardware receipts: `cpu-detile-{wide,wide128,2threads,4threads}-{hardware,benchmark}-20261114`
under build/decoder-research. Temporary device inputs/libraries/output removed.
Jellyfin remains HTTP200 Healthy; thermal/storage guards active, zero failed
units,2.7GiB root free,/tmpempty, original installed driver hash unchanged.
