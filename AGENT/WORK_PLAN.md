# Automatic work queue — Debian Shield server

Current authoritative forward queue: APPLIANCE_TASKS.md. HDR tone mapping and
hardware encoding are active TODO items explicitly requested by the user.
Earlier milestone scopes and rates below are historical.

The user requested automatic progression, regular commits and persistent notes.
Debian 13 remains the target. The accepted processing geometry is 4K -> 1080p;
other scaler sizes are not a prerequisite. Preserve Direct Play as the default.
Complete reversible local preparation and authorized bounded SSH tests without
milestone approval questions. Never infer permission for physical flashing,
USB writes, repartitioning, internal installation or unattended reboot tests.

Priority update — 2026-11-17: the user explicitly prioritizes hardware decoding.
G6/G4 delivery is implemented as an optional stream-driven runtime and adapter.
Current sequential priorities: VALIDATION_QUEUE.md. Main10 scaling is now
explicitly high priority; see debian/MAIN10_SCALING.md for the primary-format
constraint. HEVC_TASKS.md retains earlier bounded-delivery outcomes.
Use HEVC_TASKS.md for deployment and real-workload optimization. Continue server items only when they unblock this work
or when decoder progress requires hardware/user action. Existing H264 decode
and VIC results remain useful; do not confuse them with HEVC support.

Statuses: TODO, IN PROGRESS, PASS (with scope), HARDWARE NEEDED, DEFERRED.
A pending item does not prevent independent work on later items.

| ID | Status | Item and acceptance |
|---|---|---|
| G1 | PASS (sample only) | Full, unlooped H264 sample: all frames accounted for, NVDEC/VIC status checks, resource/thermal bounds, cleanup. 2026-11-16: original sample2878frames EOF,31.640fps,all2878NVDEC/VIC accounted;RAM staging hash/cleanup PASS. Existing repeated-input and single-seek tests are supporting evidence only. |
| G2 | PASS (bounded API test) | Jellyfin session behavior: start midway, forward/backward seek, stop/restart and cancellation; independently decode received segments and verify no workers remain. Keep test instance private. 2026-11-16: active cancel/start/12s-forward/4s-backward/restart passed;9 independently decoded segments and actual FFmpeg offsets verified. Browser/LAN clients remain R5. |
| G3 | PASS (bounded guard) | 4K ->1080p integration: explicit supported profile, safe bitrate negotiation, clear CPU fallback/rejection for unsupported inputs, no misleading hardware capability claims. No requirement to add 720p/other sizes now. Conservative input/storage guard passed isolated hardware acceptance; unsupported GPU jobs are rejected, normal CPU/Direct Play profile stays separate. |
| G4 | PASS (HEVC sidecar installed) | Optional experimental deployment artifacts: pinned driver/runtime/launcher, matching kernel modules, integrity checks, easy server-profile rollback; Direct Play default. Prepare locally; HEVC runtime installed versioned under /opt/shield-hevc; real adapter HLS passed. Existing VPP-only package remains separately uninstalled. Physical boot deployment remains separate. |
| G5 | PASS (tiny fixtures only) | HEVC Direct Play/remux and CPU baseline: inspect available fixtures; distinguish server delivery from decoding. Synthetic Main/Main10 64x64 CPU hashes and whole/range HTTP delivery PASS; no HEVC GPU or 4K throughput claim. |
| G6 | PASS BOUNDED; LONG RUN PENDING | Stream-driven Main8/Main10 FFmpeg/DRM runtime installed. Real4K moving Main8:288 NVDEC/VIC frames,24 CPU-exact full-resolution frames, CRA seek48 frames equal continuous output. Cached-UV24.678fps with hashes; NVDEC/VIC/CPUx26427.815fps to null. Actual live Jellyfin HLS and seek/cancel/restart passed. Main10 eight reference frames CPU-exact from earlier checkpoint. Longer Main10/varied streams, concurrency and broad feature coverage remain open. See HEVC_TASKS.md. |
| R1 | PASS bounded; broader recovery pending | Fault/cancellation recovery: bad input, unsupported codec/profile, killed transcode, repeated sessions and resource exhaustion must fail without harming the server or leaking resources. Private malformed-input, output-escape, unsupported-filter, duplicate/implicit GPU options and oversized-storage rejections passed before driver load, followed by a valid 96-frame GPU job. No deliberate kernel hang/reset tests. |
| R2 | IN PROGRESS | Resource policy audit and soak: root headroom, capped logs/transcodes/temp/cache, bounded worker/memory counts; prepare 24/72-hour monitoring with a defined end and evidence, run only while device remains available. |
| R3 | HARDWARE NEEDED | Clean shutdown/start and power-loss recovery: repeat attended storage checks, Android fallback/restore and auto-boot behavior. Prepare runbooks; no automatic power cycles or slot writes. |
| R4 | TODO | Permanent SSD/media safety: UUID-pinned mount, unavailable Samba share when missing, backing-drive display, space alerts, filesystem health, appropriate discard/SMART support. Local/VM tests first; real SSD behavior needs the actual drive. |
| R5 | TODO | Real network/client workloads: Ethernet throughput, concurrent Direct Play plus Samba copy, web/SSH responsiveness, subtitles/audio compatibility; Wi-Fi fallback needs actual association. Separate LAN delivery from decode benchmarks. |
| R6 | IN PROGRESS (tachometer observed) | Thermal/fan validation: measured temperatures under sustained work, guard operation and fan controls/RPM evidence; investigate the previously observed fan discrepancy. 2026-11-17: tachometer 3489 RPM, PWM145, cooling state2/6. Regulator console message traced to explicit regulator_ignore_unused bootarg; policy unchanged. Do not change regulator/clock policy casually. |
| R7 | PASS single-db online/disposable restore; operational policy pending | Backup/restore: consistent Jellyfin configuration/database backup, media-share configuration, reproducible release manifest and tested disposable restore. Never include private/login keys or identities in reusable images. |
| R8 | TODO | Production access/update policy: replace bring-up password with user-supplied access, LAN exposure review, signed/pinned dependencies and tested update/rollback path. Keep kernel/firmware updates deliberate and separate. |
| D1 | TODO — interface gates | Hardware encoding/NVENC: separate kernel/interface/firmware work; current encoding remains CPU x264. Do not block useful HEVC decode or Direct Play work on this. |
| D2 | DEFERRED | Dolby Vision, AI upscaling, desktop and gaming. |
| R9 | LOCAL REVIEW | Internal eMMC migration. Establish normal boot and rollback first. UDA is the available root candidate, subject to a separate decision about Android data. See [internal eMMC migration](../debian/INTERNAL_STORAGE.md). |

Evidence: AGENT/STATUS.md, TESTS.md, CURRENT_GPU.md and DEBIAN_PORT.md.
Update this table after actual acceptance, and record failures as well as passes.
