# Deployment readiness and first hardware session

Current status: **host-validated, not approved for Shield flashing**.
The current a04 candidate has completed host review/build and matches the
device identity; actual hardware behavior is unverified. Authenticated matching
9.2.4 stock restore material and a narrow manual procedure are now available.
Use HARDWARE_SESSION.md for the current staged first test and approval gates. External USB root
does not remove the need for recovery or the factory reset caused by unlocking.

## What is ready

- Debian 13 ARM64, systemd, wired DHCP, iwd/iw, Darcy firmware and SSH.
- CLI-only image. Initial console/SSH account **shield / shield**, sudo without
  a password, root SSH disabled. No embedded SSH login/private keys or host keys.
- Jellyfin installed; configure it through http://SHIELD_IP:8096 after boot.
  No administrator/library is pre-created. Acceleration remains disabled.
- Patched U-Boot/Linux/FIT compiled. Kernel and modules match.
- Four-GiB ext4 filesystem; local integrity and userspace tests pass.
- Actual target kernel + firmware-only initramfs boot on QEMU virt. This tests
  the kernel/userspace pairing, not the Shield DTB, cboot, USB or GPU.

## Resolve these before unlocking or flashing

1. Matching stock boot/recovery and installed-key authentication are now verified
   (STOCK_RECOVERY.md). Review the narrow procedure in HARDWARE_SESSION.md.
   Historical requirement: obtain matching boot/recovery or a NVIDIA-approved
   restoration path for Shield TV 2017 16 GB, installed 9.2.4/33.2.0.400.
   Establish any rollback restrictions. Do not infer safety from 9.2.1 availability.
2. Host-side a04 review/candidate is complete (BOARD_A04.md); physical validation
   remains. Review covered thermal sensor, fan, rails, RAM-code/timing
   handoff and cboot header compatibility. A separate a04 candidate must not
   masquerade as hardware-validated merely because it compiles.
3. Preserve Android user data through Android-supported backup/export where
   available before unlock. The existing metadata/source backups are not raw
   Android partition backups. Unlock factory-resets settings/apps/accounts.
4. Confirm native Windows Fastboot and physical keyboard/menu access before
   relying on any Linux image. Current work does not run Windows commands.
5. Record exact proposed partition writes and separately approve the operation.
   No low-level firmware/DTB/userdata writes, flash-all, relock or fastboot boot.

Suggested NVIDIA support question (not sent):

> For SHIELD TV 2017 16 GB darcy, installed Experience 9.2.4 build 33.2.0.400,
> board DTB p2894-0050-a04, please provide the matching consumer recovery package
> or confirm a supported restoration procedure. Is the official 9.2.1 recovery
> compatible with this installed firmware without rollback or bootloader/DTB
> changes? Can matching stock boot and recovery be restored independently while
> retaining installed system/vendor? Please identify applicable restrictions.

## External storage preparation

The release's rootfs.img is a **filesystem image, not a whole-disk image**.
Never write it to the disk's first sector as if it contained GPT.

Select the exact USB drive by stable identity, capacity and current contents.
Prefer the SSD for deployment; the 32 GB flash drive is suitable for early
experiments. Confirm a Linux access method; WSL USB passthrough is not assumed.
After explicit selection/approval, create a GPT Linux ARM64 root partition
named `darcy-root`, place the ext4 image inside it, check it and grow ext4 to
the partition. Leave over 2 GiB free. No physical-disk writer is included.
Use a powered/reliable enclosure and a known USB 3 data cable.

Verify release files from inside their directory with `sha256sum -c SHA256SUMS`.
Keep an immutable known-good copy on separate storage; the workspace backups
do not protect against loss of the workspace volume.

## Controlled hardware sequence, once gates are satisfied

1. Test the diagnostic U-Boot image through the separately approved recovery
   slot route. Capture the complete HDMI report and payload CRC. Stop on wrong
   RAM map, board identity, image sizes or missing expected payload evidence.
2. Test the system image with USB root attached. Capture full first-boot output;
   do not assume a black screen proves either success or failure.
3. Find the address from DHCP/router or console. Log in as shield, inspect
   services and logs using [LIVE_DEBUG.md](LIVE_DEBUG.md). Keep HDMI/keyboard
   connected. There is no assumed physically accessible serial console.
4. Verify Ethernet link/negotiation and a real transfer. Test Wi-Fi association
   separately with iwctl; confirm a unique MAC and valid country configuration.
5. Verify root is external, USB link speed, free space, firmware loads, fan,
   all thermal sensors/trips, memory pressure and watchdog ownership.
6. Confirm Jellyfin HTTP readiness and configure the wizard. Test representative
   media and subtitles using actual clients, keeping hardware acceleration off.
7. Test normal reboots, HDMI-disconnected operation, repeated cold boots and
   power restoration. Panic/watchdog handling may stop in Fastboot; this must
   be resolved before claiming unattended recovery.
8. Only after stable baseline operation, run isolated GPU diagnostics/experiments.

Do not install permanently into the boot slot during first recovery-slot tests.
Android can rewrite recovery on its normal boot; this is expected and does not
replace the verified restoration procedure. Do not relock custom images.

## Acceptance before unattended service

| Area | Required evidence |
|---|---|
| Network | Gigabit link if supported; DHCP/DNS/time; wired and Wi-Fi fallback tested |
| Storage | Actual USB link speed, sustained read/write, no resets/errors, adequate free space |
| Thermals | Working fan and sensors; throttle before shutdown; prolonged load stays safe |
| Reliability | Repeated reboot/cold boot; 24-hour then 72-hour mixed-load soak |
| Recovery | Bounded crash retries, accessible recovery, paired kernel/modules rollback |
| Jellyfin | Scan and simultaneous playback; Direct Play/stream behavior verified per client |
| Performance | Same media, clients, SSD/network, clock/power conditions against Pi4B |
| Maintenance | Preserved artifacts, package manifest, config/database backup and tested restore |

Freezing automatic kernel/image replacement is deliberate until a transactional
paired update/rollback design exists. Do not run upstream update/install scripts.
