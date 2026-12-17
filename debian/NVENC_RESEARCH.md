# Tegra210 encoder research — 2026-11-13

Hardware encoding is a separate task from NVDEC. The user explicitly asked
whether missing drivers and integrations can be built, and requested continuing
the research. Local source/prototype work is authorized; no encoder activation,
new recovery flash, power-domain experiment or alternate BSP deployment occurred.

## Actual installed state

Read-only live inspection of `7.3.3-shield-decoder` found:

- FFmpeg advertises `h264_nvenc`, `hevc_nvenc` and `av1_nvenc`. These are compiled
  wrappers, not evidence the Shield supports each encoder/codec.
- NVENC device-tree node is disabled. No bound NVENC platform driver or
  `/dev/nvhost-msenc`, `/dev/nvidia0` or video encoder node was found.
- Loader lookup found no CUDA, NVENCODE or NVCUVID library.
- A bounded one-frame `h264_nvenc` probe failed immediately loading
  `libcuda.so.1`, exit255, and produced no encoded packets. It did not activate
  NVENC or establish anything about the silicon's encoding capabilities.
- The checked7.3.3 kernel has an NVENC binding, clock and Host1x class0x21, but
  no Tegra NVENC driver in its DRM client list/Makefile. A binding/firmware file
  alone cannot expose encoding.

Private evidence: `device-info/live-shield-20261108/nvenc-readonly-audit-20261113.log`
and `nvenc-one-frame-probe-20261113.log`.

## What we can implement

The prospective mainline route has two substantial layers:

1. A kernel Host1x encoder client: lifecycle, Falcon firmware loading, clocks,
   reset/power/IOMMU handling, channels/syncpoints and safe memory submission.
2. A userspace encoder backend: exact Tegra210 firmware command structures,
   input/reference/bitstream buffers, H264 parameters and completion/status
   handling. A small encoder test must succeed before FFmpeg integration.

FFmpeg could receive a dedicated Tegra encoder backend, or a VA-API encode
entrypoint could be added alongside the experimental decoder. That would avoid
reimplementing NVIDIA's entire CUDA stack. VA-API encoding is only a proposed
integration route; the current private driver implements no encode entrypoint.
Neither route automatically supplies `libnvidia-encode` or makes Jellyfin's
NVIDIA NVENC option functional.

The alternate vendor L4T/Jetson Multimedia API path requires a compatible kernel
and platform stack. Installing legacy libraries on the current mainline kernel
or putting them in a container cannot create missing kernel interfaces. That is
a separate Shield BSP project, not an approved deployment action here.

## First host-only prototype completed

`prepare-nvenc-prototype.py` generates a Tegra210-only draft from the exact
reviewed kernel's NVDEC/Falcon client plumbing. It changes names, firmware,
compatible and Host1x class, retains original GPL notices, disables probe by
default and refuses legacy channel-open/submission with `EOPNOTSUPP`.

The generated draft is **not registered in a kernel**, is not a module or boot
image, and is not installed. It retains inherited unreviewed low-level plumbing;
compilation does not validate NVENC register layout, clock/reset/power sequence,
firmware boot or encoder commands. The newer Host1x submission API and its
firewall/memory rules require explicit additional review; the legacy refusal
must not be mistaken for a verified firewall protecting every future path.
Do not set its experimental probe parameter on hardware.

It compiles using the preserved NVDEC object's exact AArch64 kernel compiler
flags, with outputs/dependency files redirected into a separate build directory.
The generator verifies all recorded kernel-build hashes before and after. The
live source/kernel/module cache is unchanged.

Artifacts: `build/nvenc-research/host-prototype/`:

- `nvenc.c`: reviewable generated source, SHA256
  `80d860d80df089f70d2b5f64b60776ccddd186474be7acf54f245f88977cf988`.
- `nvenc.o`: host-compiled AArch64 kernel object, SHA256
  `a8111e234ad7ee2f21cb9e015b073c4460b8861ce4f9a09575338b27d3ce7390`.
- `BUILD.json`, `COMPILE-COMMAND.json`, `compile.log` document scope and checks.

The staged official NVENC firmware is121,088bytes, SHA256
`c583def0cd3cf99c0948ff719276ef9c8d156e7c71f212a0e575c525614e6700`.
It has a valid Falcon-v1 container, payload at512, code1280bytes and data512bytes
within the120,576-byte payload. This is format/bounds evidence, not a firmware
boot test or proof the generic NVDEC boot sequence works for NVENC. Its pinned
official linux-firmware provenance is preserved in the existing firmware manifest.

Regression tests cover malformed/truncated/overflowing/unaligned firmware
envelopes, restricted compatible matching and the default probe/legacy submission
guards. Full local suite:88tests PASS22.175s with FAKEROOTDONTTRYCHOWN=1.

## Next concrete gates

1. Review the T210 encoder-specific bootstrap, reset, power, IOMMU and firmware
   method/register definitions against appropriate vendor source. The historical NVENC 5.0 header selection is now identified below; firmware
   command compatibility and bootstrap behavior still require validation.
2. Specify/validate encoder command buffers and address-register firewall rules,
   plus both legacy/new Host1x access paths. Add host tests for layouts, bounds,
   references and malformed command rejection.
3. Only after review, create an isolated matching kernel/module/DT test profile
   and explicit attended bring-up plan with the working server rollback. Existing
   decoder approval is not a new NVENC recovery-flash approval.
4. First hardware gate: firmware readiness/status, then one H264 I-frame with a
   bounded output buffer. Parse SPS/PPS and decode the output independently on
   CPU before quality, repeated frames or performance claims.
5. Integrate into FFmpeg and only then evaluate Jellyfin's actual generated
   command. Encode validation is different from exact decode hashes because
   ordinary H264 encoding is lossy.

## Primary references

- [NVIDIA FFmpeg integration guide](https://docs.nvidia.com/video-technologies/video-codec-sdk/13.0/ffmpeg-with-nvidia-gpu/index.html):
  standard NVENCODE/NVDECODE API integration and dependencies.
- [NVIDIA published video interfaces](https://github.com/NVIDIA/open-gpu-doc/tree/master/classes/video):
  useful starting points, subject to engine/firmware-generation matching.
- [Pinned official multimedia firmware](https://kernel.googlesource.com/pub/scm/linux/kernel/git/firmware/linux-firmware/+/bdeb9f0f93f18d10b281217e66e81838527ce55a).
- [FFmpeg Tegra series](https://ffmpeg.org/pipermail/ffmpeg-devel/2024-May/328549.html):
  a decoding implementation for Horizon/L4T, not a ready mainline encoder.

The source prototype establishes that we can start building the missing layer.
There is still no working hardware encoder in this project.


## Bootstrap integration and generation checks — 2026-11-13

Implemented a separate host-only integration builder:
`python3 debian/prepare-nvenc-bootstrap.py`. It consumes the preserved kernel
candidate and guarded initial prototype, refuses an existing output directory,
and writes only `build/nvenc-research/bootstrap-integration/`. It does not produce
an installable module or boot image. The generated patch adds a default-off
experimental Kconfig option and leaves the separate probe parameter disabled.
It removes the inherited maximum-clock request; clock policy remains unresolved.

The initial legacy-client guards were insufficient for the newer Host1x UAPI.
The new integration adds a shared deny flag checked before legacy runtime PM,
modern channel/resource allocation, and modern submission fence/buffer work.
NVENC always sets that flag. Tests compile and execute the generated C open paths
with instrumented resource operations: denied clients perform no PM/channel
operations, while existing clients still open successfully. Modern submission
ordering is separately checked. This is access prevention, not a validated
command firewall: all encoder submissions remain blocked.

All 28 Tegra DRM objects were rebuilt against the changed private client
structure and linked into an ARM64 relocatable aggregate. BUILD.json records
PASS and unchanged baseline artifacts; aggregate SHA256:
`29ea2616d03f38b1120b5743443bed7bb23767c82242a02584b24184978173c9`.
No device tree, live module, firmware loading or Shield state was changed.

Historical vendor evidence narrows the firmware generation:

- The [ChromeOS Tegra210 NVENC driver](https://chromium.googlesource.com/chromiumos/third_party/kernel/+/factory-smaug-7265.B-chromeos-3.18/drivers/gpu/drm/tegra/nvenc.c)
  uses the Tegra210 firmware path, NVENC Host1x class and Falcon bootstrap.
  Its old kernel interfaces need adaptation; it is not a drop-in modern driver.
- NVIDIA L4T R32.7.6 `t210.c` identifies the encoder as Falcon version 5.0.
  Seven selected host/Falcon source files and their archive/hash provenance are
  retained under `build/nvenc-research/l4t-source/MANIFEST.json`.
- NVIDIA's [2021 Tegra video header](https://github.com/NVIDIA/open-gpu-doc/blob/97c510e793804d116b6bc110e1b3473565fc1440/classes/video/nvenc_drv.h)
  selects magic `0xd0b70006` with `NV_NVENC_5_0`. Those bytes occur in the staged
  firmware at offset 36765. This is consistency evidence, not ABI proof.

`python3 debian/check-nvenc-abi.py` verifies that pinned header's SHA256 and
builds/runs static layout assertions natively and under ARM64 QEMU. Both PASS:
H264 picture setup 512 bytes, surface 32, picture control 272, rate control 88,
statistics 128; input/output/control offsets 36/68/200. NvBool is 8 bits as in
NVIDIA's type definitions. Receipt: `build/nvenc-research/ABI-CHECK.json`.
These checks establish compiler layout agreement only. Firmware readiness,
address methods, buffer bounds, reset/power sequencing and actual H264 output
remain unverified. Next work is a reviewed command-buffer and bootstrap design,
then an isolated attended hardware test kit; there is no deployable encoder yet.


## Input buffers and bootstrap review — 2026-11-13

Implemented `shield_build/nvenc_buffers.py`: host-only linear NV12 input surface
planning and serialization using the pinned header's 32-byte surface layout.
It accepts only even dimensions 2..4096, pads height to macroblocks, uses a
conservative 256-byte pitch, and computes chroma offsets in 256-byte units.
For 130x74: pitch256, padded height80, chroma offset20480, allocation30720.
The future uploader must initialize every padded pixel: the firmware header
explicitly says NVENC does not initialize padding. No uploader is implemented.
Reference and reconstructed surfaces require tiled layouts and remain absent.

Address-range checks reject misalignment, allocation overruns, negative/empty
ranges and overflow beyond a conservative 32-bit shifted-address envelope.
That envelope is a host test policy, not proof of the Tegra210 DMA aperture.
This is not a command firewall and generates no Host1x packets.
Five regression tests cover malformed dimensions, padding, exact allocation
boundaries, alignment and end-address overflow. The ABI checker now compares
Python's 130x74 descriptor byte-for-byte with a structure initialized using
NVIDIA's C field definitions, natively and under ARM64 QEMU: PASS.

Bootstrap comparison against the extracted vendor sources:

| Step | Evidence in current sources | Remaining requirement |
| --- | --- | --- |
| Reset/power | L4T t21_msenc_info requests poweron_reset; historical ChromeOS uses MPE powergate/reset | Map to current generic power-domain/reset ownership; draft T210 path has no explicit reset acquisition |
| Firmware transfer | Modern falcon_boot waits for memory scrub, loads data/code through DMA and waits for completion | Verify firmware DMA mapping/coherency and address aperture for this engine |
| Interrupts/context | Modern falcon_boot programs masks/destinations and enables method/context interfaces, as vendor common Falcon does | Verify register/bit definitions and required context state for T210 NVENC |
| CPU start/readiness | Both implementations start Falcon at vector0; draft waits for idle | Define encoder-specific readiness/failure evidence; idle alone is not encoded-output proof |
| Engine commands | Pinned 2021 directory provides clc5b7.h plus shared nvenc_drv.h | It does not provide a generation-specific D0B7 method header; do not transplant newer method/address definitions without evidence |

The source listing is preserved as video-classes-2021.json under the research
build directory. This review does not establish that no older method definition
exists elsewhere. The initial renamed NVDEC client remains deliberately blocked.
Next implementation needs verified NVENC5 command methods, tiled reconstruction
buffers, and an explicit modern reset/power lifecycle before a hardware kit.


## Reset ownership correction and prepared input — 2026-11-13

Further review narrows the earlier reset gap. In the preserved modern kernel,
`tegra210.dtsi` connects NVENC to `pd_nvenc` (`mpe`); both reference CAR reset219.
`drivers/soc/tegra/pmc.c:tegra_genpd_power_on()` calls
`tegra_powergate_power_up()`, which asserts reset, powers the partition, enables
clocks, removes clamps, deasserts reset and applies the Tegra210 MBIST workaround.
It then releases the reset handle. Power-off reacquires it and asserts reset.
Thus absence of an explicit T210 client reset call does NOT prove a missing
power-on reset. Do not copy legacy direct powergate calls or acquire a duplicate
exclusive reset in this prototype. Runtime-PM attachment, initial already-on
state and actual NVENC readiness still need verification before hardware use.
This supersedes the earlier suggestion that a new client reset sequence must
necessarily be implemented.

The [official D0B7 class header](https://github.com/NVIDIA/open-gpu-kernel-modules/blob/main/src/common/sdk/nvidia/inc/class/cld0b7.h)
was inspected: it defines the class ID only, with no command methods.
Saved copy `build/nvenc-research/cld0b7-reference.h`, SHA256
`9e065049a736739e011cd7f58abadb7b1faafeb9df5c00c37b38df176af4429d`.
It does not resolve command offsets or address-register firewall policy.

Implemented `pad_nv12()` to copy one tightly packed host frame into the planned
allocation. It replicates edge luma samples, complete UV pairs and last rows,
initializing the entire padded allocation; incomplete/extra frames are rejected.
Tests independently check every padded row in a tiny explicit frame, preserve
all active samples of a 130x74 frame and reject invalid lengths/types.
This produces regular host bytes; it performs no device upload or DMA mapping.

`python3 debian/prepare-nvenc-input.py` creates a synthetic 130x74 fixture under
`build/nvenc-research/input-fixture/`, refusing to overwrite existing evidence.
INPUT.json records tight input14430 bytes, padded input30720 bytes and descriptor32
bytes with hashes. Padded SHA256:
`f1c8fd11733375d1b638f9b7168a7eaf2418d747d2f0018cc4a1525da295e7a6`.
Native/ARM64 structure comparison still PASS. No reconstruction surface,
submission packet, boot image or encoded frame was generated. Verified NVENC5
methods and tiled reconstruction remain the critical missing pieces.

## Explicit active TODO — 2026-11-17

The user has now explicitly requested hardware encoding on the forward task
list. It remains unsupported, not abandoned or implicitly enabled. Continue
from the existing reviewed ABI/input/bootstrap evidence above; do not restart
with a renamed NVDEC driver or repeat ABI tests as an encoding milestone.

Next implementation gates: establish NVENC5 method/address definitions and
reference/reconstruction layout, review modern Host1x firewall/submission and
power lifecycle, then prepare an isolated kernel/test payload with rollback.
Hardware activation needs its own attended approval. First output acceptance is
one bounded H264 I-frame independently decoded, followed by moving references,
rate control, cancellation, memory bounds and a stream-driven FFmpeg backend.
HEVC encoding support is a separate gate; do not infer it from HEVC decode or
from generic FFmpeg encoder listings. Keep current CPUx264/Direct Play usable.
Current priority and cross-project ordering: AGENT/APPLIANCE_TASKS.md.

## Vendor userspace compatibility check — 2026-11-23

Extracted the `nvidia-l4t-gstreamer` and `nvidia-l4t-multimedia` packages
from the provided Jetson Nano L4T R32.7.6 archive for offline inspection.
`dpkg-deb`, `readelf -d` and `strings` confirmed the vendor V4L2 path:

- `libgstnvvideo4linux2.so` references `/dev/nvhost-msenc` and depends
  on `libv4l2.so.0` and NVIDIA buffer libraries.
- The vendor package supplies a libv4l2 symlink to `libnvv4l2.so`.
  `libtegrav4l2.so` also references `/dev/nvhost-msenc` and links
  against `libnvrm`, `libnvrm_graphics`, `libnvos` and
  `libnvmmlite_video`. The last library contains video encode entrypoints
  and links to `libnvmedia`.
- The matching 4.9 source registers the legacy `msenc` devfs name in
  `t21_msenc_info` and uses `nvhost_nvenc050.fw`. The release documentation
  advertises H.264 and H.265 encoding in the Jetson V4L2 stack.
  [NVIDIA L4T R32.7.6 Accelerated GStreamer](https://docs.nvidia.com/jetson/archives/l4t-archived/l4t-3276/Tegra%20Linux%20Driver%20Package%20Development%20Guide/accelerated_gstreamer.html)

This establishes the vendor kernel/userspace dependency on a concrete legacy
interface that the current Shield profile lacks. Installing the plugin or
copying shared libraries into Debian would also pull in the vendor multimedia
stack. The source archive search found no D0B7 method header. Neither the
libraries nor kernel modules were executed or installed. Extracted inputs
remain private under `build/nvenc-research/vendor-32.7.6/`.

Keep the mainline Host1x approach for the Debian image. A matched Jetson Nano
on R32.7.6 is a suitable independent reference for observing known-good command
and buffer layouts, if available. The next implementation gate remains verified
NVENC 5.0 address methods and reconstruction layout, then an isolated firmware
readiness check and one independently decoded H.264 I-frame. NVENC and HEVC
encoding remain unsupported on this Debian release.

## Tegra210 H.264 command evidence from R32.7.6

Followed the vendor encoder call chain offline from `NvMediaIEPFeedFrame`
to `TVMRVideoEncoderFeedFrameYUV` in `libnvtvmr.so`. The H.264 dispatch
branch reaches a command builder that calls the vendor Falcon method and
relocation writers. No NVIDIA binaries were loaded. The pinned ARM64
`libnvtvmr.so` SHA256 is
`db8f49f52d74032207cc3c9f456da88408def79de8631d29ca93cdb18b339980`.

The ARM64 disassembly at 0x2e450–0x2e9e8 gives these concrete observations.
Method arguments in the vendor calls use word offsets. The byte offsets and
descriptive names below are corroborated by overlapping definitions in the
later C5B7 reference. Treat the reconstruction semantics and write bounds as
open until checked against the actual Tegra210 buffers.

| Word | Byte | Observation |
| --- | --- | --- |
| 0x80 | 0x200 | Immediate application ID 1 in the H.264 path |
| 0xc0 | 0x300 | Immediate execute value 0x100 before stream flush |
| 0x1c0 | 0x700 | Immediate control, codec value 3 in low bits |
| 0x1c1 | 0x704 | Immediate picture index |
| 0x1c4 | 0x710 | Relocation, picture setup |
| 0x1c6 | 0x718 | Relocation, encoder status |
| 0x1c7 | 0x71c | Relocation, bitstream |
| 0x1c8–0x1c9 | 0x720–0x724 | Relocations, history and rate-control state |
| 0x1cc–0x1cd | 0x730–0x734 | Relocations, reference luma and input picture |
| 0x1d0–0x1d1 | 0x740–0x744 | Relocations, input chroma |
| 0x1d3 | 0x74c | Relocation, reference chroma |

Relocation calls inspected here pass shift 8. The direct input and
reconstruction relocation calls pass a type derived from a surface descriptor.
That type must be traced to the vendor allocation and its layout before
using native DRM allocations. The listed methods cover the observed branch
and are insufficient as a firewall allowlist. The zero-submission gate remains
in place until the full command and writable ranges have independent evidence.
Private disassembly under `build/nvenc-research/vendor-32.7.6/`.

## Tegra210 H.264 buffer sizing and native availability — 2026-11-24

The NVENC 5.0 Tegra firmware extracted from R32.7.6
`nvidia-l4t-firmware` is byte-identical to the pinned Linux firmware.
Both 121,088-byte files have SHA256
`c583def0cd3cf99c0948ff719276ef9c8d156e7c71f212a0e575c525614e6700`.
This connects the observed vendor allocation path to the same firmware
bytes used by the draft. The observed sizes apply to progressive H.264
8-bit 4:2:0, except for the provisional bitstream size below. See the
constant-QP fixture section for the verified 4:2:0 allocation branch.

- The H.264 create dispatch passes format 6 and flag `0x20` to
  `TVMRVideoSurfaceCreate` for Tegra210. At 0x4304 that selects two planes,
  full-size 8-bit luma and half-size interleaved 16-bit chroma.
  Both pitches align coded width to 64 bytes. The per-plane layout field
  is 2 at 0x44d0. `NvRmSurfaceComputeSize` in the matching `libnvrm.so`
  rounds each plane's height to 16 rows and allocation to 128 KiB.
- The two allocations are adjacent in one object. The Tegra210-specific
  submit branch at 0x30294 issues only `0x730` for reconstruction, while
  the firmware descriptor carries the chroma offset in 256-byte units
  and sets the tiled bit. Do not apply the separate chroma relocation
  from other chip branches to this one.
- The old kernel calls a per-engine address transform only if
  `get_reloc_phys_addr` is present. There is no such callback in
  `t21_msenc_info`. The type-1 relocation emitted for the tiled surface
  does not redefine its tiling. The firmware descriptor carries that
  information, and the address is shifted by eight.
- The captured allocation branches at 0x31008–0x310e8 and
  0x317f0–0x31858 give bitstream `max(32768,768*MBs)`, status
  `128+align(16*MBs,256)`, and history
  `align(192*mb_width*(mb_height+1),256)`. The 256-byte rate-process
  allocation goes to `0x724`. The per-picture setup allocation is 0x1500,
  including parameter arrays outside the 512-byte structure.
- The current Tegra SMMU has a forced 32-bit aperture. The host checks
  enforce that limit for complete allocations. They also check each span,
  reconstructed chroma extent, and pairwise IOVA overlap. The current
  generic DRM relocation interface does not check every target span.
  A driver must enforce role-specific extent and direction before enabling
  the encoding path.

| 256×256 initial IDR allocation | Bytes |
| --- | ---: |
| Tiled reconstruction | 262144 |
| Bitstream | 196608 |
| Status | 4224 |
| History | 52224 |
| Rate process | 256 |
| Picture setup and its arrays | 5376 |

The host parser verifies the status cookie, IDR type, error bits, reported
range and bit count before exposing a half-open bitstream byte interval.
Native and QEMU AArch64 compare the reconstruction descriptor against the
pinned C ABI. These are allocation and readback guards. Firmware DMA and
optional buffer/method bounds still require validation. The one-slice host validator checks the size, generation magic, zero
count-minus-one fields and setup array offsets. The ME, mode-decision, slice
and quantization tables begin at 0x200, 0x300, 0x400 and 0x1400 respectively,
with C ABI record sizes 192, 128, 128 and 192 bytes. Their contents still
need review before submission.

The format-2 path of R32.7.6 `NvRmSurfaceWrite` provides the tiled input
byte order: 16-byte runs within 16-row tiles, with a 256-byte step between
neighboring horizontal tiles. The host fixture now packs both planes with
that layout and initializes padding. It retains the linear fixture as a
comparison. This validates sample placement on the host. It does not
exercise input pitch/relocations or NVENC reads. To generate a 256×256 fixture:

```bash
python3 debian/prepare-nvenc-input.py --width 256 --height 256 \
  --output build/nvenc-research/tiled-idr-fixture
```

The updated bootstrap-only research generator has a second default-off
firmware verification parameter. It records idle only after the Falcon wait
returns successfully. It checks the firmware IOVA before load, frees and
clears a failed mapping, and balances the runtime-PM reference. The Tegra
DRM aggregate compiles and links, with both userspace channel/submission
paths denied. This receipt is host-only and contains no bootable payload.
Build it with:

```bash
python3 debian/prepare-nvenc-bootstrap.py \
  --output build/nvenc-research/bootstrap-readiness-final
```

**Live attempt.** The deployed `7.3.3-shield-vic-test` node reports disabled.
The native DRM NVENC channel returned `ENODEV`; NVDEC opened and closed
normally using the same render node. The installed Jellyfin FFmpeg
`h264_nvenc` one-frame attempt failed loading `libcuda.so.1` with exit 255
and produced zero packets. A packet-level attempt through a Tegra-native
backend requires an encoder-enabled test kernel, a firmware readiness gate,
and completion of the constrained submission validator. No hardware encode
is established. Private receipts under `build/nvenc-research/`.

## Falcon readiness bundle and initial IDR bounds

The ordinary R32.7.6 H.264 path allocates two zeroed colocated-motion
buffers at 0x30e78–0x30efc. At 0x2f534–0x2f590 it alternates the two
handles on word methods 0x1ce and 0x1cf (byte offsets 0x738 and 0x73c),
using shift 8 and zero offsets. The pair is present even in the ordinary
branch with the split/half-scale option off.

The observed allocation per buffer is
`align(4 * align(mb_width, 4) * (mb_height + 1), 256)`, or 1,280 bytes
at 256×256. The public NVENC ABI describes 64 bytes of motion data per
macroblock. The host first-frame plan conservatively reserves that
64-byte record with the same aligned geometry (17,408 bytes per buffer
at 256×256), records the smaller vendor size separately, and checks both
against IOVA limits and overlap. These are host guards. The firmware's
condition for selecting the compact layout and the actual DMA extents and
directions still need verification before submission.

The one-slice envelope now requires a static slice covering the entire
coded macroblock grid, with ME, mode-decision and quantizer indexes zero.
It rejects ROI, nonzero weight-table selectors, and completion reports
with any slice count other than one. Native and QEMU AArch64 tests check
the bit positions against the C ABI. This verifies constraints on these
fields. The ME, mode-decision and quantization presets remain open.

The separate local bundle is documented in [NVENC_READINESS.md](NVENC_READINESS.md).
Its built-in driver checks Falcon start and idle, with both submission
interfaces blocked. A RAM-only init reports the result on the console,
with the firmware in initramfs for the built-in driver. Setup failure
clears the channel pointer, and teardown frees firmware DMA through the
allocator that created it before detaching the IOMMU group. The bundle
contains the working Debian HDMI rollback and authenticated stock recovery.
See the [Linux firmware loader guidance](https://www.kernel.org/doc/html/v6.0/driver-api/firmware/direct-fs-lookup.html).

## Initial IDR table replay and DMA allocation

The attended Shield readiness test passed with Falcon idle and runtime PM
suspend observed. Encoding is a separate test.

The pinned R32.7.6 ARM64 initializer at 0x31328–0x317ef and its Tegra210
branch at 0x31b9c–0x31c17 can run in Unicorn with synthetic session
memory and two read-only data-table relocations. The replay produced all
four creation-default records. The static fixture has one 256-macroblock
slice and initial QP 28. The ME and mode-decision records include nonzero
flags and the quantization record includes nonzero dead-zone tables.
Initialization is only one stage. The feed routine revisits the slice at
0x2dea8–0x2e14c and patches the ME record starting at 0x2e18c, among other
frame-dependent changes. The extracted defaults cannot be submitted as a
complete first-frame payload.

The feed routine maps vendor picture kind 4 to firmware IDR type 3 at
0x2d954–0x2d974. At 0x2e6ec it takes the branch to 0x2e890, bypassing
the inter-frame ping-pong pair (0x1ce and 0x1cf). With the optional modes
off and an empty reference history, the replay captures word method
0x1cb (byte 0x72c), shift 8, offset 0, and a handle indexed by the
reconstruction slot. The creation path at 0x30db0–0x30e18 allocates that
buffer at 256-byte alignment with
`align(64 * mb_width * align(mb_height, 2), 256)` bytes. The replay confirms
16,384 bytes at 256×256 and 3,584 bytes at 130×74. Host validation now
requires that one allocation for the IDR profile.

NVIDIA's documented C9B7 methods corroborate the likely directions.
0x72c is colocated-motion output, while 0x738 and 0x73c are predictor input
and output. This explains the two distinct vendor allocation formulas.
The host plan records the compact inter-frame size separately and applies
the 64-byte record geometry to the IDR buffer. The directions remain an
inference for Tegra210 pending firmware DMA observation.
[NVIDIA encoder method documentation](https://raw.githubusercontent.com/NVIDIA/open-gpu-doc/master/classes/video/nvenc_drv.h).

Run the replay with Unicorn 2.1.4 and the private, SHA256-pinned
`libnvtvmr.so` from R32.7.6:

```bash
PYTHONPATH=build/nvenc-research/replay-python \
  python3 debian/replay-nvenc-init-tables.py /path/to/libnvtvmr.so \
  --output build/nvenc-research/first-idr-dma-replay
```

The harness records the vendor arguments before the relocation or allocator
call and stops those calls from running. Complete the feed-time table changes,
then build a driver-owned submission with checked buffer roles and extents.

## First IDR feed tables, method sequence and output checker

The same pinned ARM64 replay now runs the per-frame table-writing stage
from 0x2de1c to 0x2e41c and its Tegra210 branches. A synthetic session
selects vendor IDR kind 4, one slice, optional features off, and QP 28.
Compared with the creation defaults, it changes five ME bytes, three
mode-decision bytes, and three slice bytes. The quantization record
remains identical under this configuration. Changing QP to 27 affects
only the expected slice byte. The replay starts after the earlier picture
header and rate-control preparation, with synthetic inputs to that stage.

The second replay captures 14 method calls from 0x2e4c4 to 0x2e9b8 and
the ordinary one-frame branches. The captured immediate values are
control 0x12001903, picture index 1, application 1 and execute 0x100.
All ten relocations use shift 8. In the tiled NV12 fixture both chroma
methods use the same input allocation and 131,072-byte UV offset.
The reconstruction uses its single base method, and reference motion has
its own 16 KiB allocation. Host validation checks all resolved address
values, alignment, the 32-bit aperture and input/output non-overlap.
These results cover encoder method arguments. Host1x packet construction,
syncpoint completion and DMA permissions still require the driver path.

The software acceptance checker can take a captured Annex B bitstream,
the raw device completion record, and the original NV12 test frame:

```bash
python3 debian/check-nvenc-idr.py first-idr.h264 --status first-idr.status \
  --picture-index 1 --reference-nv12 input-tight.nv12
```

It checks the completion range, SPS/PPS and one IDR slice, then decodes
exactly one progressive 256×256 frame with FFmpeg's software H.264 decoder.
It reports hashes and per-plane quality. The checker passed a CPU x264
fixture and rejected the wrong dimensions, two frames, a truncated slice
and an error completion. Hardware output remains pending.
[FFmpeg command documentation](https://ffmpeg.org/ffmpeg.html).

If the firmware emits only a slice, supply matching Annex B headers via
`--parameter-sets`. The checker evaluates the completion range against
the raw device bytes before adding the SPS and PPS for software decoding.

## Constant-QP picture setup for the first IDR

The replay now starts at the vendor's initialization of the complete
picture record (0x310f8), then runs the picture, rate-control and table
writes (0x2d4ac–0x2e41c) with bounded synthetic session state. The
reference helper at 0x34e88 runs with empty reference lists. The resulting
5,376-byte fixture is progressive Baseline Level 2.1, 256×256, 8-bit 4:2:0,
one static reference IDR slice at QP 28, and 30 fps in the rate header.
The pinned C ABI and host checks agree on SPS/PPS, surface fields and
rate-control offsets. The input uses explicit chroma methods, so its
descriptor UV offset is zero. The reference and reconstruction descriptors
carry a UV offset of 512 units of 256 bytes.

The previous method replay seeded session mode zero, which reached control
value 0x12001903. The vendor's constant-QP selector under this fixture
produces 0x00001903. NVIDIA documents the high byte of the matching older
control interface as the rate mode, with 0 for constant QP and 18 for
macroblock-row CBR. The pinned vendor library still emits the 256-byte
rate-process relocation at 0x1c9. Keep it mapped and zero-initialized for
the diagnostic. Its actual use by the Tegra210 firmware is unmeasured.
[NVIDIA encoder method documentation](https://raw.githubusercontent.com/NVIDIA/open-gpu-doc/master/classes/video/nvenc_drv.h#L2983).

The 4:2:0 initializer sets format 1. That selects the 394-byte-per-MB
allocation at 0x31b78, rounded up to 256 bytes and floored at 32 KiB.
This replaces the earlier 768-byte-per-MB assumption for the fixed
profile. The emulated allocator arithmetic and independent host plan
agree at 256×256 (100,864 bytes), 130×74 (32,768 bytes) and 192×112
(33,280 bytes). The fixture advertises exactly the verified 256×256 limit.

`build/nvenc-research/idr-cqp-final/feed-picture-setup.bin` is a private
offline replay fixture. The pending hardware stage must build a bounded
driver-owned Host1x job, manage mappings through completion and timeout
recovery, and capture the stream for independent software decoding.

The host planner also emits the 42-word Falcon method body. A separate
emulation of the pinned R32.7.6 `libnvrm_graphics.so` immediate and relocation
writers confirmed the three-word layout for each method and the locations
of the ten relocation placeholders. Mock relocation values resolved to
the same body as the host planner. The vendor caller also writes 0x100b0001
and a syncpoint-derived value before the body. The planner covers the method
body, while class selection, syncpoint programming and completion recovery
belong to the future driver job.

## First IDR Host1x gather and buffer lifetime

The bounded replay follows the Tegra210 path at 0x2cf00 and 0x2d0a0,
then executes the prefix stores at 0x2e498. It verifies
`[0x100b0001, (selector << 8) | syncpoint_id]` for three synthetic
selectors and syncpoints. Combined with the existing 42 words, the
host planner generates a 44-word gather for the kernel job's Host1x
class 0x21. The class is set by the kernel job outside the gather.
The replay compares the programmed bytes and address roles. The selector's
completion behavior and the number of actual increments still need
confirmation before wiring the gather into the driver.

The offline admission check requires eight separate DMA windows, page
alignment, exact page-rounded sizes, and room for an unmapped 4 KiB
guard on each side. It rejects overlaps, boundary crossings, extraneous
roles and the Host1x reserved syncpoint. The proposed permissions are
device read for input/picture setup, device write for status/bitstream,
and read/write for working state and reconstruction. These permissions
are a mapping policy to validate on hardware. The host test uses mock
IOVAs. See `build/nvenc-research/idr-host1x-gather/REPLAY.json`.

The reviewed kernel's timeout path stops Host1x command processing,
tears down the channel, cancels the job and unpins from the CDMA queue.
Its channel freeze has no explicit NVENC reset call. The default channel
stop also waits for the queue to drain. The diagnostic must keep
driver-owned mappings and runtime power alive independently of the
Host1x job, especially if the wait times out. After timeout, prohibit a
second submission, establish engine quiescence or run an explicit NVENC
reset, then release the engine buffers. Prove a real hardware completion
and bitstream/status readback on the successful path. Use a separate
recovery-only diagnostic and preserve the working eMMC boot path.

Tegra210's NVENC node and its MPE power domain both reference CAR reset
219. The readiness driver acquires a reset handle only on the RISC-V
path, which leaves the Tegra210 Falcon path without one. The PMC releases
its exclusive handle after successful power-on and acquires it again
before power-off. A candidate timeout path can hold runtime PM active,
acquire a released reset handle for the engine, and release that handle
before allowing PMC power-off. An unsuccessful reset must leave the
engine buffers owned by the diagnostic.

### Reset probe built and selector source traced

The opt-in reset probe now requests the released Falcon reset once at
probe, holds runtime PM active, releases reset ownership even when the
pulse fails, and reloads Falcon before suspend when reset succeeds.
The local bundle is `build/releases/shield-nvenc-reset/`. Its init
requires startup, reset, restart and suspend markers in order. The
physical idle reset and any recovery with outstanding DMA are separate
pending checks. [Falcon reset procedure](NVENC_READINESS.md#falcon-reset-probe).
[Linux reset controller API](https://docs.kernel.org/driver-api/reset.html).

In the pinned R32.7.6 `libnvmedia.so`, both H.264 wrappers copy the low
byte of the caller's 32-bit initialization field at offset 72 to
offset 65 of the TVMR creation record. The TVMR constructor copies it
to session offset 121, where the verified prefix code reads it. Local
Unicorn replay confirmed both wrapper paths with four synthetic
values, including truncation to a byte. The field comes from the
caller. The application value and firmware completion behavior
remain unverified. Receipt:
`build/nvenc-research/reset-vm/SELECTOR-TRACE.json`.

## Fixed test frame and capture verification

`build/nvenc-research/first-frame-test/` holds the deterministic 256×256
8-bit NV12 reference and its tiled input. The tiled allocation is 262,144
bytes, with chroma at 131,072 bytes. The validated 5,376-byte picture
setup selects a single progressive Baseline IDR at QP 28 and picture index
1. `FRAME.json` records sizes and hashes. The result directory contains
a software H.264 control with a synthetic completion record. Keep those
files distinct from the future hardware readback.

After the driver establishes hardware completion and synchronizes DMA,
export the raw bitstream's 100,864-byte logical allocation and the
completion record, each as its own file. For an Annex B result, run:

```bash
python3 debian/check-nvenc-idr.py bitstream-raw.bin --raw-allocation \
    --status completion.bin --picture-index 1 \
    --reference-nv12 build/nvenc-research/first-frame-test/input-tight.nv12
```

The checker decodes only the reported byte window and can accept matching
separate SPS/PPS where the capture contains only the slice. A 30 dB
per-plane floor passed for the CPU control and rejected deliberately
swapped chroma. Use `--min-plane-psnr 30` to enforce that bound for this
control. Review the first physical result before adopting a hardware
quality threshold. CPU control measured 47.154/56.408/56.258 dB on Y/U/V.
The checker does not establish DMA completion, and no frame has been
submitted to NVENC.

## Kernel guarded DMA preflight

The diagnostic reserves one unmapped guard page on each side of all eight
first-frame allocations using the existing Tegra DRM carveout allocator.
It requires a 4 KiB kernel and the encoder's attachment to that explicit
IOMMU domain. It maps the page-rounded ranges with role-specific device
read/write permissions and inspects the SMMU translations. A short or
incomplete unmap leaves the backing allocation and IOVA reserved until
reboot. This checks the mapping path independently of cache synchronization,
submission and DMA completion. The preflight runs after a successful
Falcon reset/restart, while runtime PM is held. Both userspace submission
paths remain closed. [Diagnostic commands](NVENC_READINESS.md#guarded-first-frame-dma-preflight).

The R32.7.6 NvMMLite video library (SHA256
`a02fbd759ba01c18a727afeeacad7f7bcdf0e843c8473d4f790b167e62704878`)
dispatches attribute `0x201e` to `0x13b28`. That handler copies a byte
into encoder state at offset `0xe6d2`. The H.264 initialization helper
at `0x1bc60` clears the creation record, tests that byte, and sets
the 32-bit field at offset 72 to 1 only when it is nonzero. The
`NvMediaIEPCreate` call at `0x17cc8` uses this creation record. The
pinned vendor `libtegrav4l2.so` calls attribute `0x201e` with byte 1
on an optional branch (see `0x1dc2c–0x1dc58`). This establishes the
unset and enabled selector values for this path. It does not establish
which value signals only after final output DMA on the Shield.

## Driver-owned IDR preparation

The kernel now materializes the fixed gather from its own mapped IOVAs
and allocated syncpoint. The canonical diagnostic uses selector 0. The
builder admits selectors 0 and 1 and rejects syncpoint 0 and out-of-range
IDs. A compiled host test compares every generated word with the independent
vendor-replay planner. The isolated boot bundle checks the fixture hashes
before embedding them and re-extracts the exact bytes from its initramfs.

For the submission path, keep `syncpt_recovery` off. With that option
enabled, the Tegra210 Host1x timeout handler can advance the syncpoint in
software. With it off, the timeout path locks the syncpoint and cancels
the job. A completed syncpoint still needs a valid, cache-synchronized
status record and independently decodable output. Keep engine mappings
alive on timeout until the channel is stopped and encoder reset succeeds.
The current preparation path submits no job and does not transfer cache
ownership.

## Physical status and vendor flush completion

The log retry reached syncpoint 2 through both control jobs. The full IDR
wrote index 1, status 2 and 53,032 bits, but the hardware counter stayed at
2. That status was read after channel retirement, encoder reset and cache
invalidation.

The R32.7.6 `libnvrm_graphics.so` flush helper at 0x3bb0 tests stream byte 9.
The zero branch at 0x3f98 accounts for an additional increment and calls
the packet writer at 0x39b0. The ordinary initializer zeros the stream
header and clears byte 8. A bounded Unicorn replay, stopping before any
kernel submission, produced `0x20000001, 0x100 | syncpoint` for IDs 1, 17
and 191 on the zero branch. The other branch skips these words. The
retry appends that condition-1 increment after EXECUTE on the NVENC class.
Software timeout recovery remains disabled. An exact one-step physical
increment is required, including a recheck after encoder reset.
[NVIDIA Host1x synchronization](https://http.download.nvidia.com/tegra-public-appnotes/host1x.html)

The NVIDIA picture-status ABI separates the low two status bits from a
30-bit microcode error field. The pinned R32.7.6 `libnvtvmr.so` H.264
BitsAvailable path tests the upper 30 bits at 0x320f8 and reports that
shifted value on its microcode-error branch at 0x322dc. Word 2 therefore
has a zero microcode error field, although this does not identify the full
meaning of the low status. The experimental retry admits exactly 0 or
2 after the hardware fence and retains the bounded IDR shape checks.
Host validation requires opting in to low status 2, checking the returned
status and independently decoding the actual bytes.
[NVIDIA encoder status ABI](https://raw.githubusercontent.com/NVIDIA/open-gpu-doc/master/classes/video/nvenc_drv.h#L1902)
