# MPEG2 pixel diagnosis — 2026-11-13

The decoder kernel boots on the Shield and the Tegra driver exposes
`renderD128`. Explicit VA-API hardware frames plus `hwdownload,format=nv12`
produce eight frames, but the installed experimental backend fails the exact
CPU-reference hashes. Jellyfin remains masked for the decoder boot.

The user approved diagnosing this mismatch. All tests below used the same tiny
128x72, eight-frame MPEG2 fixture. Hardware calls were limited to20seconds per
FFmpeg process. Output and diagnostic libraries were staged only in temporary
directories on the256MiB `/tmp` tmpfs, with a2MiB per-file limit. Captures were
copied to ignored host build output; device temporary directories were removed.
No new kernel flash, module reload, clock/power change or persistent driver
replacement occurred during this diagnosis.

## Confirmed bugs and changes

1. VA-API supplies MPEG2 quantization matrices in zigzag order. The backend
   copied them directly into NVDEC raster-order fields. Converting supplied
   matrices to raster order reduced worst luminance error from45 to2 levels.
   Defaults were already raster order and are preserved.
2. The backend's `vaCreateImage` allocated `width * height * 3` bytes, while
   advertising padded pitches and a padded chroma offset. At128x72 it allocated
   27,648 bytes, but advertised pitch256 and chroma offset20,480. The final
   visible chroma byte is beyond that allocation; even page rounding to28,672
   bytes does not cover the last four chroma rows. A diagnostic GEM mapping dump
   confirmed the allocation and visible corruption. The candidate now allocates
   the padded NV12 layout:30,720 bytes, with overflow/invalid-size rejection.

The matrix conversion is in `decoder-mpeg2-matrix.h`; layout calculation is in
`decoder-nv12-layout.h`. Experimental patches0002/0003 are applied only by
`build-decoder-mpeg2-fix.sh`, which preserves the original source/binary and
builds a separate `build/decoder-research/vaapi-mpeg2-fixed` candidate.
Both helpers have native tests with independent scan-order and plane-bound
oracles. The AArch64 DSO build, invalid-display loader, mocked lifecycle and
full86-test suite pass. Mock libraries are never deployed to the Shield.

A separate trial rounding NVDEC picture height72 up to80 did not fix the
chroma problem. That trial was rejected and is not part of the candidate.

## Captured results

| Backend | Maximum Y error | Maximum UV error | Result |
|---|---:|---:|---|
| Installed original |45|242|Visible artifacts; reference mismatch|
| Matrix conversion only |2|213|Large errors confined to bottom four chroma rows|
| Matrix + allocation fixes |2|3|Large artifacts removed; still not exact-reference equal|

For the combined candidate, only two of36,864 chroma samples differ by3; all
other samples differ by at most2. Final-frame mean absolute error is about0.102
for Y and0.136 for UV. CPU-only comparison using FFmpeg's `int`, `simple`,
`simpleauto` and `faani` IDCT choices also gives small differences but no exact
match. Rounding is a plausible explanation for the remaining differences,
not a proved cause or a justification to silently weaken the acceptance gate.

The original strict hash gate remains FAIL. No H264/HEVC/encode tests, larger
workloads, throughput claims or Jellyfin acceleration enablement followed.
This is evidence that the hardware MPEG2 path executes and that the isolated
fixes improve this fixture, not broad codec conformance or production readiness.

## Artifacts and current state

- Captures and comparison receipts:
  `build/decoder-research/mpeg2-pixel-diagnostic-20261113/`.
  `RUN.json`, `PIXEL-COMPARISON.json`, `MATRIX-FIX-*`, `MAP-DEBUG-RUN.json`,
  `FIXED-RUN.json`, `FIXED-COMPARISON.json`, `CPU-IDCT-COMPARISON.json` record
  commands, results and frame data. `map-*.bin` are diagnostic GEM contents.
- Candidate build receipt:
  `build/decoder-research/vaapi-mpeg2-fixed/BUILD.json`.
  Binary SHA256:
  `f80b3a51e77c400e7f7aac165c1748d962e704289e07b96383a0affcd8c8a6d4`.
- Full tests: `build/decoder-research/mpeg2-fixed-tests-20261113.log`,
  `FAKEROOTDONTTRYCHOWN=1 bash debian/test.sh`:86PASS,17.064s.
- Private live health/monitor evidence is under
  `device-info/live-shield-20261108/decoder-*-20261113.log`.

The installed backend remains unchanged, SHA256
`05dc286372829adbc5a49f265416da390cec29611055335a43e1da5d7646c204`.
All diagnostic candidate libraries were removed with their temporary folders.
The Tegra kernel module remains loaded; Nouveau remains unloaded. Jellyfin is
still intentionally masked. Final checks:zero failed units, thermal and storage
guards active,42..45C,2.7GiB root free and `/tmp` empty. No new kernel faults
appeared during these tests. This boot's earlier ext4 journal recovery and
damaged journal rotation predate decoder activation and remain separate issues.
Reviewed release directories/Windows bundles remain unchanged.

## References and next gates

- Installed libva `va.h` documents `VAIQMatrixBufferMPEG2` zigzag order.
  Mesa's `src/gallium/frontends/va/picture_mpeg12.c` also reverses that order.
- [NVIDIA MPEG picture parameters](https://developer.nvidia.com/docs/drive/drive-os/7.0.3/public/drive-os-linux-sdk-api-ref/structNvMediaPictureInfoMPEG1Or2.html)
  describe raster-order quantization matrices required for NVDEC.
- [NVIDIA NVDEC programming guide](https://docs.nvidia.com/video-technologies/video-codec-sdk/13.0/nvdec-video-decoder-api-prog-guide/index.html)
  explains decode versus mapping/postprocessing, surface pitch and lifecycle.
  It explicitly mentions Jetson, with newer Jetson Thor in its capabilities
  table. Do not generalize older SDK restrictions to all Jetson products.
  Its CUDA/libnvcuvid API is not automatically available in this Tegra210
  mainline/Host1x/VA-API stack.

Next: establish a defensible independent MPEG2 conformance/rounding criterion,
broaden bounded fixtures to exercise dimensions and picture/reference types,
and verify all advertised VAImage layout/format paths. Keep exact-match and
tolerance-based evidence separate. Only then assess real media performance,
H264 and Jellyfin integration. NVENC remains a separate driver/API investigation;
the Jellyfin NVIDIA setting cannot substitute for an exposed encoder interface.

## Additional bounded fixtures — 2026-11-13

The user requested continued work. The same temporary combined candidate was
tested on four CPU-generated eight-frame fixtures, still without changing the
installed backend or invoking other codecs. Each process had a20second timeout,
2MiB file cap, tmpfs-only output, temperature gate75C and pre/post kernel checks.
The predeclared operational stop screen was a new fault, over-temperature,
an error above8 levels, or any mismatch for the flat/DC control. This was an
engineering stop screen, not a replacement conformance/acceptance threshold.

| Fixture | Picture types | Exact CPU match | Maximum sample error |
|---|---|---|---:|
| Flat gray128x72 |8I|Yes|0|
| Test pattern128x80 |8I|No|1|
| Custom quantization matrix130x74 |8I|No|1|
| Test pattern176x96 |I/B/B/P/B/B/P/P|No|2|

All expected frames/byte counts were returned with no new kernel fault; all
temperatures stayed below45C in these checks. Commands, fixture hashes, raw
outputs and receipts are under
`build/decoder-research/mpeg2-fixture-matrix-20261113/RESULT.json` and adjacent
files. CPU flat/DC control being exact, all-intra errors at most1 and slightly
larger predicted-frame errors strengthen the IDCT-rounding explanation; they
do not constitute a complete IDCT/decoder conformance test.

[H.262(02/2000), Annex A](https://www.itu.int/rec/dologin_pub.asp?id=T-REC-H.262-200002-S%21%21PDF-E&lang=e&type=items)
specifies IDCT accuracy requirements for defined coefficient/block conditions
and discusses predictive mismatch accumulation. Those requirements are not
simply an arbitrary tolerance between two complete decoded video sequences.
No formal standards-conformance PASS is claimed, and the original fixture's
exact CPU-hash gate remains separately FAIL. A future harness should report
both exact equality and per-plane numeric differences rather than treat a
reference hash as the only possible correctness measurement.

The encoder investigation is now documented in [NVENC_RESEARCH.md](NVENC_RESEARCH.md).


## Offline diagnostics and guarded image candidate — 2026-11-14

Added `compare-decoder-pixels.py` and `shield_build/decoder_pixels.py`.
The tool reads saved, tightly packed, even-sized 8-bit NV12 captures, with
explicit dimensions/frame count and a64MiB per-input cap. It requires regular
files of exactly the declared size, rejects FIFOs without waiting, and reports
SHA256, per-frame and aggregate Y/U/V signed-error histograms, maximum error,
MAE, signed mean, RMSE and PSNR. Zero-error PSNR is JSON null (infinite), not a
nonstandard Infinity value. Exit0 means exact equality,1 means differing pixels,
and2 means invalid input. No numeric tolerance changes the exact-hash gate;
conformance and hardware verification are explicitly false in these reports.

Example, using the latest saved original-fixture captures:

```bash
python3 debian/compare-decoder-pixels.py \
  --reference build/decoder-research/image-guards-hardware-20261114/cpu.nv12 \
  --candidate build/decoder-research/image-guards-hardware-20261114/hardware.nv12 \
  --width 128 --height 72 --frames 8
# Expected exit1: numeric diagnostics are emitted, exact hash remains FAIL.
```

Offline reanalysis of the five older captures reproduced their reported error
bounds. Reports are under `build/decoder-research/pixel-reports-20261114/`.
Seven tests independently check exact/signed errors, U/V interleaving, frame
boundaries, full byte-difference range, invalid sizes/dimensions and CLI results.

### Additional image API defects and isolated fixes

`0004-guard-image-downloads.patch` addresses source defects beyond the earlier
allocation fix:

- QueryImageFormats advertised24 bits per pixel for NV12; it now reports12 and
  zero-initializes the complete format descriptor.
- CreateImage accepted unsupported fourccs while allocating NV12. It now rejects
  them/null arguments, allocates before publishing handles, and records private
  layout metadata. Output descriptors are fully initialized.
- GetImage ignored cropping and image dimensions, then programmed VIC with the
  full source dimensions/pitch. It now supports only full-frame, same-sized NV12
  copies and rejects other rectangles/destinations before map or engine calls.
  Source/destination GEM sizes are checked, and output pitch comes from the
  destination image's recorded layout.
- DeriveImage exposed internally tiled data as an ordinary NV12 VAImage without
  representing the tiling. It now fails explicitly so clients use a linear image
  copy. The [libva image contract](https://github.com/intel/libva/blob/master/va/va.h)
  requires failed derivation when a surface cannot be represented for direct CPU
  access. Returning success is not evidence that the mapping is usable.
- DestroyImage released GEM but left live object handles. It now retires image
  and backing-buffer handles; repeated destruction and stale-buffer mapping are
  rejected. Generic lookups check bounds and dynamic object type instead of
  throwing on unknown IDs or reinterpreting objects of another type.

Build with `bash debian/build-decoder-image-guards.sh` into a fresh
`build/decoder-research/vaapi-image-guarded/`; existing output is refused.
This layers over the preserved matrix/allocation candidate and produces a
separate DSO. SHA256:
`359e17bf0f72237bd37383b4178a27e733d1015be73c72f33537d3b9d75ffce4`.
The original installed DSO and earlier candidates are unchanged.

Actual ARM64 entrypoints are exercised under QEMU using an allocation-only
mock: invalid formats/rectangles/IDs, smaller destination, zero dimensions,
allocation failure, tiled derivation refusal, reserved fields and64 repeated
create/destroy cycles. All successful mock GEM allocations are closed, and
rejected operations make no map/channel/engine ioctl. This tests API behavior,
not GPU execution. The shim and test executable must never be deployed.
Invalid-display and original mocked lifecycle checks also pass.

Initial compile failed because the status constant was named incorrectly;
corrected to libva's VA_STATUS_ERROR_INVALID_IMAGE_FORMAT. Failed output is
preserved as vaapi-image-guarded-failed-status. The corrected build and full
106-test suite PASS (23.629s, FAKEROOTDONTTRYCHOWN=1).

### Bounded hardware regression

The Shield was reachable on the already-running7.3.3-shield-decoder kernel,
with Tegra DRM already loaded, Jellyfin masked, thermal/storage guards active,
zero failed units and about2.7GiB free on root. No driver/module activation,
reboot, flash, clock/power change or persistent installation was performed.

The new DSO was tested only from `/tmp` tmpfs with the original eight-frame
fixture and the four previously exercised fixtures. Each process retained a20s
timeout,2MiB output-file cap and75C temperature gate. Outputs had the expected
frame/byte counts; no new kernel faults were detected and all observed test
temperatures were at most45C. Temporary device files were removed afterward.

| Fixture | CPU exact-hash gate | Max Y/U/V error | Equals prior corrected backend |
| --- | --- | --- | --- |
| Original128x72 | FAIL |2/2/3| Byte-for-byte |
| Flat gray128x72 | PASS |0/0/0| Byte-for-byte |
| All-I128x80 | FAIL |1/1/1| Byte-for-byte |
| Custom matrix130x74 | FAIL |1/1/1| Byte-for-byte |
| I/P/B176x96 | FAIL |2/2/2| Byte-for-byte |

Receipts/captures: `build/decoder-research/image-guards-hardware-20261114/`
and `build/decoder-research/image-guards-matrix-20261114/`. Pixel reports retain
independent U/V statistics and hashes, not just a combined chroma maximum.
The image API changes preserve these known outputs; they do not resolve the
CPU difference, establish standards conformance or validate larger workloads.
Installed baseline SHA05dc2863... remains unchanged; Jellyfin remains masked.

### Remaining source-review gates

The old backend still needs substantial validation before broader media or
Jellyfin use. Source inspection identifies these next issues; no malformed input
was submitted to hardware to investigate them:

- RenderPicture treats parameter data as complete structs without consistently
  checking buffer length, and copies slice ranges without source-range checks.
- Slice-parameter arrays, partial slices and multiple RenderPicture calls need
  explicit handling; currently the first parameter is consumed and counters are
  reset locally. Small successful fixtures do not cover those cases.
- CreateBuffer multiplies size/count before vector allocation without an
  explicit overflow/error policy.
- CreateSurfaces2 computes allocation/pitch before validating the format and
  narrows dimensions/pitch into16-bit fields. Oversized and partial-failure
  handling need a separate bounded review.
- Surface/context/general buffer destruction is still incomplete. The image
  handle fix is not a full lifecycle/thread-safety audit, and object slots are
  not recycled yet.
- Formal IDCT/decoder conformance and additional advertised codecs remain
  separate gates. Do not relax exact hashes or proceed to H264/HEVC simply
  because the engineering error bounds are small.


## Buffer preflight candidate — 2026-11-14

The next isolated candidate, `vaapi-buffer-guarded`, layers
`0005-bound-render-buffers.patch` and `decoder-buffer-bounds.h` over the image
candidate. Build with `bash debian/build-decoder-buffer-guards.sh` into fresh
output; original candidates are preserved. DSO SHA256:
`b4ae1c3aeb09a268b3089ae75f3567a3eafea55216a31a26bc1c81a3104c7f67`.

CreateBuffer now validates nonzero size/count/output, uses a wide product with
an explicit64MiB experimental cap, and converts vector-allocation failure into
a VA error before publishing a handle. Per-element size/count are recorded.
RenderPicture preflights complete parameter structs and slice source ranges
before GEM allocation/map, bounds total submission size and buffer count, and
rejects unknown buffer types. The prototype explicitly rejects parameter arrays,
partial slices, multiple pending parameters and additional slice-bearing batches
in a single picture instead of silently processing them incorrectly. These
restrictions define the tested subset; this is not full VA-API slice support.

BeginPicture/RenderPicture/EndPicture track whether a picture has started,
parameters were supplied and the slice batch completed. Empty, incomplete or
failed batches cannot proceed to engine open. Failed GEM mapping is checked
before memset. This fixes a demonstrated host-mock null-map crash path without
attempting to reproduce the crash on hardware.

Two new tests cover wide-arithmetic oracles and actual ARM64 driver entrypoints
under the allocation-only mock. Overflowing allocation, truncated picture data,
missing parameter/data pairs, out-of-range slice offsets/lengths, partial slices,
arrays and incomplete EndPicture are rejected. A well-formed pair reaches an
intentional mock map failure and returns cleanly, without any engine submission.
The earlier image API/loader/lifecycle checks pass against this new DSO too.
Full suite:108tests PASS17.940s with FAKEROOTDONTTRYCHOWN=1.
Receipt: `build/decoder-research/regression-buffer-guards-20261114.log`.

Initial patch application failed because the upstream context header lacks a
final newline. Added the explicit patch no-newline marker; failed output is
preserved as vaapi-buffer-guarded-failed-patch. Corrected build PASS.

The stricter backend was then checked only on the same five small, valid MPEG2
fixtures under the existing20s/2MiB/75C limits, temporary DSO in `/tmp`, no
persistent replacement. All outputs remain byte-identical to the image-guarded
and earlier matrix/allocation candidates. Original CPU exact-hash gate remains
FAIL2/2/3; flat gray PASS; other fixtures retain their1- or2-level maxima.
No new kernel fault was observed; peak observed temperature46.5C. Receipts:
`build/decoder-research/buffer-guards-hardware-20261114/` and
`buffer-guards-matrix-20261114/`. Device temp files were removed, installed driver
hash unchanged, Jellyfin still masked, guards active, no failed units.
Malformed inputs were tested only under the host/QEMU mock, never on the Shield.

The above buffer checks supersede the unchecked-length/product findings for
this candidate, but not for the still-installed original backend. Remaining
work includes surface sizing/partial allocation cleanup, full context/surface
lifetimes, deliberate support for additional slice layouts, and formal decoder
correctness criteria. H264/HEVC and Jellyfin hardware acceleration remain gated.

## Surface allocation candidate — 2026-11-14

`vaapi-surface-guarded` layers patch0006 and decoder-surface-bounds.h over the
buffer-guarded backend. The builder preserves previous candidates and produces
a separate DSO. Width/height/count and NV12 pitch/size are checked before any
allocation or uint16 narrowing. Experimental limits are64surfaces per batch,
64MiB per surface and128MiB per batch; these are allocation budgets, not decoder
capabilities or a global live-memory quota. Unsupported formats/attributes fail
before allocation. Pixel-format NV12, internal VA memory and integer usage hints
are handled explicitly rather than ignoring arbitrary external-memory requests.

Surface IDs are published only after the complete batch succeeds. Partial GEM
failure unwinds every preceding surface/buffer. DestroySurfaces validates the
whole list before mutation, rejects duplicate/invalid handles, retires the pair
and releases GEM storage. Object creation holds unique ownership until handle
publication, covering vector-allocation exceptions. This is not a concurrent
object-lifetime guarantee; slot recycling and context/general-buffer destruction
remain separate work, as do exported/borrowed-reference lifetime semantics.

Host tests exercise wide layout arithmetic and real AArch64 entrypoints under
an allocation-only mock: invalid dimensions/count/format/attributes, third-GEM
failure with two prior successes, untouched caller IDs, full rollback, duplicate
and stale handles, and128 create/destroy cycles with equal allocation/close
counts and no engine IOCTL. Prior image/buffer/API/loader gates also pass.
Full110tests PASS17.757s after rerunning with loopback/ptrace available. Initial
restricted run had eight socket errors and one PRoot permission failure; no
product-test failure is concealed.

DSO SHA256 e497a8fe15560e63b48a5cc6b4de2606f0b2bc13dfb14a731056156b2d442d8f.
A temporary copy was tested on the already-running decoder kernel against the
same original fixture and four valid small fixtures only. All outputs match the
previous buffer-guarded candidate byte for byte. Original CPU-exact gate still
FAIL(maxY/U/V2/2/3), flatgray exact, allI/custommatrix max1, IPB max2. No new
kernel faults; peak47.5C. No malformed hardware inputs, module activation,
clock changes, reboot, flash or persistent driver replacement. Temporary files
removed; original installed DSO unchanged, guards active, Jellyfin runtime-masked,
zero failed units and2.7GiB root free. Receipts live under surface-guards-hardware-
20261114 and surface-guards-matrix-20261114 in build/decoder-research.

## Context and application-buffer retirement — 2026-11-14

The separate `vaapi-lifetime-guarded` candidate adds patch0007 over the surface
candidate. DestroyContext now validates and retires its handle and releases its
owned slice GEM allocations. It can cancel a picture that has not been submitted;
engine runs in this backend wait synchronously. This is not a concurrent API or
asynchronous cancellation guarantee.

DestroyBuffer now frees application-created buffer storage and invalidates its
handle. Image/surface-owned buffers cannot be independently destroyed through
that API. Map/unmap counts reject premature destruction and unmatched unmaps;
CreateBuffer/CreateContext turn handle-publication allocation failure into a VA
error. This does not complete mapped-image destruction or exported-reference
lifetime handling. Slot entries remain tombstones; generation-aware bounded
handle-table reuse still needs a separate design to avoid stale-handle aliasing.

The ARM64 mock test performs512 context/buffer retirement cycles, validates
contents across nested maps, checks deletion rejection while mapped, stale and
wrong-owner handles, and pending-picture cancellation. Previous surface/image/
buffer/loader checks also pass. All111local tests PASS23.716s.
DSO SHA256 ce17d1fb88fa32db37c6a2f2e187913a6f2001f9e64842a8b7b47ac678e394ab.

The same five valid, small MPEG2 fixtures ran with only a temporary DSO and the
existing20s/2MiB/75C limits. All outputs are byte-identical to the prior surface
candidate. No new kernel faults; peak46C across these runs. CPU-exact gate still
fails original2/2/3; gray is exact, allI/custom max1, IPB max2. No malformed
hardware tests, module load, persistent installation, flash, reboot or clocks
changed. Temporary files removed, original installed driver unchanged, guards
active, Jellyfin runtime-masked, zero failed units and2.7GiB root free.
Receipts: lifetime-guards-hardware-20261114 and lifetime-guards-matrix-20261114;
full suite log regression-lifetime-guards-20261114.log under build/decoder-research.

## Bounded live-handle index — 2026-11-14

Patch0008 replaces the append-only pointer/tombstone vector with an index of live
objects. IDs increase monotonically and are never reused within one driver
instance, so stale handles cannot alias new objects. Metadata follows the peak
live-object count rather than lifetime allocations. The index has a65,536-live-
object cap and rejects allocation before reserved32-bit IDs/wraparound. This
bounds index metadata, not all decoder memory; eventual ID exhaustion requires
reinitialization. It is an alternative to generation/slot reuse, not a claim
of complete concurrent object lifetime safety.

CreateImage now builds its description privately and unwinds the image handle
and GEM if buffer-handle publication fails. The caller output stays unchanged.
Host tests cover200,000 index insert/erase cycles, live-cap/exhaustion/clear and
stale-ID rules. Actual ARM64 API tests fill the index, trigger second-image-
handle failure, then run100,000 buffer retirements; no engine is opened. All
prior gates and113local tests PASS24.687s. DSO SHA256:
2491e9e65db6d198459dee7a4e70bdd51bed90ace47b3a526070715d48f1d50a.

Five previously reviewed valid hardware fixtures are byte-identical to the
lifetime candidate, no new kernel faults, peak46.5C. Exact CPU discrepancies
remain unchanged; no conformance promotion. Receipts: handle-guards-hardware-
20261114 and handle-guards-matrix-20261114. No driver activation or persistent
replacement, flash, reboot or clocks changed. Malformed/capacity tests are host
mocks only. Next gate is mapped-image destruction/device-write ownership.

## Mapped-image ownership — 2026-11-14

Patch0009 rejects DestroyImage while its buffer remains CPU-mapped, and rejects
GetImage device writes while a source/destination buffer is publicly mapped.
The host-only mapping shim supplies anonymous CPU memory, tracks actual unmap,
and delegates allocation to the existing mock. Sixty-four nested-map cycles
verify retained contents, no device-copy mapping attempts while mapped, and
release after the final unmap. No mock is deployed on hardware. All114tests
PASS19.000s. Five existing valid hardware fixtures remain byte-identical to
the handle candidate, with no new faults. This does not cover arbitrary
exported DMA-BUF ownership or concurrent callers.

## Independent regression exposed a tiled chroma under-allocation

Three sub-2MiB samples were downloaded from the official
[FFmpeg FATE MPEG2 corpus](https://fate-suite.ffmpeg.org/mpeg2/) and inspected
only on the host initially. FATE definition bytes were checked against the
Git blob IDs returned by the official FFmpeg GitHub API. CPU strict decoding
of the first eight frames succeeds for all three. sony-ct3.bs and tcela-6.bits
are720x480 interlaced and were NOT hardware tested. The progressive
matrixbench_mpeg2.lq1.mpg is716x236, 8-bit4:2:0, with stable dimensions across
the first16 inspected frames. Sample SHA256:
85e49a80cd97b0c91a548ffa7ab980575d55c8e6e2c9148a1d7bd8c2ce9b77d1.
Eight NV12 frames require2,027,712bytes, below the existing2MiB file cap.
These are regression samples, not asserted standards-conformance vectors.

The mapped-image candidate produced NVDEC SMMU read/write faults on this sample
while FFmpeg exited0. Peak errors were Y199/U138/V130. The fault screen caught
this and subsequent hardware submissions stopped until the new footprint was
reviewed and host tested. This is a real failure, not a rounding discrepancy.
Original failed captures/messages remain preserved under
independent-progressive-hardware-20261114. FFmpeg exit0 alone is insufficient;
firmware-status/error propagation needs a separate audit.

The [Linux NVIDIA modifier documentation](https://github.com/torvalds/linux/blob/master/include/uapi/drm/drm_fourcc.h)
defines GOBs as64x8 with vertical stacking. Our NVDEC gob_height0 selects two
GOBs, and VIC uses TWO_GOB/SlotBlkHeight1: each plane must cover16-row blocks.
The allocator rounded luma height to16 but reserved only half that many rows
for chroma, without rounding chroma independently. At716x236, pitch768 and
luma240, the old allocation was276,480bytes; page rounding covers278,528bytes.
The chroma plane needs128 rows rather than120: total282,624bytes. The deficit
is one mapped page. Tiny128x72 tests were accidentally covered by page rounding.

Patch0010 and decoder-tiled-surface-layout.h reserve complete chroma blocks for
internal tiled surfaces only. Chroma offset/pitch and linear VAImage allocation
remain unchanged. Independent native oracles cover dimensions/counts/budgets,
and an ARM64 allocation observer verifies real CreateSurfaces2 allocations
versus linear CreateImage sizes. All earlier API tests and116local tests
PASS19.199s. Candidate DSO SHA256:
b5a40c04417b7eff0bad493de65e723da0323e424c09fad5349f26c85dfc9bf5.

After the original small fixture passed unchanged, the same independent eight
frames were retried once with the fixed candidate. No new kernel messages or
SMMU faults; maximum errors dropped to Y3/U2/V1. All five earlier fixtures also
remain byte-identical. Exact CPU hashes still FAIL where previously unequal;
this fixes a footprint bug without claiming general conformance. Post-fix
receipts: independent-progressive-tiled-20261114, tiled-guards-hardware-20261114
and tiled-guards-matrix-20261114. Postchecks: zero failed units, guards active,
Jellyfin runtime-masked, root2.7GiB free, original installed DSO unchanged and
temporary captures/libraries removed. No module activation, reboot, flash,
persistent install or clock change occurred. H264/HEVC remain gated.

## Firmware status and reference preflight — 2026-11-14

The driver allocated a status page but never read it, and the legacy submission
path returned directly after waiting. Diagnostic patch0011 clears the output
page per submission and reads it after either wait path. The original fixture
reports40 correctly decoded macroblocks per picture, zero error fields and
changing reserved/timing data. Reserved fields are deliberately ignored.

Patch0012 pins the reviewed56-byte status ABI and offsets, rejects missing or
incomplete progress, error macroblocks, error_status and slice-header errors,
and returns an error through the existing EndPicture VA error path. A successful
trace is opt-in per process with SHIELD_NVDEC_STATUS_TRACE=1; error diagnostics
remain enabled. This candidate's execution gate is MPEG2-only; no H264/HEVC
hardware support is inferred. Host tests inject error/missing/partial reports
and compile the actual EndPicture body with a mocked engine to check propagation.
No hardware fault injection or malformed bitstream was attempted.

Known generated fixtures report40/40,45/45 or66/66 macroblocks as appropriate.
The progressive716x236 fixture reports675/675. All pixels remain byte-identical
to the tiled-allocation candidate and there are no new kernel faults. Status
validation is additional evidence, NOT a replacement for SMMU/kernel checks:
we did not deliberately restore the under-allocation to test firmware reporting
of that fault. No claim is made that every DMA/SMMU failure appears in status.

Trace analysis exposed an earlier reporting assumption: eight OUTPUT frames on
the independent sample invoke13 decode calls because of buffering/reordering.
An initial eight-status-record assertion failed; corrected evidence records13
complete reports and8outputs. The run stayed within its20s/2MiB/75C gates and
reviewed progressive input, but -frames:v8 is NOT a hard eight-submission cap.
shield_build/decoder_status.py and summarize-decoder-status.py now distinguish
these counts and reject missing/malformed/error traces. Their count budget is
post-run validation, not pre-submit execution enforcement. Input-packet bounding
is the next harness change. Exact pixel/conformance gates remain unchanged.

Patch0013 preflights reference existence, width/height/pitch/format and tiled
storage before allocation/submission. The unfinished H264 path's reference
count is bounded to its16-entry arrays. ARM64 mock tests cover17/255 counts and
mismatched/stale references without opening any codec engine. This is host-only
H264 safety groundwork; the execution gate still refuses H264.

All123local tests PASS19.530s. Final candidate SHA256:
ebb60e8773f1a8cc0bdda2b5819f8652c1faf7d1e0d00ff532371718a9b9b57b.
All six reviewed MPEG2 inputs reproduce prior pixels, complete firmware status
and no new kernel faults. Device remains healthy with2.7GiB free, guards active,
Jellyfin runtime-masked and the installed original DSO unchanged. Temp DSOs and
captures removed; no module activation, flash, reboot or clocks changed.
Receipts: status-audit-hardware-20261114, status-guards-*, reference-guards-*,
independent-progressive-status/reference-20261114 under build/decoder-research.

## Packet-bounded preparation and exact DC controls — 2026-11-14

prepare-decoder-fixture.py remuxes at most the requested video packets into a
fresh MPEG2 elementary stream, then probes/counts and CPU-decodes the WHOLE
result. It does not use an output-frame cutoff for that validation. Accepted
metadata requires a single progressive8-bit4:2:0 stream, stable even dimensions
within the explicitly limited test subset, no repeated pictures, a keyframe at
the start, and equal packet/decoded-frame budgets. Raw capture must fit2MiB.
Inputs/outputs are regular files, output lives under build/, child processes
have20s/2MiB limits, and CPU decoding explicitly disables hardware. Optional
--rootfs runs staged ARM64 tools under QEMU; no device, mount or network access.
The result is a host-preparation receipt, not hardware or conformance proof.

Example for the reviewed progressive sample:

```sh
python3 debian/prepare-decoder-fixture.py \
  build/decoder-research/fate-source-review-20261114/matrixbench_mpeg2.lq1.mpg \
  build/decoder-research/new-reviewed-fixture \
  --rootfs build/remediated-20261113/stage
```

The prepared716x236 fixture has8packets/8CPU frames, SHA256
6b17947ebe9aba29fba4c3246215e2708bcaa738e5bf1494518f2c235c5a5dc3.
Its full-input GPU run removed the -frames:v cutoff and used -xerror. Result:
exactly8decode calls,8output frames, all675/675 reports, no new kernel faults;
maximum CPU/HW errors3/2/2. Device CPU equals host CPU reference exactly. This
is a derived shorter clip; do not compare its final picture blindly to the old
8-output/13-call run, since trimming coded packets affects reorder/EOF output.
Input bounding addresses the observed lookahead cause; it is not a universal
hardware execution quota. Timeout, file-size, temperature and post-trace gates
remain necessary. Receipt: packet-bounded-fixture-20261114 and
packet-bounded-hardware-20261114 under build/decoder-research.

Continued into flat/DC coverage at the same716x236 geometry: CPU-generated
black, white and red all-intra clips were packet-bounded and whole-input checked
before any hardware calls. CPU planes are uniform Y/U/V16/128/128,235/128/128
and81/90/240 respectively. All three GPU captures match both host and device CPU
references byte for byte, with exactly8decode calls, complete status and no new
kernel faults. Peak45C. This strengthens exact flat-color/layout controls, not
arbitrary full-video IDCT conformance. The complex clips' exact-hash FAIL remains.

All126tests PASS26.320s, including a real QEMU preparation and metadata rejection
checks (13vs8counts, interlace/repeats, geometry, unsupported formats and budget).
Private receipts: dc-control-fixtures-20261114, dc-controls-hardware-20261114;
postcheck confirms original driver unchanged, temporary files removed, guards
active, Jellyfin runtime-masked, zero failed units and2.7GiB root free. No module
activation, persistent install, reboot, flash or clock change occurred.


## Independent coefficient experiment — 2026-11-14

See [MPEG2_BASIS.md](MPEG2_BASIS.md) for generation/review commands, exact fixture
hashes, mathematical/Decimal reference, bounded hardware results and limitations.
DC is exact; signed AC basis GPU and CPU each differ from the independent IDCT
by at most one level. Exact gates still fail; this is not conformance proof.
All132tests PASS22.338s. Installed driver/releases unchanged.


## Picture variants and DMA-BUF export — 2026-11-14

[MPEG2_BASIS.md](MPEG2_BASIS.md#picture-setting-variants--2026-11-14) records
five additional independently referenced modes, seven clean bounded live runs,
135 passing local tests and a separate export-guarded candidate. Incorrect tiled
DMA-BUF export is refused; explicit VIC download stays tested. Borrowed surface
pointers across API calls remain the next ownership gate. No codec promotion.


## Picture ownership — 2026-11-14

[DECODER_OWNERSHIP.md](DECODER_OWNERSHIP.md) records the reproduced premature
GEM-close bug, fixed picture storage ownership and whole-call serialization.
ARM64 mocks and137local tests pass; eight bounded valid hardware fixtures remain
byte-identical with clean status/kernel windows. No new codec/conformance claim.
