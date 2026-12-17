# Consolidated Debian 13 ARM64 USB candidate

`usb-disk-consolidated.img` is the whole-disk image for external USB storage.
Extract the release ZIP and select this exact file in Etcher; do not format it as a Windows filesystem first.
Imaging replaces the target USB's partitions and data. Preserve existing logs,
media and configuration first. Never send a USB disk image to Fastboot.

Initial console/SSH/web account: **shield / shield**. Web console:8080;
Jellyfin:8096. Change the temporary password after bring-up. The image has fresh
Jellyfin setup, no personal media, no login keys, no fixed machine ID or SSH host
keys. Device identity is generated on first boot. Existing Jellyfin accounts and
libraries must be backed up/restored separately; they are not baked into this image.

## Boot choices

- `boot-server.img`: normal headless server,7.3.3-shield-poweroff. Initial root
  mount is read-only for Debian ext4 checks. Jellyfin starts without GPU
  acceleration. This is the same reviewed poweroff payload already tested once
  on hardware; repeated shutdown cycles remain unverified and testing is paused.
- `boot-working-headless.img`: previous7.3.3-shield-candidate fallback.
- `boot-decoder-test.img`: attended7.3.3-shield-decoder experiment. Its boot
  arguments mask Jellyfin. That inactivity is intentional; normal server startup
  is tested separately. Video/display drivers remain manually guarded.
- `boot-poweroff-test.img`: alias of boot-server.img, retained for existing notes.

A recovery flash persists; select Boot recovery kernel for later boots of the
same installed payload. Reflashing an unchanged payload each time is unnecessary.
Stock Android may restore stock recovery. No automatic Linux cold boot or USB
kernel-loading feature is added. Android boot/system/vendor/userdata remain
unchanged by building this package. The user handles any later hardware writes
separately in native Windows; the agent has not written a physical disk/device.
Never flash DTB, bootloader, BCT, TOS, EKS, partition tables or internal userdata;
never use fastboot boot, flash-all, full OTA sideload or relock with custom images.

## Current software and optional video tests

Signed APT package refresh was performed in a disposable ARM64 VM; see
PACKAGE-UPDATES.json. Current private console dependencies are checked against
upstream; see UPSTREAM-CHECK.json. The hardware-tested7.3.3 kernels and exactly
matching modules are retained.7.3.4 is a separately pending kernel update; this
bundle does not claim every upstream component is the newest release.

The old experimental default decoder library has been replaced with the reviewed
MPEG2 contract-guarded checkpoint. It still refuses H264. Private libraries,
firmware and the tiny test fixture are staged under /opt/shield-decoder-test.
The newer optional H264 download driver is separately staged under:

`/opt/shield-decoder-experiments/h264-download/tegra_drv_video.so`

This prototype has exact8-frame CPU comparisons and bounded48-frame benchmarks
on the user's1080p/4K H264 High8-bit progressive samples. Download throughput
reached38.4/12.5fps with2CPU workers and39.8/13.1fps with4. This is not general
Jellyfin acceleration: diagnostic geometry/job limits remain, HEVC/encoding and
multi-stream operation remain unproven. Do not select it globally for Jellyfin.
Read H264_STATUS.md and DECODER_SESSION.md before attended experiments. The
original session's early codec-status statements are historical; H264_STATUS.md
is the current evidence. No VIC clock change is included. Kernel parent-clock
patching remains a separate, locally compiled proposal.

## Verification and recovery

Run in PowerShell against the extracted bundle:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\Verify-Session.ps1 -Directory .
```

This checks local bytes only. SHA256SUMS/manifest.json cover the included files.
OFFLINE-CHECK.json records archive ownership, absent identities, guarded decoder
hashes, log policy and ext4 checks. VM-CHECKS.json covers the exact final image
with all three kernels: real Jellyfin HTTP readiness, web console, matching
modules, root check and clean QEMU shutdown. QEMU does not emulate Shield video,
Ethernet, cboot or PMIC. The new complete image still needs physical boot tests.

The authenticated stock9.2.4 recovery is a recovery-only Android rollback,
not a full Android backup or Linux fallback. Preserve the kit privately because
it includes NVIDIA stock material. Do not downgrade to9.2.1.

Bounded persistent logs and caches are enabled; media Samba sharing remains
unavailable until a separate registered media filesystem is mounted, preventing
copies from silently filling root. Unattended reset recovery, repeated physical
shutdown, Wi-Fi association, external SSD hotplug and long-duration operation
remain separate acceptance tests. See RESOURCE_POLICY.md and SHUTDOWN_TEST.md.
