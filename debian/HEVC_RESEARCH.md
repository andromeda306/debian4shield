# HEVC work queue and current evidence

HEVC is an explicit project goal. Keep three claims separate: byte-preserving
server delivery, software decoding, and Tegra NVDEC hardware decoding. Main
8-bit, Main10 SDR, and HDR/tone mapping also need separate acceptance gates.
The installed driver still advertises MPEG2/H264 only. A separate embedded-input
executable has hardware-decoded one 192x192 Main8 IDR with complete CPU pixel
equality. Main10 also has a separate one-IDR P010 CPU-exact hardware result. General
HEVC decoding, larger geometry and production integration remain pending.

## Public interface source

Pinned [NVIDIA open-gpu-doc header](https://github.com/NVIDIA/open-gpu-doc/blob/2ef75cf8d6cc6311625c772171834c465e0319d0/classes/video/nvdec_drv.h),
commit `2ef75cf8d6cc6311625c772171834c465e0319d0`, SHA256
`6211a3cf07e381374d81cee0b7745ebcbad8b6ef7e8fed8d903945a0a8878a73`.
The MIT notice stays with the ignored downloaded header. No developer login or
new proprietary package was needed. The header identifies T210 as NVDEC2 and
separates its unversioned HEVC structure from later-generation extensions.

Host/ARM64 layout checks agree: 276-byte current structure, 220-byte prefix
before v1, stream length at byte48, strides68, colocated size76, SAO80, BSD84,
width88 and height90. The tested Main8 packed bit-depth/chroma word is0x881.
Selected common H264 offsets match the existing working driver header.
These are header/compiler checks, not proof the Shield firmware accepts a
particular HEVC buffer, version, method sequence or workspace allocation.

Reproduce without a device:

```bash
python3 debian/check-hevc-layout.py \
  --header build/hevc-20261116/source/nvdec_drv.h \
  --output build/<fresh-layout-check>
python3 debian/prepare-hevc-fixtures.py \
  --sysroot build/vic-research/image/stage build/<fresh-hevc-fixtures>
```

The generator uses the pinned ARM64 Jellyfin FFmpeg under QEMU. Synthetic64x64
Main/Main10 clips contain8frames with one reference and no B-frames, plus
extracted first-IRAP packets. Main10 includes nonzero low bits. Full CPU output
and first-frame hashes are saved independently. An initial all-intra encode
reported Rext and failed the profile gate; keyint8 with first-frame extraction
produced the intended Main/Main10 profiles. Do not relabel Rext as Main.

Initial live CPU checks on the Shield decoded both clips with `-hwaccel none`;
each result matched the host reference. Static/range Jellyfin delivery also passed byte-exact whole-file and HTTP206
checks with no encoding workers; receipt: live-cpu-delivery-ready/RESULT.json. These tiny clips are functionality/ABI fixtures,
not4K HEVC throughput evidence or proof that a client supports HEVC playback.

## Hardware acceptance sequence

1. Establish exact T210 payload/method compatibility, bounded scratch/MV/filter
   layout, CTU accounting and slice/start-code/end-of-stream rules.
2. Map and validate actual libva HEVC picture/slice parameters in host mocks.
   Start with one64x64 Main8 IRAP, no references/tiles/WPP/SAO/PCM, rejecting
   unsupported/reserved fields and malformed buffers before any submission.
3. Use separate opt-in build with tiny job/time/memory bounds only after the
   complete packet/resource path is reviewed. Require hardware status and CPU
   pixels; retain kernel-fault and cleanup checks.
4. Add P/B/reference cases, varied content, resolutions and VIC integration
   incrementally. Keep the accepted processing target4K ->1080p.
5. Review Main10 separately, including output surface format and precision.
   Current fast path is NV12/8-bit. Do not advertise P010, HDR tone mapping,
   Dolby Vision or correct10-to8-bit conversion based on a header field.
6. Integrate Jellyfin only after decoding/scaling correctness and session gates.
   Direct Play/CPU fallback remain available through the normal server profile.

Private evidence: build/hevc-20261116/source/PROVENANCE.json, LAYOUT.json,
fixtures-main/FIXTURES.json and bounded live-test receipts. No public raw logs,
private keys, identities, downloaded firmware or images belong in Git.

## Active priority and first submission plan — 2026-11-17

The user explicitly made hardware decoding the priority. Main8 is first;
Main10 stays separate. Server housekeeping must not displace decoder work.

The previously noted nvtegra series has now been inspected specifically for
HEVC: [patch 13/16](https://ffmpeg.org/pipermail/ffmpeg-devel/2024-May/328564.html).
It supplies T210-oriented scratch arithmetic, HEVC method bindings and picture
translation. Its nvhost/nvmap interface is not the mainline DRM interface used
here. Do not install that backend or assume the proposal is upstream-supported.

`hevc/plan.py` independently implements bounded scratch arithmetic and a narrow
Annex-B envelope validator. `check-hevc-plan.py` accepts only the SHA-pinned
synthetic Main8 first frame. It extracts one 554-byte IDR payload from the
reviewed access unit. It validates NAL headers/layer/temporal ID and exactly
one first-slice IDR, not full SPS/PPS semantics or CABAC conformance.

For 64x64: colocated data 4352 bytes (17 slots of 256), filter scratch 280320
bytes, total page-aligned scratch 286720 bytes. Forty-three sizes, including
4K, match the actual reference C arithmetic compiled during the host test.
Malformed and ambiguous access units and invalid dimensions are rejected.

Still required before submission: VAAPI picture/slice mapping, firmware
sw_hdr_skip_length (not simply the full VAAPI slice-data byte offset), HEVC
method constants/DRM relocations, exact surface layout and zeroed scratch.
The reference uses scaling/tile/filter/colocated bindings and fills unused
surface slots with a valid scratch surface; a codec-ID-only change is inadequate.
At that earlier checkpoint no HEVC engine job had run. The hardware milestones
below supersede that status; no throughput claim is established.

Private reference provenance: build/hevc-priority-20261117/source/PROVENANCE.json.
Extracted patch SHA256: 6c933394bffe1c787f75243e2926ea23accf4d75c423b850a4f60b06b9488a48.
The public reference's GPL notice remains in the cached download; its code is
not copied into the runtime planner. Tests compile its extracted arithmetic
only inside a disposable host directory.

## First hardware acceptance — 2026-11-17

One Main8 IDR now passes; see AGENT/HEVC_TASKS.md and CURRENT_GPU.md for the
exact receipt and limits. The earlier 64x64 hardware plan is superseded: the
[common nvtegra decoder](https://ffmpeg.org/pipermail/ffmpeg-devel/2024-May/328557.html)
sets HEVC minimum144 aligned64, so the hardware fixture is192x192.
That reference checks error fields without requiring H264-style decoded-block
counts. This firmware reports nonzero cycles but zero block counters for the
passing frame. Whole-frame CPU equality remains mandatory, not an inferred
counter-based success. No error checks or H264 acceptance were removed.

Reproduce local preparation without a device:

```bash
python3 debian/prepare-hevc-fixtures.py --sysroot build/vic-research/image/stage --size 192 build/<fixtures>
python3 debian/prepare-hevc-picture.py --fixture build/<fixtures>/first-main8.hevc --sysroot build/vic-research/image/stage --output build/<syntax>
python3 debian/check-hevc-picture.py --input build/<syntax> --output build/<picture>
python3 debian/build-hevc-one-frame.py --picture build/<picture> --syntax build/<syntax> --output build/<executable>
python3 debian/check-hevc-command.py --build build/<executable> --output build/<commands>
```

The executable accepts only embedded inputs and exactly one job. It is not a
replacement FFmpeg or VAAPI driver. The live harness requires explicit
--run-on-shield, authenticated known-host trust and the reviewed CPU reference.
Next: P/reference mapping before throughput or Jellyfin integration.

## Reference-state milestone

The separate eight-frame executable now passes CPU-exact 192x192 I/P decoding
with two retained RPS pictures. Main8 decode is no longer limited to one IDR,
but all inputs are still embedded and strictly finite. Generic VAAPI handling,
B pictures/seek, arbitrary clips,4K and Main10 are not established.

The source pipeline is prepare-hevc-ip.py -> build-hevc-first-ip.py, then
prepare-hevc-reference-sequence.py -> build-hevc-reference-sequence.py.
Both command candidates use check-hevc-command.py with --first-ip or
--reference-sequence before any live job. The hardware harness uses the same
explicit mode switches and compares the complete output to pinned CPU data.

## Main10 precision milestone

One192x192 Main10 IDR now passes P010 CPU equality, including lower10-bit
precision. It uses a separate compiled executable/flag and no production driver
change. It does not establish HDR conversion, references or movie playback.
prepare-hevc-picture.py --main10 records the actual header trace;
prepare-hevc-main10.py checks every changed field against the proven Main8
picture; build-hevc-main10.py builds the one-job executable. Run
check-hevc-command.py --main10 before any explicit live-harness --main10 test.
Detailed scope/receipts are in CURRENT_GPU.md and HEVC_TASKS.md.

## 4K and VIC milestone

One3840x2160 Main8 IDR now decodes CPU-exact. The unchanged reviewed VIC scaler
also produces a1080p frame with54.46dB Y/40.22dB UV versus CPU-area scaling.
This is a separate embedded-input executable, not generic FFmpeg/Jellyfin HEVC.
The bounds include partial final CTUs and16-row tiled chroma padding. The CPU
reference is derived from the actual decoded image, not the uncompressed source.
No sustained performance or subjective/conformance claim follows from one frame.

Local stages: prepare-hevc-fixtures.py --four-k-idr, prepare-hevc-picture.py
--four-k, build-hevc-4k.py, check-hevc-command.py --four-k, then
build-hevc-vic-frame.py. Live modes --four-k and --four-k-scale still require
--run-on-shield and authenticated SSH. Keep the exact pinned reference files
and matching candidate manifests; no application/global driver is installed.
