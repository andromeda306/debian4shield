# VIC download profiling and varied H264 — 2026-11-16

PASS isolated userspace work on the existing7.3.3-shield-vic-test kernel.
No kernel change,firmware change,clock write,reflash or global installation.
Two CPU copy workers improve the diagnostic client; a separate driver candidate
corrects one narrowly reviewed H264 contract. This is not FFmpeg/Jellyfin
integration or production hardware transcoding.

## Profiling and optimization

An instrumented480-frame repeated-sample run spent12.191s inside packet submit/
decode,5.440s copying pixels,1.121s in VIC GetImage,0.320s reading packets.
Receive0.009s,sync0.001s,map0.004s and unmap0.003s were negligible. Timers are
exclusive host-call intervals,not hardware-engine utilization measurements.
The no-download control reached33.907fps overall; it omits CPU readback and is
not a download,encoding or playback result.

The new copy2 mode holds the VAImage mapping until two workers finish disjoint
visible-row ranges (0–809 and810–1619 across luma+chroma). Plane padding is
excluded. Thread startup/join costs are included. The normal copy mode still
uses one worker; no-download is explicitly labeled. Bounds are validated before
copying; tests check padded planes,short buffers,ranges,guard bytes and source
immutability under actual ARM64 emulation. Eight downloaded frames are byte-
identical between serial and parallel paths (24,883,200bytes each).

| Workload | Serial download | Two-worker download |
|---|---:|---:|
|2304-frame repeated-sample checkpoints|25.175fps|32.321fps|
|Paired480-frame nonrepeated section, same candidate|26.675fps|34.393fps|
|Copy time in that paired480-frame comparison|5.347s|1.995s|

The paired throughput gain was28.9%. The longer two-worker run lasted71.3s;
240-frame windows31.950–32.646fps,peak47C. These are bounded measurements,
not a guaranteed gain on every file or an encoding-headroom certification.
Most remaining time is now in the synchronous decode submission path.

## Varied-content rejection and correction

The unmodified driver rejected a section near40s after12 successful submissions.
Diagnostic trace: I-slice,type2,frame_num9,one slice,three valid short references.
Its guard incorrectly treated every I-slice as an IDR (NAL type5/no old refs).
H264 also has non-IDR I-slices in NAL type1; FFmpeg's h264dec.c handles NAL types
separately from slice type. The existing firmware setup already supplies frame
number,reference flags and DPB state; no new register layout was introduced.

The optional DEBIAN_VIC_NONIDR_I_TEST_BUILD=1 build copies the H264 contract into
its private include directory. SHIELD_H264_NONIDR_I_TEST=1 plus the existing HD/
benchmark flags permits only the observed progressive reference-I case with a
nonzero frame number and valid prior short references. A separate NAL/parameter
check retains IDR restrictions and rejects forbidden bits,non-reference I and
mismatched NAL types. Other geometry,bit-depth,field,slice,reference,allocation,
status,fault and job-limit guards remain. Default builds/flags do not gain this
case. Non-reference-I,frame-number-wrap edge cases and broader conformance are
still unproven.

Initial16 full-size frames crossing the rejection boundary were CPU/NVDEC byte-
exact using streaming SHA256 (199,065,600bytes per path). Follow-up: first48
full-size frames from each of three distinct sections were byte-exact
(597,196,800bytes per path/section),including frames beyond that boundary.
The byte streams are hashed while read,not written as giant root-disk files.

Nonrepeated stream-copied original footage near0/40/80s,480 output frames each:
33.002/34.514/33.806fps with bilinear and two-worker download. Each completed482
NVDEC submissions with correct32400 macroblocks and zero errors;no new kernel
faults. Samples are about20s apiece,from one120s H264 High8-bit23.976fps file.
They are stronger than a repeated clip,but not independent codec test vectors.
No HEVC,encoding,multi-stream,long-term stability or arbitrary-content claim.

## Reproduction and evidence

Matching source/header/library prerequisites: VIC_SCALING.md. Fresh outputs only:

```bash
DEBIAN_VIC_DRIVER_OUTPUT="$PWD/build/vic-research/<fresh-driver>" \
DEBIAN_VIC_NONIDR_I_TEST_BUILD=1 bash debian/build-decoder-vic-sustained.sh
bash debian/build-vic-sustained-probe.sh build/vic-research/<fresh-probe>
```

The explicit SSH harness now accepts --mode copy/copy2/no-download,--nonidr-i,
--frames48..2304 and --repeats1..49. Use --repeats1 for nonrepeated sections.
The probe reports its actual mode,worker count and download state; the current
harness requires agreement. Old probes without those fields must be rebuilt.
Raw diagnostic output is capped at8frames; sustained runs discard output but
still copy bytes unless no-download is explicitly selected.

`test-vic-h264-pixels-ssh.py --run-on-shield` takes the same explicit host,
identity,authenticated known-hosts,driver,clip and fresh build output arguments.
It streams CPU/NVDEC hashes for48 full-size frames. Both harnesses require an
explicit hardware opt-in; no local test implicitly contacts the Shield. Thermal,
time,frame,space and file-size limits remain; all payloads live temporarily in
RAM. No reusable image contains keys or the new experimental driver.

PASS164 local tests35.967s; actual ARM64 allocation-only API rejection checks
also PASS for the final non-IDR candidate. A missing C++ system_error include
was caught at compile time and corrected. The first streaming pixel harness
hit its timeout because it sampled systemctl per pipe read; sampling was fixed
to every2s and the same pixel test passed. These were harness/build failures,
not evidence of successful decoding before the corrected runs.

Private receipts: build/vic-research/profile-20261116/SUMMARY.json,paired-*,
copy2-sustained,section*-nonidr-copy2,pixels-section*,nonidr-api.log and
local-tests-final.log. Receipts record binary/source/input hashes. The final
postcheck found zero failed units,active guards,CPU43C,2.5GiB root free,/tmpempty,
VIC idle clock-gated and original installed8a705db0... driver unchanged. No
remaining workload. Next useful step:integrate a validated shared-surface/VPP
path into FFmpeg and establish encoding separately,not more short microbenchmarks.
