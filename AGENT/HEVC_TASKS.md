# Remaining delivery tasks — 2026-11-17

Latest: Main10 SDR NVDEC/VIC1080p implemented and live HLS accepted; full2878-frame
CPUx26435.712fps, moving-frame quality and exact seeks PASS. Current active queue
is VALIDATION_QUEUE.md. New-image normal/media VM PASS; Android TV/physical
deployment/soak remain separate. See MAIN10_SCALING.md and RESOURCE_POLICY.md.

Work through this list automatically. Preserve Direct Play and use bounded live
SSH/API tests; never infer permission for flashing, USB writes or reboot.

| Order | Status | Task and acceptance |
|---|---|---|
| 1 | PASS (12s Main8 clip) | Sustained HEVC on varied moving content: inventory actual media, test supported Main8 decode/VIC1080p, measure throughput, memory, temperatures and kernel deltas. Separate codec correctness from CPU encoding speed. |
| 2 | PASS (bounded live API) | Live Jellyfin seek/cancel/restart with a multi-second HEVC input: independently decode received HLS, no surviving transcode worker or temporary library. Fix observed failures. |
| 3 | PASS (bounded fallback/restart) | Unsupported-input fallback and resource recovery: a rejected HEVC feature must use CPU before output; a stopped job must release GPU/process resources and allow a subsequent valid job. No deliberate GPU hangs. |
| 4 | PASS LOCAL/VM; DEPLOY PENDING | Next-image parity: optional HEVC profile must carry the tested adapter, safe encoding defaults, THP startup policy and an explicit persistent server boot profile; preserve CPU rollback and unique identities. Prepare locally; hardware deployment remains separate. |
| 5 | PASS (bounded audit); SOAK PENDING | Bounded operational monitoring: journal/transcode/cache/root usage, thermal/fan guards, failed units and service responsiveness under media load. Fix leaks/uncapped growth in source. |
| 6 | PASS (single SQLite snapshot) | Consistent Jellyfin configuration backup and disposable restore verification; exclude private state from images/git. |
| 7 | PASS (commit recorded in git) | Consolidate current docs, remove contradictory active-state claims, run relevant regression checks and commit/push completed work. |
| 8 | HARDWARE/ATTENDED | Deploy next release, repeat clean shutdown/start and storage durability; permanent SSD mount/Samba absence behavior, Wi-Fi and real browser/client seeking; then 24/72-hour soak. No unattended power cycles. |
| 9 | TODO — separate gates | HDR tone mapping and hardware encoding now explicitly requested; see APPLIANCE_TASKS.md, HDR_TONEMAPPING.md and NVENC_RESEARCH.md. Wider HEVC coverage remains independent. Internal installation has its own review in INTERNAL_STORAGE.md. Dolby Vision remains deferred. |

Completed foundation: reusable FFmpeg/DRM HEVC runtime, CPU-exact short Main8/
Main10/B/WPP/SAO outputs, VIC1080p, optional versioned package and image staging,
actual live Jellyfin Direct Play and one-frame NVDEC/VIC HLS. Full regression196
PASS. These are not sustained real-time or broad conformance acceptance.

Receipts belong in build/ (private); record scoped outcomes in STATUS/TESTS and
DEBIAN_PORT after each meaningful result. See CURRENT_GPU for pinned artifacts.

## Outcomes and next performance queue

- Real-footage Main8: all288 decode/VIC frames completed;24 full4K frames
  CPU-exact. Fixed CRA seek retention;48 sought frames equal continuous96–143.
- Cached UV download: all288 output hashes unchanged;15.387s ->11.671s
  (24.678fps including hashing). Full GPU decode/VIC/CPU x264 to null27.815fps
  over288 frames. These are short sample results, not movie-length guarantees.
- Live Jellyfin:96-frame first HLS segment,8s forward/4s backward/restart,
  independent decoding, zero remaining workers. Unsupported scaling lists use
  CPU before output, followed by successful supported GPU job.
- Root/log/transcode caps verified live; web console now512MiB/128-task bounded.
  Private online backup of one SQLite database +config restored/integrity checked
  in a disposable tree. Test library/media/token removed.
- Corrected server image: optional profile removes exact legacy DRM install
  guard, enables module autoload and drops only diagnostic Jellyfin/DRM bootarg
  masks. Fresh image contains no live account/database, machine ID or host keys.

Continue next: longer varied Main8 and Main10 media, real browser/client
playback, simultaneous Direct Play and a single transcode, and sustained HLS
throughput/quality measurements. Keep long-run acceptance separate from this
12-second clip. HDR/tonemapping, NVENC and full HEVC feature coverage remain open.
Receipts: build/hevc-delivery-20261117/; final image is image-deploy/.

## High priority: Main10 GPU scaling (user requested2026-11-17)

Current whole-stream Main10 decode/full-resolution download is correct but only
9.349fps. Investigate avoiding that readback through VIC4K P010->1080p SDR
conversion/scaling before CPU download. Gate1: primary Tegra210 format/header/
TRM evidence; gate2: isolated pixel/layout and conversion-quality acceptance;
gate3: bounded real-content throughput/memory/thermal test; gate4: opt-in
Jellyfin integration and fallback. Do not infer support from Main8 VIC success.
Keep HDR/tonemapping and hardware encoding separate.

Primary-source correction: X1 TRM Table51/format enumeration does not document
P010 input to VIC. Native Main10 VIC cannot be assumed. Follow
[MAIN10_SCALING.md](../debian/MAIN10_SCALING.md): stage timings, primary-evidenced
conversion route and bounded multiworker/vectorized readback fallback before
GPU submission. No guessed format value or later-SoC assumptions.
