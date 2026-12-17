# Bounded longer-session and seek tests

The standard VPP prototype previously stopped at 2,304 processed frames and
2,400 decoder jobs: about 96 seconds at 24 fps. Those defaults remain intact.
The following changes are separate diagnostic userspace builds, not kernel
changes, global installs, production acceleration or movie-length support.

## Two independent opt-ins

Build a fresh candidate with:

```bash
python3 debian/build-decoder-vpp.py --long-test build/<fresh-driver>
```

Only that build recognizes `SHIELD_VIC_LONG_TEST=1`. It also requires all existing
sustained/benchmark/half-scale flags plus VPP and bilinear flags, with the exact
value `1`. The resulting finite ceilings are 7,168 VPP frames and 7,200 decoder
jobs. Removing any required flag restores the original ceilings. An ordinary
build cannot be unlocked by setting the runtime flag. Format, parameter,
allocation, synchronization and hardware-status checks remain unchanged.

Native tests exercise missing/malformed flags and both build types. Actual
ARM64 driver API tests use CPU/VIC mocks to reach both VPP boundaries and
verify the next operation is refused. Both fresh default and long builds pass.
Mocks never run on the Shield.

## Hardware evidence — 2026-11-16

Separate long candidate SHA256:
`9c5098a253f54c050ab4b8f902e1271d29044dfff557fe8de75e6c8ab89d1265`.
Installed Jellyfin FFmpeg is unchanged, SHA256
`8c8dec30164a279cbc53e2a25a0ef77fdc4d8df2c6b295ba282f838f885954f1`.

PASS short regression with the long flag disabled: 96 encoded H264 1080p frames,
independently decoded. This preserves the existing short-test contract.

PASS two-minute repeated-input session: 2,880 output frames, 91.859 seconds,
31.352 fps, 2,886 correct/zero-error NVDEC statuses, and 2,881 CPU-image download
markers. Temperature peaked at 55 C. Encoding was CPU x264 ultrafast CRF23;
output was a null muxer, not a saved movie or network playback benchmark.

Forty-four two-second memory samples ranged from 135,152 to 151,848 KiB RSS.
RSS settled near 151,500 KiB after approximately 30 seconds. Minimum sampled
system MemAvailable was 2,334,096 KiB. This short plateau does not prove absence
of all process/GPU/kernel leaks over a full movie or days of operation.

PASS five-second seek: two full-resolution NV12 frames were CPU/GPU byte-exact,
SHA256 `26176a9c99cfcb51d84832584574c208069d97be891265f497e0d2023e10a7ce`.
The subsequent scaled output independently decoded as 96 H264 1920x1080 frames;
140 decoder submissions were correct/zero-error. Elapsed 4.562 seconds includes
seek preroll, so its 21.045 output fps is not comparable to steady-session fps.
This is one FFmpeg seek, not Jellyfin session seeking or arbitrary seek coverage.

PASS near-five-minute repeated-input processing: 6,912 output frames (288.288
seconds of input), 218.855 seconds elapsed, 31.583 fps, 6,918 correct/zero-error
NVDEC submissions and 6,913 CPU-image download markers. Peak temperature 54.5 C.
There were 106 memory samples; after the first minute RSS stayed between
148,336 and 152,016 KiB. Minimum system MemAvailable was 2,284,284 KiB.
This is repeated-input null-muxer processing, not a five-minute saved/network
playback test. It remains within the finite diagnostic build ceilings.

## Resource and failure handling

The SSH harness requires explicit `--run-on-shield`, authenticated host identity,
bounded regular build inputs, matching VIC kernel, and active thermal/storage
guards. Inputs and temporary output stay on RAM-backed /tmp and are removed.
No service, kernel, firmware, recovery slot or physical disk is updated.

Session stages use a seekable MP4 fixture (maximum 32 MiB). An initial attempt
to loop raw H264 failed in FFmpeg's input thread at the first loop, after correct
first-pass decoding. This was not a passed long-session test. Container-dependent
stages now reject non-MP4 input before SSH. The fixture is repeated footage;
it does not establish decoding compatibility with a complete varied movie.

The memory monitor initially raced with a short CPU-reference process exiting:
/proc status existed without VmRSS. The retry checks process exit before treating
that as an error. The driver did not change for that correction.

Temperature is checked every two seconds (stop at 70 C), with RSS below 1,200 MiB
and MemAvailable above 384 MiB. Child runtime limits are 150 seconds for 2,880
frames and 270 seconds for 6,912 frames; the SSH controller remains bounded.
Core files are disabled and individual output files capped at 32 MiB.

Private receipts live under `build/vic-research/session-20261116/`. Keep the
original installed driver and all production Jellyfin configuration unchanged.
Do not remove these diagnostic ceilings based solely on repeated-input tests.

## Final checks

PASS 172 local tests in 37.456 seconds, both build manifests and current remote
source hash against the soak receipt. Postcheck: zero failed services, active
thermal/storage guards, CPU 40 C, root 2.5 GiB free, VIC clock gated, installed
8a705db0 driver unchanged, and no FFmpeg workers or test staging directories.
Production Jellyfin remains intentionally inactive. Kernel-fault checks passed
within every successful GPU child run. Shared /tmp remained at 676 KiB.

Next gates are unlooped varied-content longer streams, actual Jellyfin/client
seeking, broader geometry/bitrate negotiation and fault recovery. Do not promote
the long profile into normal images or remove ceilings based on this milestone.
