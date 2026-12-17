# Sequential validation queue — 18 November 2026

Current evidence: [LATEST_BUILD_ACCEPTANCE.md](LATEST_BUILD_ACCEPTANCE.md).
Execution priorities: [NEXT.md](NEXT.md); completion roadmap:
[APPLIANCE_TASKS.md](APPLIANCE_TASKS.md). Later sections retain historical results.

| Check | Current state | Next requirement |
|---|---|---|
| Packaged image physical boot | PASS | Revalidate any newly rebuilt root image separately. |
| Main8/Main10 SDR GPU/Jellyfin | PASS bounded | Actual Android TV visual/lip-sync/subtitles/seeks and broader content. |
| HDMI console | PASS user + live profile | Retain SOR isolation in next release; native KMS/hotplug unproven. |
| GPU concurrency/resources | PASS bounded | Longer intended-workload soak, not more identical short benchmarks. |
| Shutdown/USB durability | FAIL/OPEN | Final-console capture and USB flush/teardown diagnosis; repeat clean-cycle evidence after fixes. No automatic poweroff. |
| Persistent checksums | PASS limited | Canary and closed-journal hashes survived; active-journal damage remains. |
| Permanent SSD/Samba | Missing-media guard PASS | Real media-drive transfer/removal and backup/restore. |
| Wi-Fi | Scan PASS | Correct generic MAC, then association/fallback with user credentials. |
| Next complete image | DEV4 VERIFIED; DEPLOY PENDING | Clean bootstrap/offline/local/exact-image Samba VM/bundle checks pass; physical dev4 acceptance separate. |
|24/72h soak | PENDING | Bounded monitoring on intended storage after reliability gates. |
| HDR/NVENC | UNSUPPORTED | Independent quality/hardware/interface gates; keep accepted SDR path stable. |

No standing permission for flash, physical USB write, reboot/power cycle or
internal-storage installation. Continue available source/read-only work.

## Historical checkpoints below (superseded where stated above)

Starting baseline: release build/releases/shield-hevc-server-20261117T120536Z;
live optional runtime /opt/shield-hevc-5d431b001b97. Twelve-second Main8 decode/
VIC/CPUx26427.815fps is short sample evidence only. See STATUS/CURRENT_GPU/TESTS.

Latest outcomes: Main8 full-stream28.948fps including CPUx264; Main10 full4K
readback9.349fps, correct but below real time. Both2878frames and CPU-exact seek
samples pass. Narrow stereo native-AAC mapping keeps GPU video active. AAC/text
compatibility and mixed transcode/two-LAN-client tests pass. Actual Android TV
client is user-selected but has not yet connected;32MiB Shield Validation
library is ready on the running server. Hardware/media/power steps stay attended.
See debian/VALIDATION_RUNBOOK.md. Soak sampler's two-sample smoke pass is not a
24/72-hour result. High-priority Main10 VIC/P010 research is added as3a.

Current release: build/releases/shield-hevc-validated-20261117T160414Z. It contains
the final Main10 four-reference/AAC mapping package, exact VM/media evidence and
203-test receipt. No physical deployment or long soak has been performed.

Main10 update: documented packed byte-plane VIC bridge implemented and hardware
validated:28.066fps full2878-frame decode/scaling,35.712fps with CPUx264,
8-frame quality and24-frame exact seek gates PASS.209 local tests PASS.
New regular-file image and exact ARM64 normal/media VM PASS. Actual HLS exposed
concurrent CPU image extraction crossing the memory soft cap; test-library image
fetching is now disabled and repeated live Main10 HLS/AAC/SRT/seeks PASS.
Keep existing caps.
Follow MAIN10_SCALING.md and RESOURCE_POLICY.md; no HDR tone-map claim.

Final Main10 mixed smoke PASS:268919831 exact bytes/73LAN range requests alongside
GPU HLS/audio/subtitle/seeks. API9.546s worst is an open responsiveness concern;
web/SSH remained under0.031s/0.437s. Current candidate release:
build/releases/shield-main10-vic-20261117T171417Z. No physical deployment yet.
