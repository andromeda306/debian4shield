# Active appliance and media roadmap — 24 November 2026

Current facts: [STATUS](STATUS.md). Evidence: [acceptance matrix](LATEST_BUILD_ACCEPTANCE.md).
Completion contract: [APPLIANCE_LIFECYCLE.md](../debian/APPLIANCE_LIFECYCLE.md).
History is retained in DEBIAN_PORT, TESTS and the status/acceptance archives.

| Priority | State | Required result |
|---|---|---|
| 1 | PASS attended eMMC durability | One reboot and two cold cycles from eMMC. Canary and journal checks passed. Preserve the older USB journal evidence for comparison. Automatic crash/power-loss handling needs separate acceptance. |
| 2 | DEV4 eMMC DEPLOYED | Clean dev4-derived image starts on eMMC with working console, Ethernet, SSH and Jellyfin API. Complete first-run Jellyfin setup and register media storage. |
| 3 | USER/HARDWARE | Android TV visual quality, lip-sync, subtitle toggling and seeks; physical media storage and Samba copy/disappearance checks where applicable. Register the intended library on the fresh installation. |
| 4 | CONFIG/HARDWARE | Replace generic Wi-Fi MAC with a valid unique identity; association and fallback. Scan works, production Wi-Fi acceptance does not. |
| 5 | eMMC BASELINE RUNNING | The 24-hour service baseline is active. Complete the 72-hour operational soak after Jellyfin setup and real playback checks. The older USB baseline is historical. |
| 6 | PARTIAL lifecycle | Close C1/C2/C8 reproducible inputs, source/license and hardware ownership gaps. Finish C3 state activation and C4/C5 durable boot trial/fallback with database rollback. |
| 7 | PASS byte-exact HEVC samples and live HLS; wider acceptance open | Keep Main8/Main10 SDR NVDEC/VIC+CPUx264 and Direct Play reliable. More genuine content, cancellation, unsupported-feature fallback and long-session conformance. |
| 8 | EXPERIMENTAL HDR10 | Bounded 24 fps Hable SDR conversion passed on Shield. Verify more 24/30 fps titles, color quality, custom scaling lists and opt-in Android TV playback. HLG and Dolby Vision remain separate. |
| 9 | NVENC READINESS PASSED | Falcon startup and runtime suspend passed on Shield. Reset diagnostic staged locally. Verify reset, then complete the driver-owned one-frame H.264 submission and independently decode its output before longer sessions or Jellyfin integration. HEVC encoding remains open. |
| 10 | PASS internal root | Linux boots automatically from UDA with USB absent. SOS boots the verified USB rescue system. The Android restore path remains separately untested. [Internal storage](../debian/INTERNAL_STORAGE.md) |

| Lifecycle gate | Current scope |
|---|---|
| C1/C2 | Four versioned package-owned components, native bootstrap, exact-image VM and physical core startup pass. Finish clean-host source/input closure, production access and release-state reporting. |
| C3 | Offline snapshot/restore staging passes, including SQLite WAL/account selection/config conflicts. Activate restored state and prove ownership and database-version rollback in a disposable environment. The initial eMMC deployment used fresh state. |
| C4 | Signed transactional eMMC updates are open. Prototype two bootable generations, shared writable state, bounded trial selection and paired kernel rollback within the eMMC space budget. |
| C5 | Signed inactive-loop-slot RAUC VM and independent physical USB rescue pass. Test interrupted updates, failed boot rollback and restoration of compatible application state. |
| C6 | Bounded Main8/Main10 SDR and HTTP checks pass. Finish actual Android TV playback, media storage fail-closed checks, Wi-Fi and workload limits on the deployed configuration. |
| C7 | Normal eMMC startup, reboot and two attended cold cycles pass. Finish service and operational soaks, and test unattended crash/power-loss recovery separately. |
| C8 | Finish security/update cadence, licenses/SBOM, source recipes and maintenance handover. Hosted Actions remain paused. |

Continue authorized host/source work and bounded live diagnosis. Hardware flashes,
physical disk writes and further power cycles require explicit approval.
