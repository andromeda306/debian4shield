# GPU and video measurement plan

The user reports smooth Jellyfin playback of both supplied 1080p and 4K clips
on the current headless build. Playback mode is not yet captured; this is useful
client evidence, not proof of hardware video processing.

## Upstream comparison

The upstream benchmarks (archived hardware reference)
measure glmark2 and SuperTuxKart. The accompanying
findings (archived hardware reference)
do not quantitatively establish video decode performance. Their graphics scores
use a desktop and different CPU/memory clock conditions. They cannot be compared
directly with a headless shader or CPU codec result. Their work does establish
a useful Nouveau/Mesa rendering route and synchronization fixes we retain.

## Separate the stages

| Measurement | Evidence needed | Current state |
|---|---|---|
| CPU decode | Exact sample hash, codec, frame count, wall time | Hardware: 1080p119.29fps;4K31.77fps, short tests |
| CPU transcode | Encoder/preset/quality, output size, wall time | x264 veryfast CRF23 to1080p:25.05/13.53fps |
| GPU rendering | GM20B renderer, known-answer pixels, fault-free journal | Pending hardware |
| GPU filter | Upload + conversion + resize + full readback, frame-time tails | Software/native and ARM64 QEMU harness PASS |
| Decode + GPU filter | CPU producer, bounded pipe, combined wall time | Small real-input software/QEMU functional PASS |
| Video engine | Actual NVDEC/NVENC interface and correct codec output | Not implemented |
| Jellyfin playback | Client playback mode and generated FFmpeg command | Smooth playback reported; mode pending |

The new filter test uses BT.709 limited-range NV12, nearest scaling, and full
RGBA readback. Four known-answer warmups precede timed frames. It reports
filter-stage fps, wall fps including input waits, and p50/p95/p99/max frame times.
Hardware mode rejects software renderers and requires GM20B/NV12B identity.
`--software-check` explicitly labels its output as software validation only.

Record context creation and producer startup in a separate overall pipeline
timer; internal filter timings exclude those. Do not add fps across stages.
Full RGBA readback is a deliberate cost measurement, not a zero-copy video path.
Real-video pixels are not yet validated against a CPU reference; constant-color
checks cannot prove resize geometry/chroma siting. Compare equal algorithms and
output formats before claiming a speedup. No encoder is included in this test.

## Hardware progression and repeatability

Use an attended session described in GPU_SESSION.md. Start tiny, then test both
sample resolutions, at least three repeats with warmups, and preserve raw results.
Record kernel/Mesa/firmware hashes, renderer, clocks if safely readable, thermal
readings, memory limits and concurrent services. Keep stock clocks initially.
Use short bounded runs before any sustained test; no benchmark needs a desktop.
Inspect kernel faults and correctness before performance. Leave the existing
thermal guard intact and abort test workloads at75 C.

The existing CPU tests use720 decoded frames or240 encoded frames, four encoder
threads,75 C cutoff and bounded memory/runtime. Their peak58 C is encouraging
but not a long-soak result. The separate~93Mb/s HTTP path must not be mistaken
for disk throughput or a GPU limit. Keep compressed samples in /home/shield;
avoid raw-video files and unbounded logs on the4GiB root filesystem.

No amount of GLES rendering testing closes the separate mainline video-engine
and FFmpeg/Jellyfin integration gap. Hardware decoding, encoding and actual
Jellyfin use must each be demonstrated before enabling acceleration by default.


## First actual GPU results, 2026-11-09

Nouveau initializes GM20B and exposes renderD128. NV12B renderer passes clear
readback and shader known answers. Three120frame synthetic repeats yield
1080p40.58..41.35fps and4K-to-1080p25.48..26.67fps for upload/shader/fullreadback.
Peak47.5C. CPUdecoded realclip inputs complete120frames each without error;
overall startup-inclusive rates~10.57/12.88fps, peak49.5C. Short cold/warm input
runs are functional evidence, not a speedup result. No GPUfault observed in
captured kernel log. No video-engine/encoding/Jellyfinacceleration proof.
Set GBM_BACKENDS_PATH=/opt/shield-gpu-test/lib/gbm alongside private
LD_LIBRARY_PATH; hostcompiledbackenddefault is not relocatable by itself.


## Equal-input CPU/GPU comparison, 2026-11-09

`performance/filter_comparison.py` supplies the same repeated NV12 frame from
RAM to both implementations through the same Python feeder. It compares CPU
FFmpeg conversion/nearest scaling to the GPU shader with full RGBA readback.
There is no compressed decode/encode in the timed region. It warms each path,
alternates order, runs three repeats, caps each job at30s and aborts at75C.
Startup/input transfer are included. The repeated first frame is a filter
microbenchmark, not a sustained real-video or Jellyfin workload.

| Input -> RGBA output | CPU:1 filter thread | CPU:4 filter threads | GM20B pipeline |
|---|---:|---:|---:|
| 1080p ->1080p |92.98fps|90.63fps|18.93fps|
| 4K ->1080p |14.84fps|27.88fps|10.13fps|

These are median whole-pipeline rates. CPU1/CPU4 name filter-thread settings,
not a measured cap on total CPU cores: FFmpeg's other threads and the Python
feeder are included in recorded CPU time. GPU shader-stage fps alone cannot
be compared with these pipeline values. CPU wins this particular transfer-heavy
path; this does not prove NVDEC/VIC or zero-copy paths would lose.

The new full-frame check caught a real sampling issue: normalized texture
coordinates at2x shrink boundaries could select different rows. The shader now
computes integer source pixel centers explicitly, including chroma coordinates.
A spatial luma/chroma regression test checks against an independent mathematical
BT709 reference. GPU maximum error is1/255 across each checked real frame.
CPU conversion at source resolution followed by nearest RGBA resize gives the
same sampling geometry. GPU/CPU differ at most1 on1080p and6 on4K (69 of8294400
channels exceed3 on4K). The CPU reference's bounded coefficient/rounding differences
remain reported: CPU versus mathematical oracle max6, mean~0.224; GPU versus
oracle max1, mean~0.022. This is not bit-identical output. The initial strict
comparison failures are retained, not silently discarded or called passes.

Separate120frame synthetic stage diagnostics report approximate means:

| Input | Upload CPU call | Draw + glFinish | Full RGBA readback |
|---|---:|---:|---:|
| 1080p |4.18ms|4.87ms|11.06ms|
| 4K |14.17ms|10.27ms|11.35ms|

These are serialized CPU wall intervals. They are not independent GPU timer
measurements: asynchronous upload work can be charged to draw/glFinish. They
support prioritizing transfer avoidance and NVDEC/VIC integration over enabling
this readback path in Jellyfin. The GPU's simple_ondemand governor reached
998.4MHz during a short monitored run without clock writes; idle76.8MHz does
not mean it was permanently underclocked. Maximum paired-test sensor57.5C,
no thermal abort, reset or new GPU fault observed. Post-test root2.6GiB free;
generated raw files removed automatically from tmpfs.

Raw paired receipts are private under device-info/live-shield-20261108;
aggregate report:build/gpu-investigation/20261109/comparison-summary.json.
The revised probes are separate from the immutable original GPU release kit.
