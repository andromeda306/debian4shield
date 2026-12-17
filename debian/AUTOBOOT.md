# Automatic Debian startup with external USB root

Investigation: 2026-11-14. Host preparation PASS; normal-boot Shield test PENDING.
No device write is authorized by this document. The consolidated USB release
has not been modified; the boot-test kit is separate.

## Result and scope

The preferred experiment is cboot -> internal LNX/boot containing the existing
U-Boot + FIT payload -> Debian on USB, root=PARTLABEL=darcy-root. This removes
manual recovery selection on ordinary starts, if normal-slot execution passes.
It does not relocate Debian to eMMC or enable a PC-style USB boot-order setting.
The internal-root investigation uses this normal-boot test as a separate
prerequisite. See [internal eMMC migration](INTERNAL_STORAGE.md).

Upstream explicitly describes this route in docs/install.md, step 10:
https://github.com/marcho78/omarchy-shield/blob/main/docs/install.md#10-install
Its Arch installer is not our deployment procedure and must not be run. In
particular its optional UDA writes and broad stock restoration are prohibited.

## Verified locally

- Historical device inventory and actual LNX read-back both give a 26,738,688
  byte boot partition. The 11,044,132-byte stock 9.2.4 boot image matches the
  historical read-back prefix and the authenticated OTA source.
- Consolidated boot-server.img is 12,732,416 bytes, SHA256
  80d2bcefd9d6dd4d444dafaf25a3fcc4d5a34dd443fbbda95d47c039aec256ac.
  It fits LNX, uses header v1/page 2048, and has the stock kernel/tags addresses
  and OS/version fields. Its ramdisk address matches stock recovery.
- Extracted FIT has /chosen/darcy,system, USB root label, initial ro and
  rootwait=90; it contains the normal server profile, not the decoder profile
  that masks Jellyfin. Modules already exist in the consolidated USB image.
- Server, fallback and decoder wrappers contain identical decompressed U-Boot.
  Its boot command uses the embedded FIT; the Linux command line comes from
  the FIT device tree, not cboot's Android command line.
- U-Boot CONFIG_USB is disabled and its environment is nowhere/persistent save
  disabled. It does not scan USB for kernels or offer an Android boot selector.
  Linux discovers the USB root after the embedded kernel starts.
- The system-payload branch does not force the diagnostic recovery reboot
  reason. It still deliberately reports a previous panic/watchdog and enters
  Fastboot. Automatic cold startup is distinct from unattended crash recovery.

Receipt and extracted FIT/DTBs: build/autoboot-review-20261114/REVIEW.json.
Checks are offline eligibility, not proof of normal-slot cboot execution.
Stock Android's boot image has zero ramdisk bytes/address; our FIT handoff in
normal boot remains an explicit hardware gate. An initial overstrict comparison
failed on this intentional difference; the corrected check compares the ramdisk
address with stock recovery and retains the normal-slot uncertainty.

## Android fallback and failure behavior

Replacing LNX removes normal Android startup until stock boot is restored.
Android system/vendor/userdata can remain untouched. Selecting recovery does
not automatically start Android; recovery is an independent image, not a second
Android boot slot. Do not put stock boot in SOS and assume Android will work:
recovery-specific cboot arguments and system-as-root behavior need separate
validation. Do not implement dual-boot or modify low-level firmware for this test.

Use physical native Windows Fastboot as the primary rollback route. The kit
must contain authenticated stock-9.2.4-boot.img as well as stock recovery.
Stock boot SHA256:
a1111a6924a5bdffa8e88c960219b299a7b80d4690bffe92e415c6afb29ddd75.
Stock recovery SHA256:
ebe2fc16c2b82114712f18bd78781b63c8d4b9a52de2294239b08a817098341d.
Restoring only boot is the planned way to regain normal Android startup;
stock recovery is separately available if SOS also needs restoration. Actual
rollback still requires an attended hardware exercise. Never flash-all/sideload
the OTA, erase userdata, touch DTB/bootloader/partition tables, or relock.

With USB missing, the present kernel waits for the root label then can panic
and reset. The loader can stop in Fastboot afterward; it does not fall back to
Android. That is acceptable for an attended first test, not final appliance
recovery. Do not remove crash reporting merely to hide this limitation.

## Staged hardware acceptance — later, separately approved

1. Deploy the consolidated USB image and verify its server profile through the
   existing recovery route first: actual root, modules, network and HTTP health.
2. Independently preserve stock boot/recovery and checksums on the Windows host,
   and verify the separate boot-test kit with Verify-Session.ps1. Confirm current
   physical menu/Fastboot access, product, unlocked state and boot partition size.
3. Obtain specific approval for one LNX/boot write of the reviewed server image.
   The user performs it in native Windows. No erase/repartition or other internal
   writes. Keep the already-working recovery image available as a rescue route.
4. Boot normally without choosing recovery. Confirm kernel, /dev/sda1 root and
   application health. Record board/ramdisk handoff if normal boot fails.
5. Check ordinary reboot and a cold start independently, with keyboard/controller
   removed and Ethernet/USB root attached. Shutdown testing is currently paused:
   do not resume it or force power loss implicitly as part of host preparation.
6. Later approve bounded missing-USB and reset-recovery tests. Define acceptance
   for startup after a power outage and logs retained after a failure.
7. If normal boot fails, use physical Fastboot to restore only the exact stock
   boot image. Confirm normal Android startup as a separate rollback test.

No new rootfs/kernel build is needed solely to test the different boot partition.
Do not combine this experiment with VIC clocks, GPU enablement or kernel updates.
