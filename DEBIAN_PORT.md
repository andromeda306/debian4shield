> Current state: [AGENT/STATUS.md](AGENT/STATUS.md). Current acceptance:
> [AGENT/LATEST_BUILD_ACCEPTANCE.md](AGENT/LATEST_BUILD_ACCEPTANCE.md).
> Entries below are chronological. Early locked-device/no-hardware-boot,
> key-only/wired-only and decoder limitations were subsequently superseded.
> Debian now boots with working HDMI, Ethernet and SDR HEVC GPU processing;
> shutdown write durability remains unresolved. Never infer current authorization
> or safety from an old command entry.

# Debian Shield port: persistent handoff record

## Objective and authorization

Debian 13 ARM64, headless Jellyfin, USB SSD root, Android retained as fallback.
Target: Shield TV 2017 16 GB, P2897/P2894, `darcy`, Tegra210, 3 GB RAM.
User reports Android 11 / Shield Experience 9.2.4 / build 33.2.0.400 /
4.9.141-tegra / January 2026 patch. At the initial audit Windows Fastboot worked
and the bootloader was locked; later user-approved unlocking is recorded below.

2026-11-06: initial read-only audit completed. User then authorized preparing
everything first. This authorizes source/configuration/build preparation,
**not** unlocking, flashing, USB disk erasure or device changes.

Never flash DTB, bootloader, BCT, TOS, EKS, staging blobs or partition tables.
Never install Linux into internal userdata. Unlocking itself factory-resets
Android userdata and requires separate explicit approval. Do not use
`fastboot boot`; upstream reports it freezes. Recovery-slot tests are
experimental and require separate approval after recovery is established.

Development/builds: Debian WSL2. Device Fastboot: native Windows PowerShell.
Do not assume USB passthrough works in WSL. Do not silently run upstream install
scripts. Update this file with commands, results, decisions and blockers.

## Decisions

- Keep upstream Shield-specific U-Boot, kernel, DTB and hardware patches.
- Add a separate `debian/` layer rather than adapting the Arch rootfs in place.
- The shared library accepts an explicit trusted `SHIELD_CONFIG_OVERRIDE`.
  Existing behavior is unchanged when no profile is supplied.
- Debian profile enforces external `PARTLABEL=darcy-root` and trixie ARM64.
- Initial build is wired-only: no NVIDIA Wi-Fi/Bluetooth firmware dependency.
  Ethernet link is still unverified. Wi-Fi requires separately supplied firmware.
- systemd-networkd/resolved/timesyncd, named key-only SSH administrator, sudo,
  thermal guard, watchdog, bounded logs; headless Debian userspace.
- User clarified the final image must not contain a baked-in login key.
  The builder generates no login key. First boot imports a public key supplied
  separately at deployment, from /etc/shield/authorized_keys or a read-only
  SHIELDSETUP filesystem. SSH fails closed until provisioned. Host keys are
  generated uniquely on the target. No common password exists.
- Jellyfin installed through authenticated APT using Debian extrepo. Complete
  its first-run wizard on the real device. Prefer Direct Play; hardware
  transcoding is not assumed available.
- No disk writer or flashing helper is supplied during preparation. PowerShell
  helpers only inspect Fastboot and verify local artifact hashes.

## Verified repository facts and assumptions

Boot chain: cboot -> Android boot wrapper -> gzipped patched U-Boot -> FIT
(Image.gz + project DTB + firmware cpio) -> kernel mounts USB ext4 -> systemd.
The system archive has no `/init`; diagnostic payload uses tools/darcy-init.c.
`darcy-system.dts` passes root=PARTLABEL=darcy-root, rootwait=30, panic=10.
Boot/root drivers must be built in. Check the final config, not only fragments.

Upstream recovery is pinned to 9.1.1. BOOTIMG_ARGS derive from that version.
Configured boot/recovery ceiling is 0x1980000 (25.5 MiB), download 32 MiB.
Those values and the cboot handoff remain unverified on this user's firmware.

Kernel modules are installed under /usr/lib/modules/<release>, firmware under
/usr/lib/firmware. Match modules and kernel exactly. Linux and U-Boot patches
are distro independent; legacy package management/base image/default users/desktop scripts are not.
Existing U-Boot panic/watchdog handling can stop in Fastboot: unattended crash
recovery is not solved. Android fallback requires restoring stock boot; it is
not an automatic dual-boot menu.

## Recovery blocker

Public NVIDIA catalog search found 2017 16 GB recovery 9.2.1, not verified 9.2.4.
Do not infer downgrade compatibility. No matching recovery archive or original
partition backup is available in the workspace. No images were read from the
device. Anti-rollback behavior for this build is unresolved; generic AOSP
documentation is not device-specific evidence. `secure: Yes` and bootloader
version 1.0 do not establish downgrade safety.

Candidate paths: NVIDIA-provided matching recovery; authenticated full darcy
9.2.4 OTA with complete verified boot/recovery images; existing privileged
read-only access to installed partitions. Ordinary ADB may not read raw boot
partitions. Rooting/unlocking to obtain a backup does not satisfy the prerequisite.
Readable vendor firmware alone is not a restoration backup. Incremental OTAs
cannot be assumed reconstructable without their exact source images.

Conditional limited restoration: preserve all Android partitions other than
explicitly approved boot/recovery writes, hold verified matching stock images,
retain physical Windows Fastboot access, and restore only changed partitions
after approval. This does not cover full eMMC/bootloader failure. Do not run
NVIDIA flash-all blindly; it may conflict with the prohibited-partition list.

Sources inspected 2026-11-06:

- https://developer.nvidia.com/tools-downloads
- https://developer.nvidia.com/shield-open-source
- https://support-shield.nvidia.com/android-tv-release-notes/9.2.4/
- https://source.android.com/docs/security/features/verifiedboot/verified-boot
- https://source.android.com/docs/core/ota/nonab/block
- https://packages.debian.org/trixie/mmdebstrap
- https://packages.debian.org/trixie/qemu-user-static
- https://jellyfin.org/docs/general/installation/advanced/manual/

## Preparation commands and results

- Read requested repository files and related update/watchdog logic. No scripts
  executed during the initial audit; clean worktree confirmed then.
- Host: Debian 13 trixie x86_64; ARM64 compiler, debootstrap, qemu-user present.
- `git ls-remote https://github.com/gregkh/linux.git refs/tags/v7.2.11` succeeded
  with approved network access. The repository's pinned commits are used for builds.
- `sudo apt-get update` could not run: sudo requires an interactive password.
  Inside the sandbox, sudo is additionally restricted by no-new-privileges.
- Downloaded missing Debian tool packages with approved `apt-get download` and
  extracted them into ignored `build/host-tools/root`; no host package install.
- `bash scripts/03-fetch-sources.sh lineage-u-boot linux` started with approved
  network access. This touches vendor checkouts only, never the device.
- With local tools on PATH, `debian/preflight.sh` passed command discovery and
  reported ARM64 binfmt registration absent in this execution environment.
- `unshare --map-auto --map-root-user true` with the local uidmap binary failed:
  `newuidmap: write to uid_map failed: Operation not permitted`. Rootfs bootstrap
  therefore needs a properly configured ordinary WSL terminal or a less
  restricted execution environment. Do not claim a completed rootfs image.

Further build/test results will be appended below during this implementation.

### Compilation and local behavioral validation

- Built patched U-Boot: u-boot-dtb.bin 399,304 bytes. Upstream safety invariant
  checks passed. Probe boot image 25,352,192 bytes, Android header v1/2048-byte
  pages; test verifies its compressed kernel equals the built U-Boot bytes.
- Built pinned Linux 7.2.11 Image.gz: 11,853,488 bytes, with all repository
  Linux patches. check-kernel.sh passed the generated USB-root/systemd config.
- Built wired system FIT 12,013,740 bytes and Android wrapper 12,201,984 bytes;
  below configured 0x1980000 ceiling. Size is not proof of firmware compatibility.
- Checksum-verified upstream firmware fetched; no NVIDIA recovery/vendor
  package was downloaded or used for this wired payload.
- Downloaded Jellyfin Release and ARM64 Packages metadata only, under build/.
  Published trixie metadata includes ARM64 server and FFmpeg packages. Jellyfin
  was not installed or started on the host or Shield.
- No Docker/Podman runtime available. Added Python unittest behavioral tests.
  Ten tests passed outside the restrictive sandbox: profile safety, reject
  modular root driver, image ownership/modes/symlinks/content and overwrite
  refusal, missing/corrupt/unsafe artifact verification, ARM64 QEMU-user
  execution, real sshd policy parsing, U-Boot wrapper contents, and first-boot
  public-key provisioning through PRoot filesystem isolation (missing/invalid
  key fails; valid key imports; existing key is not overwritten).
- Fakeroot/PRoot need ordinary execution outside the Codex sandbox; tests
  correctly failed there first due to ownership/ptrace restrictions, then
  passed with approved execution. No physical disk is used by these tests.
- Replaced user-namespace image population with tested fakeroot + mke2fs -d.
  Filesystem image is checked before atomic rename from .partial.
- Rootfs bootstrap still requires namespace/binfmt support on x86; a native
  ARM64 root VM mode avoids those host restrictions. Staged matching modules
  have a SHA256 manifest and are installed root-owned into the target.

### Disposable VM fallback (in progress)

- Downloaded QEMU/UEFI/ISO tools to build/host-tools, without host installation.
- Downloaded official Debian 13 generic ARM64 cloud QCOW2 over HTTPS and verified
  its SHA512 against Debian's HTTPS SHA512SUMS. The listing had no detached
  signature at the attempted SHA512SUMS.sign URL; do not claim GPG verification
  of the cloud image. Package installation inside the VM uses signed APT.
- VM has a 16 GB virtual work disk, read-only build inputs, writable output
  directory, user-mode outbound networking, and no Shield/USB passthrough.
- Native guest builds rootfs, then tests an extracted copy in systemd-nspawn.
  The delivered archive/image must retain no test key or host key. Generic VM
  kernel testing cannot validate the Shield kernel or hardware.
- First VM run failed because the cloud-init seed and guest script both mounted
  the same 9p input channel. Fixed by using one /mnt/input mount and checking it
  with mountpoint. Stopped only the identified disposable QEMU process and
  preserved failed work/console files under build/debian-vm/.
- Second VM run booted Debian ARM64 and installed native mmdebstrap, fakeroot,
  e2fsprogs, kmod and systemd-container. Rootfs build/validation is ongoing.
- Expanded local suite to eleven passing tests, adding verification of the
  generated system DTB's USB root arguments, firmware-only newc archive with
  checksum-pinned XUSB firmware, and exact FIT bytes in the Android wrapper.

## Remaining acceptance gates

### Latest local image finding and correction

- The archive built successfully in the native ARM64 VM and passed twelve local
  tests. It is 811,957,760 bytes (about 775 MiB); final exact sizes/hashes belong
  in build/debian/artifact-report.json. Verify the recorded size rather than
  assuming this approximate handoff value if artifacts change.
- Shared 9p file I/O made duplicate image creation slow. Stopped the disposable
  builder VM gracefully after obtaining its complete archive; nested nspawn
  service validation did not run and is not counted as passed.
- Built the actual ext4 image on the host with fakeroot; e2fsck passed. Booted
  a disposable overlay through a GPT test disk with root=PARTLABEL=darcy-root,
  generic Debian ARM64 kernel/initrd 6.12.115, 3 GiB RAM, and separate read-only
  SHIELDSETUP public-key media. The base archive/image were never personalized.
- First 1.5 GiB image failed Jellyfin startup: available about 600 MiB, required
  at least 2 GiB. This was a genuine test failure, not an emulation limitation.
- Fixed image builder: minimum 4096 MiB for Jellyfin, calculated headroom at least
  2560 MiB plus reserved-block allowance. Config rejects undersized settings;
  regression test checks actual image size. Preserved rootfs-undersized.img.
- Corrected image: 4 GiB, e2fsck passes, 2.9 GiB free in VM. All twelve local
  tests pass. SSH, networkd, resolved, timesyncd, thermal guard and Jellyfin active;
  external key provisioning/host-key generation, SSH login and sudo all work.
- Jellyfin 12.4.0 initially returned 503 during first-start migrations, then
  returned HTTP 200 from /System/Info/Public. Core startup complete, zero restarts,
  zero failed units. Wizard remains incomplete, intentionally no default admin.
- Generic-kernel logs listing accelerator types are not proof of hardware
  acceleration. Rockchip probe warnings on dummy-virt were nonfatal.
- Added root AGENTS.md, scoped debian/AGENTS.md and AGENT/ current handoff files.
  Keep them updated alongside this chronological log. The protected .agents/
  directory was not changed.

1. Actual compilation and image inspection; do not equate source preparation
   with a boot-tested image. Verify kernel built-ins and exact module release.
2. Complete configured Debian rootfs and ext4 image with correct ownership,
   signed packages, SSH/service checks, and manifest. Validate Jellyfin packages.
3. Matching Android restoration artifacts, compatibility assessment and physical
   Fastboot recovery path before unlocking/flashing approval.
4. Establish exact USB disk and Windows/WSL write access; separate erase approval.
5. Test Ethernet, USB enumeration/speed, root mount, SSH, fan/thermal behavior,
   systemd watchdog takeover, normal reboot and power-loss restart on hardware.
6. Crash retry/fallback policy, bounded failure behavior and matched kernel/module
   update rollback before unattended deployment.
7. Jellyfin Direct Play clients/codecs/subtitles, sustained scan/load and backups.

## NVIDIA download assistance (2026-11-06)

User offered manual Developer downloads. Verified official R32.7.6 T210 BSP
and source links; optional legacy GPU/multimedia research inputs recorded in
`AGENT/NVIDIA_DOWNLOADS.md`. No compatibility or acceleration claim follows
from package availability. No downloads or device operations performed here.

## Received and inspected (2026-11-06)

Both user-supplied archives are accessible read-only via `/mnt/c/Users/<you>/Downloads`.
Archive traversal completed without executing package code. Local inventory JSONs
are in ignored `build/nvidia-research/`. SHA-256 records establish local identity,
not independent NVIDIA signature verification.

- `public_sources.tbz2`: 162171868 bytes; SHA-256 `8e2d10fb5a582ab9802d4014740a54140bc204fcdcc29794bfa020a856d807c7`; 45 archive entries.
- `Jetson-210_Linux_R32.7.6_aarch64.tbz2`: 279353831 bytes; SHA-256 `865717eed7076babd3c193fc39bc7df41cc457b554059d374c624c42bcde0212`; 254 archive entries.

BSP contains ARM64 packages for multimedia, GStreamer, 3D core, CUDA support,
and kernel 4.9.337-tegra. Sources include V4L2 libraries, NVIDIA video4linux2
GStreamer plugin and kernel sources. Selected source archives staged for
inspection only. No packages installed and no boot/firmware changes made.
Kernel interface and Debian ABI compatibility still need analysis; these files
do not establish working Shield video acceleration. No additional NVIDIA
download is required for this first inspection.

## Host completion and pre-deployment review (2026-11-06)

User authorized remaining Linux-host work and emphasized upcoming deployment.
No Windows process, Shield operation or physical disk write was invoked here.

- Reconfirmed upstream main with git ls-remote: a24df60536d11524baeb85720f6cdd6fc6a1c2a2.
- Completed debian/UPSTREAM_AUDIT.md, GPU_ROADMAP.md, LIVE_DEBUG.md and DEPLOYMENT.md.
  Carried forward a04 thermal-sensor differences, recovery/header gates, fan,
  watchdog crash-stop behavior, Wi-Fi placeholder MAC, USB 2 benchmark caveat,
  dangerous powergate debugfs reader and non-harmless thermal-guard dry run.
- NVIDIA BSP source/package inspection found vendor nvhost/NvBuffer interfaces,
  coupled L4T dependencies and EGL-changing maintainer scripts. None executed.
  Current mainline has T210 NVDEC code, but no validated video userspace pipeline;
  HOST1X userspace interface is disabled in current config. NVK defaults reject
  Tegra. OpenGL ES compute is a plausible first experiment, not proven support.
  Jellyfin-FFmpeg Jetson PR 653 was open/unmerged and describes NX testing.
- Applied all seven Mesa patches with zero fuzz to checksum-verified 26.2.5 in
  build/mesa-audit. No Mesa compilation or Shield GPU execution claimed.
- Added optional read-only gpu-inspect.sh and a regular-file release packager.
- Expanded payload integrity test to verify the full early Wi-Fi triplet.
  bash debian/test.sh: 14 pass, log results-completion-final.log. Sandboxed
  fakeroot/PRoot failure resolved by authorized outside-sandbox test execution.
- Actual target kernel + firmware-only initramfs VM: seven services active,
  Jellyfin HTTP 200. Normal guest reboot followed by restarting the same QEMU
  overlay preserved machine ID, SSH host key and Jellyfin ID, changed boot ID,
  restored all services/API; zero Jellyfin restarts and clean package checks.
  Persistent journal lists earlier boots. Final poweroff completed; VM stopped.
  Evidence/reboot comparison: build/debian-smoke/reboot-summary.json.
- e2fsck -fn final rootfs: all five passes, 18,653 files, 238,649 blocks used.
  Artifact report regenerated/verified; clean image remains unpersonalized.
- Renewed NVIDIA recovery search found 9.2.4 release notes, not a verified
  matching restoration image. No downgrade/rollback compatibility inferred.

Host scope proved kernel/userland pairing on QEMU virt, not Shield cboot/DTB or
Tegra hardware. Optional full GPU port and production recovery/update design
remain engineering projects. Device deployment still requires recovery and
board gates; source/docs cannot substitute for controlled hardware acceptance.

## Whole-disk USB preparation (2026-11-06)

User plugged in Windows removable drive F:, about 28.91 GB free. Linux lsblk
shows only WSL virtual disks; no USB raw access. Created a regular-file GPT
image using debian/make-usb-image.sh, no physical writer. It contains one
partition named darcy-root at sector 2048; complete partition hash matches
verified rootfs.img. Whole image size is 4 GiB + 16 MiB. Added compressed .xz
copy and Windows image-writer instructions in debian/USB_PREPARATION.md.
No pre-format is needed. Extra drive space remains unallocated until a later
identified/approved Linux grow operation. USB creation does not unlock or
make a stock Shield boot Linux; recovery and a04 board gates remain.

Final USB-stage test run: 15 tests passed in 9.258 seconds; ShellCheck and bash
syntax passed. Evidence results-usb-final.log. xz -t passed. Raw USB image SHA256
10aa59e0dbd43ed5f004ca633de23ecacaf549045945683930974ec0e883ce4e;
compressed SHA256 0243240dc548e537030c3ce57452de426531b368a448656a056bd34a11908776.
No physical media write occurred.

## User reports USB written (2026-11-06)

User reports the image has been built and written to the USB. Record as a
user-performed operation; exact image selection and successful writer read-back
verification have not yet been independently confirmed. Asked whether writer
verification passed. No Shield operation occurred. Matching Android restoration
and a04/a08 board compatibility remain unresolved before unlock/flashing.

## Next recovery investigation: installed recovery recipe

Read-only debugfs inspection of the supplied **9.2.1 reference**, not the device,
found /vendor/bin/install-recovery.sh. It reconstructs SOS (recovery) from LNX
(boot) plus /vendor/recovery-from-boot.p using applypatch. Its recorded hashes:
source boot 11044132 bytes, SHA1 3f8861177ead98d2dae159e32bcc4df110ae1968;
target recovery 20573480 bytes, SHA1 54057cac45d684070eed9378b3a88b7058323e96.

Next useful read-only device evidence is the **installed 9.2.4** version of this
script and patch permissions/content, after the user returns normally to Android
and authorizes ADB. If the installed recipe expects exactly the supplied stock
recovery/boot bytes, this may resolve specific partition restoration questions;
otherwise matching boot plus patch could permit offline reconstruction. This is
not yet established. Readable vendor files do not grant raw boot access. Never
execute the script/applypatch on the device as part of collection. Do not unlock
to obtain evidence needed before unlocking. This does not authorize downgrade,
DTB/low-level writes or broad stock reinstall.

## Installed Android read-only ADB findings (2026-11-06)

User returned normally to Android; native Windows ADB is connected/authorized
and identifies darcy. Reading /vendor/bin/install-recovery.sh failed with
Permission denied. Listing /vendor/recovery-from-boot.p succeeded: root-owned
0644, 9,563,574 bytes. ro.build.version.incremental returned 13961458_4387.0822;
this property alone does not establish the NVIDIA Experience/vendor version.
The reference 9.2.1 patch is 9,561,797 bytes, so the installed file's reported
size differs; no identical-recovery inference is justified. Next: user performs
read-only adb pull of the patch and collects system/vendor/boot fingerprints.
File mode 0644 does not guarantee SELinux permits transfer. Do not execute the
recovery script, invoke applypatch on-device, change permissions or obtain root.
An extracted patch alone is not a standalone restoration image or verified backup.

## Installed recovery extraction blocked (2026-11-06)

User reports adb pull of /vendor/recovery-from-boot.p failed to stat with
Permission denied; listing /vendor/bin/install-recovery.sh also denied. Mode
0644 on the patch did not imply ADB read access. Specific denial mechanism was
not established; do not assert SELinux alone or attempt a bypass/root/unlock.
System, vendor and bootimage fingerprints all report:
NVIDIA/darcy/darcy:11/RQ1A.210105.003/13961458_4387.0822:user/release-keys

Ordinary authorized ADB cannot obtain these restoration inputs through the
attempted paths. No original partition image or recovery patch was backed up.
Next credible sources remain an authenticated matching full OTA/recovery or an
NVIDIA-confirmed restoration procedure. No flash/downgrade is authorized by
these findings. Device has returned to Android; bootloader was not unlocked.

## OTA client identified (2026-11-06)

User's read-only ADB queries confirm package com.nvidia.ota and display ID
RQ1A.210105.003.13961458_4387.0822, matching the previously collected fingerprint.
Next: query pm path and, if readable, copy the updater APK to Windows Downloads
for Linux-host offline inspection of endpoints/protocol/build selection. Copying
an APK is not root access, a firmware backup, or evidence of a matching full OTA.
Do not invoke updater install/update actions or assume an endpoint response is
suitable without target-build, model, signature and full/incremental checks.

## Exact 9.2.4 full OTA located and recovery reconstructed (2026-11-06)

APK successfully copied from installed /system/priv-app/TegraOTA/TegraOTA.apk;
6,598,775 bytes, SHA256 331ca0d34ca8b7e51297d9a96e922e12c2a2194f8169a156ebd6fc24ff95064d.
Offline inspection identified public availableRom.php plus full_ota=1. Querying
from the official 9.2.1 build returned the exact installed 9.2.4 fingerprint.
No serial/hash, MAC, credentials or private endpoint were used. The current-build
query returned no update; public searchRom.php returned 404. No APK was executed.

Official full OTA URL:
https://ota-downloads.nvidia.com/ota/productionBL-droid-signed-darcy-full_ota-13961458_4387.0822_76B4A5.zip
Downloaded 1,067,694,046 bytes; service MD5 65dc61d4c38b048b5c162436252fa9fd matches;
SHA256 b865494c3e459c2dd08c0452e948c8d595d13a57f1384d3a1f485228dec677ac.
Whole-file OTA CMS signature verifies; signer equals included otacert. Comparing
to the actual installed otacerts.zip remains pending. No authenticity claim is
based on MD5 alone. Full target metadata: darcy, build 13961458_4387.0822, Jan2026.

Rebuilt full vendor filesystem from new/zero/erase transfer list and Brotli,
e2fsck passed. Read recovery recipe as data, never executed. Stock boot source
hash matches recipe; BSDIFF reconstruction yields recovery 20,575,528 bytes,
SHA256 ebe2fc16c2b82114712f18bd78781b63c8d4b9a52de2294239b08a817098341d,
exact recipe target SHA1 baec8f3a73215a4cd473035d88ea375a44c7fe74. Stock boot
SHA256 a1111a6924a5bdffa8e88c960219b299a7b80d4690bffe92e415c6afb29ddd75.
Patch size equals user's installed listing; bytes were not readable from device.
New bounded offline reconstruct-recovery.py reproduces exact recovery hash.
Added malformed/oversized-patch tests; complete local suite 17 passed.

9.2.4 a04/a08 downstream DTBs extracted as data. Each decompiled tree equals its
9.2.1 counterpart except build timestamp. Previous sensor/mapping delta thus
applies to 9.2.4. Current mainline payload remains a08; hardware compatibility
still unproven. Matching recovery header offsets/version/page agree with inherited
layout; stock patch field is 2026-01 versus custom wrapper's 2022-04.

This is a major improvement over missing restoration material, not completed
restoration approval. Finalize installed trust key comparison, narrow recovery-
only restoration procedure, a04/mainline/header review and separate unlock/write
approval. Do NOT sideload this OTA: updater writes APP/vendor/LNX and stages blob
and bitmap firmware, which exceeds permitted scope. No device operation occurred.
Full details: debian/STOCK_RECOVERY.md; evidence: build/ota-analysis/.

## Installed trust anchor verified (2026-11-06)

User pulled /system/etc/security/otacerts.zip (1,702 bytes) from the running
locked stock Shield. ZIP SHA256:
1e2c7ecc5f6e0d1246352b305ac6559b91bb3303c1cc5e831b071c7398004695.
Its sole certificate's SHA256 is:
c29ea632ea15ec535f1c10db2f667438ccb9b61f0b2d95fd698f18ce1ca16bd7.
This exactly matches the downloaded full OTA signer. Whole-file CMS verification
was repeated with -nointern and the installed certificate supplied externally;
PASS. No CA chain/date policy was substituted for Android's trusted-key model.
Evidence: build/ota-analysis/installed-trust/TRUST-CHECK.json and signature-check.json.

The missing matching-image/authenticity blocker is resolved: the target build
matches installed fingerprints and we have hash-verified stock boot/recovery
material from a package signed by the installed trusted key. This is not an
actual restoration exercise or raw partition backup. a04/mainline compatibility,
custom-header alignment, final narrow restoration procedure and separate unlock/
flash approval still remain. No device write or low-level firmware installation
occurred. The existing USB filesystem is unchanged.

## a04 candidate, header alignment and hardware-session preparation (2026-11-06)

User requested finishing pre-hardware items. Local scope retained; no Windows
interop or device commands executed. Read authenticated 9.2.4 board trees in full.
Stock tegra_nct72 node is actually ti,tmp451, enabled on a04 and disabled on a08.
Corrected the earlier generic NCT72 naming assumption. Supply resolves to SD3
1.8 V. Mainline LM90 supports it; compiled module and unchanged USB archive have
matching ti,tmp451 aliases. Existing SoC fan/throttle protection is retained.

Added Debian-only a04 system DTS, correct model/compatible, TMP451 hwmon channels,
mainline vcc-supply/extended-range binding, without legacy DVFS/ALERT wiring.
Added optional profile DTS selection to payload builder and optional extra-patch
hook to U-Boot builder. Debian-only U-Boot patch corrects its compatible label;
review found no behavior branching on the old a08 label. RAM map and trained
EMC table remain derived from cboot/hardware RAM code with existing checks; no
clock increase enabled. Prior boot artifacts preserved in build/pre-a04.

Aligned Debian wrapper header to authenticated 9.2.4: header1/page2048, Android11,
patch field2026-01, unchanged verified kernel/ramdisk/tags offsets. Built new
U-Boot/probe and Linux FIT using existing kernel/modules. Upstream safety checks
passed. Test suite expanded for a04 sensor/fan/module and stock header equality:
19 pass, results-a04.log. Rootfs/image and existing USB unchanged; no rewrite
needed. Header and build checks are not actual cboot/hardware acceptance.

Raw complete stock-DTB comparison records 704 nonthermal property differences
whose changed cells resolve to identical referenced node paths, plus chosen
console differences, downstream GPU thermal-trip mapping differences and the
sensor status. Classification is diagnostic, not generic binding-aware proof.
No hidden timing/voltage/pin replacement was introduced to silence a board label.

Prepared HARDWARE_SESSION.md with exact staged manual Windows commands, per-stage
approval, serial selection, diagnostic CRC 6b05be7e, bounded stop/restore points
and stock recovery-only rollback. No automatic device writer. User correctly
questioned write capability: recorded that only Windows Fastboot communication
is confirmed, while actual writes on this locked unit are unproven. No test write
or permission bypass performed. Native Windows steps are user-run after approval.

Prepared and hash/ZIP-verified hardware-session package with a04 probe/system,
stock 9.2.4 recovery/boot, installed trust proof, checksums, local-file-only PS
verifier and instructions. PS verifier source reviewed, not run on Windows.
Details and limits in BOARD_A04.md; current package path in AGENT/RELEASE.md.

## Windows bundle-verifier failure (2026-11-06)

User ran the downloaded Verify-Session.ps1 without -Directory and received
Cannot bind argument to parameter LiteralPath because it is an empty string.
No Verified lines appeared. Treat this as a path-resolution failure, not an
image hash failure or successful verification. Proposed existing-bundle
workaround: powershell -NoProfile -ExecutionPolicy Bypass -File
.\Verify-Session.ps1 -Directory . (from its extracted manifest directory).
Do not edit the downloaded verifier: its original hash is in the manifest.

Source helper now resolves its default directory in the script body, falls
back to MyInvocation.MyCommand.Path and gives an explicit error if unresolved.
Existing distributed ZIP is unchanged, preserving its hashes. Windows execution
of this source fix and the explicit-directory workaround remain pending. No
new images, device operations or unlock/flash approval resulted from this issue.

## Windows hardware-session bundle verified (2026-11-06)

User reran the original distributed Verify-Session.ps1 with explicit -Directory .
on native Windows. All 13 manifest entries reported Verified: probe/system,
matching stock recovery/boot, original verifier, guides, trust/signature/
reconstruction receipts and test log. Final file-integrity success reported.
This confirms the copied Windows bundle's manifest hashes match. It does not
validate physical boot/write capability or authorize unlocking/flashing.
The original helper default-path issue is bypassed by the verified invocation;
source fallback changes remain separately untested on Windows. No redownload
or USB rewrite is needed. Next gate is explicit unlock/factory-reset approval
and Android user-data backup/export confirmation before any destructive action.

## Explicit unlock approval (2026-11-06)

After all 13 bundle files verified on Windows, user explicitly answered "yes its
fine" to the request to unlock the bootloader accepting Android's factory reset.
Approval scope: bootloader unlocking and associated Android data reset only.
No diagnostic/system recovery flash, stock restore write, boot/DTB/firmware or
partition-table write is included. Agent remains Linux-host only; user runs
native Windows commands. Actual unlock completion and write capability remain
unverified until user reports device results.

## Unlock confirmation keyboard correction (2026-11-06)

User reports arrow keys/Enter do not work at the bootloader unlock confirmation
prompt. Unlock completion remains unconfirmed. NVIDIA official Fastboot menu
instructions specify keyboard X/Y for navigation and A for selection:
https://nvidia.custhelp.com/app/answers/detail/a_id/4359/
Upstream scripts/08 also documents X/Y/A for the controller, while install.md
reports arrows/Enter for ordinary menu navigation. Do not assume those controls
work identically on the confirmation screen. Next: try physical keyboard X/Y/A,
with keyboard directly in port nearest HDMI. No reissued unlock, flash or reset
was executed by agent. Existing unlock/reset approval persists; flash unapproved.

## Unlock command reports already unlocked (2026-11-06)

User reports fastboot oem unlock returned "Bootloader is already unlocked."
with OKAY and successful completion. This is direct bootloader evidence of
unlocked state; getvar unlocked confirmation and Android reset/setup completion
remain pending. User previously saw Confirmed. Unlocking the bootloader screen.
Do not interpret a static confirmation screen as ongoing flash activity when the
command has completed, or infer data reset finished without observing Android.
Next: read getvar unlocked, then normal reboot once Yes is confirmed. Upstream
notes fastboot reboot may report FAILED while actually resetting; observe TV.
No recovery/boot/DTB/firmware write is authorized. Earlier initial getvar was No;
unlock occurred during the user-authorized confirmation sequence.

Keyboard finding: user reports navigation works after power cycle with keyboard
connected before Fastboot. Keep that configuration for future menu/confirmation.

## Android running again after unlock (2026-11-06)

User reports USB debugging has been re-enabled after the bootloader reported
already unlocked. Android is therefore running again; exact reset/setup details
were not reported. Prior bootloader command directly reported unlocked, but a
post-reset getvar unlocked result has not yet been supplied. Next: confirm ADB
transport authorization, then read-only Fastboot state/product/board/size checks
before requesting separate diagnostic recovery-write/rollback approval. No flash
approval exists; Linux-host-only agent scope remains in force.

## Unlock independently confirmed (2026-11-06)

User confirmed authorized ADB on running darcy, rebooted to bootloader, then
native Windows fastboot getvar unlocked returned "unlocked: Yes" successfully.
Unlock/reset approval has been exercised; do not ask to unlock again. Shield is
currently in Fastboot. No partition write has been reported or approved.
Next proposed operation: diagnostic probe-a04.img to recovery only, followed by
manual Boot recovery kernel and HDMI/CRC/board/RAM review. Request explicit
approval for that diagnostic recovery write and exact stock-9.2.4-recovery.img
rollback on test failure. Linux system payload is excluded from this approval.
Android boot/DTB/low-level firmware and internal userdata remain out of scope.
Existing native Windows bundle's 13 hashes were verified by user. Probe expected
CRC is 6b05be7e; Debian USB stays disconnected during this diagnostic stage.

## Diagnostic recovery write and rollback approved (2026-11-06)

User explicitly approved writing probe-a04.img to recovery only and restoring
stock-9.2.4-recovery.img to recovery if the diagnostic test fails. Approval does
not include Linux payload, Android boot, DTB, low-level firmware, userdata or
partition-table writes. Unlock is already confirmed Yes. Agent rechecked local
probe/stock recovery hashes and size limits before providing the native Windows
command. User performs the operation; no Windows/device tool runs from Linux.
Actual recovery write success and probe behavior remain pending user evidence.
Expected probe ramdisk CRC32 6b05be7e; USB root drive remains disconnected.

## First recovery write succeeded (2026-11-06)

User ran native Windows fastboot flash recovery probe-a04.img under the explicit
diagnostic-write approval. Sending recovery 24,758 KB: OKAY in 0.610s. Writing
recovery: OKAY in 1.047s. Total 1.739s. This demonstrates actual recovery write
capability on this unlocked unit, beyond prior communication-only evidence.
The immediately preceding filename typo (.im) failed locally before sending;
no write occurred for that typo. Correct .img write is now confirmed successful.

Device recovery now contains diagnostic U-Boot probe, not stock recovery. Android
boot and other partitions were not part of this command. Next: select Boot
recovery kernel directly, without normal Android boot, photograph report, verify
a04 board/memory and ramdisk CRC32 6b05be7e. Keep Debian USB disconnected.
Probe boot/CRC/board behavior and actual stock recovery restoration remain
unverified. Linux payload flashing remains unapproved. Matching recovery-only
stock rollback is already approved if the diagnostic test fails.

## Probe memory transcription resolves initial RAM concern (2026-11-06)

User supplied exact cboot bank values: 0x80000000+0x1f000000 (496 MiB),
0xa0000000+0x5ec00000 (1516 MiB), 0x100000000+0x40000000 (1024 MiB).
Sum is **3036 MiB**, not 6108 MiB: consistent with 3 GiB physical minus 36 MiB
carveouts. Banks do not overlap; the 24 MiB probe at 0x84100000 ends at
0x85900000 inside bank 1. Initial reported 6108 MiB is superseded by these raw
values; report_memory prints individual banks and does not calculate that sum.
Do not treat it as a firmware memory bug. Prior upstream example differs by
4 MiB of usable carveouts, not a different physical memory capacity.

User confirmed probe CRC32 6b05be7e and 25165824 bytes, and visible Nothing to
boot console. cboot/U-Boot diagnostic handoff and large ramdisk integrity pass
on this unit. Board filename scrolled out of view; no claim of direct observation
of that line. Prior native Fastboot established a04. fb0_carveout none is also
in upstream successful probe: U-Boot reads the live display-controller framebuffer
as its primary path. Visible console is consistent with that working path.

Evidence recorded privately in device-info/probe-a04-result.json. Linux has not
been flashed or booted; separate Linux recovery-slot write approval is required.
Diagnostic stock recovery rollback remains already approved on test failure.

## Linux recovery-slot test approved (2026-11-06)

After diagnostic handoff/CRC passed and exact banks resolved the RAM concern,
user explicitly approved writing debian-a04.img to recovery for first Linux
boot, retaining the approved matching stock recovery rollback on failure.
Approval is recovery-only; Android boot, DTB, low-level firmware, userdata and
partition-table writes remain excluded. No hardware acceleration/overclock
experiment is included. Existing prepared USB image is unchanged and suitable
for this test; actual USB boot/link/PHY/thermals remain unverified.

Agent reverified local system-image hash and size before providing Windows
steps: 12,609,536 bytes, SHA256
ee4052ee732da9cb6453aae36ed43cd55828e262d96e206eab8e4866e2e5efd3.
Next user action: return to Fastboot with keyboard connected from power-on,
verify unlocked Yes, flash only recovery/debian-a04.img, require send/write OKAY,
then attach prepared USB at port nearest HDMI and choose Boot recovery kernel.
Keyboard can be replaced by USB root once menu selection/boot can be completed;
a hub for keyboard+root may be needed. Do not assume hotplug is scanned by the
bootloader; Linux mounts USB itself and has a 30-second root wait.
No device command was run from Linux; actual Linux flash/boot results pending.

## First Linux recovery image write succeeded (2026-11-06)

User ran the approved native Windows fastboot flash recovery debian-a04.img.
Sending recovery 12,314 KB: OKAY (0.313s). Writing recovery: OKAY (0.592s).
Total 0.957s. Recovery now holds the a04 Linux FIT/U-Boot wrapper. Android boot
and low-level firmware were not targeted. Linux execution, USB-root discovery,
networking and thermals remain pending actual boot evidence. Stock recovery
rollback remains approved on failure; do not assume Android or Fastboot behavior
from transfer/write success alone.

Next user action: select Boot recovery kernel directly with keyboard; if using
the single host port without a hub, immediately swap keyboard for prepared USB
in port nearest HDMI during rootwait. Keep root USB attached once mounted.
Ethernet recommended; record full HDMI boot/error output before interventions.

## First Linux boot becomes black; status unknown (2026-11-06)

After the approved Linux recovery write, user selected the image and observed a
Linux kernel loading screen, then black HDMI and green housing LED off after USB
insertion. This is not proof of shutdown or successful boot. Root mount, systemd,
Ethernet and thermals are unconfirmed. Do not declare Linux running from U-Boot's
kernel loading line. The project's PWM is shared with the lightbar; LED state is
not reliable evidence of uptime. HDMI transition/driver failure is plausible but
not established. Hardware watchdog was configured for 150 seconds, with runtime
systemd takeover if userspace starts; behavior on this a04 board is unverified.

Next non-destructive evidence: elapsed time, Ethernet/router port/link and DHCP
leases; Windows fastboot devices and adb devices -l to detect return to firmware
or Android; SSH port test only against a known Shield lease. Do not disconnect
root USB or power-cycle immediately, as root might be mounted and logs/RAM panic
evidence could be lost. Preserve visible logs if watchdog brings the screen back.
No new flash or firmware action is needed to collect this evidence.

## Live network probe and MAC-history search (2026-11-06)

User requested SSH to candidate <candidate-ip>. Local SSH first hit an unrelated
host ssh_config permission issue; using -F /dev/null bypassed that host config.
Authorized outside-sandbox SSH then failed No route to host. Two ICMP probes
received no replies; Jellyfin port 8096 connection also failed. This establishes
unreachability from this Linux execution environment, not proof Shield is off.
No authenticated live connection was established and host identity is unknown.

User asked for MAC in history. Searched saved device-info text/JSON/logs and
tracked handoff/chronology: no observed physical Ethernet/Wi-Fi MAC recorded.
Only 00:90:4c:16:70:01 appears, explicitly the generic Darcy NVRAM placeholder;
do not treat it as the Shield's verified address. Router DHCP/ARP history or
Windows Get-NetNeighbor for the candidate IP may provide an observed address;
a stale neighbor entry is not proof of current reachability or Linux identity.

## Second candidate IP unreachable (2026-11-06)

User requested <shield-ip>. Authorized Linux-host probes: SSH port 22 failed
No route to host; Jellyfin port 8096 connection failed. No connection/authentication
or hardware identity was established. This could reflect host routing/firewall
or an absent/wrong target; do not infer device power state. Next useful comparison
is Windows Test-NetConnection for the same address and port, plus router lease/
ARP status. Do not issue additional flashes based on these network failures.

Repeated user-requested probe of <shield-ip>: SSH again returned No route
to host; Jellyfin port 8096 again failed. No authenticated connection or OS
identity obtained. Whether the user rebooted since the prior check is unknown.
Windows-side reachability comparison is still needed; no power-state inference.

## Startup screen reports candidate IP; WSL path investigated (2026-11-06)

User reports startup screen identifies <shield-ip> after retrying Linux boot.
Host retry still fails SSH No route to host and Jellyfin TCP connection. Outside-
sandbox interface/route inspection confirms WSL NAT address and a valid route
through its Windows gateway to the target; no specific LAN route overrides it.
Thus "No route to host" is a connection error, not absence of a configured route.
Neither authenticated Linux identity nor successful Windows-side reachability
has been supplied. Do not conclude powered off or flash again from WSL failures.
Ask user to test TCP/SSH directly in native Windows to separate the network path
from target availability. Keep running system/USB intact for evidence.

## Transient router lease and Windows same-subnet failure (2026-11-06)

User observed a MAC associated with the temporary router lease, now gone. Actual
address is stored only in ignored device-info/live-network-observations.json,
not tracked handoff. This is the first observed network MAC; interface/device
identity is not yet authenticated. User's native Windows Ethernet interface is
on the same /24 as candidate <shield-ip>. Test-NetConnection port22 failed and
ping returned DestinationHostUnreachable. This is not only WSL connectivity.
It is stronger evidence of target/link loss, not proof of a specific kernel crash,
watchdog, thermal shutdown or power failure. Transient DHCP/startup IP suggests
some network initialization, but successful Linux userspace boot is unconfirmed.

Next priority is evidence: persistent USB journals/rootfs readback before any
rewrite/repair, or a keyboard+root USB hub for local diagnostics. Asked whether
hub is available. Do not disable watchdog/thermal protection or change clocks
based only on these symptoms. Avoid repeating blind boots/flashes. Existing
stock recovery rollback remains approved if needed.

## User-supplied detailed boot captures (2026-11-06)

Probe capture: board filename remains outside visible frame (unverified in this
capture); CRC32 6b05be7e for 24 MiB at 0x84100000 matches. Not a FIT/Nothing to
boot correctly identifies the diagnostic random-ramdisk probe, not a failed Linux
FIT. Three non-overlapping banks total 3036 MiB with 36 MiB gaps out of 3 GiB.
fb0_carveout none is not itself an error given the separate display-controller
framebuffer path. Do not conflate this probe with the separate Linux attempt.

Linux capture now proves actual hardware progress: USB 3.0 flash detected as
sda, darcy-root/sda1 ext4 mounted read-write; /sbin/init launched and Debian13
trixie arm64 systemd/services started, hostname shield. No login prompt captured;
SSH/Jellyfin readiness, sustained operation and shutdown cause remain unverified.
Network log identifies RTL8168g/8111g with r8169; actual MAC is recorded only in
ignored device-info/boot-capture-analysis.json. Link-up, IP/DHCP and default route
are absent from this capture. resolved/timesyncd starting is not link/DNS/NTP
reachability evidence. Earlier transient lease is separate user-router evidence,
not proof of stable Ethernet or a specific captured boot's DHCP success.

GPT backup at LBA8421375 equals the end of our 4 GiB+16 MiB image; actual drive
ends at LBA60620799. Thus the warning is expected when writing this fixed-size
GPT image to a larger drive, not a USB/root-mount failure: root mounted afterward.
Backup-header relocation and partition/filesystem growth should wait until logs
are preserved and the external drive is positively identified/approved. No internal
Shield partition-table repair, rootfs rewrite or automatic resize is authorized.

Loss of network plus black screen/LED makes reset/shutdown plausible, but these
captures contain no panic, shutdown or thermal diagnosis. Next: local console
via available hub, previous persistent journal and serial/HDMI ending if possible.
Console-first diagnostic image is prepared separately; never disable protection
or claim a GPU/thermal cause from symptoms alone.

## Console-first diagnostic build prepared (2026-11-06)

User has USB hub and asked to continue. Added separate diagnostic DTB/profile
and build-boot.sh diagnostic mode; output build/system-debug/darcy-debug.itb and
boot-uboot-darcy-debug.img. Ordinary a04 outputs and USB root remain unchanged.
Actual original Linux capture now proves root mount/systemd, not stable runtime.

Diagnostic disables GPU node and blocks nouveau/tegra_drm modules, preserves
built-in simpledrm/USB-HID, uses verbose console/systemd and rootwait90. Thermal/
fan/watchdog/guard remain. This isolates graphics; it does not establish GPU as
the cause, nor is it a hardware-tested fix. Initial dtc attempt used unavailable
&gpu label; corrected to the existing absolute /gpu@57000000 path and rebuilt.
Build/stock wrapper checks pass; output 12,609,536 bytes. Regression confirms same
kernel/initramfs, correct a04 sensor/fan and protection, blacklists/root wait and
built-in HID/simpledrm. Entire suite **20 tests passed**, results-a04-debug.log.
Added DEBUG_BOOT.md with hub swapping, local console and previous-journal checks.
No new image was flashed or physical disk accessed by agent.

## Correct console-diagnostic Windows bundle verified (2026-11-06)

User first verified an older a04 bundle, then switched to the correct extracted
shield-debug-a04-924-20261106T222249Z directory. Native Windows verifier with
-Directory . reported all 16 entries Verified, including debian-a04-debug.img,
DEBUG_BOOT.md and diagnostic-tests.log. File integrity now confirmed on Windows
for the diagnostic bundle. No explicit approval to write this distinct diagnostic
image has yet been supplied; verification itself is not approval. Existing stock
recovery rollback approval persists. Next gate: diagnostic recovery-only write
approval, then one recorded boot with hub/keyboard/root and journal collection.

## Console-first diagnostic recovery write approved (2026-11-06)

After all 16 files in the correct Windows diagnostic bundle verified, user
explicitly approved writing debian-a04-debug.img to recovery only for one
observed diagnostic boot. Existing matching stock recovery rollback remains
approved. No Android boot, DTB, firmware, partition-table, userdata or USB-root
rewrite is included. Agent remains Linux-host only; user runs native Windows.
The expected image SHA256 is c38f4326bd30ef52c50de1cff68b44533ebe002ba9131c8fc6a6813e5030139a,
size 12,609,536 bytes. Actual diagnostic flash/boot outcome remains pending.
Next: confirmed Fastboot/unlocked state, write exact debug filename, require
send/write OKAY, then one recorded recovery boot with hub/root/keyboard.

## Additional diagnostic Linux capture at ~11.5-11.8 seconds (2026-11-06)

User transcribed: r8169 attaches Generic FE-GE Realtek PHY, tegra_drm blacklist
reported twice, HDMI/DP HDA device registered, Tegra missing thermtrips fallback
messages. No readable login/completed boot or link/IP is captured. Blacklist
matches the console-first diagnostic's intended boot arguments, suggesting the
new diagnostic was selected; a separate diagnostic flash success output has not
been supplied, so do not fabricate transfer/write timing evidence.

Source verification: drivers/thermal/tegra/soctherm.c explicitly logs missing
nvidia,thermtrips and falls back to thermal-zone critical trip temperatures;
this path programs shutdown protection. A "will shut down when ... reaches"
message reports a configured future threshold, not current temperature or proof
that shutdown occurred. Need actual thermal/critical event or measured readings.
PHY attachment is progress beyond PCI recognition, not carrier/DHCP proof.
HDA registration does not establish HDMI audio output. Dim/red console cause
unestablished; do not use color to classify failure or diagnose framebuffer.
Next local-console check: press Enter/Ctrl+Alt+F2 with keyboard on hub; if login
appears collect previous/current journal, network status and actual temperatures
before changing protections or clock settings. Preserve phone recording ending.

## Shutdown configuration review and terminal-first correction (2026-11-06)

## Current correction: terminal diagnostic (2026-11-06)

This section supersedes earlier diagnostic state/approval statements. The first
debug boot apparently reached PHY attachment but still lost HDMI; its actual
flash command output was not supplied. No sustained console/server success.

Configuration review found our forced TMP451 extended-range initialization was
unsafe: lm90 changes encoding without translating every inherited alarm limit.
Actual register values/THERM wiring and causal shutdown remain unverified. All
new a04 payloads leave this optional chip disabled and remove the range flag.
Do not reuse the earlier normal/debug bundles for new tests. SoC thermal/fan/
watchdog protection remains; terminal also isolates GPIO KEY_POWER because
stock disables these keys during recovery and logind otherwise powers off.

New terminal candidate adds tty9 passwordless physical root shell, runtime
Jellyfin mask and early persistent journal flush/sync every second. No USB-root
rewrite. Ctrl+Alt+F9 requires working HDMI/HID; it is not hardware-validated.
Twenty-one tests pass; actual target-kernel/rootfs ARM64 VM validates debug shell,
logging readback, runtime mask and active thermal guard/SSH/networkd. VM cleanly
powered off. This does not validate Shield sensors, fan, display or power.

Bundle: build/hardware-sessions/shield-terminal-a04-924-20261106T225406Z.zip.
Terminal image SHA256 bcad9c82f4cb77c6462a3ce2ded7cdf641afb67ec473b7d81c026776198e2fdc.
This distinct candidate has not been approved for a hardware write or tested.
Existing stock recovery rollback approval persists. See SHUTDOWN_REVIEW.md and
TERMINAL_BOOT.md under debian/. No device commands were executed by the agent.

Commands/results: rebuilt system, diagnostic and terminal payloads with
`bash debian/build-boot.sh` respective profiles; terminal wrapper 12,609,536 bytes.
`bash debian/test.sh`: PASS, 21 tests in 9.315s, results-terminal.log. Validated
compiled DTB sensor disabled/no range flag, terminal GPIO keys disabled, retained
kernel/initramfs, exact decoded runtime logging service and command-line length.
QEMU ARM64 actual kernel/rootfs: PASS debug-shell active on /dev/tty9, persistent
journal marker read back, sync service active/no restarts, Jellyfin masked-runtime,
thermal guard active, SSH/networkd active, no failed units; clean VM poweroff.
Evidence: build/debian-smoke/VM-TERMINAL-CHECK.json and private terminal logs.
`python3 debian/prepare-hardware-session.py --terminal`: PASS, new checksummed
bundle, old unsafe boot candidates excluded. Existing rootfs/USB bytes unchanged.
Old pre-review boot outputs preserved under build/pre-sensor-review/.

Watchdog registers/timeout consistent between U-Boot and kernel, but inherited
running-state handoff is not proven: driver does not set WDOG_HW_RUNNING. Need
actual reset timing/owner. pwm-fan initializes highest inverted cooling state;
physical fan/thermal module binding remains unverified. No evidence establishes
that thermtrip fallback text, GPT warning, RAM banks or LED state caused shutdown.

## Second-pass reevaluation — 2026-11-07

See debian/BOOT_REEVALUATION.md. Prioritize read-only recovery of existing USB
journal plus /var/lib/systemd/pstore before another cold reset/flash. Upstream
had a black HDMI screen with a fully booted system and diagnosed it offline.
Shutdown remains unproven. New leads: HDA still active in the display domain,
PSCI deep idle and DFLL transitions unisolated, thermal guard active-with-no-
sensors blind spot. Stock a04 intended extended-range sensor configuration
weakens the prior reset-limit causal hypothesis; actual registers unknown.
Confirmed compiled SOR deletion, matching Realtek firmware and broad wired-name
match. No image/config/code/device changes; existing terminal ZIP unchanged.
Review recommends one-variable experiments only after preserving evidence.

## Ghostty browser console implementation and local verification (2026-11-07)

Added debian/web-console/, prepare-web-console.py (pinned npm0.4.0 SHA512),
stage-web-console.sh, manual installer, native APT layer exporter and guarded
archive merger. Rootfs builder now optionally includes python3-aiohttp, stages
local browser assets and enables shield-web-console. Node/desktop/GPU not needed.
Documented initial LAN access, separate web password policy and production opt-in.
No physical writes, Windows interop or recovery changes. Existing USB untouched.

Commands: python3 debian/prepare-web-console.py; PYTHONPATH=build/web-console/python
bash debian/test.sh: 28 PASS in 11.116s, shell syntax/ShellCheck pass.
Local HTTP/WS tests exposed a socket-close/PTY cleanup deadlock; corrected pump
cancellation and switched shell ownership/reaping to asyncio subprocesses.
ResourceWarning-strict backend rerun PASS. Browser test first lacked Chromium
libraries; unpacked Debian packages under build/ rather than install host-wide.
Playwright wait_for_function required eval forbidden by CSP; corrected test
assertions instead of weakening runtime CSP. Desktop/mobile browser PASS.

Started disposable QEMU actual-kernel VM, installed signed Debian Python/Aiohttp
packages via manual installer (initial shield web password), copied final sources
and restarted service. Native aiohttp3.11.16, service User=shield/active/NRestarts0.
VM browser receipt confirms Ghostty WASM rendering, actual shell output, five
info cards, mobile layout, reconnect/logout and real journal download, no JS errors.
VM evidence: build/web-console/{arm64-install.log,vm-final-check.txt,
vm-browser-check.json,vm-dashboard.png}. Sensors unavailable on virt as expected;
active guard is not sensor/fan proof. Free root 2.7GiB before further test logs.

Offline exporter base package manifest exactly matched original rootfs archive.
Layer SHA256 988e5e79ef0a72537f37605c1f6b2bace64af07cd3e7d2a7e0dfd6a8aa9eb01b.
Merged rootfs-web-console.tar:865617920bytes SHA256
678df14e85e876a0ce129ddae34843c9d8a488c13afb64a70c4f225460f9fa29.
Archive retains empty machine-id, no SSH host/login keys and root:root0600 web
hash config. Broad authorized_keys string check initially matched the manpage;
corrected to actual credential paths. Ordinary extraction could not create /dev
nodes; repeated under fakeroot. First PRoot import lacked libtalloc search path;
rerun with the existing local host-tool LD_LIBRARY_PATH. No result fabricated.
Original rootfs/USB artifacts unchanged; new archive is not directly flashable.

Final merged-archive validation PASS: actual ARM64 Python3.13/aiohttp3.11.16
imported backend and constructed app under QEMU-user/PRoot. Stage-web-console.sh
PASS on extracted copy (unit enable/User, WASM, hash0600); original archive
unchanged. Original artifact-report --verify PASS. VM enabled/health receipt and
clean poweroff requested; no hardware operations.

Final console package hash/content checks PASS. Local snapshot backups/20261107T073259Z-ghostty-web-console manifest verified. VM clean powerdown observed. See latest full-tests.log for final suite timing.

## Dependency/OS review in progress — 2026-11-07

Found original image only enabled trixie, missing security/updates suites.
Added signed deb822 trixie/trixie-updates/trixie-security for future builds;
validating full-upgrade in disposable ARM64 VM. Debian13 stable remains the OS.
Console now uses current aiohttp3.14.5 and nine hash-locked ARM64 CPython3.13
wheels bundled privately (no target pip), Ghostty0.4.0 remains latest. Lock and
read-only update/EOL checker added; exact-version proposed-lock workflow added.
Refactored shared credentials, cached/coalesced system info, batched systemctl,
PTY child setup after exec instead of preexec_fn, no WebSocket compression,
static revalidation and hidden-page polling pause. Tests initially29 PASS.

Kernel.org marks baseline7.2 EOL. Independently downloaded7.3.3 stable and
verified developer signature against GregKH fingerprint
647F28654894E3BD457199BE38DBBDC86092693E published on kernel.org. New candidate
is separate from baseline; seven patches need one context-only API adaptation
(vm_get_page_prot(vma->vm_flags) to vma_get_page_prot(vma)). Build in progress;
no candidate payload/modules installed, no device operations. See build/update-review/.

## Final review evidence — 2026-11-07

Supersedes earlier in-progress/stale-image notes. New reviewed image boots on
a fresh ARM64 VM with7.3.3 and both module sets present.30 full local tests and
9 native console tests pass; Chromium real Ghostty/mobile/PTY/reconnect/logout/
journal-download passes. Actual image has no baked SSH/machine identity, correct
root-only web hash and updated certificate store; Jellyfin HTTP200/12.4.0 plus
synthetic CPU encode pass. See build/update-review/VERIFICATION.json and logs.
Hardware behavior remains unverified. Current physical USB/device untouched.

Debian security/updates channels fixed;13 package updates applied, no pending
upgrades in VM. Private current aiohttp3.14.5+9 hash-locked wheels,5MiB after
stripping native debug symbols (7.73MiB saved), no target resolver. Strict file/
ABI checks, safe PTY helper, typed app state, poll coalescing, batched queries,
private atomic password writes and clean code-tree upgrade/rollback implemented.
Supported-kernel version pin is centralized in debian/config.sh. Baseline7.2 EOL
is explicitly rejected by the production version gate. New7.3.3 wrapped payload
is separate and within recovery size, but no physical write is authorized here.

Caveats retained: initial VM source extraction reused root-owned files and left
a stale copy; fresh extraction + manifest preflight caught/corrected it. Old VM
had one SEGV during stop before final exact-image checks; later repeated clean
restarts/poweroffs did not reproduce it. No definite causal claim. Layer exporter
initially lacked its /tmp baseline after reboot, now explicit error; original
manifest restored from verified base archive. Generated cert/loader caches and
obsolete files are included/removed deliberately; arbitrary package postinst
state is not claimed universally portable.

Commands: check-updates.py (read-only; baseline EOL), propose-console-update.py
(explicit versions reproduce active lock), prepare-web-console.py, native VM
review-update-vm.sh (QEMU compatible guard), strict package/deletion manifests,
apply-web-console-layer.py. Developer signature7.3.3 verifies against published
GregKH fingerprint647F28654894E3BD457199BE38DBBDC86092693E. Kernel candidate build
first failed nouveau patch context; reviewed rename only, zero fuzz thereafter.
Image/modules compile; check-kernel.sh supports explicit config path.

Built supported-terminal via separate source/build/output profile; binary checks
confirm new Image.gz in FIT, U-Boot bytes, stock9.2.4 header/page/patch level,
a04 isolation and partition limit. New boot SHA256
2119cb5c0149bb2e096ad7d4931b62ab3923ad517a5f55bd5907ebcc3fc04974.
make-rootfs-image.sh rootfs-reviewed: e2fsck five passes clean,21198files and
260730/1048576blocks. make-usb-image.sh rootfs-reviewed usb-disk-reviewed:
GPT/label/full partition SHA pass; xz integrity checked. Original artifacts
remain unchanged. New exact-image smoke uses its own disk/overlay/host identities;
QEMU7.3.3 boot, API/browser/native/CPU encode checks pass. No GPIO/I2C/MMIO or
device writes. No new Nvidia developer downloads needed.

Final artifact evidence:30 tests in15.821s (latest suite log),9 exact-image native
ARM64 tests in36.160s, browser/HTTP/software encode pass. All68 requested built-ins
retained in7.3.3; terminal command line fits2048 including U-Boot tag. Exact-image
VM powered off cleanly. Compressed image CRC/integrity and portable sidecar pass;
original artifact-report --verify passes. Release manifest/ZIP CRC verified.
Current package: <repo>/build/releases/shield-reviewed-20261107T123224Z.zip

Important observed/corrected review failures: non-root re-extraction into root-
owned /tmp tree left stale code; switched to fresh stage and exact installed-file
manifest. Exporter lost /tmp baseline on VM reboot, restored original verified
manifest and improved diagnostic; SSH pipelines now propagate errors. Strict
identity filter correctly rejected log data but initially also rejected empty
package-owned /var/log/apt directory; now permits directories only, never logs.
Generated certificate/loader state added; revoked/removed certificate paths
confirmed absent and aggregate hash equals actual fresh VM. A failed SSH fd3
transfer was retried via stdout; final layer archive/metadata hashes verify.
No device writes or hardware conclusion from these host corrections.

## Samba, protected media storage and previous-boot evidence — 2026-11-07

User requested Samba transfers, bounded persistent logs, physical drive reporting
and no writable root-disk fallback when the SSD is absent. Implemented separate
Debian-only Samba staging/live add-on, UUID registration, shared media group,
first-boot SID/passdb creation, protected underlying mount directory, systemd
mount binding, pre-start/per-share validation, and dashboard drive details.
SMB2/3 on TCP445 only; NetBIOS/printer/AD services disabled. Initial bring-up
credentials shield/shield; no baked SSH keys or Samba runtime identity. UUID
registration does not format/repartition. See debian/SAMBA.md.

Journald: persistent128MiB, runtime32MiB, individual16MiB, retention14days,
keep-free512MiB, sync5s; diagnostic1s flush remains. Authenticated dashboard
downloads current/previous boot, last1500entries; full journal via CLI. Actual
previous-boot marker survived a clean QEMU poweroff/reboot and Chromium download.
Missing registered virtual drive timed out in10s while SSH/web/Jellyfin booted;
Samba inactive, root underlay mode0. Abrupt-end cause remains unproven; physical
UART access/voltage is unverified and ordinary PC USB is not serial.

Installed signed Debian Samba4.22.11+dfsg-0+deb13u1 without recommends in disposable
ARM64 VM. Authenticated1MiB Unicode-named transfer roundtrips with equalSHA256;
bad password refused, Jellyfin reads samehash and uploaded files660 shield:media.
Stopping srv-media.mount stops Samba; absent/unregistered media rejects writes.
Fresh first image generates a distinct SID and deletes password seed,2.8GiBfree.
No test drive UUID/media/SID/logs are exported; /etc/passwd/shadow unchanged.

Review corrections: chmod000 preserves directory SGID, changed to00000. Early
SMB test ran before smbd readiness, corrected orchestration. Wrong-password
client raises LogonFailure as well as SMBAuthenticationError; test handles both.
Read-only helper is0644, run via python3. Chromium uses existing private browser
path/libraries. Minimal target has no curl; HTTP test belongs on the host.
Explicit lsblk --tree is required when selecting PATH without NAME; otherwise
partition ancestry disappears. Found before release, fixed source and added
regression plus a partitioned virtual disk test. Initial samba images are
intermediate; final corrected outputs use rootfs-samba-final/usb-disk-samba-final.
Physical USB/Shield unchanged; preserve their existing failure logs before writes.

Final corrected image verification:39local tests PASS (36.723s),18native ARM64
media/console tests PASS (27.422s), all210deployed console files hash-match.
GPT-partitioned virtual media /dev/vdb1 correctly resolves physical /dev/vdb;
Chromium API and rendered panel both verified. FinalSMB1MiB upload/download and
Jellyfin read SHA256 b4d63ddbadd6c8ad168730345aa778a2338c27f4a44c39a24f09c2f87ef1780f;
wrong password refused. Unmount closes share; no fallback library exists onroot.
Jellyfin first startup initially returned503/reset during database/FFmpeg setup,
then completed normally after ~3min emulated startup, no restart, HTTP200/12.4.0.
MPP/dummy-virt allocator warnings remain VM platform noise, not acceleration proof.

Final reboot without virtual media PASS:10smount timeout, Samba unavailable,
root underlay mode0/no library, access services active, unchanged runtime SID.
Persistent final marker survives and authenticated Chromium previous-boot
log download contains it. Journals16MiB observed under128MiBlimit. CLI/hostSMB
negative-write checks PASS. VM powered off cleanly after testing. Exact hashes
and test scope recorded in build/samba-test/VERIFICATION.json; final release
uses the existing supported-terminal boot payload without a new kernel change.
No physical device or USB write. Separate hardware approval/validation still
required; preserve current physical USB failure evidence before any overwrite.

Final package: build/releases/shield-samba-20261107T162833Z.zip. ZIP/manifest checks pass. Compressed disk SHA256 e8e14cf455d360f88d0e346f27875171de68b8956e1945b80bea9d091e02dcac. Source/release/receipts snapshot: backups/20261107T162920Z-samba-storage-logs (same-volume only).

## Windows-exported physical USB logs reviewed — 2026-11-07

User supplied Downloads/logs export, inspected read-only through /mnt/c. Exactly
four regular files: README1041bytes (generic systemd journal explanation), and
zero-byte wtmp/btmp/lastlog. Exported journal, log/journal, pstore, apt, jellyfin,
private and runit/ssh directories contain no files. No diagnostic boot/shutdown/
network/USB evidence can be recovered from this export; it does not establish
poweroff, failure cause, completeness of extraction or which image last booted.
Private inventory/hashes: device-info/exported-logs-review/inventory.json.
User now intends to write the prepared new image to USB; agent has not written
any physical disk. Point to corrected samba-final image in verified release,
never the recovery/boot image or the intermediate samba image.

## Latest physical boot after USB rewrite — 2026-11-07

User reports new image written/deployed; same symptom, HDMI loses signal after
boot. Exact writer verification and recovery payload currently installed are
not supplied. Updating the USB filesystem does NOT replace the recovery-slot
kernel/DTB/boot arguments. Do not assume supported-terminal7.3.3 is running.
Need distinguish USB-only rewrite from separate recovery write before any new
kernel/DTB comparison. No stable network/terminal or physical shutdown evidence
reported for this attempt. Check current DHCP/IP/web8080/SSH while leaving root
attached; collect this new boot's persistent logs after safe stop if inaccessible.
No new flash or physical disk write executed by agent.

## Supported-terminal recovery write approved — 2026-11-07

User confirmed USB-only rewrite (no new recovery flash), then explicitly approved
boot-supported-terminal.img to recovery ONLY. Authorization now covers this
specific new candidate; do not ask to reapprove it. Native Windows execution
remains with user; agent remains Linux-host only. Rechecked release image:
12732416bytes, SHA2562119cb5c0149bb2e096ad7d4931b62ab3923ad517a5f55bd5907ebcc3fc04974,
manifest match; stock9.2.4 rollback20575528bytes/SHAebe2fc16c2b82114712f18bd78781b63c8d4b9a52de2294239b08a817098341d
also matches. Windows local verification then unlocked/serial confirmation,
recovery-only flash and Boot recovery kernel directly; require transfer/write
OKAY. Hub root+keyboard, tty9debugshell, web8080, logs; Jellyfin intentionally
runtime-paused. Actual flashing/boot outcome pending user output. No unlock,
Android boot/DTB/firmware/tables/userdata writes, fastboot boot or relock.

## Supported-terminal recovery write confirmed — 2026-11-07

User's native Windows release verifier checked all17bundle entries successfully.
Initial Bundle variable had embedded newline and failed local path parsing only;
corrected one-line single-quoted assignment then verification PASS. User reports
getvar unlocked Yes (0.034s), followed by approved boot-supported-terminal.img
recovery-only write: Sending12434KB OKAY0.369s, Writing OKAY0.573s, total1.076s.
Recovery now holds supported-terminal7.3.3 candidate; Android boot/DTB/firmware
not targeted. Earlier USB-only test did not exercise this kernel. Physical boot,
HDMI retention, terminal/network and log persistence remain pending. Next select
Boot recovery kernel directly, keep external root and keyboard on hub, trytty9.
No further flash needed to initiate this test; stock recovery rollback approval
persists. Jellyfin runtime pause is intentional for this diagnostic.

## Supported-terminal first hardware attempt: runtime evidence and return — 2026-11-07

User observed repeated 'Received client request to sync journal', consistent
with diagnostic1sflush reaching running journald. No tty9 action: user clarified
no USB hub currently available, superseding earlier 'have a hub' assumption.
Root USB must remain connected while Linux mounted; prefer web/SSH or offline
log export. User transcribed tegra-pmc sync_state pending and regulator Not
disabling unused regulators; isolated lines do not establish fault or cause.
Latest message 'rebooting into the bootloader menu' is ambiguous: automatic
return vs deliberate user reboot is unconfirmed. Ask timing and whether reset
was automatic; do not claim watchdog/thermal shutdown. If confirmed at Fastboot,
Linux root is no longer mounted by Linux and new journal/pstore export can be
collected without another Linux boot. Preserve distinct export for this attempt;
avoid power cycling/reflashing/repairing before evidence. No new device command.

## Explicit VFS root-mount panic reported — 2026-11-07

User reports 'Kernel panic - not syncing: VFS: Unable to mount root fs on
unknown-block ...'; numeric major/minor and preceding disk enumeration not yet
provided. This establishes root mount failure for the panic attempt, not thermal
shutdown. That boot could not reach Debian systemd/journald; earlier sync-message
observations must not be conflated without attempt/timestamp evidence. Locally
checked candidate.config: TegraXHCI/XUSBPHY, USBstorage,SCSI,SD,EFIpartition,ext4
allbuilt-in (UASdisabled; no blanket missing-module conclusion). Source terminal
bootargs root=PARTLABEL=darcy-root rootwait=90 rw panic=10. NeedUSB connectedport/
insertiontiming, actualunknown-blocknumbers, precedingUSB/sda/partition/errors.
No-init firmware-only initramfs cannot offer rescue shell before root. Persistent
USB journal cannot record this pre-root panic. No further flash or storage repair.

## User distinguishes post-poweroff attempt — 2026-11-07

User clarifies root-mount panic occurred after switching Shield off; current
attempt clearly does not reach systemd. Earlier observed journal-sync output
belongs to a separate earlier attempt and remains evidence of userspace then.
Do not retroactively dismiss that progress. Cold/warm USB/controller state,
port/insertion timing, drive detection/partition identity and filesystem state
remain alternatives. Poweroff method/clean shutdown unknown; corruption is a
possibility, not established. Ask exactunknown-blockmajor/minor and preceding
USB/partition/ext4messages; avoid another filesystem rewrite/fsckrepair/flash.
Since currently at bootloader/pre-rootfailure, can inspect USB read-only in
Windows to confirm partitionvisible and /sbin/init or /usr/lib/systemd/systemd
present, then export earlierattemptjournals without anotherLinuxboot.

## Detailed7.3.3hardware root-failure capture — 2026-11-08

User capture identifies modelP2894-0050-a04 and kernel7.3.3-shield-candidate.
At~3.9s SuperSpeedUSB detected as31GBsda, but partition scan prints sda: with
no partitions and finaldisklist lacks sda1. PARTLABELdarcy-rootwait expires~92s;
unknown-block(0,0)panic then10sreboot. This is unresolved rootdevice because no
partition is discovered, not an ext4 mount error or evidence of I2C/PMC cause.
Compiled kernel has EFI/MSDOSpartition support and ext4/USBstorage built-in.

Read-only sourceimage GPT validation PASS: MBR55aa, primaryheaderCRC,
partitionarrayCRC, backupheaderCRC, soleGPTdarcy-root start2048/end8390655,
ext4superblockmagicatpartitionoffset. This verifies host artifact only; actual
USB sectors/write tool/selectedfilename/readback remain unverified. Need exact
writer/inputbasename and read-only Windows partition visibility/disk image export.
Do not repair/reformat physicaldrive before preserving evidence. A partitionless
rootfs.img mistakenly written aswhole-disk is a candidate, not established.

Independently parsed released Android bootimg: ramdisk12544508bytes CRC32b067ad14,
exactly matching newpostresetcapture. Earlier25165824bytes/6b05be7e was random
probe, soCRCchangeexpected and not payloadcorruption. Devicecapture reports
runtimeplacement0x84100000; rawheaderaddressnotusedtoassertcbootplacement.
No new flash/physical disk write or boot hypothesis patch introduced.

## USB GPT inspection prepared after Etcher identification — 2026-11-08

User identifies balenaEtcher. Windows Get-Disk sees31,037,849,600byte USB GPT,
Get-Partition findsnone, consistentwithhardware no sda1. Actualselectedfilename
andEtcherverificationresultstillpending. Added debian/windows/Inspect-UsbImage.ps1:
USB/non-system/non-boot/512sector guards; opensphysicaldrive FileAccess.Read only,
comparesfirst64KiB withuncompressedGPTimage, exportsfirst64KiB+imagebackupheader+
physical-lastsector+JSON toWindowsDownloads. Doesnotformat/offline/initialize/
repair/writeUSB. Physical512bytebuffer avoidsoversizedbufferreadatdiskend.
Host sourceGPTsignature/headeroffset/hashcalculationchecked; scriptnotexecuted
onWindows(noPowerShellavailablehere). UserwillrunAdministratorPowerShell.
Evidenceprefixonlynotfullimageverification. No new flash or formatting approved
or performed byagent. PhysicaldisknumberiscurrentinventoryonlyandUSBguardretained.

## ActualUSBrawGPTanalysis — 2026-11-08

Read user-exported usb-inspection-20261108T161847613 files via /mnt/c read-only.
USBprimaryGPT headerCRCvalid, entries128x128 atLBA2 entirelyzero, arrayCRC
ab54d286 matcheszeroarray. Headerbackup60620799,lastusable60620766,firstusable34.
PhysicalendGPT valid anddescribesemptyarray. Originalsource differsonlysectors
0,1,2 in first64KiB: sourcefirstentrydarcy-root2048..8390655,CR C98660dc1.
USBstillhasoriginalimagebackupheaderatLBA8421375 withvalidCRC/sourcearrayCRC
98660dc1. Thus validemptyfull-deviceGPT replacedoriginalprimarymetadata, consistent
withpost-imageinitialization; actor/timingunknown,notprovenEtcherfailureorbadUSB.
Originalbackupentries/ext4payloadnotyetchecked. Extendedread-onlyWindowsinspector
exportsoriginalbackupentries16KiB and rootprefix64KiB atsourcepartitionoffset,
reportsbackupentriesmatch/ext4magic. No physicalwrites authorized/performed.
Private fullanalysis: device-info/usb-inspection/gpt-analysis.json.

## USB partition restored after user rewrite — 2026-11-08

Following user'sexplicitrequesttofixandrewriteguidance, userreportsWindows
Update-HostStorageCache/Get-Partition Disk3 nowfindsonepartition: offset1048576,
size4294967296, GPTtypeb921b045-1df0-41c3-af44-4c6f280d3fae. Exactlymatches
releasedwhole-diskrootlayout. PriorvalidemptyGPTblockerresolvedatWindowslayout
level; Etchervalidationresultnotexplicitlyprovided. No agentphysicaldiskwrite.
Recoveryalreadycontainsapprovedsupported-terminal7.3.3; noadditionalflashneeded.
NextbootwithrootUSBnearHDMI(withouthubswapkeyboardimmediatelyafterrecoverychoice),
lookforsda1/darcy-rootmount/systemd. Preservefreshlogsiflaterfailure; do notinfer
allhardwarefaultsresolvedfromcorrectpartitionlayout.

## Partition persists after reported Shield attempt — 2026-11-08

UserWindowsGetPartitionstillshows1MiBoffset4GiBrootGUID. NoevidencethatShield
erasedpartitiontable. Currentfreshkernelpartitionlinevsreplayedbootloaderlog
stillunverified. Reviewed7.3.3block/partitions/efi.c find_valid_gpt: validprimary
ispreferred; backupreadfromprimaryalternateLBA. MerelyhavingstaleemptyGPTat
physicaldiskenddoesnotexplainsda1missingwhenprimaryvalid. Do notpromotebackup
relocationasfixwithoutreadback. NextcurrentextendedInspectUsbImage rawevidence:
first64kcomparison,originalbackupentries,ext4magic. Windowscorrectpartition
layoutaloneisnotfullfilesystem/label/media-readvalidation. Noadditionalflash.

## Follow-up GPT relocation evidence and another failure — 2026-11-08

Latest163000499rawexport differsfromsourceonlysector1(first64KiB). HeaderCRCvalid,
sameimageGUID, backuprelocatedto60620799,lastusable60620766 ANDprimaryentryarray
pointerchangedfromLBA2 toLBA2016. OriginalarrayatLBA2stillmatchesCRC98660dc1;
originalimagebackupentriesmatch, ext4superblockmagic/labeldarcy-rootpresent,state1.
LBA2016outside64KiBprefix, soinitiallocalparserCRCfalse/partitions[]wasinvalid
analysisofmissingbytes, NOT evidenceofbadarray; correctedprivateJSONtounknown.
UserreportsanotherfreshUSBbootattemptsameerrors. NeedactualLBA2016arrayand
physicalendbackuparraychecks beforeGPTfixorhardwareclaim. Inspector nowexports
current-primary-entries and physical-backup-entries usingactualheaderpointers,
comparessourceentrybytes. Sourceunchanged; no physicalwrites/newflash.

## Root-mount blocker identified from raw GPT arrays — 2026-11-08

Latest163140214capture: primaryheaderCRCvalid, pointerLBA2016, expectedarrayCRC
98660dc1; actual16KiBat2016 allzero, CRCab54d286 => primaryGPTINVALID. Physical
backupheader/arrayCRCvalid and containscorrectdarcy-root2048..8390655; original
imagebackupalsoCRCvalid/sameentries. OriginalLBA2entriesintact. Windowspartition
visibilityconsistentwithbackupuse/caching, notproofofvalidprimary. Kernel7.3.3
find_valid_gpt normalpathonlytriesbackupifprimaryvalid; force_gpt wouldalterthat,
but no kernelworkaroundimplemented. This concreteGPTfault explainsLinuxnosda1,
rootwait90/VFS(0,0), and differsfromearlierpostsystemdHDMIfailure. Causeofpointer
rewriteunidentified; donotblameShield/Etcher/Windowsasestablishedactor.

Prepared build/usb-gpt-repair/primary-header.bin +repair.json, single512bytesector
atbyteoffset512: pointer2016->2 andheaderCRCupdate, retaininggeometry/GUID/root/
backup. UsesalreadycorrectexistingLBA2array; nofilesystems/partitionsresize/delete.
No physicalwriteperformed. NeedexplicitapprovalforspecifictargetedUSBheader
writebeforegivingexecutablerepair; priorapprovalwasrewritewithEtcher,notblanket
rawphysicalsectorrepair. User'sphotosconfirmfresh7.3.3/a04USBsda no sda1,~92.187s
panicand10sreboot; postreset60sFastbootcountdownisdistinct. CRCb067ad14expected.

## Specific USB header repair approved/prepared — 2026-11-08

Userexplicitlyapprovessingle512byteprimaryGPTheaderrepairtothe31GBUSB(current
Disk3). AddedRepair-UsbGptHeader.ps1(defaultdryrun; -Applyrequired), guardsUSB/
nonboot/nonsystem/size/sector/writableonline/currentheaderSHA/LBA2entriesSHA/
patchSHA; savesoriginalheadertohost,rechecksheader,writesoffset512length512only,
flushes/readbackverifies. Noformat/offline/fsck/partitionresize/recoveryflash.
Regular-filecapture simulationPASS primaryheaderCRC/entriesCRC/physicalbackup
consistency; onlypointerandCRCbytesdiffer. Proofbuild/usb-gpt-repair/validation.json.
PowerShellnotavailablelocally; actualWindowsdryrun/writependinguseroutput.
Userapprovalpersiststhroughthisrepair; nofurtherapprovalquestionneeded.

## User Windows USB GPT repair succeeded — 2026-11-08

UserreportsdryrunPASSthenapproved-ApplyDisk3(size31037849600)PASS: exactly512bytes
atbyteoffset512writtenandreadbackverified. Originalheadersaved
build/usb-gpt-repair/before-repair-20261108T163557093.bin. Primarynowpointsintact
LBA2entries. ThisisuserexecutedexternalUSBwrite, notagentexecutedShieldwrite.
Need safeeject/reconnect+extendedread-onlyinspection toconfirmpersistency before
anotherboot. Do notexpectfirst64kfullsourcehashmatchbecausevalidgeometry/backup
relocationretained; requirecurrent_primary_entries_lba2, entriesmatchtrue,
ext4magictrue andCRCvalidation. Noadditionalflashorformatneeded.

## Repaired USB GPT survives reconnect — 2026-11-08

User163722644inspection: primaryentriesLBA2, entriesmatchimageTRUE, original
backupentriesmatchTRUE, ext4magicTRUE. Independentlyparsednewrawcapture:
primaryheaderCRC PASS, pointedarrayCRC PASS, darcy-root2048..8390655correct.
Repairpersistedafterreconnectionperrequestedflow. First64KiBhashdiffexpected
becausefull-deviceGPTgeometrywasretained. No additionalformat/flashneeded;
nextcontrolledShieldbootlooks forfreshsda:sda1, ext4rootmount, systemd. Earlier
postsystemdHDMIfailurestillunresolved; do notclaimcompletehardwarefix.

## First confirmed live7.3.3Debian access on Shield — 2026-11-08

AfterapprovedUSBGPTheaderrepair userreportswebconsoleloginandterminalworking.
Liveuname7.3.3-shield-candidate; findmnt / shows/dev/sda1ext4rw,noatime. Confirms
hardwarekernel/rootmount/userspace andweb/networkaccess, resolvingcurrentVFS
blocker. IPbriefshowsenp1s0UP withIPv4+IPv6, wlan0DOWN. Actualaddressesremain
private(no trackedIP/MAC). Onefailedunitsystemd-networkd-wait-online; noother
failedunitsreported. Wait-onlinecausependingservicejournal/networkctlstatus,
notprovenWiFiwait. Continuousjournalsyncmessagesexpecteddiagnostic1sservice.
Normalpersistentjournalingretainedifmanualstopafterlogpreservation. Jellyfin
intentionallymaskedthisboot; noJellyfin/GPU/stabilitysoakclaimfromwebsuccess.
Needactualthermalzones/fan/guard/WDT, preservecurrentbootlogbeforechanges.

## Live network/thermal facts — 2026-11-08

Usernetworkctl: enp1s0routable/configured,wlan0no-carrier/configuring; wait-online
journalreportsconnectivitytimeout. ProfilesbothdefaultrequiredDHCP; disconnected
WiFiisstrongsupportedcause, notEthernetfailure. No configurationchanged yet,
userprioritizescurrentbootlogdownloadthenstopdiagnosticshield-log-syncservice.
Thermalguardactive; livezonescpu43500,gpu43500,pllx41000,mem42000mC. Actualreadable
zonesconfirmed(41..43.5C); notfan/longterm/watchdogproof. Userpastedprosesentence
'Also...' intoshell, command-not-foundharmlessforprovidedcommands. Fullbootlog
location/downloadandlog-syncstopnotyetconfirmed. Keepchangesdeferreduntilcapture.

## Actual hardware boot-log export reviewed — 2026-11-08

ReadWindowsDownloads/shield-boot(1).log(26433bytes,302lines)read-only; privatecopy/
SHAreceiptdevice-info/live-shield-20261108. Exportstartsaround32s andends391s;
250linesareexpecteddiagnosticjournalsyncrequests. Earlykernel/rootenumeration
notincluded, so donotclaimfullbootstorage/watchdogreview. At131.04s multi-user
reached; startup4.458skernel+126.584suserspace=131.042s, delayedbywait-online
connectivitytimeout. Earlierlivenetworkctl showsWiFiconfiguring/Ethernetroutable.
Sambaskippedbecause/srv/medianotmountpoint: intendedfailclosedunregisteredmedia.
NTPfirstservertimeoutfollowedbysuccessfulsync. RepeatediwdinvalidHEcapabilities
warningsfornearbyAPidentifiers; addressesprivate, WiFiassociationuntested.
No panic/thermalshutdown/USBdisconnect/I/Oerrorinprovidedexcerpt; absenceisnot
fullbootproof. Diagnosticshield-log-syncstopSUCCESS390.849s, useractionconfirmed;
normalpersistentjournalnotdisabled. Needfullkerneljournal/guard/fan/watchdog and
longersoak; noadditionalshutdownhypothesisorconfigchangefromthisreview.

## Direct live diagnosis and reliability fixes — 2026-11-08

UserexplicitlyauthorizedfixesandcomprehensiveinspectionofrunningShield, then
askedintermittentthermalmonitoringuntilreturn. ConnectednativeLinuxSSH(using
bringupaccount,privateknown_hosts), noWindowsinterop. Preservedcomplete774line
kernelringfrom0s,fullavailablejournal, actualFDT/kernelconfig,thermal/cooling/
watchdog/network/PCIe/USB/CPU/package/ext4metadata. Collectorread-only, noMMIO,
I2C,watchdogdeviceopens,internalblockreads,clockchangesorstresstests. Private
snapshotdevice-info/live-shield-20261108/diagnostic-snapshot.json (~1.2MiB),
blobs extractedrunning.dtb/config andembeddedcbootDTB/EMCtable; identifiersnottracked.

PASSactualkernelconfigbyteequalstobuild; fullFDTcomparison18expectedruntime/
bootloaderpropertydifferences, fanmatches. sda1found3.788s,ext4mounted3.992s,
PID1Tegrawatchdogtakeover6.14s/60stimeout, Ethernet1Gbpsfullat15.2s. PID1holds
/dev/watchdog0; watchdogsysfsunavailablebecauseCONFIG_WATCHDOG_SYSFSdisabled.
Noactivewatchdogresettest. NICerrors/PCIeAERcounterszero,capturedext4errorszero,
dpkg--audit/--verifyclean. LiveGPTstillvalidpointer2arrayCRCvalid. Ramoops
registered2MiB; bothcurrent/archivedpstoreempty. cpu-sleep/WFIusageandDFLL/
schedutil2014.5MHzcapobservedactive; nofrequency/idle/powerchangesmade.

Coolingread-only:SoCzones~40..47C,fan2250..2290RPMatPWM190; inverseduty255=off.
Observednaturalrestart0->117->1436->2050->2199->2228RPM in5seconds,interrupts
increasing,CPU46->43C. Someonce-per-minutezerosatPWM190werealiasedstartup
samples; no permanentstallestablished. Usercannothear/feelairflow. NoforcedPWM
orheatworkload. Thermalguardremainsactive. ZeroR P Mat255normaloff, notmaxduty.

Appliedauthorizedrootfs-onlylivefixes(no Shield recovery/firmwarewrites):
- wait-online drop-in --any --timeout=30; unitrestartSUCCESSwithWiFistill
  no-carrier/configuring, Ethernetroutable; no networking restart. Zerofailedunits.
- shield-capture-boot oneshotenabled:current/previous2MiBkernelringcaptures
  andbootIDsroot:systemd-journal0750/0640,atomiclogreplacement,oneshotsync.
  Verifiedsavedlogbegins0s. Newauthenticatedfixed-pathEarlykernellogdownload
  worksinrealShieldChromiumdesktop/mobile/actualPTY/logout. Dependenciesunchanged;
  updateusedvalidatedlockedprivatewheelsandSHIELD_CONSOLE_SKIP_APT=yes,kept
  priorcodetree. Credentialsunchanged. Briefwebrestartonly,SSHcontinuous.
- journaldMaxRetentionSec=0 while128MiB/16MiBfiles/512MiBkeep-free/5ssyncstay.
  RTC0bootednear1970,PID1advancedAprilbuilddate,NTPjumpedNovember;RTC1reads2000.
  Time-based14dayvacuumislikelycauseofmissingearlyjournal,butnotcontrolled-
  reproduced. NoRTC/systemclockwritesmade. Journaldrestartedonceafterevidence
  preserved; allaccess/guardserviceshealthy. OfficialDebianjournaldmandescribes
  agevacuumandstatesizecaps; noageboundneededfordiskbounding.

Failures/corrections:systemd-analyzeverifyfirstfailedonlymissingmanpage, reran
--man=noandunitsvalid. Nonrootlsprivatekernelcapturefailedpermission; reran
sudoandverifiedcorrectroot/groupmodes. Firstbrowsercheckoverlappedwebrestart
andlostsession; reranafteractive/readinessandPASS. Noignoredhardwarefailure.

Source/futurebuildfixes: overlayunits/logging/captureandconsoleAPIupdated;
layerexportincludesstaticfixfilesbutrejectsruntimekernelcaptures. Thermalguard
nowwarnsonmissing/invalidsensorswithoutfalsecoldcoverage, unchanged86/92C
thresholds; thisguardchangeisSOURCE/fixture-testedONLY,notdeployedontoliveguard.
Supportedrootfs/stage-modules/VMinputselectmatchingcandidatebuildandseparate
cache; actualcandidate1141filesstagedandfanmodulehashmatchesfactoryimage.
Comparison7.2rootfsbuildsnowrequireexplicitoptin. NativeVMflowhadstaleoutput
symlinkandkey-onlyassumptions; correctedsource, completecoldbootstrapnotrerun.
CanonicalimageGPTfirstusable34withrootstill2048verifiedinregular-fileexperiment;
fullWindowsroundtripandnewimagebootpending. Originalreleasedartifactsunchanged.

Furtherfinding:WiFimatchesgenericNVRAMMACplaceholder,radio/FW/scanningpresent,
associationuntested. IwdnetworkrandomizationusesSSID+permanentMACsowouldnotfix
sharedidentityonidenticaltemplates. Needper-deviceuniqueLAA/factoryMACsolution
beforeWiFiisreliablefallback; noMAC/radiosettingschangedwhileuseraway.
Bluetoothfirmwaremissingnoncriticaltoheadlessserver. DisplayrelatedI2Cdefer/
PMCexternalthermtripnodewarningremain; SoCcriticaltripsprogrammedandreadingsgood.

MonitoringactivehostPID458931/execution_session20102,read-onlySSHsample60s,
JSONLdevice-info/live-shield-20261108/thermal-monitor.jsonl. Userhasnotreturned.
Controlrecordbuild/live-fixes/monitor-control.json; verifyexactPIDcommandbefore
SIGINTonreturn. Initial33samplesvalid,40..47C,bootIDunchanged,noalerts. Never
reboot/heatloadShieldwhilemonitoringrequestactive. Continueuntiluserreturns.

## Final source validation, read-back backups and monitoring — 2026-11-08

47localtestsPASS(15.112s): canonicalGPTregular-filebuild, supportedrootfsprofile,
stalemodulecache-rejection,snapshotrotation/2MiBbounds,kerneldownloadauth/path
checks, missingsensorwarningsandunchangedcap/rebootthresholdsdryrunfake-sysfs,
pluspriorregressions. Actualhardwarebrowserearlydownload/PTY/mobile/logoutPASS;
receiptcorrectlylabelledphysicalShield(afterfixingoldharnessVMlabelmetadata).
No freshcoldbootstrap/newimage/Windowsroundtripclaimed. Sourceonlyrouteswired
metric100/WiFi600; nodisruptionofrunninginterfaces. Supportedbuildnowselects
candidatebuilder; fromscratchconfigmergeshardwarefragment; WATCHDOG_SYSFS=y
addedfornextkernel,isolatedolddefconfigacceptancePASS. Existingkernel/config/
modulepaironShieldunchanged. Stagingnowhash-bindsconfig+Image.gz+release and
refusescacheoverwrite; oldcachepreservedbefore-restage,newreceiptvalidated.

CriticalWindowsinspectorimprovementaddsactualprimaryheaderCRC/arrayCRC rather
thanrequiringseveralmanualrounds; thisnewPowerShellCRC-reportingversionnotrun
onWindowsyet. No rawrepair/writestriggeredbyinspection. CanonicalGPTfirstusable
34isfutureimagecompatibilitychange,testedhostonly; currentrepairedUSBunchanged.

Actualauthorizedread-backbackups: DTB4MiB/LNX26738688bytes/SOS26738688bytes.
SysfsallowlistonlyDTB,LNX,SOS; neveruserdata/EKS/keypartitions. Hoststreameddd
withoutof/devicewrites. LNXprefixmatchesofficialstock9.2.4boot11044132bytes;
DTBvalidembeddedblobexactmatchesofficiala04(12-DTB.bin); SOSprefixmatches
currentLinuxsupported-terminal12732416bytes. Manifests/SHAunderprivate
android-partition-backups/. Noadditionalflashapprovedfromtheseproofs.

Thermalmonitoringremainsactiveperuseruntilreturn: hostPID458931,session20102,
60sSSHread-onlytelemetry. Initial53samplesvalid,sameboot,noalerts,40..48.5C,
~79minuptime. Userhasnotreturned; do notstop/rebootorstressShield. Natural37
sample/3min/5sfanobservationcapturedCPU41.5..45C,fan0..2287RPM,state190/255.
Allnewrawdata/privateidentifiersexcludedfromGit. Sourceandprivatediagnostic
snapshotpreparednext; oldrelease/USBphysicalstateunchangedexceptauthorized
liveOSconfig/applicationupdatesanduser-approvedearlierGPTheaderrepair.

## Journald write amplification diagnosed and reduced — 2026-11-08

Read-only60.43sidleobservation:rootwrites24724KiB,journald23068672writebytes,
only~18journalrecords/2min. smaps:journalfilesFilePmdMapped2048KiB,THPeligible1,
globalTHPalways;2MiBdirtymappings. Suspectedfile-THPwriteamplification.
Compiled67KiBARM64C execwrapper PR_SET_THP_DISABLE thenexecv(realdaemon),
fail-openifoptionalprctlunsupported. Host/nativetestTHPflag0; runtimejournald
onlyoverridewithauto-rollback,rotatejournalnewactivemappings. No syncinterval
relaxation/globalTHP/hardwarechange. After60.43sroot432KiB,journald131072bytes,
FilePmdMapped0; independentrepeat60.44sroot440KiB. SavedTHP-WRITE-RESULT.json.
~57foldblockwriteimprovementinthesetwoidlewindows; workloadnotuniversalbenchmark.
Persisted/etcunitdropin,removed/runtrialoverridewithoutfurtherrestart; PIDsame,
allcore/access/guardunitsactive,zerofailedunits. Globalsysfsstillalways,5ssync
and128MiBcapunchanged. Existingjournalsretainedthroughrotation/cap.

Sourcehelperprep/checksums/ARM64ELFvalidationintegratedcoldrootfs,VMinputand
legacyremixoverlayconsumer; nologicalextradaemonorPythondependencyforjournald.
TestsverifyPID/env/inheritedactivationFD/exitstatuspreservation,andLD_PRELOAD
forcedprctlfailurestillrunningrealprogram.49localtestsPASS(15.402s)beforefinal
integrationrerun. Newsourcehelper/post-liveevidencenotin17:00snapshot, supplemental
snapshotneeded. No newkernelcompiled, no Shieldrecovery/diskwrite; current
rootOSconfigupdateswereuserauthorized. Monitoringstillactiveuntilreturn.


## GPU preparation and resource audit — 2026-11-08

Read-only actual Shield preflight: GPU disabled in DTB, Nouveau kernel-blacklisted,
no render node, all 15 required GM20B firmware files absent. Existing matching
7.3.3 source already contains upstream-project fuse-clock/cache fixes.
Authenticated Debian InRelease, ARM64 package index and firmware package hashes;
staged firmware-nvidia-graphics 20250410-2 on HOST only. Exported GM20B-only
firmware/license addon (121117 bytes); no device installation.

Added shared-purpose GPU preparation/preflight scripts, isolated Meson build
recipe, ARM64 sysroot preparation and a headless known-answer pixel harness.
All seven Mesa patches applied. Native x86_64 and AArch64 cross builds PASS.
Native softpipe, ARM64 softpipe under QEMU and packaged ARM64 softpipe PASS.
These prove software build/harness functionality, NOT GPU execution. Optional
private /opt/shield-gpu-test addon is 6.5 MiB, no global library changes; host
retains debug symbols. All packaged hashes verified. 52 local tests PASS.

Built supported-headless candidate earlier (same hardware as working terminal,
removes debug shell/Jellyfin mask/1s sync flags), and separate supported-gpu-test
candidate. GPU host checker proves same U-Boot/kernel/initramfs and only GPU
status/bootargs DTB delta; kmod alias blacklist retained, KMS/lm90 remain kernel
blacklisted, Jellyfin masked for GPU isolation. No recovery flash, reboot,
GPU driver load, firmware install or power/clock/voltage change performed.
GPU candidate SHA256 267ce781b1c8e182168e1a5ac1acb741b87a8d881d3ecef7ab8d713d29eb6547.
Firmware addon SHA256 074af8d5421c75ff6b0fc4f4a72e400e2b66734e60b15e032a322719d4ccce24.
ARM64 test addon SHA256 28c992b3f2f519d11f53e22775865345ffddf3ff656c5ad37542b05371b99cd4.
See build/gpu-investigation logs and metadata. Hardware activation requires
attended review and explicit recovery-write approval.

Failures: sandbox blocked loopback/PRoot tests; authorized host rerun passed.
Native link initially picked non-PIC static expat due missing shared runtime;
private Debian runtime extraction + explicit-path reconfigure fixed it. Test
link needed private dependency rpath-link. Firmware exporter initially rejected
Debian's legitimate sibling gm200 symlinks; bounded checksum-verified package
symlink resolution fixed it and corruption rejection is tested.

Resource audit only (not yet a completed resource-policy refactor): live root
3.9 GiB, 948 MiB used, 2.8 GiB free; available RAM ~2.5 GiB, no swap; journal
19 MiB, zero failed units. /tmp already tmpfs; Samba uses journal and registered
separate-media guard. Jellyfin runtime-masked, installed data/cache/log dirs
empty; configured file log cap ~100 MiB aggregate, vendor defaults can differ.
No coredump daemon/logrotate executable currently installed; core_pattern=core.
Remaining safeguards: bounded Jellyfin cache/transcodes, metadata/free-space
policy, core limits, package/text-log housekeeping. Do not claim these are
implemented yet. User then requested full refactor; planning/audit started,
no broad runtime/source refactor completed before summary request.


## Completed refactor, clean factory verification and actual media tests — 2026-11-08

Source: shared shield_build integrity/repository/FDT libraries; no command-module
imports for GPU tooling; bounded FDT parsing and validation that survives python
-O. One profile table, supported-headless default, kernel/module pairing kept.
Artifact inventory now uses that table, selected output directory, main guard,
streaming hashes and symlink/path refusal. stage-runtime unifies overlay/helper/
resource staging. build-rootfs/make-rootfs/make-usb support isolated output under
build/. prepare-vm has isolated directories and checksummed inputs, copies console
addon and explicit Darcy firmware allowlist; missing Wi-Fi inputs fail clearly.

Console split: server owns auth/PTY, system_info caching, network_info read-only
socket/route/neighbour inventory, console_process bounded2MiB/cancel/reap. Six
cards; authenticated console session/terminal counts, link speed/MAC/addresses,
TCP peer list, IPv4 routes and explicitly unconfirmed neighbours. Diagnostic
Jellyfin mask explained. No privileges/scans/new dependencies. Locked addon
rebuild/deployment kept credentials and prior code tree. First installer call
omitted --install and exited before changes; corrected invocation PASS. Physical
Chromium desktop/mobile/PTY/auth/current/previous/early downloads PASS. Exact final
factory-image browser PASS, zero JavaScript errors in both.

Resource policy: 128MiB journal budget,32MiB runtime,16MiBfiles,512MiBkeep-free;
root/cache guard every30s, 2GiB startup reserve,768MiB stop reserve and256MiB
persistent-cache monitored budget; never deletes media/DB or auto-restarts.
Private transcodes256MiB/logs32MiB/temp64MiB each; memoryHigh1400/Max1800MiB,
Tasks256, low CPU/IO weights, core suppression. APT/dpkg logrotate1MiB/four archives;
future general/tmp256MiB, no live remount. Root/cache polls are NOT hard quotas.
Static live policy and authenticated ARM64 logrotate/libpopt packages installed
with rollback config archive. No Jellyfin start/reboot/firmware write on hardware.

Validation failures fixed: VM lacked console addon; added explicit copy. nspawn
mask refused regular /etc units; replaced only in disposable extracted copy.
Fresh signed APT bootstrap449.7s PASS, factory e2fsck PASS. Actual candidate-kernel
VM caught small CachePath tmpfs failure: Jellyfin requires2GiB there. Corrected to
persistent parent and bounded transcodes child; configure encoding path/ownership.
Initial10s API check returned503 during migrations; waited for real readiness.
Final fresh clean archive/static correction built into4GiB ext4, GPT wrapper
partition fully SHA-matched. Exact corrected image booted under actual7.3.3 kernel,
Jellyfin12.4 API PASS, zero failedunits, storageguardactive, memorycapverified,
Chromiumdesktop/mobile/realPTY PASS. Source fixture tests64 PASS; gitdiffcheckclean.
Sandbox fakeroot extraction failed chown emulation; permitted rerun PASS and
failed staging preserved. The first cache-policy image is explicitly rejected;
do not deploy vm-complete/output/rootfs.img. No live identity was cloned.

Candidate: <repo>/build/releases/shield-refactored-20261108T215806Z
Whole USB SHA25635fd1578672dba2d1ff71d8920e64367fb2a2ac26eeca5b99360be56b44068be;
rootfs image53b12ca6160a02930b86c219d0163b5e5480cfcb19b6035d7831ffa06a6f2bef.
Supported-headless boot SHA4ec0db267cc0a3df0e4a7cf792bffc7e57fbfd022e794de1144f518186e238fd.
No new Windows verification or Shield image boot claimed; physical writes need
approval. Existing older reviewed-release pointer unchanged.

Actual media: samples47/140MiB, each120s H264High8bit23.976fps SDR/AACstereo.
Benchmark runner usesCPU only, fourthreads, 1.2GiB cgroup,60swall/75souter/75Ccutoff.
Decode720frames:1080p119.28fps/6.04s/54C;4K31.09fps/23.16s/56C.
x264veryfastCRF23to1080p240frames:1080p25.06fps/9.58s/56C;
4K13.51fps/17.76s/57C. Allcomplete, no errors/aborts/OOM/reboot. Noaudio/subtitles/
rendering orlongsoak. HTTP first attempt stopped prematurely and hashfailed;
discarded. Separate valid full-file transfers:93.15/92.69Mb/s, lengths/SHA match.
NIC1000/full/RXTXerrors0; localRAMHTTP4641Mb/s suggestsbottleneckelsewhere, notlocated.
No Pi4 execution or actual Jellyfin client playback. See MEDIA_PERFORMANCE.md.
Inputs wereRAM-backed, cleaned afterward; originals unchanged. Root946MiBused,
2.8GiBfree;~2.5GiBavailableRAM;0failedunits; guard/web/SSHactive.

Thermal monitor ran from16:05UTC until user return/test completion; verified
PID command thenSIGINT, controlJSONmarkedstopped. Minute samples peaked51C,
benchmark0.5ssampling57C; noalerts/reboots. Deviceguard/watchdog unchangedactive.
Both disposableVMs cleanlypoweredoff. Source/private supplemental snapshot next.

Final candidate manifest verified against all files, including pinned stock recovery SHA256. Supplemental snapshot `<repo>/backups/20261108T220301Z-refactor-media-tests` contains source, private diagnostics/read-backs, helper and verification/media receipts; its SHA256 manifest passed. Same-volume backup only. Temporary host monitor stopped after exact-command verification; Shield guard/watchdog remain active. Media copies removed, originals intact; final state zero failed units, 2.8 GiB root free, about 2.5 GiB available RAM. No device flashing or physical USB write performed.


## User-requested shutdown before USB replacement — 2026-11-09

User explicitly requested poweroff before writing the new image. Verified live
Shield identity/kernel and /dev/sda1 ext4 root, zero failed units, thermal guard
active. Flushed journal/filesystems and scheduled shutdown for08:30:12CET. After
user requested immediate poweroff, SSH was already unreachable (No route to host),
consistent with that scheduled shutdown having completed. Physical power state
was not observed remotely. Disconnect power before removing the USB. No flash
or physical USB write was executed. New recovery-image flash still needs its
specific approval; shutdown approval does not authorize it.


## Physical shutdown outcome confirmed — 2026-11-09

User confirms the power cable had to be pulled after shutdown remained at
“exiting KVM hardware virtualization.” SSH becoming unreachable did not prove
physical power-off. Classify clean hardware power-off as FAILED in this attempt;
manual power removal was required. Journal/filesystems had been explicitly
flushed beforehand, but final unmount completion was not captured. The exact
hang point and cause remain unverified. Capture serial/pstore/previous-boot
shutdown evidence on a future attended test; do not trigger another shutdown
or reboot implicitly. No device or disk command performed for this confirmation.


## Supported-headless recovery flash confirmed — 2026-11-09

User explicitly approved flashing only recovery with the verified bundle's
boot-supported-headless.img. Native Windows Fastboot reported unlocked Yes and
Verify-Session passed every bundle artifact. Flash result: Sending recovery
12432 KB OKAY0.368s; Writing recovery OKAY0.567s; total1.076s. This confirms the
transfer/write, not successful hardware boot or read-back verification. USB
rewrite/verification completion has not yet been reported in this exchange.
Next: confirm new USB is written/validated, boot recovery manually and verify
root/kernel, Jellyfin API, networking and resource limits. No other partition
write or future flash is authorized by this narrowly scoped approval.


## First supported-headless hardware boot verified — 2026-11-09

Read-only SSH at the existing address succeeded after deployment. New host key
accepted into separate private known_hosts-headless (old key preserved). Board
reports a04, kernel7.3.3, ext4 /dev/sda1 rw/noatime. Command line matches headless:
no diagnostic shell, Jellyfin mask or forced-sync credential. Console server and
storage-guard hashes exactly match the clean factory staging files. Wired route
metric100 is present. Jellyfin/web console/storage timer/thermal guard all active;
zero failed units. Real Jellyfin12.4 API returns successfully; setup wizard still
uncompleted. Temperatures39.5–42.5C; root2.8GiBfree. First boot journal/dmesg and
resource state captured privately. This advances headless boot and Jellyfin API
to actual Shield evidence; client playback, repeated boots, shutdown and GPU
acceleration remain separate pending tests. No write/control command executed.


## New build independently confirmed and timed — 2026-11-09

Live /dev/sda1 filesystem UUID exactly matches the final factory image UUID.
Three more SHA256 checks (Jellyfin resource drop-in, wired profile and console
network module) exactly match factory staging; earlier console/guard hashes and
headless boot flags also matched. This confirms new root plus new boot profile.
An unprivileged hash attempt on encoding.xml was denied; not used as evidence.
Systemd reports4.118s kernel +14.178s userspace =18.297s to multi-user target,
excluding bootloader/menu time. Wait-online8.767s versus earlier120s timeout.
Jellyfin logs core startup complete at55.814s after kernel start (36.252s app
startup). Service activation is not the same as API readiness. No mutation made.


## Repeat benchmarks, temporary library and setup repair — 2026-11-09

Repeated the unchanged CPU runner on verified new headless build with Jellyfin
active:1080p decode119.29fps,4K31.77fps;software x264veryfast to1080p25.05/13.53fps.
All jobs complete, peak58C, no75Ccutoff. Separate full HTTP transfers93.13/93.33
Mb/s; lengths and SHA256 match originals. Detailed receipts build/performance/
20261109/. No GPU acceleration or client playback claimed.

User configured temporary library path /home/shield. It was0700 and Jellyfin
logged inaccessible/empty. Installed Debian acl2.3.2-2+b1 from authenticated
index/packageSHA099b5f8bfa3ffea30a10308a89a5467d3fa7d8d16b94df931f0299344c2a4291.
Added only named jellyfin:r-x ACL; basegroup/other permissions remain---. Copied
1080p.mp4/4K.mp4 to/home/shield, hashes match, sudo-u-jellyfin read testsPASS.
User explicitly approved retaining these temporary media files on USB root;
2.6GiB remains free. RAM originals removed after copy. No Samba root fallback.

Aborted user creation diagnosis:startup incomplete, one Users row and one
password-present flag (only counts/boolean selected, no credentials read).
Upstream StartupController refuses second password setup. Other browser did
not fix it. Completed existing wizard via normal POST/Startup/Complete204;
API nowreportsStartupWizardCompletedtrue. No account/password/library reset.
User advised normal sign-in with previously entered credentials. Private
evidence jellyfin-aborted-setup-diagnosis/account-state/setup-completion files.

Current active task: investigateGPU and improve upon upstream benchmarks.
Upstream glmark2/STK measuregraphics, publisheddocs say video not quantitatively
measured. CurrentGPUdisabled+kernelblacklisted; firmwaremissing15files, no render
node. GPU-test recovery flash is NOT authorized by previous headless approval.
Prepare/review isolatedtests first; no raw MMIO/powergate reads or clockwrites.


## Attended GPU preparation complete — 2026-11-09

User reports smooth Jellyfin playback of both supplied clips. Playback mode is
not yet captured; this does not establish GPU decoding. Both retained media
files were rechecked at /home/shield with original hashes and Jellyfin access.

Added gpu-video-filter.c: headless NV12 BT.709 conversion/nearest resize/full
RGBA readback, known-answer warmups, frame-time tails and separate stage/input
wall rates. No codec or zero-copy claim. Hardware mode rejects software/non-GM20B
renderers. Native and AArch64 builds pass with warnings as errors. Native
softpipe, ARM64 QEMU, short real-input ARM64 QEMU, and final packaged ARM64
software runs PASS. These are harness tests only, not GPU performance results.
Constant-color checks do not prove spatial resize or real-input pixel accuracy.

Added static-only stage-gpu-tools.py and prepare-gpu-session.py. Staging checks
all file hashes, allowed paths/modes and disabled a04 hardware state; refuses
destination symlinks, conflicting files and tampering. Writes manual Nouveau
guard first. No boot/initramfs/ldconfig/global library/service/clock changes.
New staging/filter failure-path tests PASS; full debian/test.sh:68 tests PASS.
GPU payload equivalence rechecked: only bootargs and GPU status differ; exact
same U-Boot/kernel/initramfs as working headless. GPU image SHA256
267ce781b1c8e182168e1a5ac1acb741b87a8d881d3ecef7ab8d713d29eb6547,
ramdisk CRC36b5644b. Existing working headless and stock9.2.4 rollback included.

Concrete kit: build/releases/shield-gpu-test-20261109T091500Z.
Top-level manifest10 artifacts checked; payload44 files28,474,197 bytes checked.
Windows verifier is supplied but not executed by Linux agent. The tools archive
is manifest-covered; individual extracted dependencies are installer-checked.

Authorized live static staging completed on actual Shield:44 files installed
under private /opt/shield-gpu-test and GM20B firmware paths. Manual guard:
/etc/modprobe.d/90-shield-gpu-manual.conf contains blacklist nouveau and
install nouveau /bin/false. GPU remains DT-disabled and kernel-blacklisted,
Nouveau unloaded. Installed hashes rechecked. Explicit software-only tiny shader
run on real ARM64 passes; not hardware acceleration. curl was absent during a
readiness check; repeated with Python urllib:HTTP200 Jellyfin12.4.0 setupcomplete.
Jellyfin/thermal guard active, zero failed units, sensors40.5..43C, root2.6GiBfree.
Private evidence:gpu-tools-staging-20261109.txt, gpu-tools-software-check-20261109.txt,
gpu-stage-jellyfin-readiness-20261109.json under live device-info. GPU driver was
NOT loaded and no recovery/USB write occurred. Existing boot approval does not
cover the new GPU recovery image. Specific attended recovery-only approval is
next. No USB rewrite needed. GPU_SESSION.md and GPU_BENCHMARKS.md describe scope,
rollback and upstream graphics/video benchmark differences. No clock writes,
raw powergate/MMIO probes, NVDEC/NVENC or Jellyfin acceleration claims.


2026-11-09 approval update: user explicitly approved recovery-only flash of
boot-gpu-test.img from shield-gpu-test-20261109T091500Z followed by attended
manual Nouveau activation/tests. This supersedes pending-approval statements
for that exact experiment only. Bundle hashes reverified PASS. Agent has not
flashed or rebooted the device; native Windows Fastboot and physical boot
selection remain user-operated. No DTB/Android boot/low firmware/userdata/USB
writes, clock changes or unbounded GPU testing authorized by this approval.


2026-11-09 attended GPU transition: user ran sudo shutdown now; reports shutdown
sequence stalled for several minutes. Bounded SSH check to current Shield IP
failed with No route to host. Filesystem unmount/read-only state cannot be
confirmed remotely. Await exact final HDMI shutdown lines before advising
physical power removal. Keep root USB attached; no agent reboot/flash occurred.


## Actual attended GM20B result — 2026-11-09

User-approved native Windows recovery-only GPU image flash: Sending12432KB and
Writing bothOKAY,total1.027s. User booted existing USB; no USB rewrite. Live
command line matches GPU-test profile, GPU DT statusokay; Nouveau initially
unloaded, manual-load guard intact, thermal guardactive, Jellyfin runtime-masked
by design. USBroot/dev/sda1 ext4rw. Beforeload43C maximum. Host-side bounded
thermal JSONL and kernel journal capture started before manual activation.

sudo timeout25 /usr/sbin/modprobe --ignore-install nouveau returned0. Kernel
identified NVIDIA GM20B(12b000a1), IOMMU enabled, registered nouveau1.4.3 and
renderD128. No new GPU/IOMMU fault observed in captured session. First probe
mistakenly targeted absent renderD129:failedopen, no GPU work. Correct renderD128
was checked via sysfsdriver. Next failure was compiled-in GBM backend path still
pointing at hostprefix. Per-command GBM_BACKENDS_PATH=/opt/shield-gpu-test/lib/gbm
fixed it; LD_LIBRARY_PATH alone is insufficient. Updated source GPU_SESSION;
previous reviewed bundle kept immutable, use this documented path correction.
No global linker config or library replacement. No raw register/clock writes.

Actual Nouveau rendererNV12B:32clear/readback checksPASS; tiny shader8framesPASS.
120syntheticframes,three repeats each, all shaderknownanswersPASS:
1080p filterstage41.352/40.874/40.576fps,p95 26.182/26.580/26.213ms;
4K->1080p26.674/25.660/25.475fps,p9540.615/40.451/40.444ms.
ScopeCPUupload+BT709nearestshader+fullRGBAreadback, no compressedcodec/encode.
Peaksynthetic47.5C. Knownanswersconstantcolor, not spatialresize accuracy.

Real user samples: CPUFFmpeg(hwaccelnone,threads4,filter_threads1) producesNV12
through bounded pipe into GPU shader,120frames each. Bothprocesses exit0,
noFFmpegstderr, NV12Brenderer andwarmupanswersPASS. Overallpipeline11.353s1080p
(~10.57fps),9.320s4K(~12.88fps);includesprocess/context/IOstartup. Internalstage
39.919/19.772fps; wall includingstdin12.101/13.462fps. Peak49.5C. These are short
functional runs with differentcold/warmIO and no outputcodec, NOT a demonstrated
speedup. Fullreadback/CPUupload and producer conversion impose substantialcost;
no zero-copy, realframe CPUreference, NVDEC/NVENC, JellyfinGPU or soakproof.

Journal warning user-1000.journal corrupted,rotating captured beforedriverload.
Current8MiB userjournal read-only journalctl--verify PASS. Exactprior rotated
file not located/verified by initial filename query, no cause/resolutionclaim.
User had previouslyreported finalshutdownlines KVMexiting/rebootPowerdown,
thenenteredFastboot; hardwarepoweroffstillstalls. No broadfilesystemhealthproof.

Private raw receipts under device-info/live-shield-20261108/:gpu-boot-before-load,
gpu-manual-load,gpu-render-private-backend,gpu-filter-tiny,gpu-filter-hd-4k,
gpu-real-input,gpu-post-test-health and attendedkernel/thermal files(20261109).
No unload/reboot/extra flashperformed. GPU remainsmanuallyloaded on testboot;
Jellyfin remainsruntime-masked. Returning to headlessfallback removesbootmask
and disablesGPU after attended recovery transition; no productionGPUautoload.


## Equal-work benchmark and decoder preparation — 2026-11-09

User requested an equal-work benchmark plus background hardware-decoder work.
Added performance/filter_comparison.py: same repeated real-sample NV12 frame
through common RAM feeder, CPUFFmpeg1/4 filter threads versus GLES NV12->RGBA
nearest filter/fullreadback; warmups, alternateorder,3repeats,120frames,30s/75C
cutoffs, CPUtime and sampledRSS. Framesdecodedonceoutside timing; no codecencode.
Initial full-frame comparison caught2x sampling error in originalshader:
normalized coordinates at integer texture boundaries selected differingrows.
Fixed by explicit gl_FragCoord/source/output integerpixel centers and chroma
coordinates. Added exclusive firstRGBA dump and independent mathpixel oracle.
Native spatial luma/chroma regression testPASS, full73testsPASS plus revised
focused4testsPASS. Cnative/ARM builds use-Wall-Wextra-Werror. Oldkitimmutable;
new probes staged separatelyunder/home/shield/gpu-tools-20261109, not systemMesa.

Final3run pipeline medians:1080pCPU1filter92.979/CPU4filter90.634/GPU18.935fps;
4K->1080pCPU1filter14.837/CPU4filter27.880/GPU10.135fps. GPU actualNV12B. CPU1/4
are filterthread settings, notwholeCPUcorecaps. StrictCPU/GPU3value checkpasses
1080pmax1 but4Kmax6/69of8294400channelsfails; independently GPU/mathoraclemax1
passes2value bound andCPU/mathmax6passes6valuebound. CPUcoeff/roundingdifferences
reported, no bitexactclaim. Rejectdifferentgeometry/errors, retainearlierfailed
results. Peak57.5C, noabort/OOM/reset/newGPUfaultobserved. Rawtmpframescleaned,
root2.6GiBfree,tmpempty,thermalguardactive,zero failedunits. Jellyfin intentionally
masked byexistingtestboot. Noadditionalflash/reboot/clockwrite.

Stagediagnostics120syntheticframes:1080p upload4.182ms/drawfinish4.869ms/readback
11.060ms;4K14.174/10.272/11.350ms. Serializedwallintervals, notindependentGPUtimer.
GPU simple_ondemand reaches998400000Hz underload (idle76800000), nofixedlowclock
explanation. Transfers/serialization arethe currentpath's problem, notproofGPU
or dedicatedvideoenginescannothelp. CPUwinsthisRAMupload/readbackbenchmark.

Newdecoderlead:cyndis/vaapi-tegra-driver@49a56d392a21ef3ff9ed848b6b98293572d14eba,
T210MPEG2/veryexperimentalH264 mainlineHost1xbackend. Clonedread-onlyhostsource.
Prepared trackedheadlesspatch:missingarrayheader, explicitduplicatedlibvaDRMfd,
rejectnontegra/invaliddisplay, removeX11/DRI2presentationdependency, currentVAABI.
ARM64 sharedlibrarybuildwith-zdefsPASS, QEMUdlopeninvalid-displaytestsPASS,
selectedHost1xIOCTLnumbers/submissionstructsizesMATCHcheckedkernelheaders.
Unpatchedbuildinitiallyfailedmissing<array>;patchedbuildfixed. Initialdirectraw
kernelUAPIcompilefailed__userannotation;userspace-no-opdefinitionfixedcomparison.
No hardwareengineopened/decoderplugininstalled on Shield. Buildreceipt under
build/decoder-research/vaapi-headless, sourcebuilder build-tegra-vaapi.sh.

Officialpinnedlinux-firmware commitbdeb9f0f93f18d10b281217e66e81838527ce55a
providesT210NVDEC128000bytes,SHA2567b5ac5ad66dad47e77f2a056991e422dd2630fa17e0a57a5874af492efa0f909.
VIC/NVJPG/NVENCblobshoststagedonly, noencodingdriverclaim. SHA256andGitblobIDs
matchedpinnedofficialtree, licenseLICENSES/LICENCE.nvidiasaved. RootLICENCE.nvidia
andLICENSE.nvidiaURLguesses404;correctLICENSESpathresolved. No signedDebianclaim
for these blobs; notinstalledlive. Hostcreated8frame128x72MPEG2fixture+CPUNV12
framemd5reference underARM64QEMU; hardwaredecodingpending.

Criticalnewupstreamfixes:NVDEC requiresNVJPGpowerdomain. BothPMCtwo-passdomain
registration/removal andDTparentdependency areabsent inourcurrent7.3.3. Both
upstreampatchespreparedseparatelyunderdebian/patches/decoder-kernel, applyfuzz0;
patchedPMCexactexistingflagsobjectcompilePASS; a04DTBphandlematchPASS. Current
CONFIG_DRM_TEGRA_STAGINGdisabled, requiredHost1xIOCTLsgated, tegra_drmkernelblocked.
Do nottry decoder oncurrentboot orapplyDTdependencywithoutPMCfix. NoMMIO/power
writes. build-decoder-kernel.sh running isolatedcopy withbothfixes,Host1xy,
-shield-decoder distinctrelease. Fullbuildstillrunning atthisrecord; logfile
build/decoder-research/kernel-candidate-build.log, execsession63096. BUILD.json
onlyexists oncompletesuccess; no bootkit/moduleaddon yet. Preserveworkingbuilds.
Specificnewdecoderrecoveryflash notauthorized; priorapprovalwasoriginalGPUtest.
See debian/DECODER_BRINGUP.md and revisedGPU_BENCHMARKS.md for human-readable
procedure, primarysources, measuredlimits and nextacceptancegates.


## Decoder kernel and VM completion — 2026-11-09

Isolated full kernel/modules build completed successfully:7.3.3-shield-decoder.
Image.gz SHA256c2e3b152318217fbcaecb3a25dadc850f479b88c854605c2f24c1122ff69ae46;
tegra-drm.ko SHA256d429646fde4a8d0a22d3390660bc8e4c66ef32b706ea22ab0e1f6a4e1e985e35.
BUILD.json present. Configdelta exactlyLOCALVERSION(-shield-decoder) and
DRM_TEGRA_STAGING(n->y). Matchingtegra/Nouveaumodulevermagic, USB-root/systemd
configchecksPASS. Originalsource/build artifacts preserved; sourcefixesonlyin
isolatedcopy. No livekernel/module/firmwareinstall ornewrecoveryflash.

Fresh ARM64QEMUvirt VMbooted newkernel withQCOW2overlaybackedbyfactoryUSBimage.
FirstSSHchecksconfirmeduname,ext4root,zero failedunits,Jellyfinactive. Initial
hostHTTPpoll~60..100s timedoutduringfreshDB/appmigrations; laterguest-localHTTP200
waspreserved.240souterVMwrapperexpired beforemanualreadiness/poweroffcompletion,
sofirstVMexit124,notclean-shutdownproof. Repeatedwithautomatedboundedready+poweroff
harness(verify-run.py inprivatebuildVMfolder): HTTP200 actualversion12.4.0,
readiness174.778s, uname7.3.3-shield-decoder, zero failedunits, cleanpoweroffQEMUexit0.
Serialconfirmsfilesystemsdetached/sync/Powerdown. BothVMsstopped. NoShieldNVDEC
emulationorhardwaredecodeproof; noapplicationreadinessclaimbasedonlyonactive.

Additional hostintegration: test-only DRMshim + /dev/null FD exercises8rounds
VAinitialization/profilequeries/termination andcallerFDownership; PASSunderARM64
QEMU, noenginesubmissions. Builderreproducesinvaliddisplay,limitedUAPI andmockAPI
checks. Shimnotdeployedlive. Generatedfixture8MPEG2frames plusNV12CPUframemd5
reference retainedhostonly. Fullsuite74PASS; targetedspatialtestnowvariesboth
luma/chroma. Latesttestedprobespromotedtocanonicalbuild/gpu-probes pathsafter
preservingoldpre-comparisonfolders; immutableoriginalGPUreleaseunchanged.
Normaltest.shwithcanonicalprobes isbeingcheckedagain, no specialpathsrequired.

Consolidated AGENT/STATUS.md andNEXT.md intoactualcurrentstate, retaininghistory
inthisledger/TESTS; savedpreconsolidationcopies underignoreddecoder-research.
UpdatedrootAGENTS hardwareproofwording andREADME links. Benchmarkanddecoder
procedurelimitations recordedinGPU_BENCHMARKS.md andDECODER_BRINGUP.md. Future
hardwaregate is a separatelyreviewed decoderboot/matchingmodule/firmwarekit,
then explicitapprovalfornewrecoveryimage; currentGPUtestapprovaldoesnotcoverit.
LiveShieldremainsoriginalGPUtestboot,Nouveauloaded,Jellyfinintentionallymasked.

Final canonical-path verification: debian/test.sh PASS,74tests in18.347s.
Both decoder VM runs stopped; automated repeat HTTP200/zero failedunits/clean
poweroff exit0 confirmed. No live decoder activation or new recovery flash.


## Retained previous shutdown logs — 2026-11-09

User requested live read-only exploration because USB was unchanged. Also asked
whether Android could eventually be replaced on eMMC; answered possible in
principle, untested/separate migration requiring backup/recovery/new overwrite
approval. No internal-install approval inferred, no device modification performed.

Journals retain previous normalboot andcurrentGPUboot, usage32.9MiB/128MiB cap,
noagevacuum. Previousreadabletail10:22:41 monotonic5331.615769normalstorageguard
completion; no readable shutdownrequest/stopping/unmount/sync/KVM/Powerdown sequence.
Nextboot10:23:07 explicitlyEXT4-fs(sda1):recoverycomplete plus damagedsystemjournal
rotation; userjournalrotatedlater. Kernel ext4 sourceconditionalonorphans/needs
recovery, so cannotclaimcleanfinalfilesystemstate. No specificUSBIO-errorcause
established. Earlyprevious-kernel.log~38KiB endsatboot, notshutdown;pstoreand
systemdpstorearchivesempty. Ramoopsregistered2MiBRAM,butcoldpowercannotpreserveRAM.

Preservedall5journalsandbootsnapshotsprivatelyas shutdown-journals-20261109.tar
under device-info/live-shield-20261108 withSHA256andtwoidenticalsource-readreceipts.
Hoststablecopiesverify:current system/userPASS,earliestarchivedsystemPASS,later
archivedsystemFAILinvalidobject999424,archiveduserFAIL579136. Initialrestricted
hostverifyfailedscratchfile creation(EROFSoffset0allfiles), repeatedwithhosttemp
accessandgotrealresults. Initialonlinecurrentjournalverifyfailedwhilelivewrites;
stablecopyPASS, notproofofongoingcorruption. Nojournalrepair/deletion/vacuum.

Powerdownsourcekernel/reboot.c occursbeforemachine_power_off,afterkernelshutdown/
syscore. Rebootsyscalldoesnotsyncfilesystems itself. EarlieruserassurancePowerdown
aloneprovedsafephysicalremovalwastoostrong; explicitlycorrected. No retainedlast
filesystemsync/unmountproof. Existingobservedpoweroffhangstillunresolved.

Read-onlyliveDT:MAX77620pmic3c lacks system-power-controller; built-inMAX77620
handlerregistrationconditionalonthatflag. PSCIoverSMC configured;bootreports1.1.
Candidateforboard/firmware/handlerreview, notconfirmedcauseorsafefix. NoPMIC/I2C/
MMIO/powercontrolwrite, no reboot/shutdown/newflash. See newlywritten
SHUTDOWN_LOG_REVIEW.md forreadablefindingsandprivateevidencepaths.


2026-11-13 boot recovery steering: user reports recurrence of earlier boot failure,
systemd not starting, Shield currently Fastboot. User requests same fix and says
USB attached to Windows as F:. This prioritizes recovery over decoder/shutdown
candidate work. Linux lsblk sees only WSL virtual disks, no physical USB. Windows
F: is not a physical disk number. Need fresh native Windows inspection against
current refactored USB image, not old Samba image/old repair receipt. Old repair
was pointer2016->2 plusheaderCRC, exact512bytesonly; current defect unverified.
No new physical write/reflash/format performed. LastknownliveSSH unreachable.
Prepared decoder kit exists build/releases/shield-decoder-test-20261113T124308Z,
manual-only new kernel, display/3D isolated, staticaddon60391166bytes; notdeployed.
Decoder/shutdown tests remain tofinish after recovering currentdevice evidence.


## Prepared image and persistent boot request — 2026-11-13 (validation in progress)

User chose to continue building a fresh image and deploy it personally rather
than diagnose the existing USB further. Read-only Windows capture identifies
Disk3 (31,037,849,600 bytes, 512-byte sectors). Primary GPT header CRC is valid,
entry array is at LBA2, CRC2311364152 and SHA256
1b1d26dd29bf21f920db37f2145994832de70efc9d0e427bd68a0e4c29ee671a match.
Single darcy-root entry spans LBA2048..8390655 (4GiB). Physical-last-LBA backup
header is zero. Earlier pointer fault is not reproduced; no repair/write issued.

Poweroff kernel build finished, modules staged and recovery wrapper built.
check-poweroff-payload.py PASS: exact built kernel, same U-Boot/early firmware,
only PMIC system-power-controller DT opt-in. Payload SHA256
d52e73bcb3348804ab0a7ce0283ee0bc6312fa7cc4d0e553dad2b832bc7f08ba.
No physical PMIC/driver experiment or flash performed.

build/prepared-20261113 contains a fresh factory-based rootfs.tar/rootfs.img
and usb-disk-prepared.img. It stages current runtime policy, bounded shutdown
evidence, guarded decoder libraries/firmware and matching headless/decoder/
poweroff modules. Existing releases are preserved. Base archive hash and both
new module builds verified. ext4 e2fsck-fn PASS; whole partition SHA256 matches
filesystem and canonical GPT validation PASS. Disk SHA256
1cee892597933d21c3783efc8cd9482c957d6093f9a813f98cba849952f3893d.
Ownership initially failed EINVAL in this sandbox; explicit
FAKEROOTDONTTRYCHOWN=1 fixed offline extraction/image population. First stage
preserved as prepared-20261113-failed-ownership. Server restart interrupted the
second build after rootfs.tar; resumed image generation without rebuilding it.

Full debian/test.sh: 76tests, 8socket errors and 1PRoot failure under current
sandbox after ownership workaround. No clean full-suite PASS claimed.
Explicit available subset:67tests, OK(skipped1). Restricted and available logs
under build/shutdown-research; blocked tests are named in the subset log.
New verify-prepared-vm.py uses disposable QEMU snapshots, serial login and
inside-guest HTTP to avoid host sockets. First VM startup failed because QEMU
used read-only /var/tmp; fixed TMPDIR to local evidence directory. Headless
retry, decoder and poweroff validations currently running; do not claim PASS
until VM-CHECK.json says PASS with HTTP200 and QEMUexit0. First headless attempt
uses initial base64 command, subsequent profiles use serial heredoc.
prepare-server-release.py packages only after all three VM gates and payload
checks pass. No final release created yet at this entry.

User asks to avoid repeated `fastboot flash recovery ...boot-gpu-test.img`.
Explained recovery persists; choose Boot recovery kernel to reuse same image.
Stock Android may rewrite it; switching embedded kernels requires reflashing.
Inspected actual U-Boot: USB, ext4 and partition commands disabled; it boots
embedded FIT. No USB kernel loader or automatic cold-start change implemented.
Asked optional clarification (switch kernels, automatic Linux startup, or both),
no answer received yet. Normal Android boot slot remains untouched. Do not
interpret build/deploy intent as authorization for agent device writes.


## Prepared image VM gates complete — 2026-11-13

PASS exact build/prepared-20261113/usb-disk-prepared.img in disposable QEMU
snapshots with all three kernels: candidate, decoder and poweroff. Guest checks
confirm fresh machine/SSH identity, matching module trees present, video drivers
inert, active SSH/shutdown evidence, zero failed units, Jellyfin12.4.0HTTP200 and
web-consoleHTTP200. Guest startup headroom~2.66GiB available. Jellyfin readiness
from serial guest checks:170.48s candidate,154.51s decoder,154.00s poweroff; these
are emulation results, not hardware timings. All final runs exitQEMU0; serial
explicitly records ext4read-only, all filesystems unmounted, final sync and
Powerdown. VM uses virt DT and masks hardware thermal/capture/network-wait units;
it does not test Shield DT/cboot/NVDEC/PMIC or actual decoder boot mask.

Harness failures recorded: first result parser attempted partial JSON; fixed
line buffering. Full-line parser then missed ANSI/CR prefix after shell heredoc.
Final VM runs had complete passing guest results and clean exit0, but parser
marked FAIL(statechecks). Fixed serial_result() and used --recheck on those
existing completed logs with original exit0 receipts and final-unmount/Powerdown
requirements; PASS, serial_record_rechecked:true. No extra boot was invented or
hardware result inferred. Original failed attempts/logs remain preserved.
Parser checks against all three real logs, partial chunks and ANSI prefix PASS.

Offline rootfs archive inspection PASS: no machine ID/login/host SSH keys/live
Jellyfin DB; sudo root4755, shadow root:42mode640, user home1000:1000mode700.
All1154decoder files exact manifest hashes/modes and root ownership. Rootfs
builder now explicitly sets FAKEROOTDONTTRYCHOWN=1 for sandbox-compatible offline
ownership emulation. Its ownership regression passes without caller env tweaks.
67 available local tests OK(skipped1:hostsshd unavailable in subset PATH);
full76-test run still restricted by8socket tests and1PRoot test. Not full-suite
PASS. Poweroff callback mock test and optimized decoder/poweroff payload checks
PASS. New hardware acceleration and physical shutdown remain unverified.

User clarified goal is switching test kernels without reflashing, accepts current
limitation. Current release retains embedded FIT boot; no USB kernel loader,
normal boot-slot modification or automated cold-start change. Recovery persists
for repeated boots of the same kernel; Android can restore stock recovery.
Separate boot images are necessary for changing kernels in this release.
Release packaging underway at shield-prepared-20261113T134822Z; final ZIP/hash
receipt follows on completion. No new disk/device write or hardware engine test.


## Release packaging complete — 2026-11-13

PASS: build/releases/shield-prepared-20261113T134822Z and matching .zip ready.
ZIP bytes:476076670; SHA256:0ee9a644831670afaf9a7ad67aaebc5210c1de7695e59b17e1a2f929c3a68381.
ZIP CRC test passed in packager. All top-level artifacts have size/SHA256 in
manifest.json and SHA256SUMS; Windows Verify-Session.ps1 included. OFFLINE-CHECK,
VM-CHECKS, payload checks and both restricted/available test logs included.
RELEASE.txt under build/prepared-20261113 points to the completed release.
Normal entry is boot-working-headless.img with usb-disk-prepared.img; decoder
and poweroff boot images are separate attended experiments. Initial access
shield/shield; old USB accounts/settings/media not cloned. No physical write
performed. User will deploy; no additional permission prompt needed for local
build/package completion. Kernel switching without reflashing is deferred per
user clarification; existing embedded FIT loader remains unchanged.


## Restart handoff and SSH/log-policy request — 2026-11-13

User supplied successful Windows ZIP/hash and all-artifact verification for
shield-prepared-20261113T134822Z, then invited SSH login and requested remaining
diagnostics and long-term log space protection. Current SSH attempt to last-known
<shield-ip> failed before connection: socket:Operation not permitted. No live
state was inspected/changed; installed new-image status remains toverify.
Reviewed existing journald/Jellyfin/logrotate/Samba/boot/shutdown logging policy;
no new implementation yet. Logrotate cadence, login accounting, unlisted writers
and actual live application of existing bounds remain tocheck. Preserved exact
state, commands, checks and scope in AGENT/RESTART-20261113.md. User will restart
with networking; continue baseline SSH diagnostics and log-retention work then.


## Root-space audit follow-up — 2026-11-13

LIVE PENDING: SSH endpoint responds at the last address, but ED25519 host key
changed following reimage. Strict checking rejected the old trust entry. Asked
user to verify fingerprint through the web terminal; no login or live change
performed. Do not equate network response with verified Shield identity.
LOCAL PASS: resource policy now stages an hourly logrotate timer (up to five
minutes jitter), and adds maxsize 1M/rotate 2 to existing Debian wtmp/btmp
stanzas without duplicates. Four resource behavioral tests pass, including
idempotent accounting edits and real logrotate archive retention. Calendar
parsing of hourly PASS. Existing release/image remains unchanged; source fixes
are for the next build. Rotation size triggers are not hard quotas. Journal,
Jellyfin temporary storage and root-space guards still need live verification.
Full test suite launched; final result follows separately.

Validation update: full77-test suite PASS with FAKEROOTDONTTRYCHOWN=1
(`FAKEROOTDONTTRYCHOWN=1 bash debian/test.sh`); log at
/tmp/shield-resource-tests-final-20261113.log. Initial run had one fakeroot
ownership fixture error; repeat with the existing sandbox ownership workaround
passed all77. Live audit remains pending host fingerprint confirmation.


## Verified live storage audit and bounded benchmarks — 2026-11-13
PASS SSH identity confirmed via user web terminal fingerprint; separate trusted
host file and user-installed audit key, never part of factory image. Live
candidate kernel and prepared-build marker confirmed. Root2.7GiB free/27%used,
inodes10%,journals16.9MiB,zero failedunits. Jellyfin,tmpfs32MiB logs/256MiB
transcodes,storageguard and thermalguard active. No deleted-open disk log found;
.NET deleted memfd is not a leaked root file. Source fixes only, no live edits:
hourly logrotate, in-place package/main accounting and alternatives triggers,
wtmp.db8MiB/two archives, final journald no-syslog-forward override. Corrected
initial assumption accounting stanzas were only in main logrotate.conf.
Read-only bounded benchmarks: HTTP five samples each, dashboard median2.69ms,
Jellyfin5.05ms,all200; CPU SHA256 858MB/s for3seconds;32MBdirectread67.1MB/s,
buffered206MB/s (cache influenced). Hottest sensor43.5->46C; memoryavailable
~2285MiB,no failedunits. No sustainedstress/GPUloads/reboot/diskwrites. Initial
HTTP curl unavailable; used Pythonstdlib successfully. Initial read target
missing, reran on libicudata existing regularfile. Private evidence under
 device-info/live-shield-20261108/*audit*20261113.log and *benchmarks*20261113.log.
Jellyfin metadata/database and arbitrary admin writes still can grow; guard is
not a quota. Old release unchanged. Hardware thermtrip DT warning remains;
software thermalguard active does not prove emergency hardware cutoff.

PASS final source validation: FAKEROOTDONTTRYCHOWN=1 bash debian/test.sh; all78tests passed. Log /tmp/shield-resource-audit-final.log.


## Shutdown readiness verification — 2026-11-13
PASS live enabled/active capture unit, correct reverse shutdown ordering,
20s timeout and systemd-analyze verify. Manually ran capture only, no shutdown:
latest.log25694bytes/root:root0600, no temporary residue. Both installed scripts
and poweroff modules.dep exact host hashes. pstore empty; no previous persisted
shutdown capture before this diagnostic run. PASS all prepared-release SHA256SUMS,
rerun poweroff structure checker and mocked actual callback test. Prior VM
poweroff PASS is userspace/generic virt only. Current kernel remains candidate;
no live PMIC changes, shutdown/reboot or flash. Prepared reviewed Windows flash,
rollback and attended gates in debian/SHUTDOWN_TEST.md. Windows copy must still
be verified locally by user before device write; no new flash approval inferred.
Private evidence shutdown-readiness-20261113.log/shutdown-capture-check-20261113.log.


## Experimental poweroff kernel booted on Shield — 2026-11-13
LIVE PASS: SSH uname7.3.3-shield-poweroff; kernel reports experimental Darcy
PMIC poweroff handler registered; DT system-power-controller exists. Capture
and thermalguard active,zero failedunits,2.7GiBfree,CPU46.5C. Prior capture
preserved privately before next shutdown overwrite. EXT4 recovery complete
reported on this boot: preceding baseline shutdown not proven clean. New PMIC
handler has registered but has NOT executed a tested poweroff. Await attended
user shutdown and physical observations; no agent shutdown command issued.
Evidence device-info/live-shield-20261108/poweroff-kernel-live-check-20261113.log.


## First attended physical poweroff success — 2026-11-13
HARDWARE PASS (single user-observed test): after verified boot of
7.3.3-shield-poweroff and PMIC handler registration, user reports device did
turn off. No power cable pull reported for this test. User-supplied visible
console: shutdown/umount/final/poweroff targets reached; systemd-shutdown syncs
filesystems at140.734s, sendsSIGTERM154.745s,SIGKILL156.095s,unmounts156.125s,
starts root read-only remount156.153s. These are kernel uptime timestamps, not
elapsed shutdown duration. Last visible line is remount-in-progress: final
remount success,late marker and PMIC callback messages not captured. Journald
streamFD connection-refused/disconnected messages occur during manager teardown;
not by themselves disk corruption evidence. Around14s between sync andSIGTERM
is visible; precise cause unproven. Physical success is user observation, not
proof all unmounts succeeded. Next boot inspect prior journal, latest shutdown
capture,EXT4 recovery/errors and filesystem state; repeat attended test before
calling shutdown reliable. Do not automatically reboot or issue power commands.
Keep candidate fallback and experimental isolation; decoder branch lacks this
PMIC fix. Existing release manifest hardware_tested:false is immutable build-time
metadata; this handoff adds later single-test evidence,not a rebuilt release.


## Local default carries successful shutdown fix — 2026-11-13
User requested local implementation after first physical poweroff pass. Default
DEBIAN_BOOT_PROFILE now supported-poweroff-test, preserving existing profile and
artifact names and coupled matching modules. Original supported-headless remains
explicit fallback. Next prepared-image metadata records defaultprofile and one
attended hardware pass, with repeated-cycle/filesystem evidence caveat. Next
server release includes boot-server.img alias for tested poweroff payload and
SHUTDOWN_TEST.md; retains original fallback and separate decoder experiment.
Immutable releases unchanged; no new image/ZIP built or live change performed.
Decoder profile deliberately still lacks PMIC patch; combined implementation and
hardware validation deferred rather than conflated with this headless success.

PASS default shutdown update validation: all78tests (FAKEROOTDONTTRYCHOWN=1 bash debian/test.sh); package script py_compile PASS; actual default resolved kernel/rootfs kernel same shutdown candidate build and modules-poweroff cache. Log /tmp/shield-poweroff-default-tests.log.


## CRITICAL storage anomaly after poweroff test — 2026-11-13
Current SSH kernel7.3.3-shield-poweroff,PMICregistered,zero failedunits,
2.7GiBfree,CPU40C. However currentboot EXT4 recovery complete and journald
reports system and user journal corruption/rotation. latest shutdown capture
is8MiB mode640 binaryjournalmagicLPKSHHRH,not expected bounded600text.
READ-ONLY stat: /var/lib/shield-shutdown/latest.log and current
/var/log/journal/<machine>/user-1000.journal BOTH inode131136,links1.
Distinct paths same inode with links1 is filesystem metadata inconsistency
candidate,not ordinary intentional hardlink. No live repair/delete/capture
rerun performed. Cause unproven: unsafe finalpowercut/flush,USBmedia or filesystem
corruption,otherkernel/storagefault remain possibilities. Successful physical
poweroff does NOT establish clean filesystem shutdown. Preserve USB backup and
perform offline e2fsck on an unmounted backed-up filesystem,not live root.
Do not infer oldGPTproblem: currentkernel detects sda1 and mountsroot.
Previous journal lacks final shutdown proof. Clockjumps overlap journal realtime;
usebootids/monotonicorder. Private fullreview includes accidentalbinarycapture;
separate summaryomitsbinary. Files poweroff-nextboot-review-20261113.log,
poweroff-nextboot-summary-20261113.log,shutdown-file-anomaly-20261113.log.
Next default reliability/promotion remains provisional pendingstorageinvestigation.


## Filesystem remediation containment — 2026-11-13
LIVE repeated stat confirms anomalous inodealias; ext4 errorcounter0 does not
clear it. Stopped Jellyfin and apt-daily/upgrade timers (sessiononly). Installed
RAM-only /run systemd capture override ExecStop=/bin/true,daemonreload verified;
prevents replacing suspect file during subsequent shutdown. No journald deletion,
filesystem repair,remount,reboot,shutdown or physicaldisk write. Configuration,
Jellyfinstate and journals streamed to private fs-remediation-backup-20261113.tar.gz,
842entries archive-readable,SHA256
3f0359e8b5d5387786578b5ef2d86ff6ee0d2f09728185887138acfe8b5d3f04.
This is file-level backup of suspect online storage,not block-level recoveryproof.
LOCAL implemented capture failclosed ifexistingcapture wrongmode,symlink,
linkcount or >2MiB; cap pipeline drainsproducer to avoidSIGPIPE/pipefail. New
regression preserves suspicious files. Full79tests PASS with sandboxfakeroot
workaround. Existing deployed script unchanged; RAMoverridecontains currentrisk.
Prepared debian/FILESYSTEM_RECOVERY.md for fresh Windowsread-only partitionbackup,
regular-file hostcopy e2fsck and offlinevalidation. Need user move USB to PC after
attendedshutdown; currentoldbackup predatesnewimage,not usable substitute.
No clean-shutdown reliability claim until offlinecheck and repeatcycles pass.


## USB backup UNC flush failure — 2026-11-13
User read-only Windows backup to WSLUNC failed Flush(true):operationcanceled.
File20261113T160922808-rootfs.img reached4GiB but NO completedreceipt: preserve
as unverified copy. HostSHA saved, e2fsck-fn READONLY shows inode131136 refcount1
should2 plusbitmap/freecount inconsistencies. No repair performed; journal may
be unreplayed,needverifiedcopy before interpretingallerrors. FreshinspectionGPT
validLBA2,entriesmatch,ext4magic. ChangedBackup-UsbRoot.ps1 to rejectUNCoutput
beforedevicereads and require nativeWindowsdestination; verifiesdestination
readbackSHA equalsstreamedsourceSHA before successfulreceipt. Need user rerun
using Downloads/shield-usb-backup. No physicalwrites. This is tool destination
failure,not proofUSBreadfailed. Evidence build/usb-remediation-20261113/.


## Verified backup analysis and remediated image build — 2026-11-13
Windowsnative readbackverified backup20261113T161206021-rootfs.img SHA256
569c2ec76bf8af2c0296340feaa1ec5ac05c8ff7380059fae8ff4f0ed733cdc8.
IndependentLinuxhash and workingcopyhashmatch. OriginalWindowsbackupuntouched.
Workingcopy e2fsck-f-p exit1: journalreplayed,one remaining inode131136refcount
1should2 corrected. Subsequentfull e2fsck-fn exit0. Mostinitialbitmapissues
resolvedwithjournalreplay. Aliascontentsstilljournal: structuralrepairdoesnot
restoreintendedcaptureoridentifyrootcause. Buildnewfactoryratherthancloneit.
Identifiedsourcegap: bootroot rw makes systemd-fsck-root.service condition
ConditionPathIsReadWrite=!/ false. NewpoweroffDT overrides ONLYrw->ro,PMICfix
unchanged. Check-poweroff permits exactlyPMICproperty+thatbootargschange.
NewpayloadSHA80d2bcefd9d6dd4d444dafaf25a3fcc4d5a34dd443fbbda95d47c039aec256ac;
newDTbootpolicyhardwareunverified,despitesamekernelpriorpoweroffpass.
Fresh build/remediated-20261113 rootfs+wholeUSB built; ext4fn,GPT,fullpartitionhash
PASS. check-prepared-image.py offlinegatePASS: identitiesabsent,liveDBabsent,
1154decoderfileshash/rootownership,loggingpolicy,fsckservice/fstab. VMharness
nowusesroandrequiresfsckconditionexecuted/success. ThreeVMtestsongoing.
Capture/logrotate/accounting/no-syslog fixesincluded; originalreleasesunchanged.
Packagerusescurrentbuildtestlog ratherthanoldtestreceipts. NoUSBwriteperformed.


## Remediated image validation complete — 2026-11-13
PASS all80tests; log build/remediated-20261113/local-tests.log. PASS exact new
wholeUSBimage QEMU snapshots headless/decoder/poweroff,rootrocommandline,
root-fsck condition true/resultsuccess,JellyfinHTTP200 v12.4.0,webHTTP200,
zero failedunits,~2.66GiBavailable,driverguardsinert,freshidentities. Readiness
149.85/152.48/155.59seconds underemulation. AllQEMUexit0;serialeachconfirms
allfilesystems unmounted and Powerdown. No Tegra/PMIC/USBhardware emulation.
NewserverbootDTro policystillrequireshardwareverification. HardwarePMICpass
belongspriorrwbootpayload; unchangedkernelcode alone not fullnewimageproof.
Packagingnewrelease shield-prepared-20261113T152216Z underway; includes
boot-server.img(newroPMICpayload),boot-working-headless.img(originalrwfallback),
separatedecoderimage,cleanUSBimage,offline/VM/testreceipts and recoveryguidance.
Originalbackupandoldreleasespreserved. NoUSBwrite/flash. Deploymentneedsboth
newUSBfilesystemandnewserverrecoverypayload to enable rootcheck; USBalonecan't
changeembeddedkernelDTcmdline. FSrepairworkingcopy remainsprivate evidence,
not deployed image. Storage-lossrootcause remainsunresolved.


## Remediated deployment release ready — 2026-11-13
PASS build/releases/shield-prepared-20261113T152216Z and matchingZIP completed;
ZIPCRCtest passed,allSHA256SUMS recheckedPASS. ZIP SHA256
 d010c30ebd20e84c603f6a69c09f4db3bc61f39285a441c7a3ad98381d1f1273.
WholeUSBimageSHA c20fa62422dd221aee05e23749331ad92c705eadad22da22658777c46afe165c.
boot-server.imgSHA80d2bcefd9d6dd4d444dafaf25a3fcc4d5a34dd443fbbda95d47c039aec256ac.
Releaseprivate(stockfirmwareincluded),freshfactoryidentities,olduserconfiguration
notbaked. No physicaldisk/devicewritesperformed. Reviewnextboot root-fsckran,
cleanfilesystem/journalstate and attendshutdowncycles. Newrootrobootunverified
onShield untildeployment; originalfallback retained.


## Host workflow consolidation refactor — 2026-11-13
User asked refactor after accumulated bringup. Consolidated profile kernel
family selection inconfig.sh: onefamily derives builder/source/output/modules;
rootfs/payload staycoupled. build-boot.sh usesselectedbuilder ratherthanrepeating
profileifs,helpincludespoweroff. No renamedpublicprofiles/artifacts.
prepare-server-release.py reusessharedstreamingdigest; consumescurrentbuildtests
and nowrequiresfresh offlinechecker runbeforepackaging. build-prepared-image
storesdecoder-payload-manifest.json and runsits offlinegate automatically.
check-prepared-image removesallPythonasserts in favorunconditionalrequire/checked,
removesdateddecoderreleasepath; defaultusesbuildmanifest with explicitoverride
forolderdirectories. OptimizedcheckoncurrentrealimagePASS,1154payloadfilesand
ext4clean. Newpython-O testrejectsfactoryidentityPASS. verify.sh --payloads
coversdecoder/poweroff alongsideheadless/GPU. Documentationcorrecteddefault,
canonicalworkflow andretainedlegacyresearchscope. No runtimepolicychange,
newkernelbuild,image/release rewrite,physicalwrite or backupdeletion. Inert
experiments retained deliberately; no evidence supportsremovinghardwarefirmware
or safetyguards. Existingreadyrelease remainsdeployable withoutthishostrefactor.

PASS refactor validation: all81tests plus optimized headless/GPU/decoder/poweroff payload checks via FAKEROOTDONTTRYCHOWN=1 bash debian/verify.sh --payloads. Additional real-image optimized offline checker PASS with explicit frozen decoder manifest; package scripts py_compile and changed shell syntax PASS. Log /tmp/shield-refactor-final.log. Existing VM results remain for unchanged deployed artifacts; no new hardware behavior claimed.

## New deployment reachable, identity pending — 2026-11-13
User reports newserverboot up after verifiedbundle. SSH endpoint responds with
new ED25519 fingerprint (freshimage expected); strictchecking rejectedoldtrust.
No successfullogin,currentcmdline/rootfsck/servicehealth stillunverified. Request
webterminalfingerprint andrestoreauthorizedauditpublickey beforelivechecks.
No automaticoldkeyoverwrite or disabledhostchecking.


## Remediated first hardware boot verified — 2026-11-13
Userconfirmedfreshhostfingerprint viawebterminal;separatetrustfile stored.
LIVE PASS kernel7.3.3-shield-poweroff,cmdlinerootro,newpreparedmarker;fsckroot
ConditionResultyes,Resultsuccess,ExecMainStatus0 and darcy-rootclean. Kernel
logs initialrootro thenremount rw; noEXT4recoverycomplete or journalcorruption
messages thisboot. PMICregistered. root2.7GiBfree,journals16.9MiB,CPU41.5C.
Jellyfin/dashboardHTTP200,thermal/shutdown/storageguardactive.
Initialshield-capture-bootfailed15stimeout;filesalreadyexisted. Directtracedretry
PASS9seconds including sync-f. Originalhanglocationunproven;wholefs USBsync
latencycredible. IncreasedlocalunitTimeoutStartSec60s andRAM-only/runoverride
same,daemonreload+servicestartPASS,zero failedunits. SnapshotregressionPASS.
Existingreleaseunchanged;RAMoverridegoneonreboot (mayneedrepeatuntilnextimage).
StillGPTbackup-locationwarning fromwriting4GiBdiskimageonto32GBstick;rootpartition
recognized andfsckclean,notpriormissingpartitionissue. NoGPTwritesperformed.
Needattendedshutdown,nextbootfsck/journal/capturevalidation andmultiplecycles.
Noagentpoweroff/reboot. Evidence remediated-firstboot-20261113.log,
remediated-capture-retry-20261113.log,remediated-capture-service-check-20261113.log.

## Dolby/AI feature scope — 2026-11-13
NVIDIA 2019 launch introduces TegraX1+ AIupscaling and DolbyVision/Atmos;
not a feature baseline for our 2017X1. Vendor Android feature stack is not
established on mainline Debian/Nouveau. Headless Jellyfin DirectPlay can serve
original DolbyVision/Atmos bitstreams to compatible clients without server
GPUdecode; actual profile/container/client/outputchain compatibility must test.
No supported path established to transplant NVIDIA AIupscaler or licensedDolby
output into Debian. NVDEC/VIC bringup remains distinct. Sources:
https://nvidianews.nvidia.com/_gallery/download_pdf/5db6d943ed6ae54669b9d5c8/
https://jellyfin.org/docs/general/clients/codec-support/
No installedpackage or runtimechange performed.


## Decoder work resumed; shutdown-cycle tests paused — 2026-11-13
User explicitly paused shutdown tests,requestedGPUdecode/processingtesting and
approvedpromisingtests. LIVE readonlypreflight serverkernel7.3.3-shield-poweroff
DRM_TEGRA_STAGINGdisabled,VIDEO_TEGRA_VDEdisabled,noV4L2decode/rendernode,
card0simpleframebuffer,noNouveau/tegra_drmloaded. FFmpegcompiledVAAPI/Vulkan
not hardwareproof. Do not forceGPUdriversinthisincompatibleboot.
LIVE PASS CPUeightframeMPEG2fixturematchesallNV12framemd5referencehashes;
0.162s includesstartup,notthroughput. NativeARM64privateDSOloader rejection
PASS nohardwareopened. Selecteddriver/kernelIOCTL/layoutnativeABIcomparePASS,
nohardwareopened. Binariesstagedunder/tmp only;nomockdeployed. Postchecks
CPU44C,zero failedunits,2.7GiBfree. No stress,driverload,reboot,flash.
Implementeddecoder-smoke.py with CPU/explicitVAAPI hardwareframes+hwdownload,
8framehash/sizecomparison,20stimeout,75Cgate,reviewedkernel+rendernoderequired;
noautomaticdevice/driver/servicechanges orsoftwarefallback. Testparserregression.
ChangeddecoderDTrootrw->ro andpayloadcheckerrequiresro,rebuiltwrapper,hostgatePASS.
DecoderimageSHA2e4cf0e5f88b41e2705470044790dd913fbbb7fdc343c927c39364f6cf5370b4,
ramdiskCRC c85ffce6. Samekernel/modules/privateVAfirmware asstagednewUSB;
noUSBrewrite/addoninstallneeded. NewDTpayloadhardwareuntested,PMICpatchNOTincluded.
Concretekit build/releases/shield-decoder-test-20261113T190231Z includes
bootdecoder,reviewedremediatedboot-serverrollback,smokeharness andupdatedgates.
Kernel switch/manualtegra activation needsattendedspecificapproval/userWindows
Fastboot;notexecuted. Do not silentlyapplyoldrwdecoderfrompriorserverbundle.
Buildfoundconfigrefactorbug:upstreamscriptsourceconfigwithoutDEBIAN_DIR.
Correctedkernelbuilderpaths to ROOT/debian andaddedupstreamsourceinvocationtest.
Initialdecoderbuildfailed;correctedrebuildandpackagingPASS. Existingrelease
imagesremainimmutable;newkitdoesnotclaimphysicaldecodeorcombinedPMICsuccess.

PASS decoder-work validation: all83tests and optimizedfourpayloadchecks via verify.sh --payloads; newkitallSHA256SUMS PASS. Evidence /tmp/shield-decoder-final-tests.log and /tmp/shield-decoder-kit-check.log. No actualNVDECdecodedframes yet.


## GPU research context recovered — 2026-11-13

Latest user points back to GPU research. Read current NEXT/STATUS tails, which
supersede older RESTART handoff: remediated server deployed and decoder kit
shield-decoder-test-20261113T190231Z prepared; shutdown-cycle tests paused.
Networking now works. First read-only SSH used obsolete headless trustfile and
correctly rejected changed key; preserved it unchanged. Existing remediated
trustfile fingerprint matches returned key; audit-20261113 key login succeeds
with strict verification. Live kernel7.3.3-shield-poweroff, rootrocommandline then
rootmounted,2.7GiBfree,zero failedunits,/dev/dri/card0only(no rendernode).
Decoder kernel not yet running; no engine activation/reboot/flash performed.
Current next GPU gate remains attended switch to latest ro decoder image and
manual guarded tegra activation, then eight-frame MPEG2 explicitVAAPI correctness
check. Prior83test/nativeCPU/mockABI results remain separate from hardwaredecode.


## Decoder update go-ahead and preflight — 2026-11-13

User explicitly says lets go ahead with video decoding update. Proceed with
latest kit shield-decoder-test-20261113T190231Z, decoder recovery SHA256
2e4cf0e5f88b41e2705470044790dd913fbbb7fdc343c927c39364f6cf5370b4.
All kit SHA256SUMS rechecked PASS. Live strict-key SSH audit confirms all1154
staged payload files exact hashes, manual tegra guard intact, both tegra/Nouveau
unloaded,zero failedunits and40..42.5C. Current running kernel stillpoweroff;
no hardwaredecode or newdriverload. Evidence private decoder-update-preflight-20261113.log.
ExistingUSBneeds no rewrite/addon install. User-operated native Windows copy/
verification,reboot-to-bootloader and recovery-only flash instructions provided.
No agentWindowsFastboot operation, reboot or physicalwrite performed. Await
user flash/boot evidence, then inspect decoderkernel/rootfsck/firmware/thermals,
manual guardedtegra activation and bounded8frameMPEG2 correctness test within
attended update scope. Preserve remediated boot-server.img rollback, never old
rwdecoderimage. Shutdown-cycle tests remain paused, unrelated firmware/internal
partitions unchanged. Release manifests remain immutable historical metadata;
flash_authorized:false in build proofs describes build-time state.


## Jellyfin NVIDIA guide applicability review — 2026-11-13

User supplied https://jellyfin.org/docs/general/post-install/transcoding/hardware-acceleration/nvidia/ . Read current guide: proprietary NVIDIA driver plus
NVENC/NVDEC(CUVID)/CUDA APIs, libnvcuvid/libnvidia-encode and nvidia-smi; FFmpeg
package alone does not supply driver. Current Shield mainline experiment instead
uses tegra DRM/Host1x with experimental VA-API backend. The common NVDEC engine
name does not make the userspace interfaces interchangeable. Do not infer this
guide enables our Tegra setup by installing generic driver packages or selecting
Jellyfin NVENC. NVIDIA now documents SDK support for newer Jetson Thor, so avoid
a universal all-Tegra/all-Jetson unsupported claim based on older forum replies.
Our Tegra210 mainline stack still lacks the proprietary CUDA codec interface.
Useful acceptance principle: test actual FFmpeg transcode/decode execution and
codec support, not advertised flags. First next step remains bounded MPEG2
hardware decode+CPU hashes, then assess VA-API/Jellyfin integration separately;
no encode/HEVC/HDR acceleration claim. No change to current decoder kit needed
from this guide; no live driver/package/service change performed. Awaiting user
Windows recovery flash/decoder boot for approved update.


## Bootloader reboot command correction — 2026-11-13
User ran sudo systemctl reboot bootloader and systemd rejected Too many arguments;
no reboot occurred. Live systemd257.13 help confirms --reboot-argument=ARG.
Correct command: sudo systemctl --reboot-argument=bootloader reboot . Supersedes
earlier positional-argument instructions. Command supplied for user operation;
agent performed only read-only help/version inspection. Await decoderflash/boot.


## First attended hardware decoder attempt — 2026-11-13

User confirmed decoder boot after approved recovery transition. Strict-key SSH
PASS:7.3.3-shield-decoder,rootrocmdline,Jellyfinbootmasked,matchingtegra module.
Initialfailedshield-capture-bootservice15stimeout (oldUSBunit) remediedwith
RAM-only60stimeoutoverride,restartPASS/zero failedunits. Sourcealready60s.
Bootlogs show EXT4 recoverycomplete BEFOREdriveractivation and damaged system+
userjournals rotated; rootfsck reports success,not proof priorcleanunmount.
Preserve this separate reboot/storage issue; norepair/vacuum/GPTwriteperformed.

Attended manual sudo modprobe --ignore-install tegra_drm PASS. Waitedforasync
registration:card1+renderD128,render sysfsowner /sys/module/tegra_drm. Nouveau
stillunloaded. Kernel initialized tegra1.0.0; SORmissingoutputdefinition noted
withdisplayheadsdisabled. No newIOMMUfault/reset/engine timeout inpostchecks.
CPU8framefixture smokePASS (1.56sincludingstartup,not throughput).
FirstVAAPIattemptfailedinitializationwithoutsoftwarefallback. Verboseprobe
foundJellyfinlibva2.24hardcodeddriverpaths ignoring LIBVA_DRIVERS_PATH;
Jellyfinupstreamdocker-build.sh explicitly patches this secure_getenv expression.
Local/private env LD_LIBRARY_PATH insufficient:ldd showedbundledJellyfinlibraries.
Per-testsubprocess LD_PRELOAD absoluteprivate libva/libva-drm/libdrm confirmed
lddusesprivatecopies; no global linker/package/library replacement.

Withprivateoverride,FFmpegVAAPI processEXIT0 and explicit hardwareframes+
hwdownload produced exactly8framemd5rows, but(size,hash)comparison FAIL against
CPUreference. STOPPEDfurthercodec/hardware submissionsatcorrectnessgate.
Noactualdecodedframehashesretainedbyoldgenericmismatch exception; donot invent
pixelcomparison/rootcause. Newsourceharnessprintsboundedactual/expected rows,
command+stderr onmismatch andhardware_verified:false forfuturedeliberatediagnosis.
Do notenableJellyfinacceleration/claimcorrectdecode/advanceH264/HEVC/benchmark.
No driverunload,reboot,clock/powerwriteornewflash. tegra_drm remainsloaded;
Jellyfinremainsintentionallybootmasked. Posttest44..44.5C,zero failedunits,
root2.7GiBfree. Host monitorsbounded;shortattemptlogs mayempty becauseSSH
monitor startupnotcompletedbeforerunended; postdmesg/temperaturechecks retained.
Evidenceprivate decoder-driver-activation,decoder-mpeg2-{cpu,vaapi,postcheck},
decoder-vaapi-init,decoder-private-vaapi-{smoke,postcheck}-20261113 logs.

Changed debian/decoder-smoke.py withperprocessprivateLD_PRELOAD andmismatch
receipts; newunitregressionverifiesno success on mismatch,retained hash/size
andstderr evidence,explicit hardwaredownload andunchangedparentenvironment.
Targeted2testsPASS. Initialfull83tests1error(bootcapturefakerootownership);
retrywithFAKEROOTDONTTRYCHOWN=1 running84tests, finalreceipt tofollow.
ImmutableWindowskitandreleasefiles unchanged; sourceharnessfix was executed
viaSSHstdin only. Needuserspace/outputdiagnosis next beforemorehardwaretests.


Decoderpostattemptfinalverification: FAKEROOTDONTTRYCHOWN=1 bashdebian/test.sh
PASS84tests16.480s. FinalreadonlySSHzero failedunits,thermal/storageguardactive,
tegra_drmloaded,Nouveaunotloaded,Jellyfinmasked-runtime,root2.7GiBfree,/tmpempty,
42.5..46C. No morehardwaredecode attemptsafterframereference mismatch.
Host/sourcefixesdo notalterimmutableWindowskit; upcomingdiagnosticrunmustuse
updatedsourceharnessifrequested/approvedatnextgate.


## MPEG2 mismatch diagnosis and isolated fixes — 2026-11-13

User approved further diagnosis; supplied NVIDIA NVDEC programming guide and
asked about NVENC. Current mainlineTegra stack still lacks proprietary CUDA codec
API; SDKguide explicitlysupportsnewerJetsonThor,so do notclaimallJetsonunsupported.
NoNVENCtest/enablement. See debian/DECODER_PIXEL_DIAGNOSTIC.md for readablefull
evidence,source references,commands/artifacts and nextgates.

Capturedsame8frame128x72NV12 CPUandVAAPI output:110592byteseach,explicit
VAAPIhardwareframes/hwdownload andTegra driverconfirmed,FFmpegexit0. Original
worstYerror45/UV242,notrounding-only. FoundVAzigzagmatrixcopiedintoNVD EC raster
fields; isolatedmatrixfix reducesYerror<=2. RemaininglargeUVerrorsonlybottom4rows.
Rejectedcoded-height72->80trial(no improvement). GEMmappingdiagnosticconfirmed
vaCreateImagealloc27648bytes whilepitch256/chromaoffset20480advertised;last
visibleUVrowsbeyondallocation. SeparatepaddedNV12layoutfixalloc30720withoverflow
checksremoveslargeartifacts. CombinedcandidateYmax2/UVmax3;only2UVsamplesof36864
differby3. CPUint/simple/simpleauto/faaniIDCTcomparisonsnotbitexact;rounding
plausibleunproven. OriginalstrictreferencehashgateSTILLFAIL; no tolerancepass
invented,noH264/HEVC/encode/stress/throughput/Jellyfinenablement.

Candidatebuild build/decoder-research/vaapi-mpeg2-fixed;SHA256
f80b3a51e77c400e7f7aac165c1748d962e704289e07b96383a0affcd8c8a6d4.
Newsourceheaders,experimentalpatches0002/0003andseparatebuilderpreserveoriginal.
Full86testsPASS17.064s withFAKEROOTDONTTRYCHOWN=1; nativeindependentmatrix/layout
oracles,AArch64loaderandmocklifecyclePASS. Initialallocationpatchmalformedhunk
failedbeforecompile;preservedfailedoutput,regeneratedpatchandbuildPASS.
Candidatesonlytemporary/tmpDSOs;allremoved,installeddriverSHA05dc2863...unchanged.
No kernelreflash/moduleunload/reload/globalLDconfig/packagechange. Currenttegra
loaded,Nouveaunotloaded,Jellyfinbootmasked;zero failedunits,thermal/storageguards
active,42..45C,root2.7GiBfree,/tmpempty;no newkernelfaults. Device logsprivate.
Oldreleasesimmutable. Nextrequiresindependentconformancecriteria/broaderbounded
fixtures beforepersistentpromotion orclient/Jellyfinintegration.


## Additional MPEG2 fixtures and NVENC implementation start — 2026-11-13

User requestedcontinuedwork,thenaskedaboutNVENCandwhetherwecancreate missing
drivers/integration. See debian/NVENC_RESEARCH.md and updated
debian/DECODER_PIXEL_DIAGNOSTIC.md for reviewable detail.

Fournew8frameMPEG2fixturetests withtemporarycombinedDSO:flatgray128x72exact
CPUmatch;allI128x80maxerror1;custommatrix130x74allImax1;I/B/B/P/B/B/P/P176x96
max2. Expectedframe/bytecounts,no newkernelfaults,temps<45C;tmpfscapturesremoved.
Fullcommands/fixtures/rawoutputs under build/decoder-research/mpeg2-fixture-matrix-20261113.
H262AnnexAaccuracyrules applyspecificIDCTcoefficientconditions,notarbitrary
fullvideoCPUvsHWthreshold. Roundingexplanationstronger,but noformalconformance
claim;originalexactreferencegateFAIL remainsreportedseparately.

NVENCreadonlyaudit:FFmpegadvertisesnvencwrappers,butDTenginedisabled,no bound
TegraNVENCdriver/nvhostmsenc/videoencoderdevices,andCUDA/NVENCODElibrariesabsent.
Boundedoneframeh264_nvencprobeFAILCannotloadlibcuda.so.1,exit255,nopackets.
Noengineactivation/packageinstall/clock/power/reboot/flash. Firmware available
onhostonly;DTbinding+blobdoesnotprovideencoder.

Startedactualsourceprototype prepare-nvenc-prototype.py:generatesguardedT210
NVENCdraftfromreviewedNVDEC/Falconplumbing,separate build/nvenc-research/host-prototype.
PASScompilewithexactAArch64kernelobjectflags;baselinekernelhashesunchanged.
NVENCfirmware121088bytesvalidFalconv1envelope,boundedsections1280code/512data.
Notboot/ABIproof. Draftnotregistered/installed/nobootimage;probedefaultoff,
legacyopen/submissionEOPNOTSUPP;newUAPI/firewallandNVENCregister/powersequence
needexplicitreview. Inheritedplumbingnotverifiedencoderimplementation. Public
C9B7NVENCheadernotautomaticallyT210compatible. NextsourcegatefirmwarecommandABI,
relocationbounds/firewallandbothHost1xAPIpaths;onlythenkernel/profilebringupplan.
UserspacecoulduseVAAPIencodeorFFmpegTegraencoderwithoutrecreatingCUDA,but
noneimplemented. Full88testsPASS22.175s(includingfirmwaremalformed/boundaryand
prototypeguardtests). NoNVENCencodedframeyet.

Livefinal:decoderkernel,tegra_drmloaded,Nouveaunloaded,Jellyfinmasked-runtime,
zero failedunits,guardsactive,42..45C,root2.7GiBfree,/tmpempty,installeddriver
SHA05dc2863...unchanged. Existingreleaseartifactsunchanged.


## NVENC bootstrap integration — 2026-11-13 (latest)

PASS: host-only prototype now guards both legacy and modern Host1x channel APIs
before PM/resources, with modern submit denied before fence/buffer work. Initial
legacy-only guard was insufficient and is superseded. All 28 Tegra DRM objects
rebuilt and linked into an isolated ARM64 relocatable aggregate; no installable
module/image or live change. Experimental config defaults off, probe defaults
off, NVENC user channels always denied, inherited maximum-clock request removed.
Baseline kernel artifacts preserved. Builder: debian/prepare-nvenc-bootstrap.py.

Identified NVIDIA historical NVENC 5.0 header and vendor T210 generation source.
Native and ARM64/QEMU layout assertions PASS via debian/check-nvenc-abi.py;
512-byte H264 setup, magic d0b70006. Firmware literal agreement is consistency
evidence only; firmware boot/command ABI and encoding remain unverified.

PASS: FAKEROOTDONTTRYCHOWN=1 bash debian/test.sh — 90 tests, 16.786s.
Two new tests exercise generated legacy/modern C open paths and submit ordering.
Initial mock compile failed unused-variable warnings; fixed mock argument use,
then both tests and full suite passed. git diff --check PASS.
Receipts: build/nvenc-research/bootstrap-integration/BUILD.json, ABI-CHECK.json,
regression-bootstrap.log. Details: debian/NVENC_RESEARCH.md.
Next: review Falcon lifecycle and encoder command/address/buffer validation,
then prepare an isolated attended test kit. No hardware encoder output yet.


## NVENC input buffer validation — 2026-11-13 (latest)

Implemented host-only linear NV12 input planner/32-byte descriptor serializer
in debian/shield_build/nvenc_buffers.py. Dimensions, macroblock padding,
256-byte offsets, allocation ranges and shifted-address overflow checked.
No uploader, tiled reconstruction surface, Host1x command or hardware access.
Five new tests PASS. Official NVIDIA C structure and Python bytes agree on
native and ARM64/QEMU via python3 debian/check-nvenc-abi.py: PASS.
Full FAKEROOTDONTTRYCHOWN=1 bash debian/test.sh: 95 tests PASS, 22.188s;
receipt build/nvenc-research/regression-buffer-layout.log. git diff --check PASS.

Bootstrap review: common modern Falcon covers scrub/DMA/IRQ/context/start0,
but T210 NVENC reset/power ownership and readiness remain unresolved. Vendor
L4T explicitly requests poweron_reset. Pinned 2021 NVIDIA directory lacks a
D0B7-specific method header; finding another authoritative source remains open.
No guessed submission commands, kernel activation, device changes or flash.
Next: verified NVENC5 methods, tiled reconstruction and modern reset/power design.
Details and evidence table: debian/NVENC_RESEARCH.md. Still no encoded frame.


## NVENC padded input and reset review — 2026-11-13 (latest)

Implemented host-only pad_nv12(), with edge luma/UV-pair/row replication across
all allocated padding. Added synthetic input fixture builder, refusing overwrite:
python3 debian/prepare-nvenc-input.py. Receipt under
build/nvenc-research/input-fixture/INPUT.json. Three new tests check explicit
padding contents, all active rows and malformed frames. Full suite PASS:
FAKEROOTDONTTRYCHOWN=1 bash debian/test.sh — 98 tests in 22.296s.
Native/ARM64 ABI comparison PASS; git diff --check PASS.

Reset review correction: current PMC generic power-domain callback already
asserts/deasserts reset around MPE power-up and performs Tegra210 MBIST handling.
Missing direct client reset does not establish missing power-on reset. Avoid
duplicate reset ownership; runtime-PM attachment/initial-on state still unproven.
Official cld0b7.h inspected: class ID only, no command definitions. Saved hash
and concrete source review in debian/NVENC_RESEARCH.md. Encoder methods and tiled
reconstruction remain open. No Shield/device changes, firmware boot or encoding.
Regression receipt: build/nvenc-research/regression-input-padding.log.


## Repository migration — 2026-11-13 (latest)

User requested all Debian project files in ~/development/debian-on-shield.
Canonical workspace is now <repo>.
Moved the complete working tree, including shared upstream build dependencies,
build/releases/vendor artifacts, backups and private device-info, by same-filesystem
rename. Destination Git metadata and origin git@github.com:andromeda306/debian-on-shield.git
preserved. No commit or push performed. Original source Git metadata is archived
inside .git/workspace-migration-20261113/source.git; destination's original README
and migration inventory are in the same archive directory. All entries verified.
The earlier workspace path remains an external compatibility symlink
because build commands, absolute symlinks and historical receipts use that path.
Do not remove it until those generated dependencies have been rebuilt/reviewed.
README now identifies the active Debian project and links its instructions.
Private device-info, build, vendor and backups remain ignored by Git.

PASS: full local suite from new canonical directory, 98 tests in 22.330s
(FAKEROOTDONTTRYCHOWN=1 bash debian/test.sh). Receipt:
build/nvenc-research/regression-after-migration.log. Native/ARM64 NVENC ABI checker
PASS from new location; git diff --check PASS. No Shield changes.
Continue NVENC work from this repo; latest encoder state above remains unchanged.


## Debian-only repository cleanup — 2026-11-13 (latest)

Removed legacy desktop installers/patches, distribution-specific package recipe,
old research/benchmark/docs trees, old project notes and unused device-management
scripts/tools from the working tree. Retained only shared hardware support used
by Debian: source fetch, U-Boot/kernel/payload builders, board patches, thermal
runtime and the boot/recovery data helpers. Build helpers now load the Debian
profile by default; legacy desktop user validation and unrelated firmware/rootfs
pins were removed. README, contribution guide and PR template are Debian-only.
Canonical paths in Debian docs now point to ~/development/debian-on-shield.
Original copyright attribution in LICENSE remains intact.

Removed material and pre-cleanup source/docs snapshots are outside the repo at
<archive-dir>/shield-legacy-cleanup-20261113; MANIFEST.json lists
removed entries. Original source Git metadata and destination README from the
migration were moved there too, under removed/.git/workspace-migration-20261113.
The destination origin and existing commits are unchanged; no commit/push made.
Ignored Debian build artifacts/private diagnostics remain in place. Historical
raw build receipts retain original paths; external compatibility link remains.

PASS: full regression suite, 98 tests in 16.583s; receipt
build/debian-tests/clean-repo-final.log. Earlier cleanup pass: 98 tests,22.506s.
Native/ARM64 NVENC ABI check PASS (build/nvenc-research/abi-clean-repo.log).
Shell syntax and git diff --check PASS after removing an extra EOF blank line.
Source/docs brand scan finds only the required LICENSE attribution. No device
changes. Continue NVENC command-method and tiled reconstruction research.


## README project-status summary — 2026-11-13

Added dated, reader-facing README sections for working hardware/server features,
known failures and unconfirmed behavior, and active NVENC/decoder/reliability work.
Separated working server profile from last recorded decoder experiment with
Jellyfin intentionally masked; retained exact-hash decoder failure, absent NVENC
output, VM-only Samba scope and unresolved storage/reboot reliability.
Documentation-only change. README local links and git diff --check PASS.
No new runtime tests or hardware checks; 98-test result cited is the existing
clean-repo-final.log result, not a fresh run.


## NVDEC continuation — 2026-11-14 (latest)

Resumed at 06:07 local time after requested00:40window. Clock checked intermittently;
no tool exposes account quota remaining/reset, so no reliable5%trigger exists.

Implemented compare-decoder-pixels.py: offline bounded raw NV12 SHA256/exact gate
plus per-frame/aggregate Y/U/V signed histograms, MAE/RMSE/PSNR and max errors.
Seven tests cover errors, chroma order, frame boundaries, sizes and FIFO refusal.
Reanalyzed all five old captures; exact failures are not converted to tolerance
or conformance passes. Reports build/decoder-research/pixel-reports-20261114.

Built separate vaapi-image-guarded candidate with patch0004: validates image
format/rectangles/destination bounds, rejects tiled DeriveImage, initializes
NV12 descriptors, corrects12bpp, retires image/buffer handles and checks lookup
bounds/types. ARM64 allocation-only mock validates failure paths and64 repeated
create/destroy cycles without map/channel/engine ioctls. Initial status-constant
compile failure corrected; failed output retained. Full106testsPASS23.629s.
Candidate SHA359e17bf0f72237bd37383b4178a27e733d1015be73c72f33537d3b9d75ffce4.

Authorized existing bounded MPEG2 diagnostic repeated over strict-key SSH on
already-running decoder kernel; temporary candidate in /tmp only,20s/2MiB/75C
limits, no module loading/flash/reboot/clock change. Original8frame128x72 and
four prior fixtures all output byte-identical to previous corrected backend.
Exact CPU gate stillFAIL originalY/U/V2/2/3; gray exact; allI/custom1/1/1;
IPB2/2/2. No new kernel faults; temps<=45C, expected raw sizes. Device temporary
files removed. Installed originalDSO05dc2863... unchanged, thermal/storageguard
active, Jellyfinmasked-runtime,zero failedunits,root2.7GiBfree,/tmpempty.
Receipts under build/decoder-research/image-guards-hardware-20261114 and
image-guards-matrix-20261114; postcheck.log records final live state.

Next: validate slice struct sizes/source ranges, parameter arrays/partial slices,
CreateBuffer arithmetic, surface sizing and general object lifecycle before
broader workloads. Conformance, H264/HEVC and Jellyfin acceleration remain gated.
Readable detail: debian/DECODER_PIXEL_DIAGNOSTIC.md; README status updated.


## NVDEC buffer preflight — 2026-11-14 (latest)

Implemented decoder-buffer-bounds.h and patch0005 in separate buffer-guarded
candidate. CreateBuffer checks wide size/count product and64MiB cap before
handle publication; RenderPicture preflights parameter lengths and slice ranges,
bounds submission size/count, rejects unsupported arrays/partial slices/multiple
slice batches. Begin/Render/End picture readiness guards stop incomplete work
before engine open. Failed GEM map now returns error before memset(nullptr).
This is a deliberately limited supported subset, not full slice handling.

Actual ARM64 mocked entrypoints test malformed/overflow/range cases without
hardware. A valid pair intentionally fails mock mapping cleanly, no engine call.
Native wide-arithmetic range/product oracle PASS. Prior image API/loader tests
PASS on new DSO. Initial patch failed missing upstream EOF newline marker;
corrected, failed output preserved. Full108testsPASS17.940s; log
build/decoder-research/regression-buffer-guards-20261114.log.
DSO b4ae1c3aeb09a268b3089ae75f3567a3eafea55216a31a26bc1c81a3104c7f67.

Repeated only the same five previously reviewed small valid MPEG2 fixtures on
Shield with temporary DSO,20s/2MiB/75C gates. All byte-identical to prior corrected
backend. OriginalexactCPUgateFAIL2/2/3; flatgrayPASS; othermaxima1/2unchanged.
No new kernel fault; peak46.5C. No malformed hardware tests, module activation,
flash/reboot/clock change or persistent driver install. Tempdirs removed;
original05dc2863...DSO unchanged, Jellyfinmasked-runtime, guardsactive,
zero failedunits,root2.7GiBfree,/tmpempty (postcheck.log).
Receipts: build/decoder-research/buffer-guards-hardware-20261114 and
buffer-guards-matrix-20261114. Readable details DECODER_PIXEL_DIAGNOSTIC.md;
README now records108tests and buffer checks. Next: surface sizing and partial
allocation cleanup, general object lifetime, additional slice layouts and
formal MPEG2 correctness. H264/HEVC/Jellyfin acceleration remain gated.


## Surface allocation and cleanup — 2026-11-14 (latest)
Continueddecoderwork;shutdowncyclesremainpaused. Separate surfacecandidate
patch0006/header nowchecksNV12dimension/pitchnarrowing/countandallocationbudgets
64surfaces/64MiBeach/128MiBbatch;validatesattributes;publishesIDsatomicallyper
batch,unwindspartialGEMfailures,actuallydestroysurface/bufferpairs,rejectsduplicate
andstalehandles. ObjectcreationusesRAIIuntilslotpublication. No globalmemoryquota,
slotrecyclingorfullcontext/buffer/thread/exportlifetimesclaim.
DSOe497a8fe15560e63b48a5cc6b4de2606f0b2bc13dfb14a731056156b2d442d8f.
Hostwideoracles+actualARM64mockedAPItestPASS:thirdallocationfailureunwindsprior2,
outputIDsunchanged,128allocate/destroyloopsbalanced,noenginecalls. Allprior
image/buffer/loader/APIchecksPASS. Full110testsPASS17.757swithloopback/ptrace;
initialrestrictedsuitefailed8sockets+1PRootpermission,recordedseparately.
SSHdefaultsocketblocked;authorizednetworkescalationallowedread/checks.
LIVE fivepreviouslyreviewedvalidsmallMPEG2fixtures only,temporaryDSO/tmp,
20s/2MiB/75Cgates. Allhardwareoutputsbyte-identicaltopreviousbufferbackend.
OriginalexactCPUgateFAILY/U/V2/2/3;grayexact,allI/custom1/1/1,IPB2/2/2unchanged.
Nonewkernelfault,peak47.5C,noactivation/reboot/flash/persistentinstall. Tempdirs
removed,originalinstalled05dc2863...unchanged,Jellyfinruntime-masked,guardsactive,
zerofailedunits,root2.7GiBfree. Receipts surface-guards-hardware-20261114 and
surface-guards-matrix-20261114;fulltestlogregression-surface-guards-final-20261114.log.
Next:context/generalbufferlifetimes,objectslotgrowth,exportedreferences and
formalMPEG2correctness. H264/HEVC/Jellyfinaccelerationstillgated. See readable
DECODER_PIXEL_DIAGNOSTIC.md;allmalformedinputtestsremainhostmockonly.


## Context/application-buffer cleanup — 2026-11-14 (latest)
Separate lifetimecandidate patch0007 nowretirescontexts/releasesownedGEMs,
retiresapplicationbuffers/freesstorage,protectsimage/surface-ownedbuffersfrom
wrongAPIdeletion,andtracksmapsagainstprematuredestroy/unmatchedunmap.
CreateContext/Buffer catchhandlepublicationbadalloc. Nogenerationawaretable
reuseyet;concurrent/mappedimage/exportlifetimesremainopen.
ARM64mock512retirementcyclesandallpriorAPIgatesPASS;full111testsPASS23.716s.
DSOce17d1fb88fa32db37c6a2f2e187913a6f2001f9e64842a8b7b47ac678e394ab.
LIVE samefivevalidsmallMPEG2fixtures under20s/2MiB/75Cgates,tempDSOonly:
allbyte-identicaltopriorsurfacecandidate,no newfault,peak46C. ExactCPUgate
originalFAIL2/2/3,grayexact,othersmax1/2unchanged. Noactivation,flash,reboot,
clockchange,persistentinstall;tmpremoved,original05dc2863...unchanged,
guardsactive,Jellyfinruntime-masked,zero failedunits,2.7GiBrootfree.
Receipts lifetime-guards-hardware-20261114,lifetime-guards-matrix-20261114;
regression-lifetime-guards-20261114.log. Next generation-awarehandle-tablegrowth,
mappedimage/exportlifetimeandformalMPEG2correctness. H264/HEVC/Jellyfingated;
shutdowncycleworkremainspaused.
Userrequestedcommits/pushesatcompletedmilestones;checkpointcuratedsource/tests/
handoffonly,neverprivatecaptures,keys,firmwareorimages. Verifyremoteafterpush.


## Bounded handle index milestone — 2026-11-14
Patch0008/headerindexesonlyliveobjects;monotonic32bitIDsneverreused,safelyfails
beforewrap/reservedID,65536liveobjectcap. Peakliveindexmetadatabounded,notglobal
GEMbudget. CreateImagepublicationtransactional,calleroutputpreservedonfailure.
Host200kindexcycles/exhaustion/staleIDs,andARM64capacity+100kretirementsPASS;
all113testsPASS24.687s. DSO2491e9e65db6d198459dee7a4e70bdd51bed90ace47b3a526070715d48f1d50a.
LIVEsamefivevalidfixturesbyte-identicaltopriorlifetimecandidate,no newfault,
peak46.5C. ExactCPUgateunchangedFAILoriginal2/2/3;grayexact. Noactivation,
persistentinstall,flash,rebootorclockchanges. Privatehandle-guards-hardware-
20261114/handle-guards-matrix-20261114 receipts. Nextmappedimageprotection;
codec/conformancepromotionnotclaimed. Shutdowncycleworkremainspaused.


## Mapped ownership and tiled-chroma fix — 2026-11-14
See AGENT/CURRENT_GPU.md for curated lateststate. Patch0009 guardsmappedimage
release/devicewrites;realARM64anonymous-mapshim provesretention/unmap andno
engineIOCTL,all114testsPASS. Existing5validHWfixturesunchanged.
Hostreview3officialFATEsamples CPUstrict8framesPASS;twointerlacedNOTonhardware.
Progressive716x236sample initiallyfaultedSMMU,errors199/138/130despiteFFmpegexit0;
stoppedsubmissions. Fullfailedrecord retainedindependent-progressive-hardware-
20261114. SourceverifiedGOB2planeheight16:chroma120needs128rows,allocation
276480/page278528shortof282624. Patch0010 tiledhelperfixesinternalallocation
only;linearimagesunchanged. Nativefootprintoracle+actualARM64allocationobserver
PASS;all116testsPASS19.199s. DSO b5a40c04417b7eff0bad493de65e723da0323e424c09fad5349f26c85dfc9bf5.
Originalfixtureunchanged,thenoneindependentretry no newfault/messages,errors3/2/1;
otherfourvalidfixturesunchanged. ExactCPUgateFAILremains;notconformancePASS.
Postcheckshealthy,2.7GiBfree,guardsactive,Jellyfinmasked,installedoriginalunchanged,
alltmpremoved,noload/reboot/flash/clocks/persistentinstall. Fullreceiptsunder
tiled-guards-* andindependent-progressive-tiled-20261114;hostsource/samplehashes
underfate-source-review-20261114. Nextfirmwarestatus/errorpropagationandMPEG2
conformance;H264/HEVC/encodinggated. Shutdowncyclespaused.


## Firmware status and reference checkpoint — 2026-11-14
Patches0011/12clear/readstatusperjobafterbothwaitpaths,pin56byteABI,checkMPEG2
macroblockprogressanderrorfields;missing/partial/errorreportsbecomeVAerror.
Validtracesopt-in,notpermanentper-framelogspam. Othercodecexecutionrefused.
HostinjectionsandactualEndPicturebodymockpropagationPASS. Statusnotproven
universalSMMUdetector;kernelmonitorrequired. Patch0013preflightsreference
geometry/storageandboundsH26416entryarray;malformed17/255hostmockonly,noH264HW.
All123testsPASS19.530s. FinalDSOebb60e8773f1a8cc0bdda2b5819f8652c1faf7d1e0d00ff532371718a9b9b57b.
SixvalidMPEG2inputsunchanged,cleanstatus/kernel,originalinstalledDSOunchanged,
guardsactive,Jellyfinmasked,2.7GiBfree,temps43..47.5C,tmpclean,noreboot/flash.
Telemetryrevealed13decodecallsfor8outputsindependentclip;initial8recordassert
failed,correctedreporthonestcounts. Existingexecutiongatesheld;nextpacket-bound
inputbecauseoutput-framecapdoesnotboundsubmissions. Traceparserbudgetpost-run.
DefaultSSHsocketrestricted;authorizednetworkretryworks,devicehealthy.
Receiptsstatus-audit-hardware/status-guards/reference-guards/independent-progressive-
status/reference-20261114. No broadconformance/H264/HEVC/Jellyfinpromotion.


## Packet-bounded fixture and DC controls — 2026-11-14
Userauthorizedcontinueafterstatuscheckpoint,pushed95a9c2c. AddedCPU-onlyregular-
filefixtureprepunderbuild:copylimitedpackets,probewholeinputandstrictCPUdecode,
progressive8bit420 stablegeometry/norepeats/keyframe/counts/raw2MiB gates;
20schild/filelimits,noimplicitGPU/device/network. RealQEMUintegrationPASS;
all126testsPASS26.320s. ShortenedprogressivefixtureSHA
6b17947ebe9aba29fba4c3246215e2708bcaa738e5bf1494518f2c235c5a5dc3:
wholeGPUinput(nooutputcutoff,-xerror)8calls/8outputs,complete675/675,no newfault,
maxpixelerrors3/2/2;deviceCPUequalshostreference. DerivedclipdifferentEOForder
fromold8output/13callrun,notbytecomparisonagainstoldclip. Inputboundnotuniversal
hardwarequota;keepallruntime/posttracegates. Continuedblack/white/red716x236
all-intraDCcontrols:hostuniformYUV16/128/128,235/128/128,81/90/240;allGPUexact
CPUreferences,8calls/statuscomplete,nofault,peak45C. No conformancepromotion;
complexexactgateFAILstill. Sourcecandidateunchangedebb60e...;installedoriginal
unchanged,guardsactive,Jellyfinmasked,zero failedunits,2.7GiBfree,tmpclean,
noactivation/flash/reboot/clocks. Receipts packet-bounded-*,dc-control-fixtures-
20261114,dc-controls-hardware-20261114. NextMPEG2correctness/picturemodecoverage
beforebroaderloads. H264/HEVCremainseparategates,shutdowncycleworkpaused.

Final packet-fixture source validation PASS:126tests20.442s after integer-only budget rejection checks; log regression-packet-fixture-final-20261114.log. Firmware/reference checkpoint95a9c2c pushed; packet/DC milestone ready for source-only commit.


## Independent MPEG2 basis checkpoint — 2026-11-14

PASS: host-only fixed128x80/eight-I-picture generator and mathematical IDCT
reference added; 63 AC positions at +16/-16/+63/-63, explicit mismatch control,
no clipping. Separate60-digit Decimal cosine oracle agrees within1e-11.
Strict full CPU review:8packets/8frames/122880bytes; QEMU/deviceCPU identical.
PASS: bounded live DC and AC runs with existing temporary reference-guarded DSO
(ebb60e...):8decodecalls each,40/40macroblocks each,zero errors/no new kernel
messages,peak44C. DC exact. AC exact FAIL: CPU/ideal max1/1/1 (344/64/88 samples),
GPU/ideal max1/1/1 (1769/385/425),GPU/CPU max1/1/1 (1793/337/433).
This supports rounding for this subset, NOT standards conformance or explanation
of all predicted-video differences. No H264/HEVC/encoding/Jellyfin promotion.
PASS:132tests22.338s; regression-basis-final-20261114.log. Earlier131tests22.520s
before Decimal oracle. No failed build/test in this checkpoint.
Receipts build/decoder-research/basis-host-20261114,basis-hardware-20261114.
Postchecks:installed original driver unchanged,guards active,Jellyfinruntime-
masked,zero failedunits,2.7GiBfree,/tmpclean. No reboot/flash/module/clock change.
Shutdown tests remain paused. Details and reproducible commands:
debian/MPEG2_BASIS.md. Next extend independent coverage to quantization/picture
modes on host, audit remaining shared/exported lifetimes; new hardware scope
requires CPU-valid bounded inputs and all existing gates.


## Picture variants and export guard — 2026-11-14

PASS: five host-generated progressive MPEG2 variants isolate asymmetric matrix,
nonlinear quantization,alternate scan,DCprecision3,intraVLC1. Strict whole CPU
review8packets/8frames/122880bytes each; host/deviceCPU exact. New isolated
export-guarded candidate848c4e9cc83bb6a8ff5b27e4b552b7a2ed6ce1b4d6eb6c4b53ae304ff9dd7fcb
usespatch0014:refusesbad inherited DMA-BUF descriptor (FourCC asmodifier,
uninitializedfields),noFD/outputsideeffects;explicitVICdownload retained.
ActualARM64exportmock andall8priorAPIchecks,loader/lifecyclePASS.
LIVE7boundedvalidruns (priorDC/AC+5variants):8calls/40of40macroblocks each,
zerostatuserrors/no newkernelmessages,peak45C. Baselinepixelsunchanged.
AllACCPU/ideal,GPU/ideal,GPU/CPU maxima1/1/1;exactgatesFAIL,notconformancePASS.
PASS135localtests33.386s,noskips;regression-modes-export-20261114.log.
Receiptsmodes-host-20261114,modes-hardware-20261114,export-build-20261114.log.
InstalledoriginalDSO/releasesunchanged,guardsactive,Jellyfinruntime-masked,
zerofailedunits,2.7GiBfree,/tmpempty. No reboot/flash/module/clockchange.
Shutdowncyclespaused. Nextpriority:borrowedoutput/referenceGEMpointers retained
acrossAPIcalls,earlysurfacedestruction andconcurrency needhostownership tests/fix
beforelargerworkloads;DMA-BUFinteroperabilityremainsdisabled. H264/HEVCgated.
Commands/details:debian/MPEG2_BASIS.md. No malformed hardware inputs.

Concrete commands for this checkpoint:

```sh
bash debian/build-decoder-export-guards.sh
python3 debian/prepare-mpeg2-basis.py build/decoder-research/modes-host-20261114/nonuniform --mode nonuniform
python3 debian/prepare-decoder-fixture.py build/decoder-research/modes-host-20261114/nonuniform/ac.m2v build/decoder-research/modes-host-20261114/nonuniform/ac-reviewed --rootfs build/remediated-20261113/stage
FAKEROOTDONTTRYCHOWN=1 bash debian/test.sh
```

Repeated fresh-directory host preparation for nonlinear,alternate,dc-precision,
intra-vlc. Reviewed private run-modes-20261114.py then performed sequential
strict-key SSH runs, validated status/pixels/kernel/cleanup and saved postchecks.
Builder loader/lifecycle commands added after initial build and executed directly
against the same artifact; both PASS. Prior candidate/artifacts not overwritten.

Final staged whitespace check initially rejected blank context lines in new patch
file before any commit/push. Regenerated zero-context diff against preserved
parent; kept earlier build as vaapi-export-guarded-context-patch and rebuilt fresh
vaapi-export-guarded. Build/loader/allmockchecks PASS; cmp verifies binary is
byte-identical to the hardware-tested candidate. Final build receipt:
export-build-final-20261114.log. No device rerun needed for unchanged binary.

Final fresh-build regression PASS:135tests27.310s,no skips; build/decoder-research/regression-modes-export-final-20261114.log. Earlier33.386s run retained. Fresh binary byte-identical to hardware-tested848c4e9c... .


## Picture-storage ownership — 2026-11-14

**PASS:** isolated `vaapi-ownership-guarded` candidate, SHA256
`54f1bf932221927c76d3369c84d26c5bdbefbf54241d6ffd31a181823dd6efea`.
Patch0015 retains output/reference GEM storage in17 fixed shared-owner slots per
context; replaces pins on accepted Begin/parameters and releases on teardown.
All47 entrypoints plus initialization serialize complete calls with a recursive
process-local mutex. Mapped parameter buffers are rejected; shared allocations
are constructed before publishing handles. Parent binary/main are verified.

**Reproduced failure:** old export candidate closes the output GEM after surface
handle deletion while the context retains a raw pointer. Host-only counter test
aborted as expected, exit134, before pointer dereference/engine access. Receipt:
`build/decoder-research/ownership-red-20261114.log`; not a hardware crash.

**PASS:** ARM64 allocation-only tests cover replacement/rejection/alias ownership,
16 H264 reference slots (preflight only), cancellation/termination, mapped-input
refusal,2000 threaded buffer cycles,128 reference-retirement races and a paused
allocation proving complete-call serialization. All prior API/loader checks pass.
Full suite **137 tests PASS, no skips,33.944s**; receipt
`build/decoder-research/regression-ownership-20261114.log`.

**HARDWARE regression PASS:** eight previously reviewed valid MPEG2 fixtures,
each8 calls with40/40 or675/675 complete status, no new kernel messages/faults,
peak45C. Every output byte-identical to prior candidate. Exact CPU/conformance
gates unchanged: DC exact, AC variants max1/1/1, independent clip3/2/2.
Receipts: `build/decoder-research/ownership-hardware-20261114`.

Installed original driver and releases unchanged; /tmp clean, guards active,
Jellyfin runtime-masked, zero failedunits,2.7GiB free. No flash/reboot/module/clock
change. Shutdown tests remain paused. See `debian/DECODER_OWNERSHIP.md`.
**PENDING:** aggregate memory/context budgets, faulted-DMA/timeout quarantine,
remaining picture/slice contract validation and formal decoder correctness.
Same-context API sequence coordination remains a caller responsibility. No
cross-process serialization, DMA-BUF export, H264/HEVC or production promotion.

Commands and execution notes:

```sh
# Local builds and mocks only:
bash debian/build-decoder-ownership-guards.sh
PYTHONPATH=debian python3 -m unittest discover -s debian/tests -p test_decoder_ownership_guards.py -v
FAKEROOTDONTTRYCHOWN=1 bash debian/test.sh
```

Initial build passed all prior checks and the first ownership test. Preserved
it as `vaapi-ownership-guarded-initial`, then built fresh with the additional
serialization interposer and mapped-input checks; log
`ownership-build-threaded-20261114.log`. Two focused tests PASS0.516s. No failed
candidate build. The expected red test on the old candidate used core limit0;
its QEMU abort is deliberately retained as regression evidence.

Reviewed private `build/decoder-research/run-ownership-20261114.py` derives from
the prior bounded harness and runs strict-key SSH diagnosis sequentially. Each
fixture must have current CPU review/hash/count/size,20s child timeout,2MiB file
cap,tmpfs,75C gate and before/after kernel/status/cleanup checks. It stops on any
fault or changed prior-candidate pixels. Eight cases completed; actual64 decode
calls total. Installed DSO verified unchanged by every run and final postcheck.
Parent-main verification added to the builder after initial execution and
executed independently against the same parent; PASS. Bash syntax/diff checks
PASS. No test interposer or candidate was persistently installed.


## Aggregate decoder budgets — 2026-11-14

**PASS:** patch0016, `vaapi-budget-guarded`, SHA256
`c6d56bf476044b7833fe8a9195ae7a23ae48b27a49de7d522e5f733c3436016d`.
Process-shared ceilings:256MiB page-rounded GEM requests,64MiB application payloads,
16 contexts. RAII reserves before allocation/publication, follows retained storage,
rolls back failure and keeps charges on uncertain cleanup. Not a system/RSS quota.
Native/actual ARM64 mocks cover two displays, exhaustion/reuse, retained charges,
80k concurrent reservations,100 failed creates, page rounding and failed-close
accounting. **141testsPASS28.629s,noskips**, regression-budget-final-20261114.log.
Initial missing-cerrno build and native test compilation failures corrected;
failed outputs/logs retained. No failure/quota exhaustion submitted to hardware.
**Hardware regression PASS:**8 prior valid MPEG2 fixtures,8 calls each,complete
40/40 or675/675 status,no new kernel messages,peak45C;all pixels byte-identical.
Exact/conformance gates unchanged. Receipt budget-hardware-20261114.
Installed original driver/releases unchanged,guardsactive,Jellyfinmasked,
zero failedunits,2.7GiBfree,/tmpclean;no reset/flash/module/clock action.
Timeout source finding:userspace2s wait is shorter than kernel10s job timeout;
new-submit jobs retain mapping/BO references until release. Closing a userspace
handle does not prove DMA stopped. Next latch failures/refuse further GPU work;
hardware cancellation/recovery stays unproven. See debian/DECODER_RESOURCES.md.

Commands: `bash debian/build-decoder-budget-guards.sh`; focused
`PYTHONPATH=debian python3 -m unittest discover -s debian/tests -p test_decoder_resource_budget.py -v`;
`FAKEROOTDONTTRYCHOWN=1 bash debian/test.sh`. Preserved initial missing-cerrno
output as vaapi-budget-guarded-missing-cerrno and initial passing API-only build
as vaapi-budget-guarded-api-only. Fresh final build includes actual GEM cleanup
mock; budget-build-final-20261114.log. Earlier140-test suite failed on intentional
self-move warning; final141 pass. All prior mock/loader/ownership APIs pass.
Reviewed run-budget-20261114.py and executed sequential strict-key SSH diagnostics
with the existing20s/2MiB/75C/tmpfs/status/kernel/unchanged-pixel gates.
Kernel source hashes and4KiB page config verified from kernel-candidate, no rebuild.


## Stop-on-fault backend policy — 2026-11-14

**PASS:** patch0017, `vaapi-fault-guarded`, SHA256
`e9bf1be6bc5783896e90ed804a78c09b952a52ce544611c8fac3a76ceee4bbd5`.
Sticky first-failure state covers submission IOCTL error, failed syncpoint wait
and invalid post-wait NVDEC status. Refuses later GPU allocation/mapping,
Begin/Render/End,download,sync/status success,engine open/run and submissions;
CPU buffers/cleanup work. One diagnostic, errno preserved, reinitialization does
not reset the loaded-backend state. Allocation rejection alone does not latch.
**PASS145tests29.449s,noskips**: regression-fault-errno-final-20261114.log.
Actual ARM64 mock failures test new wait/new+legacy submit/status latch; native
actual-body tests cover both waits and missing/partial/error firmware reports.
No hardware fault injected. Initial test build include/vector issues corrected;
failed outputs preserved. Native excerpt test permits legacy C-style{0} init.
**Hardware normal-path PASS:**8 prior valid fixtures,64calls total,complete
40/40 or675/675 status,no new kernel messages,peak44C,all prior pixels identical.
Exact/conformance gates unchanged. Receipt fault-errno-hardware-20261114.
Original installed driver/releases unchanged;guardsactive,Jellyfinmasked,
zero failedunits,2.7GiBfree,/tmpclean. No reset/flash/module/clock/shutdown action.
**PENDING:** actual fault cancellation/recovery and cross-process restart policy;
new process can bypass this process-local latch. No automatic recovery claim.
Next host work: supported MPEG2 picture/slice contract, H264 firmware/parameter
translation audit before any new codec execution. See debian/DECODER_FAULTS.md.

Commands: `bash debian/build-decoder-fault-guards.sh`;
`PYTHONPATH=debian python3 -m unittest discover -s debian/tests -p test_decoder_fault_guards.py -v`;
`FAKEROOTDONTTRYCHOWN=1 bash debian/test.sh`. Corrected missing xf86drm include
path in the fault-mock compile command (first correction hit the other compile
block), then missing vector in the linked test; preserved failed output dirs.
Focused native source-body test initially failed strict compiler warning on the
original C-style aggregate initializer, now narrowly allowed without rewriting
source. Full pre-errno145testsPASS29.528s; pre-errno candidate b14854ae... completed
8 normal hardware regressions under fault-hardware-20261114. Kept candidate as
vaapi-fault-guarded-before-errno; rebuilt fresh final e9bf... with error-preserving
diagnostic and explicit errno assertions. Build fault-build-errno-final-20261114.log;
final145testsPASS29.449s. Reviewed run-fault-errno-regression-20261114.py and repeated
same8 valid clips under20s/2MiB/75C/tmpfs/kernel/status/pixel gates. No induced GPU
failure, physical writes, firmware/kernel/module changes, process restart or reboot.
Final postcheck saved under fault-errno-hardware-20261114/postcheck.log.
Budget checkpoint f8b82c8 was committed/pushed before this continuation.


## H264 hardware milestone — 2026-11-14

PASS: actual user1080p/4K H264 High samples decoded on NVDEC; first8frames
pixel-exact to CPU. Separate48-frame benchmark: CPU92.0/26.4fps,
NVDEC81.1/27.4fps, NVDEC+download23.9/7.3fps. No new kernel faults; peak50C.
PASS152 local tests39.373s, no skips. Patch0018 picture/slice gate,0019 H264
reference/parameter repairs,0020 opt-in bounded hardware proof and correctly
sized coloc workspace. No production GPU acceleration, HEVC or encoding claim.
Installed driver/images unchanged; temporary files removed. See
[H264_STATUS.md](debian/H264_STATUS.md) and CURRENT_GPU.md, which supersede
older H264-disabled/host-only summaries. User requested practical results over
further open-ended testing; prioritize working Jellyfin and useful surface handoff.

Commands: bash debian/build-decoder-contract-guards.sh;
bash debian/build-decoder-h264-audit.sh; bash debian/build-h264-idr-proof.sh;
FAKEROOTDONTTRYCHOWN=1 bash debian/test.sh.
Bounded SSH Python runners transferred temporary candidate and packet-limited
AnnexB prefixes, ran strict FFmpeg VAAPI, collected per-job status/kernel deltas,
compared CPU pixels, and removed tmpfs inputs/outputs. No device firmware write.
Expected old slot-cleaner reproduction failed(exit3); repaired cleaner passed.
Old-source format warning waived only in the red reproduction test. The4K raw
comparison exceeded utility64MiB limit; equal length+streaming SHA verified exact
output instead. All six48-frame benchmark runs passed; receipts remain ignored.

Live server restoration: Jellyfin's kernel-command-line mask was generated at
boot; systemctl unmask --runtime could not remove it. Installed a boot-local
/run/systemd/system-generators/systemd-debug-generator -> /dev/null override,
then daemon-reload/start restored the existing service and resource drop-ins.
This disables the diagnostic debug generator only for this boot; the next boot
retains its original mask unless boot configuration changes. No kernel edits.
HTTP /health returned200 Healthy via Python urllib (curl is not installed).
Thermal guard active and zero failed units. Production acceleration remains none.


## Download bottleneck and direct tiled read — 2026-11-14

PASS: patch0021 isolates VIC conversion and the CPU map/unmap interval.
For48 frames:1080p VIC736.6ms / CPU470.7ms;4K VIC2730.2ms / CPU1690.0ms.
Read-only clock sampling confirms vic03 remains19.2MHz under load (34 samples),
nvdec408MHz, EMC800MHz, host1x136MHz. Initial sampling parser hit continuation
lines and recorded nothing; corrected parser requires at least5 fields. No
clock, voltage, runtime-PM, module, boot or kernel setting was changed.
Matching kernel gem.c maps CPU access write-combined, so uncached reads remain
another cost. Matching vic.c requests maximum rate at probe; why the live clock
is19.2MHz remains unresolved. Do not turn this into an unreviewed clock poke.

PASS: patch0022 + decoder-tiled-download.h bypass VIC with an explicit
SHIELD_CPU_DETILE=1 diagnostic. It converts known TegraColor two-GOB layout into
a budgeted normal-memory shadow; default path unchanged. Source layout review:
local Mesa26.2.5 nouveau/nil/copy.rs CopyGOBTegra. Visible dimensions, source
pitch and whole-plane capacities checked before any copy; padding untouched.
Native and actualARM64 tests cover tiny, cropped,1080p/4K, padding and bad bounds.
Eight frames of each real sample are byte-exact to the previous CPU reference;
no NVDEC status or kernel failures.48-frame download benchmark improves
1080p23.9->30.3fps and4K7.3->8.7fps. This is a short test, not sustained
transcoding;4K remains inadequate. Peak45C in these tests. Temporary files removed.
Candidate SHA2566c9f00d94f18e4e9ca0ad93838f45afd69e01b851041cc5e0fc37e059a59d383.
Build: bash debian/build-decoder-download-probe.sh cpu (or profile), preserved
parent required and fresh output only. Existing directories were built with
identical compiler commands before the reusable script was written; receipts
record actual source and binary hashes. Hardware receipt directories:
`download-profile-20261114`, `cpu-detile-hardware-20261114`,
`cpu-detile-benchmark-20261114` under build/decoder-research.
Next useful change is a source-reviewed VIC clock/power-management fix prepared
for a separately approved kernel deployment, or a proper device-resident encode
path. No new image or global decoder installation from this milestone.

Final validation: PASS153 tests40.022s, no skips
(build/decoder-research/regression-download-20261114.log); shell syntax and diff
checks PASS. Live postcheck: Jellyfin HTTP200 Healthy, thermal/storage guards
active, zero failed units,2.7GiB root free,/tmpempty. Installed original decoder
hash remains05dc286372829adbc5a49f265416da390cec29611055335a43e1da5d7646c204.
No ongoing monitor or benchmark remains running.

Packaging correction: patch context-only blank lines triggered Git whitespace
warnings. Regenerated zero-context patches; dry-run application verified. No
compiled source or tested binary changed.


## Faster H264 download checkpoint — 2026-11-14

PASS: widened64-byte NEON reads and optional bounded2/4 CPU workers.
48-frame download results:1worker35.8/10.9fps,2workers38.4/12.5fps,
4workers39.8/13.1fps (1080p/4K). Previous30.3/8.7.128-byte variant had no
meaningful benefit and was discarded. Exact8-frame CPU comparisons pass for
both clips and worker counts, no new decoder/kernel errors, peak46C.4K still
below real time; no encoding/production claim. Prefer2 workers for resource use.
Final8a705db0... build reproduced byte-identically by the updated build script.
Host-only VIC PLL_P-parent patch compiles; no live clock/kernel/boot change.
Full details, receipts and caveats: debian/H264_STATUS.md. Jellyfin HTTP200
Healthy, guards active, zero failed units,2.7GiB root free,/tmpempty.

Final validation: PASS153 tests39.939s, no skips
(regression-download-wide-final-20261114.log). Reproducible final build is
byte-identical to the hardware candidate. Shell syntax/diff checks PASS.
Live server remains HTTP200 Healthy, guard services active, zero failed units,
2.7GiB free,/tmpempty. No image deployment or persistent decoder change.


## Consolidation build in progress — 2026-11-14

PASS initial fresh-image offline checks,1157 decoder/doc payload entries and
ext4/GPT; PASS153 local tests41.388s. Signed ARM64 VM APT update/full-upgrade
reports256 packages and zero updates pending. Console dependencies current;
7.3.3 kernels retained intentionally (7.3.4 available, hardware unvalidated).
Initial staging failed because Samba account configuration attempted unavailable
chroot. Preserved failed output; refreshed existing factory media configuration
offline instead. First refresh VM failed before boot due missing optional PXE
ROM; disabled the unused network ROM and retried in a fresh evidence directory.
Current VM export and exact final-image tests are pending, not yet passed.
No Shield/physical USB writes. New decoder artifacts remain manual-only.


## Consolidated release complete — 2026-11-14

PASS155 local tests41.261s; final archive identity/ownership/log policy and
1157 decoder/doc hashes PASS; ext4 fsck/GPT/full partition SHA PASS. Signed APT
refresh/full-upgrade:256 packages, zero pending Debian/Jellyfin updates.
All3 exact final-image ARM64 QEMU boots PASS: headless/decoder/poweroff,
Jellyfin12.4.0 HTTP200, web200, zero failed units, unique first-boot identities,
three matching module trees, guarded drivers, root-fsck and clean shutdown.
Jellyfin readiness after guest check began132.0/127.6/130.2s respectively;
not Shield timings. Source-image free space~2.8GB. No hardware was written.

Release: build/releases/shield-consolidated-20261114T165745Z
Raw image: usb-disk-consolidated.img (4,311,744,512 bytes)
Image SHA256:3e96e22e7c643c4f15dd0ff9f41929b9090c313524f65950dd79dac2f9d180a6
ZIP: build/releases/shield-consolidated-20261114T165745Z.zip (504,477,622 bytes)
27-file manifest hashes independently verified; ZIP CRC verification PASS.
Windows Downloads ZIP and checksum copied as regular files; full SHA256
readback matches the release. ZIP SHA256:
7eaaf5641a28761c180d280fa1b794e59271e5b78f8b10ffa4b9473c79114ab2. Boot-server.img retains tested7.3.3-shield-poweroff;
7.3.4 and VIC clock proposal deferred. New full image is NOT hardware-boot tested.

Commands: python3 debian/prepare-web-console.py;
DEBIAN_OUTPUT_DIR=$PWD/build/consolidated-20261114 bash debian/build-prepared-image.sh <reviewed decoder kit>;
python3 debian/verify-prepared-vm.py <initial USB image> <package-refresh-final> --refresh-packages;
DEBIAN_OUTPUT_DIR=$PWD/build/consolidated-20261114-final bash debian/finalize-refreshed-image.sh <initial build directory>;
python3 debian/verify-prepared-vm.py <final USB image> <fresh evidence> --profile headless|decoder|poweroff;
python3 debian/prepare-server-release.py build/consolidated-20261114-final --consolidated.
Initial chroot/PXE failures and corrected attempts preserved in build logs.
155 tests include guards refusing host package refresh and out-of-build staging.
## Automatic startup investigation — 2026-11-14

Read local U-Boot p2894.c/p2894.env/defconfig, wrapper/FIT builder, historical
Fastboot size/read-back receipts and stock recovery provenance. Reviewed upstream
docs/install.md step10, which explicitly installs the USB-root payload in boot.
Ran bounded Python extraction of three consolidated Android wrappers/FIT DTBs,
compared stock header addresses, gzip U-Boot hashes, system marker and rootargs.
Initial all-address assertion failed: stock normal boot has NO ramdisk. Corrected
test compares intentional FIT ramdisk address with stock recovery and labels
normal-slot cboot handoff PENDING. Offline eligibility PASS, not hardware proof.
Receipt build/autoboot-review-20261114/REVIEW.json. Packaged unchanged server,
authenticated stock boot/recovery, verifier, review document and receipt in a
separate shield-autoboot-review release; KIT.txt gives exact output directory.
All six file hashes and archive CRC PASS. Earlier consolidated release unchanged.
No new kernel/rootfs build needed; no SSH/device/physical USB writes performed.
Source review confirms USB disabled in U-Boot, no Android selector, no forced
recovery reason for system payload, and panic/watchdog routes to Fastboot.
Next gate is consolidated recovery-slot acceptance, then specific approved
normal-boot test with Windows rollback material independently accessible.

## Supplied shutdown logs — 2026-11-16

User supplied Windows Downloads logs/{shield-shutdown,shield-bootlogs,journal}.
Latest boot is 7.3.3-shield-decoder, NOT consolidated server/poweroff profile;
command line masks Jellyfin and no Darcy PMIC handler registration is present.
Shutdown starts08:54:06 CET; capture times out08:54:26, stopped08:54:32.
Systemd reaches poweroff target08:54:32, syncs filesystems, sends SIGTERM08:54:36
and journald stops normally. No later root-readonly/PMIC completion evidence.
No root I/O error, USB-reset, panic or OOM found in this boot's kernel journal.
Capture latest.log exists (identical duplicate); script sync -f after rename is
a possible stall location, not established by logs. Do not attribute full5min
hang to the bounded capture timeout. Older archived system/user journal hash
verification FAIL, some other files PASS; keep evidence, do not delete journals.
First verification attempt failed due default temporary directory permissions;
TMPDIR=/tmp retry yields actual hash failures. Private results preserved under
build/shutdown-review-20261116. No device write, kernel change or new image.
Next: use consolidated boot-server.img via separately approved recovery flash,
confirm uname7.3.3-shield-poweroff and PMIC registration before judging that fix.
Normal boot-slot change should wait for this server-profile acceptance.

## Dashboard placement and new server startup — 2026-11-16

User verified on new deployment: uname7.3.3-shield-poweroff, Darcy PMIC handler
registered, zero failed units. Physical shutdown still PENDING; not inferred
from successful startup. User independently confirmed new SSH fingerprint.
Requested next-build UI change implemented locally: terminal immediately after
summary cards, before Network/Services and other detail blocks. Added bottom
spacing. Static unique-terminal/order assertions PASS; no runtime logic changes,
no live deployment or existing release mutation.

## Consolidated image live acceptance — 2026-11-16

PASS actual Shield7.3.3-shield-poweroff, registered PMIC handler, zero failed
units; USB /dev/sda1 ext4 root rw,noatime. Ethernet1000Mbps/full/carrier.
PASS console login/info/journal/kernel HTTP200; Jellyfin12.4.0 /health HTTP200
Healthy and public-info200. Wizard not completed: no actual media-playback claim.
Root~2.7GiB free29%used,inodes10%; /tmp256MiB empty. Journal16MiB/128MiB cap,
SystemKeepFree512MiB, rotation16MiB, runtime32MiB; no duplicate syslog forwarding.
Thermal/storage guards and shutdown capture active; NTP synchronized.
CPU/GPU41.5-45C, PLL39-42.5C, memory42.5-45.5C across samples.
Fan cooling state1/6, hwmon PWM190, reported RPM0: physical rotation/tach support
UNVERIFIED. Heavy stress deferred; do not call zero RPM a confirmed stopped fan.
No actual USB I/O/ext4 errors/panic in collected current boot logs; generic PCI
RW1C config-write warning remains. Boot fsck reports clean root.
Samba inactive by intended missing-media mount guard; no external media UUID
registered. GPU drivers absent as intended; card0 alone is not acceleration.
PASS manual shutdown-capture under12s timeout: exit0,10s,27126bytes,root:root0600.
This writes bounded diagnostic evidence only; no shutdown/reboot/flash performed.
First checks assumed rg/curl installed; both missing. Repeated with grep and
host Python HTTP requests. Existing SSH key correctly absent from fresh image;
new host key matched user's independently supplied fingerprint. Used authenticated
web API/PTYShell for checks, no persistent login key installed. Raw private logs
and known_hosts remain ignored under build/hardware-acceptance-20261116.
Next: attended actual poweroff and next-boot fsck, fan assessment before stress,
media playback/library/SSD/WiFi checks. Normal boot-slot test remains separate.

## Five-minute fan and CPU load test — 2026-11-16

PASS actual7.3.3-shield-poweroff,four CPU workers300.0s,31samples. Automatic
abort70C/inactive guard not triggered. CPU peak67.5C,GPU61.5C,PLL59C,mem58C.
Baseline CPU43C/fan2404RPM; fan reached4017RPM,cooling1->2->3,PWM190->145->125.
Tach IRQ26159->66012 by cooldown.10s after load CPU50.5C,fan2873RPM/state1.
Guard active throughout,workers stopped,zero failed units,Jellyfin HTTP200 after.
No fan/driver/clock/reboot/shutdown changes,no GPU load or long-soak claim.
Source kernel/dts/darcy.dts: invertedPWM ch3/65536ns,GPIOG0falling-edge,two
pulses/rev. Matching pwm-fan.c samples IRQ-based RPM every second. Earlier0RPM
not reproduced; exact cause unknown. No persistent fan/tach failure established.
Private receipt build/hardware-acceptance-20261116/FAN-LOAD-RESULT.json and
load-test-console.log. No ongoing load/monitor remains. Initial post-load host
HTTP attempt hit sandbox network restriction; escalated read-only retry PASS.

## Attended poweroff/restart cycle — 2026-11-16

User reports physical poweroff~15s and startup~30s; actual current kernel remains
7.3.3-shield-poweroff with registered PMIC handler. PASS USB root returned,zero
failed units,guards active,Jellyfin HTTP200 Healthy,~2.6GiB free,CPU43C.
NOT CLEAN-SHUTDOWN PASS: current kernel explicitly reports ext4 recovery required
and recovery complete before mounting root; current journald reports corrupted
system and user journals, rotating. Fsck later says clean AFTER journal replay;
that must not be misreported as no recovery. Previous journal ends at poweroff
request/D-Bus disconnect; stored shutdown capture is still manual09:18 capture,
not this shutdown. No final remount/late hook/PMIC completion log available.
Possible USB durability/shutdown sequencing/lost logging remains unresolved;
do not blame the PMIC callback without evidence (it is registered in late
SYS_OFF_MODE_POWER_OFF). No new shutdown,physical disk write or fix performed.
Private current/previous journal,kernel,info saved in
build/hardware-acceptance-20261116/power-cycle/, terminal transcript alongside.
Normal boot-slot change should wait for clean-cycle diagnosis. User timings
are observations,not instrumented service readiness/cold-boot benchmarks.

## External USB/cache shutdown investigation — 2026-11-16

Live read-only PASS: sda reports cache_type/write_cache write-through,FUA0,
manage_system_start_stop0. Boot reports NO caching mode page; write-through is
a kernel assumption,not independently verified device durability. Root remains
ext4 defaults,noatime; no explicit nobarrier. No shutdown inhibitors, runtime
watchdog1min/reboot10min. Current capture active/success,stop timeout20s.
Source sd.c only syncs SCSI cache at shutdown when WCE is set; current fallback
WCE0 can mask a device's undisclosed cache. This is a hypothesis,not proof.
max77620 callback registered SYS_OFF_MODE_POWER_OFF; no early cut action found
in reviewed patch. USB root itself does not excuse journal replay/corruption.
Do not force cache mode,inject raw SCSI/PMIC commands or move to internal storage
as a speculative fix. Next useful attended comparison: explicit journal sync
and filesystem sync before normal poweroff,retain evidence; ultimately compare
a known-good external drive while keeping identical kernel/root configuration.
No new shutdown or physical disk write performed. Initial terminal query stalled
with systemctl show paging; reran with --no-pager and per-command timeouts,all
requested outputs captured. Private evidence shutdown-diagnosis-no-pager.log.

## Synced-cycle failure and inode alias evidence — 2026-11-16

FAIL clean-cycle gate after user reports back up following explicit sync steps.
Previous journal confirms journalctl --sync request and /usr/bin/sync invocation,
but contains no later poweroff invocation/completion; do NOT assert sync finished
or normal shutdown completed from this evidence alone. Current boot again has
ext4 journal replay and journald system/user corruption rotations.
CRITICAL read-only inode result: shutdown latest.log and bootlogs current-kernel.log
are distinct non-symlink paths on same device2049/inode131081,identical SHA256,
but inode links=1. Shutdown file now has kernel text and root:systemd-journal0640,
not expected shutdown root:root0600. Separate directories have distinct inodes.
This is inconsistent namespace/link metadata; do not overwrite the anomalous
capture or repair mounted root. Preserve raw root backup and run offline fsck
against a COPY before more shutdown/load/GPU tests. Underlying cause remains
unknown: write-loss/flash/metadata damage,not proven PMIC or USB-only cause.
Private exact transcript capture-inode-review.log and synced-cycle-console.log
under build/hardware-acceptance-20261116. Live service failed-unit list still0.
No recovery/repair/physical USB write performed by agent.

User's next-build UI request: removed Recently observed neighbours rendering
and obsolete neighbour hint; active TCP connections/default routes/interface
addresses retained. Source-only; existing release/live console unchanged.
System node unavailable; Playwright bundled Node --check PASS. No added tests
for this small presentation edit.

## USB backup/repair-copy and isolated VIC preparation — 2026-11-16

User specifically authorized shutdown for USB removal. Via authenticated console:
12s bounded journalctl --sync and18s bounded sync BOTH completed,then systemctl
poweroff accepted. User moved USB to Windows; no agent physical-disk write.
Windows Disk3 matches GeneralUSB31,037,849,600bytes. User ran read-only inspection
and Backup-UsbRoot;4GiB root backup SHA256
a1e9e05078990c3f9f26c3a44c800e8a82902623978e47d543fceec67d646674
verified again after workspace copy. Original immutable-by-workflow under
build/storage-review-20261116/original-rootfs.img; Windows original preserved.
e2fsck -fn original exit4; e2fsck -fy SECOND repair-copy exit1(corrected),
second -fn exit0. Journal replay did NOT eliminate alias/linkcount problem;
repair adjusted links and reconnected original shutdown inode131100 to lost+found.
Recovered capture27126bytes is old09:18manualcapture,not later shutdown proof.
Filesystem consistency PASS on repaired copy does not validate file contents
or fix root cause. Neither USB nor source backup repaired/replaced.

VIC local work in progress: board-scoped assigned-clock parent/rate DT replaces
earlier proposed global CAR init-table change. Matching platform.c applies clock
defaults before PM attach/probe; vic_probe maximum request should reach408MHz
with PLL_P,hardware pending. DT review shows exactly three VIC assigned-clock
properties plus PMIC controller marker changed vs decoder profile. New isolated
7.3.3-shield-vic-test builds from preserved poweroff tree + decoder patches,
no voltage/PLL table change. Compile still running; NOT yet payload-verified.
First155-test restricted run failed loopback/PRoot sandbox permissions; available
retry PASS155tests46.734s. Final image/VM/payload checks still pending.
No GPUhardware test,clock poke,flash,USB overwrite or production acceleration.

## VIC candidate and clean deployment image complete — 2026-11-16

PASS full7.3.3-shield-vic-test Image.gz/modules build,1127stagedmodule hashes
and vermagic checks;wrapper12,732,416bytes,SHA256
5f57dae58fb0f3bfe717ad6598d60a112c5b41655fbc6651f17bed658c21f8c9.
Exact DT delta three VIC assigned-clock properties+PMIC system controller marker.
Global CAR table unmodified; board/profile scope supersedes global proposal.
155final local tests PASS47.015s. Fresh clean factory tar base hash7508d521...
verified; no deployment backup used. Rootfs archive owners/identity/log policy/
1157decoderfiles PASS; ext4,GPT and fullpartitionSHA PASS. Archive UI checks:
terminal before Network/Services and neighbour section removed PASS.
Two exact-image QEMU boots VIC+poweroff PASS,HTTP200Jellyfin12.4.0/web200,zero
failedunits,newidentity,inertdrivers,rootread-only at late hook,cleanexit0.
Readiness after guestcheck114.45/120.17s,NOT Shield boot timings.
Free2,737,950,720bytes. Real physicalVICprofile masksJellyfin/manualDRM; generic
VMcommandline verifies userspace,NOT clocks,PMIC,engineperformance or USBdurability.

Release build/releases/shield-vic-test-20261116T091728Z plus ZIP.
Rawusb-disk-vic-test.img 4311744512bytes,SHA256fcd70ef54f590188b6a393e3440655057dfe15208cabb194317116757af766fc.
Contains boot-vic-test.img,unchanged boot-server-rollback.img,matchingmodule
trees,authenticatedstockboot/recovery,manualtestdoc and checksums. ZIPCRC PASS;
physicalUSB/Shield not written. Driveracceleration remains opt-in;HEVC/encode
unproven,4Kdownloadnotrealtime,nofpsmultiplier promised. Packages retainNov14
signedsnapshot;no unrelatedpackageupgrade. Backup/repaircopy evidence preserved.
Commands: bash debian/build-vic-kernel.sh; bash debian/build-boot.sh supported-vic-test;
DEBIAN_BOOT_PROFILE=supported-vic-test bash debian/stage-modules.sh;
python3 debian/check-vic-payload.py; bash debian/build-vic-image.sh;
python3 debian/verify-prepared-vm.py <freshdisk> <evidence> --profile vic|poweroff;
python3 debian/prepare-vic-release.py. HosttoolPATH/LD used for wrapper tools.

Windows Downloads handoff PASS: shield-vic-test-20261116T091728Z.zip,
461,514,635bytes,SHA256
ee716974ac00b14e541bed1882e49fda8b54ee072c82ef275706e6fd9958a6ed.
FullWindowscopy readbackmatches.14releaseartifact sizes/SHA independently PASS.
AllVM/build/test sessions completed; no running monitor/workload remains.

## VIC clock hardware acceptance — 2026-11-16

User deployed reviewed VIC recovery payload and fresh USB image;uname confirmed
7.3.3-shield-vic-test,zero failed units,new host identity independently confirmed.
PublicHTML/JS hashes match newimage;browserrefreshresolvedoldUI. Firstboot ext4
clean,no journal recovery/corruption,PMIC handler registered,guards active.
Manual modprobe --ignore-install tegra_drm succeeded; renderD128 created.
VIC parent clk_m19.2MHz beforeprobe -> PLL_P408MHz afterprobe;89 workload-active
samples across tests confirm408MHz. Idle enable_count0,not permanentlyclocked.
No raw debugfs/registerclock writes,firmware changes,globalinstall or reboot.

Same48-frame compressed clips from earlier benchmarks,driver8a705db0... opt-in
pathalreadyinimage. First8 outputframes CPU vs VIC-download byteexact for both
1080p and4K. Three48-frame timing runs each,medianfps(range):
CPU1080p91.91(91.83-91.92),VIC42.84(42.65-42.89),detile2 38.24(37.63-38.33).
CPU4K26.25(26.07-26.69),VIC12.10(12.05-12.15),detile2 12.51(12.25-12.60).
Historical oldVIC23.9/7.3fps;CPUcontrols~92/26.4consistent. This is comparison
with historical checkpoints,not samebinary/kernel controlledclock-only A/B.
Shortwalltimingsincludeprocessstartup;NOT sustainedplayback/transcoding.
VIC nowbesttested1080pdownloadpath;4KCPUdownloadstillbelowrealtime,and CPUdecode
faster than hardwaredownload. NoHEVC,encode,zerocopy or production claim.
AllNVDECstatuscheckscomplete,errorfree,newkernelmessagesnone duringworkloads;
peak51C,thermalguardactive,tempfilesremoved,tmpfs0after.
Postcheck zero failed units,fan2170RPM,CPU44C,root2.6GiBfree,nojournalcorruption,
VICidleclockgated. Jellyfin remains intentionallymasked/inactive by physical
diagnosticbootargs;manualDRMactivationbootlocal,not addedtopersistentconfig.
Rawprivate scripts/receipts/clocks in build/vic-research/hardware-20261116/,
SUMMARY.json and repeat/RESULT.json. No remaining workload or monitor process.
The isolatedVICclock gate nowhardwarePASS;newimagepowercycle/durability still
requires separate acceptance. OriginalUSBbackup/repaircopy preserved.

## VIC 4K-to-1080p scaling and boot-time investigation — 2026-11-16

PASS isolated scaling prototype: patch0024 and decoder-vic-scale.h permit only
explicit SHIELD_VIC_HALF_TEST=1, full-frame3840x2160 ->1920x1080, separate source/
target capacity checks; mixed CPU-detile flags and other crop/resize rejected.
No advertised general VPP or production installation. Actual ARM64 allocation
mock checks reject invalid calls before map/channel/submit. Signed FFmpeg8.1.3
public headers used to build a small libavcodec/VAAPI client, not new libraries.
Official archive7138d28c... signature verified with release fingerprint
FCF986EA15E6E293A5644F10B4322F04D67658D8 (HTTPS-distributed key; owner trust undefined).
C++ client compiled -Wall -Wextra -Werror; build script reproduced final binary
byte-for-byte. Null-output benchmark retains actual CPU copies via compiler
barrier. All sources/downloads stay under ignored build; no NVIDIA download.

Hardware first8 scaled frames: luma exact to CPU nearest-neighbour, chroma
PSNR55.903/50.476dB, aggregate57.163dB. Not all-plane byte exact or filtered
quality. Bilinear/area references38.166/39.004dB. Three48-frame medians:
CPU decode+scale25.676fps/5.014CPU seconds; fullGPU download+CPUscale11.100fps/
4.101CPU seconds; VIC half-scale+small download20.475fps/1.115CPU seconds.
Last processing-only rate24.814fps excludes setup. No sustained24fps,encoding,
HEVC or Jellyfin integration claim; CPU-only remains faster end-to-end.
All GPU macroblock/status checks passed; no new kernel faults, peak48C, temp
files removed. Postcheck zero failed units,guards active,CPU42C,root2.6GiB free,
/tmp0,installed H264 driver still8a705db0...,VIC idle enable_count0.
Private receipts: build/vic-research/scale-20261116/{hardware,benchmark,SUMMARY.json}.

Boot trace on current physical first boot:4.177s kernel+38.195s userspace.
Critical Samba-account initialization33.664s; kernel-log capture24.048s includes
whole-filesystem sync. First-boot identity/key costs cannot be treated as
recurring delays. Local changes defer Samba setup/start until registered media
and replace diagnostic syncfs with bounded file+directory fsync, retaining
filesystem checks and all guards. Not applied to running Shield.
PASS159 local tests42.351s; fresh boot-optimized image offline validation PASS.
Generic ARM64 VM server profile PASS,HTTP200 services,zero failed units,Samba
startup deferred,root read-only at shutdown. VM26.982s NOT physical timing.
Registered-media SMB integration test in progress; no physical reboot or flash.
See debian/VIC_SCALING.md and BOOT_TIME.md for paths,commands and exact limits.

## Final boot-optimization validation — 2026-11-16

PASS `FAKEROOTDONTTRYCHOWN=1 bash debian/test.sh`:159 tests,71.913s.
PASS fresh build with DEBIAN_OUTPUT_DIR=$PWD/build/vic-research/boot-optimized-final-20261116
and `FAKEROOTDONTTRYCHOWN=1 bash debian/build-vic-image.sh`.
PASS guest checks from `python3 debian/verify-prepared-vm.py
build/vic-research/boot-optimized-final-20261116/usb-disk-vic-test.img
build/vic-research/boot-optimized-final-20261116/vm-poweroff
--profile poweroff --media-test`. Disposable regular-file media, restricted
network with loopback1445 only, no physical storage. Registered-media transfer,
wrong-password refusal, missing-media write refusal and mount-first account
recreation PASS. HTTP200 Jellyfin12.4.0/web,zero failedunits,2.74GB free.
VM startup24.365s not Shield timing. Current running Shield unchanged.
No new Windows deployment bundle or physical writes performed this checkpoint.

## Boot-optimized physical deployment — 2026-11-16

PASS running 7.3.3-shield-vic-test, USB /dev/sda1 ext4 rw,noatime;
three updated evidence/Samba unit file hashes match local source. Zero failed
units,2.6GiB root free,/tmp empty,thermal/storage guards active,40–43C.
Current boot ext4 mounted cleanly; no observed replay,I/O errors or corrupted
journal rotation. Persistent journal8MiB with128MiB cap.
Physical startup4.377s kernel+27.107s userspace=31.484s vs prior42.372s;
10.888s lower observed startup,not controlled repeated benchmark. Multiuser
24.348s; shield-capture-boot17.080s now critical. User-provided chain confirms.
Read-only web-console collection in ignored build/boot-acceptance-20261116.
Samba account unit static,but smbd reports enabled on live system; inspect
media registration before claiming all Samba startup work is deferred.
Physical repeated boot/storage durability and GPU workloads on this deployment
remain pending. No settings changed or reboot performed by agent.

## Live SSH authorization — 2026-11-16

PASS user-requested audit public-key authorization on running shield account.
Installed existing public key idempotently via authenticated web console,
700/600 permissions and shield ownership. Host public key obtained through
that console, then BatchMode SSH with StrictHostKeyChecking=yes and separate
ignored known_hosts succeeded; sudo-n works,kernelVIC-test,zero failed units.
No private keys copied, no reusable-image key or identity changes. Private
connection receipts remain under ignored build/ssh-auth-20261116.

User-observed console message to review later (2026-11-16):
`regulator: Not disabling unused regulators`. Cause/severity not established;
check current bootargs and regulator policy against headless/decoder profiles.
Do not change clocks/regulators during the isolated scaling measurement.

## Bilinear and sustained hardware milestone — 2026-11-16

PASS built-in two-tap VIC filtering, reviewed against user-provided X1 TRM
v1.3p sec15.3.13/table65/SlotConfig. Eight-frame CPU area-reference PSNR54.111dB
vs earlier nearest39.004dB; CPU bilinear-reference45.366dB. No byte-exact or
subjective/general-conformance claim. Separate opt-in DSO,never installed.
PASS one-session2,304-frame repeated48-frame H264 clip:nearest25.133fps;
bilinear25.327fps and independent repeat25.175fps end-to-end (~91s each).
Bilinear240-frame windows24.955–27.466 and25.183–25.453fps. Decode submissions
2306/run all status-correct; no new kernel faults. ActiveVIC408MHz;peak48C
across tests,postcheck44C;idleVICgated,/tmpempty,guardsactive,zero failedunits,
installed driver8a705db0... unchanged. No outstanding workload.
This establishes24fps for repeated sample,not arbitrary content,30fps,encoding
headroom,productionVPP/Jellyfin or long-term stability. Source/harness/docs in
debian;private receipts build/vic-research/sustained-20261116.
PASS161 local tests35.244s;actualARM64 allocation-only API guards PASS.
Initial restricted full suite FAIL(socket/ptrace permissions);same suite with
required local permissions PASS. Initial hardware attempt stopped before any
decode because render node appeared asynchronously;bounded wait fixed harness,
retry PASS. No new boot image/flash/firmware/global settings changes.

## Profile,parallel download and varied footage — 2026-11-16

Built instrumented probe via `bash debian/build-vic-sustained-probe.sh
build/vic-research/profile-20261116/probe-final`. Profiling identifies CPU copy
(~28% of initial processing) rather than explicit sync/map as target. Two
disjoint row workers retain byte equality and improve paired480-frame output
26.675->34.393fps. Sustained2304-frame optimized run32.321fps,peak47C.
No-download control33.907fps explicitly excludes readback.
Used existing ARM64 FFmpeg under qemu-aarch64 locally to stream-copy482 frames
near0/40/80s from original4K.mp4,`-c:v copy -bsf:v h264_mp4toannexb`;no reencode.
Original driver FAIL guarded reference non-IDR-I near40s after12 submissions.
Trace p.frame_num9,I-slice2,three valid references. Added optional private
include override and NAL contract; IDR restrictions retained.
`DEBIAN_VIC_DRIVER_OUTPUT=$PWD/build/vic-research/profile-20261116/driver-nonidr-final
DEBIAN_VIC_NONIDR_I_TEST_BUILD=1 bash debian/build-decoder-vic-sustained.sh` PASS.
Explicit test-vic-sustained-ssh.py with --mode copy2 --nonidr-i --frames 480
--repeats1 PASS all3 sections,33.002/34.514/33.806fps. Explicit pixel SSH harness
PASS48 fullsize frames/section CPU-exact via streamed SHA256. Host/identity/known-
hosts are supplied explicitly; no key or device identifiers committed.
Initial C++compile failed missing system_error header;fixed. First pixel harness
timeout from per-read service checks;2s monitoring corrected,16-frame retry and
three48-frame follow-ups PASS. Full local suite164 tests35.967s PASS.
No active benchmark remains. Postcheck zero failedunits,guardsactive,43C,
/tmpempty,2.5GiB rootfree,VICidle gated,installed8a705db0... driverunchanged.
Kernel/firmware/boot payloads/reusable image unchanged;no physical writes.
Details debian/VIC_DOWNLOAD_PROFILE.md;
private profile-20261116/SUMMARY.json captures receipts and exact input hashes.

## Real FFmpeg bridge and hybrid encode — 2026-11-16

Implemented LGPL scale_shield filter + isolated FFmpeg8.1.3 builder. Verified
Debian InRelease withgpgv,signed PackagesSHA,and ARM64x264-devSHA1b2d0aaa...;
extracted build-only headers,no host/device package install.
`bash debian/build-ffmpeg-vic.sh "$PWD/build/vic-research/ffmpeg-20261116/candidate-final"`
PASS. BinarySHA2390c580c1dc69a8fe1fa95954834c9fb76e9507f50c1bbea6fe4459aef78a77.
Local actual ARM64 mockgraph and CPUencoder tests PASS;full suite167tests36.496s.
Local failures (filterdeclaration/sourceinitialization/wrappeddecoder) fixed;
final fresh build+tests before live. ActualGPUfilter8frames byteexact previous
VIC output. Explicit `debian/test-ffmpeg-vic-ssh.py --run-on-shield` with verified
host/key/knownhosts,binary,candidateDSO andsection40 clip: --stage encode PASS
96frame realH264output independently decoded;--stage benchmark final PASS480
frames GPU37.889fps/hybrid37.121fps/CPU20.852fps. Encoding x264ultrafastCRF23CPU.
Firstbenchmark CPUloader failed missinglibva runtimepath;fixed harnessCPUenv
without HW/testflags orpreload,reruncompletePASS. No kernel/firmware/image/
Jellyfin/globaldriver changes. No active workload. Postcheck44C,zero failed
units,guardsactive,2.5GiBrootfree,/tmpempty,VICidle,installed8aDSOunchanged.
Details debian/FFMPEG_VIC.md;private ffmpeg-20261116/SUMMARY.json.

## Standard VAAPI VPP integration — 2026-11-16

Implemented guarded VideoProc callbacks/private source adapter;ambiguous first
anchor FAIL before compilation,fixed to scoped replacement. Built with
`python3 debian/build-decoder-vpp.py build/vic-research/vpp-20261116/driver-cpu-image`.
FinalDSOceb0e22aedf8118db24bf6acfa91c179758a0240f837e909d65243d6fe534743.
InstalledFFmpegSHA8c8dec30164a279cbc53e2a25a0ef77fdc4d8df2c6b295ba282f838f885954f1
unchanged. Standardscale_vaapi8frame output exact priorVIC pixels.
Initialstandard hybrid25.803fps. Shadow-onlycopy version25.134fps,no gain;
source review showed per-frame GPU-image allocation. Added opt-in CPU-backed
VAImages with bounded leases,two-worker visible-row copy and no GEM allocation.
API/memory mocks PASS;full168tests46.068s PASS;source generation/hashes PASS.
Explicit test-ffmpeg-vic-ssh.py --pipeline standard --fast-download --stage encode
PASS96frames H2641920x1080 independently decoded. --stage benchmark PASS480frames
raw33.293fps/hybrid31.234fps/CPU21.045fps;482correctNVDEC submissions and481CPU-
image markers perGPUrun,peak56.5C,no faults. Failedoptimization retained private.
No customFFmpeg,kernel,firmware,Jellyfin/globaldriver or physical disk changes.
No workers remain. Postcheck43.5C,guardsactive,zero failedunits,/tmpempty,2.5GiB
free,installed8a driverunchanged,VICidle gated. See debian/VAAPI_VPP.md and
private build/vic-research/vpp-20261116/SUMMARY.json.

## VPP configuration-query review — 2026-11-16

PASS: added the missing opt-in VideoProc QueryConfigAttributes response
(VAProfileNone, VideoProc, YUV420). Null outputs and disabled flags fail closed;
decoder configuration behavior is unchanged. ARM64 mocked API checks include
an untouched output sentinel. Fresh candidate SHA256
cfa801e8319a94db24402c66789f928c0337d7a3b2b9ad1d62508f9809b15d6c.
PASS 168 local tests (39.137s). PASS real installed-FFmpeg 96-frame GPU
scale/download plus CPU x264, independently decoded output; this short run is
regression evidence, not a new performance comparison. No global install.
Isolated Jellyfin initial probe: public info HTTP200 while startup API HTTP503.
That is NOT application readiness; lab was removed. Setup-API readiness and
actual Jellyfin-generated transcode acceptance remain in progress.
Private receipts: build/jellyfin-vpp-20261116/.

Commands: python3 debian/build-decoder-vpp.py
build/vic-research/vpp-20261116/driver-config-query; python3 -m unittest discover
-s debian/tests -p test_vpp_api.py -v; FAKEROOTDONTTRYCHOWN=1 bash debian/test.sh.
Explicit test-ffmpeg-vic-ssh.py --pipeline standard --fast-download --stage encode
with authenticated host and fresh driver: PASS. Isolated transient Jellyfin
uses PrivateNetwork, temporary config/data, capped memory/runtime and cleanup;
production Jellyfin remains inactive/unmodified. First lab stopped before full
startup, then hit its 10s stop timeout; no readiness claim. Revised probe waits
for Startup/Configuration and allows 30s graceful cleanup.

## Isolated Jellyfin integration harness — 2026-11-16

PASS local suite170 tests37.241s;new explicit opt-in barrier and narrow filter
adapter tests. Added private-network transient Jellyfin HLS harness, separate
configuration/database, resource/temperature/root-space guards and cleanup.
Production service remains inactive and unchanged. Startup API readiness is
required:public-info HTTP200 occurred before setup API stopped returning503.
FAIL early lab prototypes:token-free Authorization shadowed X-Emby-Token;
service-wide64MiB file limit accompanied .NET migration OutOfMemory at~124MiB
RSS;removing GPU environment from .NET did not fix it. Moving that limit to
FFmpeg allowed startup/migrations. No kernel OOM/GPU fault evidence.
First forced HLS attempt reached NVDEC as jellyfin,then correctly rejected an
unreviewed720p output (only1080p supported). API item existed before full stream
metadata. Updated client requests PlaybackInfo and validates H2643840x2160
before explicit1080p request. Private launcher adapts only the exact reviewed
filter chain to fast scaling/read-only hwmap;no global install or capability
widening. HLS/independent segment acceptance remains PENDING until receipts pass.
Intermediate failed tests are retained under build/jellyfin-vpp-20261116/;
cleanup completed. See debian/JELLYFIN_VPP.md.

Reusable command: python3 debian/test-jellyfin-vpp-ssh.py --run-on-shield
--host <authenticated-host> --identity <local-key> --known-hosts <verified-file>
--driver build/vic-research/vpp-20261116/driver-config-query/tegra_drv_video.so
--clip build/jellyfin-vpp-20261116/sample.mp4 --output build/<fresh-receipt>.
Only ignored local receipts contain API identifiers/raw logs;none committed.

## Latest: isolated Jellyfin HLS PASS — 2026-11-16

PASS Jellyfin-generated 4K H264 ->1080p HLS on the running VIC kernel, using
installed FFmpeg, separate guarded VPP candidate cfa801e8319a94db... and a private
fast/read-only FFmpeg adapter. Two received segments independently decoded as
H2641920x1080,96frames each. Captured trace tail:111CPU-image download markers,
105correct/zero-error NVDEC statuses;not full-stream accounting. Encoding is CPU
x264. No kernel/global driver or production Jellyfin configuration change.
Late isolated rescan resolved folder-only discovery.6Mbps request selected720p;
20Mbps request selected1080p,actual maxrate capped to source10,625,332bps.
No new kernel messages;zero failedunits;guardsactive;CPU45C;root2.5GiBfree;
VIC03 enable_count0;original8a installeddriverunchanged;labfiles/unitsremoved.
170localtests PASS37.996s after final receipt-validator tightening. Source
controller/client/launcher hashes match the passing hardware receipt. See
`debian/JELLYFIN_VPP.md`,private build/jellyfin-vpp-20261116/SUMMARY.json.
This is bounded video-only private-network integration,not production
acceleration. Movie-length guards,negotiation,quality,networkclients,seeking,
concurrency/fault recovery,HEVC and hardwareencoding retain separate gates.

Passing command: test-jellyfin-vpp-ssh.py --run-on-shield with authenticated
host/key/known_hosts,driver-config-query DSO,sample.mp4 and fresh output
build/jellyfin-vpp-20261116/isolated-hls-1080. Earlier failed probes retained in
sibling directories;rescan/discovery/bitrate mismatches were not GPU successes.
InputMP4 SHA256c070ad61d0b0555c69a034865f967de0e0a57e469ff5c62b84a4a1441d4ac8be.
Final postcheckdmesg exactly matches baseline;no kernel messages added.
Clockcounter corrected read-only from nonexistentvic tovic03/clk_enable_count=0.
No reboot,firmware,Fastboot,USB/internal physical write or OS image update.

Final verification: FAKEROOTDONTTRYCHOWN=1 bash debian/test.sh ->170PASS37.996s;
git diff --check PASS. Current controller/client/launcher hashes exactly match
the successful isolated-hls-1080 receipt. Host validator additionally rejects
any incorrect captured NVDEC status;independent replay parsing of the existing
receipt found105statuses,allcorrect. Full trace accounting remains pending.

## Bounded sessions and seek — 2026-11-16

PASS separate long-userspace build9c5098a253f54c05... with compile-time plus
runtime opt-in. Defaults2304VPP/2400NVDEC remain;long7168/7200 remain finite.
Native flag tests and actual ARM64 API mocks reach/refuse both VPP boundaries;
fresh default/long builds PASS. Hardware96-frame regression PASS with long flag
OFF. RepeatedMP4 2880frames PASS31.352fps,2886correctdecode statuses,2881CPU-image
markers,55Cpeak. RSS settles~148MiB afterwarmup;44samples,minimumMemAvailable
~2.23GiB. One5sseek PASS:two full-resolution CPU/GPU frames byte-exact,then96
encoded1080pframes independently decoded. Not movie-length or client seeking.
Rawloop attempt FAIL inputdemuxer;fixed fixturetype,not codec guards. Firstseek
FAIL monitor race at process exit;fixed /proc handling,driverunchanged.
Near-five-minute repeated-input test is still PENDING until its receipt passes.
No global/device/production Jellyfin changes. See debian/VIC_SESSION_TESTS.md.

Commands: python3 debian/build-decoder-vpp.py --long-test
build/vic-research/session-20261116/driver-long;fresh driver-default withoutflag.
Explicit test-ffmpeg-vic-ssh.py --pipeline standard --fast-download with trusted
host/key/known_hosts,candidateDSO,verifiedMP4: --stage session PASS2880frames;
--stage seek retry PASS after monitor race correction;--stage soak in progress.
FAKEROOTDONTTRYCHOWN=1 bash debian/test.sh ->172PASS37.456s.

## Finite longer-session and seek acceptance — 2026-11-16

PASS6912frames (288.288s repeatedinput) at31.583fps/218.855s elapsed. All6918
NVDEC submissions correct/zero-error;6913CPU-image markers;peak54.5C.106memory
samples:after60s RSS148336–152016KiB,minMemAvailable2284284KiB. Previous2880
frame run and one5sseek alsoPASS;seek2fullsizeframesCPU/GPUexact plus96encoded
1080pframes independently decoded. CPUx264,null-muxer longer runs,notnetwork
or fullmovie playback.172localtestsPASS37.456s;bothdefault/longbuildmanifests
andcurrentremotesourcehashPASS. Postcheck40C,zero failedunits,guardsactive,
2.5GiBrootfree,VICgated,8a installeddriverunchanged,no workers/stagingremain.
Defaultlimits2304/2400 preserved;separatecompile+runtimeopt-in7168/7200limits
remainfinite. No kernel/firmware/productionJellyfin/image/device writes.
See debian/VIC_SESSION_TESTS.md;private session-20261116/SUMMARY.json.

Commands:explicit test-ffmpeg-vic-ssh.py --stage soak with long9cDSO and verified
MP4 ->PASS6912frames;--stage seek retry ->PASSCPU/GPUsha26176a9c... and96frames.
SHA256manifest checks for fresh driver-default/driver-long and remote-source
against soak receipt allPASS. Postchecksaved in session-20261116/postcheck.log.
Debian target reaffirmed by user;no Arch migration or systempackage change.

## Automatic queue and full-source gate — 2026-11-16

User requests list+automaticprogress,accepts4K->1080p andexplicitlyaddsHEVC.
CreatedAGENT/WORK_PLAN.md including operationalstorage/network/thermal/backup/
recovery gates;physicalwrites stillneedtheir ownapproval. FullstageSCPstages
boundedMP4onlyontmpfs,checksSHAandmetadata/packetcounts,processestoEOF and
removesfixtureonfailure/success;mockcleanupregressionPASS.
Commandtest-ffmpeg-vic-ssh.py --stage full --pipeline standard --fast-download
withtrustedhost/key,driver-long9c andbuild/full-h264-20261116/original-4K.mp4:
PASS2878frames31.640fps. Receiptfull-eof/;frontendreportcleanupverified.
Addedprivate --sessionsharness:initialAPIseekFAIL(StartTimeTicksnotallowed),
correctedsegmentpositionrequestsandexplicitactivecancel/workerchecks;pending.
DownloadedofficialMITNVIDIApublicheaderpinned2ef75cf... underignored
build/hevc-20261116/source/,noNVIDIAdeveloperaccountneeded. hevc-layout-check.cpp
compilednative/ARM64+legacyheader:layoutagreementPASS,notHEVChardwareproof.
SyntheticfirstHEVCfixtureFAILprofilegate(Rextintra);regeneratingstandardMain/
Main10withfirst-IRAPextractforfutureboundeddecoderbringup.NoHEVCjobs submitted.

## Build-only storage cleanup — 2026-11-17

User requested removal of obsolete build artifacts due to low disk space.
Initial du -x -h --max-depth=1 build reported~141GiB. Inspected image-builder
references and release dependencies;preserved archives used by build-vic-image
andbuild-prepared-image,all recovery/backups andactiveGPUroots. Explicit69target
plan saved tobuild/cleanup-20261117/PLAN.json. Applied bounded deletion only
insidebuild,withmounted/protected-path checks andsmallreceiptpreservation.
Filesystemfreebytes860699308032 ->920247795712;reclaimed59548487680(55.46GiB).
Postchecks:sha256sum -c SHA256SUMS in currentVIC andconsolidatedrollback kits
allPASS;pinnedfactoryarchive hashes anddefault/longGPUbuildmanifests PASS.
Records DELETED.json/RESULT.json/VERIFICATION.json undercleanup-20261117.
No application/code change,device action,physical writeorWindowsVHDXcompaction.
Prior GPUworkpause remains in effect;preexisting uncommittedcode preserved.

## Resumed checklist — 2026-11-17

User explicitly resumed after build cleanup. Queue AGENT/WORK_PLAN.md remains
active. G1 full2878-frame EOF gate and G2 bounded private API cancel/start/
12s-forward/4s-backward/restart have PASS receipts (9decoded1080p segments,
1759correctNVDEC statuses,zeroencodersaftereachstop). No browser/LAN claim.
HEVC64x64 Main/Main10 CPU decode onShield matched hostQEMU hashes;staticdelivery
firstattempt failed before GPU work because indexed H264 item lacked stream
metadata. Tightened readiness helper+tests; retry inprogress. No HEVC GPU jobs.
Optional profile guard/archive prepared locally,notinstalled. Quiet-proof
candidateef8b84e1... changes only positive H264 proof logging;boundary mocks
PASS,hardware regression/trace-off acceptance pending. Originaldriverunchanged.
Full175-test run initiallyhad1skip afterpruningobsoleteimage;image-layouttest
now selects retainedregular-file currentpairs. A directpreparation unittest
invocation lacked test.sh environment;fullharness remains authoritative.

Commands: test-jellyfin-vpp-ssh.py --hevc-fixtures fixtures-main withauthenticated
host andlong9cdriver:CPU Main8/Main10PASS,initialHLS metadatareadinessFAIL;
new --metadata_ready helper retry pending. build-decoder-vpp.py --long-test
--quiet-proof build/quiet-vpp-20261117/driver compiled; ARM64boundaryAPIPASS.
No package/service/kernel/firmware or physical-device writes.

## 2026-11-17 — resumed checklist acceptance

PASS: `FAKEROOTDONTTRYCHOWN=1 bash debian/test.sh`: 181 tests, 43.317 s,
no skips. Retained image fallback preserves the full GPT/partition checks.
PASS: HEVC tiny Main/Main10 CPU decode and private Jellyfin static/range delivery,
byte-exact reference checks; readiness now requires actual H264 stream metadata.
PASS: quiet-proof driver ef8b84e1a6bf020a8daf7dde8efbed31a3cc0615074783bb0fa2ca8c05b41b6c,
96-frame trace-on/off decoded hashes identical, 20,771 versus 80 stderr bytes.
Only positive proof logging is gated; failure checks remain unconditional.
PASS: `test-vpp-profile-ssh.py --run-on-shield` with the guarded optional archive:
1 GiB tmpfs refused before driver load; 256 MiB transcodes/32 MiB logs accepted;
96 H264 1080p frames independently decoded, no new dmesg, cleanup true,
36.5 C sampled peak. Private mount namespaces, no global installation.
Receipts: build/quiet-vpp-20261117/{local-tests-profile.log,trace-on,trace-off,
profile-namespace}; build/hevc-20261116/live-cpu-delivery-ready/RESULT.json.
HEVC layout checks remain host/compiler evidence only. No HEVC GPU jobs,
reboots, physical writes, firmware changes or production service activation.

## 2026-11-17 — fault rejection and fan/regulator follow-up

PASS: private optional-profile fault sequence rejected an oversized transcode
mount, malformed MP4, output path escape, and unsupported 720p filter before
loading the GPU driver. The subsequent valid HLS job independently decoded all
96 H264 1080p frames. Peak sampled temperature 38.5 C; dmesg unchanged;
temporary state removed. No global installation or production configuration
change. Receipt: build/quiet-vpp-20261117/profile-faults/RESULT.json.

READ-ONLY hardware observation: pwmfan reports fan1_input=3489 RPM, pwm1=145,
pwm1_enable=1; pwm-fan cooling state 2/6. This confirms tachometer feedback at
this instant, not the whole fan curve or acoustic/physical condition.

VERIFIED source explanation: running bootargs include regulator_ignore_unused.
The matching candidate source drivers/regulator/core.c:6850-6866 parses that
flag, emits "regulator: Not disabling unused regulators", then returns before
unused-regulator cleanup. Upstream and Debian DTS profiles retain that flag.
This message alone is not evidence of a failed regulator or shutdown cause.
Changing the policy still needs a separate attended boot/power validation;
no regulator/clock/fan writes were performed.

## 2026-11-17 — GPU admission follow-up

FIXED locally: duplicate/scoped -hwaccel arguments and implicit VAAPI filters
could evade the initial input/storage admission branch. Reject them explicitly;
ordinary CPU/remux/query commands retain their original behavior.
PASS: six negative cases in private namespaces (oversized storage, duplicate
acceleration, implicit GPU filter, malformed input, output escape, unsupported
geometry), each refused before GPU driver load. A subsequent valid job decoded
96 H264 1080p frames; no new kernel messages; cleanup passed. Sampled peak
36.0 C. No global installation.
Use the newly guarded experimental archive only:
build/quiet-vpp-20261117/addon-admission-final/shield-vpp-experiment.tar.gz
SHA256 347d962fa6fa63651f08f376f71953434d09aff289c3651526df50d11507d88b.
It supersedes earlier addon-guarded packages; still finite, optional and not
installed. Receipt: profile-admission-final/RESULT.json under the same directory.
Six local profile tests PASS; full regression PASS: 182 tests in 42.370 s,
no skips (local-tests-admission-final.log).

## 2026-11-17 — hardware decoding reprioritized

User explicitly prioritizes hardware decoding; G6 is the active task. Inspected
public FFmpeg nvtegra HEVC patch 13/16, saved source/provenance under
build/hevc-priority-20261117/source. Mainline DRM adaptation is still required.
Added host-only HEVC scratch/Annex-B planner and SHA-pinned Main8 first-frame
CLI. PASS: 43 dimension cases differential-tested against the actual public
reference C calculations; malformed packets/dimensions rejected. Main8 plan
extracts one 554-byte IDR, scratch 286720 bytes. This is not a submission or
full bitstream parser. No HEVC GPU jobs, hardware changes or global installs.
Next: actual picture/slice translation and skip-length/method/relocation review,
then bounded Main8 submission and CPU-reference comparison; Main10 separate.

PASS full local regression: 185 tests in 42.752 s, no skips;
build/hevc-priority-20261117/local-tests.log.

## HEVC Main8 first hardware frame — 2026-11-17

PASS: separate embedded-input executable decoded one 192x192 Main8 IDR on the
Shield. All 55,296 visible NV12 bytes match the CPU reference exactly (SHA256
42c3721def39acdd0fb18c75eaebf0ed637e43669e0d07f8ba8f384c25ce15d3).
Binary SHA256 d8e6a379bc141278e33737934fb1f2e6bb6d71ca72bad5f66c062dc2d82de60f.
Receipt: build/hevc-priority-20261117/hardware-hevc-status/RESULT.json.
61 ms service runtime is startup plus one tiny frame, NOT a throughput benchmark.
Peak sampled temperature 32.5 C, no new kernel messages, staging removed,
installed H264 driver unchanged. No global installation or firmware/kernel change.

Host gates: actual FFmpeg header trace supplies first-IDR syntax; native/ARM64
picture packets byte-identical; 17 refusal cases leave the output unchanged.
Actual command builder with mock memory: 41 bounded relocations, 137 words,
all 17 surface slots valid. Native/ARM64 mocks check zero counters plus nonzero
cycles, all error fields and zero-cycle failures, and repeat-job refusal.
No mock was transferred to the Shield.

Failures and correction: initial 64x64 job failed the status gate; the common
nvtegra reference enforces HEVC min144 aligned64. The hardware fixture is now
192x192; 64x64 fixtures remain CPU/parser evidence only. A 192x192 attempt also
failed the borrowed H264 block-counter requirement. The public common decoder
checks HEVC error fields without requiring that counter. Updated HEVC-only
policy requires completed fence, nonzero cycles, zero block/error/slice errors,
and mandatory whole-frame CPU pixel comparison in the harness. H264 policy
is unchanged. Status raw words show zero block counters and nonzero cycles.
The first revised build failed compilation because the legacy header names
byte8 reserved; the pinned public header identifies byte8 as cycle_count.
Fixed that alias explicitly; native/ARM64 command checks then passed.

Current task list: AGENT/HEVC_TASKS.md. Next is P/reference-frame translation,
then varied content and 4K->1080p; Main10 has its own precision/surface gate.
This one embedded synthetic frame does not establish generic HEVC support.

PASS local regression: 187 tests in 59.648 s, no skips;
build/hevc-priority-20261117/local-tests-hardware-proof.log.

## HEVC Main8 reference sequence — 2026-11-17

PASS hardware: IDR+first P (two frames), then all eight I/P frames of the
192x192 synthetic sample. Full eight-frame NV12 output 442368 bytes, SHA256
59c7a7f1345a6c527c5f1106cdae4e54933ec6fdb9fc5e6044bd987c2c450641,
exactly equals CPU output. Binary ac5437704ddc8b0898fa06866ca49bc08bb70cf84f5919f5ad8281c5ab952abc.
Receipt: build/hevc-priority-20261117/hardware-reference-sequence/RESULT.json.
Sampled peak 33 C; all eight fences/error checks passed; no new kernel messages;
RAM staging removed, installed H264 driver unchanged. Postcheck zero failed
units, thermal/storage guards active, 2.5 GiB root free, 32.5 C.

First-P skip length is15 bits; later P frames17. The actual reference-picture
set retains two pictures after frame two despite encoder ref=1. Three output
slots rotate; picture-order differences, initial lists and fallback surfaces
follow the observed RPS. Colocated MV scratch persists across jobs. Eight-frame
native/ARM64 packet generation agrees. Actual command mocks validate reference
bindings, scratch persistence, error/zero-cycle refusal and job-cap refusal.
A temporary mock compile error (#endif followed by brace on the same line)
was fixed before hardware access; passing command receipts are retained.

The finite embedded-input executable is not a generic decoder or Jellyfin
backend. B pictures, arbitrary streams/seek, larger geometry, 4K throughput,
Main10 and production integration remain separate tasks. No new install,
firmware/kernel changes or physical writes.

PASS full local regression after reference-state work: 187 tests in 66.196 s,
no skips; local-tests-reference-sequence.log.

## HEVC Main10 precision proof — 2026-11-17

PASS hardware: separate 192x192 Main10 IDR executable produced 110592 P010
bytes exactly equal to the CPU 10-bit reference after layout conversion.
Output SHA256 e532f1ceb8aaba84636ee2d51ba3cefa02f80e01230a4861abd9b830a394af5e.
The CPU reference contains nonzero low two bits; exact equality therefore
checks actual10-bit precision, not merely an8-bit preview. Firmware stride256
pixels corresponds to512-byte rows; init_qp includes the10-bit +12 offset.
Native/ARM64 packet generation and actual command-buffer mocks passed before
hardware. Explicit separate opt-in flag; one embedded input and one job only.

Binary SHA25629543ce8c4c8f6fb5c0505e7973416a89421745ad51da4d5a9fd3dd5ae38fbd3.
Private receipt: build/hevc-priority-20261117/hardware-main10/RESULT.json.
Sampled peak32.5 C, completed fence/nonzero cycles/zero error fields,
no new kernel messages, RAM staging removed, installed H264 driver unchanged.
No production install, firmware/kernel change or physical writes.59ms unit
runtime includes startup and tiny frame; not a throughput result.

Main10 reference frames, HDR/tone mapping, arbitrary content,4K processing and
Jellyfin integration remain pending. Main8 already has eight CPU-exact I/P
frames with two retained RPS pictures; do not conflate the two scope gates.

PASS full local regression with Main10: 187 tests in72.941s, no skips;
build/hevc-priority-20261117/local-tests-main10.log.

## HEVC 4K decode and VIC1080p proof — 2026-11-17

PASS hardware, separate fixed one-IDR executable:3840x2160 Main8 decoded to
12441600 visible NV12 bytes, every byte CPU-exact. SHA256
973424bb0952322a5264ee57ba046bffc880397d6cde784a53e534abecac159b.
Binary6520de20fa21da54ab53b0e90cedaee44e84bacf3415e936ed7cf9655b0e7679.
Receipt: build/hevc-priority-20261117/hardware-4k-main8/RESULT.json.
Native/ARM64 picture agreement and actual command mocks passed for larger
bitstream,18,411,520-byte scratch and12,472,320-byte padded tiled surface.
The 4MiB host NAL envelope/4MiB executable transfer bounds apply only to the
larger reviewed one-frame fixture path; earlier installed driver is unchanged.

PASS hardware pipeline: same HEVC frame -> unchanged reviewed VIC two-tap
3840x2160 to1920x1080 ->3110400-byte NV12 readback. Independent pinned CPU-area
reference comparison PSNR:54.4608dB Y,40.2166dB UV (predeclared minimum40dB per
plane). Output SHA2565f7047a47e0461d430ab2b37f561c05a43f280b418b7505e928411cbedd379d2.
Binaryb887dbd2ae1efdc5017b08d2f0b8a90aebc65c76411aae3eabf492fbd3d8c147.
Receipt: build/hevc-priority-20261117/hardware-4k-vic/RESULT.json.
VIC source is unchanged from the previously reviewed H264 scaler; no software
scaling or CPU decoding code is linked into this executable. CPU reference is
used by the controller for comparison only. Chroma quality on varied content
and siting still need review; this is not byte-exact scaling or full conformance.

Both tests: no new kernel messages, zero error fields, waited fences, RAM
staging removed, installed H264 driver unchanged; sampled temperature32.5C.
Pipeline unit peak35.7MiB, no swap;236ms includes setup and one frame and is
NOT a sustained-frame-rate benchmark. No installation, firmware/kernel changes
or physical writes. Next: varied/reference4K streams, sustained performance,
generic runtime parameter translation and optional FFmpeg/Jellyfin integration.

PASS full local regression including fresh4K/VIC preparation:188tests in98.947s,
no skips; build/hevc-priority-20261117/local-tests-4k-vic.log.

## Stream-driven HEVC implementation — 2026-11-17

User redirected effort from fixture testing to implementation. Added reusable
Tegra DRM runtime and an opt-in FFmpeg HEVC parser integration (-shield_nvdec1).
No embedded pictures or media in this implementation: actual SPS/PPS/slices,
POCs and before/after RPS drive packets, GPU allocations and reference surfaces.
Default CPU decoding remains unchanged; QEMU CPU output matched the existing
reference. Real MP4 hardware acceptance on Shield passed all eight Main8 I/P
frames,442368 planar bytes exactly equal to CPU (94d51a1f...). No new kernel
messages; staging removed; installed driver unchanged. Receipt:
build/hevc-runtime-20261117/main8-stream/RESULT.json.
Runtime library ce171323aa59bcd727637934a21044a3209349df72cf052225e98b34176f3efb;
FFmpeg7ea88032947d5a7229b43709ddd31c93bc746539631f65af2c4785f3d1c1415c.
Main10/B/SAO/WPP mappings are implemented but not yet runtime-acceptance claims.
Initial build failed configure linking -ldrm without its cross-library path;
fixed that path. No device operation occurred on the failed build.
Next: integrate VIC into this runtime and prepare an optional usable package,
not more embedded-input executables. Production settings remain unchanged.

## Implemented and installed optional HEVC runtime — 2026-11-17

The active code is now a reusable FFmpeg/DRM implementation, not the embedded
fixture executables. FFmpeg options -shield_nvdec1 and -shield_scale1080 1
consume real SPS/PPS/slices and RPS/POCs. The runtime retains ST_FOLL pictures
as well as current references, manages bounded GPU pools and handles I/P/B,
SAO/WPP/deblocking and Main8/Main10. Main8 VIC output returns1080p FFmpeg frames
without full4K readback; Main10 returns full-precision planar10-bit frames.

PASS actual MP4 hardware integration with product build:
- Main10 eight reference frames:884736 planar bytes CPU-exact (6eeb9da6...).
- Main8 B/WPP/SAO/deblocking input:442368 bytes CPU-exact in display order
  (928c4c87...). No synthetic packet/config arrays are linked into this path.
- Main8 real4K MP4 ->VIC1080p:3110400 output bytes, CPU-area PSNR54.4608dB Y /
  40.2166dB UV. Correct dimensions pass through the real FFmpeg output pipeline.
All runs: no new kernel messages, clean staging/units, installed old H264 driver
unchanged. Short inputs validate integration, not sustained production behavior.
Product binary459218b723853c35e1a85d64b9fabb8c588f107a26a8c340690ae97cade2b613;
libshield-hevc a5cab3245ae13360f01e81dda5fb72d324aa645545c9ede19a7528164295df97.
Private receipts: build/hevc-runtime-20261117/{main10-stream,normal-feature-stream,
vic-stream}/RESULT.json.

DELIVERED optional package and live versioned install:
/opt/shield-hevc -> /opt/shield-hevc-e402f02b1a27.
Archive build/hevc-runtime-20261117/addon-final/shield-hevc-runtime.tar.gz,
SHA256e402f02b1a2798edf368dafbc4ed9bb7efee2e0821918b9bc554fd348f243ed0.
/opt/shield-hevc/bin/ffmpeg-direct is the manual CLI;
/opt/shield-hevc/bin/ffmpeg is the optional Jellyfin adapter. It preserves
Direct Play/other jobs, admits supported HEVC at startup, selects CPU on startup
refusal, and fails fast on midstream errors. Existing system FFmpeg, Jellyfin
settings, drivers, kernel, firmware and boot configuration were not changed.
An initial version is preserved; update switched only the hash-identified
managed symlink atomically, adding explicit fail-fast -xerror to entrypoints.

PASS installed adapter run as user jellyfin: actual HEVC4K ->NVDEC ->VIC1080p
->CPUx264 ->HLS. Independent probe: H2641920x1080,one frame;590623bytes temporary
output, removed afterward; no new kernel messages. Receipt adapter-hls/RESULT.json.
This is a real Jellyfin-style command, not production server/client acceptance.
The diagnostic boot still masks Jellyfin; no service activation was attempted.

Next-image implementation: optional DEBIAN_HEVC_RUNTIME_ADDON archive plus
DEBIAN_HEVC_USE_FOR_JELLYFIN=yes stages the package and selects the adapter in
staged /etc/default/jellyfin. Fresh build-tree-only staging refuses redirects
and existing custom FFmpeg settings. No automatic driver loading or physical
writes. See debian/HEVC_RUNTIME.md. Source/config/package tests195PASS107.674s,
no skips; local-tests-final.log. No private login or host keys are packaged.

## Live Jellyfin hardware integration — 2026-11-17

PASS: user-authorized fresh Jellyfin setup and actual authenticated HTTP API
playback through the running service. Temporary bring-up admin configured as
approved; no credentials or API tokens are included in reusable images.
Original configuration/database backed up privately before activation.

Direct Play returned the original HEVC MP4 byte-for-byte. Forced Main8 4K to
1080p HLS used NVDEC decoding plus VIC scaling and CPU libx264 encoding. Received
segment independently probed as H2641920x1080 (590508 bytes, one frame). This is
short integration evidence, not sustained real-time or broad codec conformance.
Receipt: build/live-jellyfin-20261117/LIVE_VIC_RESULT.json (private).

The first live run decoded on hardware but scaled on CPU: Jellyfin generated an
escaped aspect-preserving scale expression rather than literal dimensions.
Adapter now recognizes that exact expression only for Main8 3840x2160, preserves
other filters, and selects VIC. Targeted regression covers that distinction.
Installed package /opt/shield-hevc-a18e4a852e4d; archive
build/live-jellyfin-20261117/addon-live/shield-hevc-runtime.tar.gz,
SHA256 a18e4a852e4dcd5854d9b8a304bb8601b642dbfd765a8b6a4a29073c9f40425d.
Binary/library unchanged from the prior product acceptance.

Live Jellyfin is active with the adapter selected, HWA type none, CPU x264
ultrafast/4 threads and HDR processing disabled. No global VAAPI claim. Added
15-small-pages.conf locally and live to preserve the successful THP-disabled
startup policy. Existing memory/tmpfs/storage limits remain. Root free2.5GiB.
Integration library/media removed, test session logged out and volatile token
removed; service remains usable. Initial setup required GET /Startup/User before
POST /Startup/User (initial POST alone returned404); first migrations took71.7s.

IMPORTANT: diagnostic kernel cmdline still masks jellyfin.service. Activation
uses a reviewed runtime /run/systemd/system.control unit override, which vanishes
on reboot. No boot configuration, driver, firmware or physical disk was changed.
Persistent server boot profile selection remains an attended deployment task.
Next: sustained real-media throughput and seeking, resource/fault recovery, then
production acceptance. Hardware encoding, HDR and unsupported HEVC remain separate.

PASS local regression after live routing/service update: 196 tests in101.043s,
no skips. Command: FAKEROOTDONTTRYCHOWN=1 bash debian/test.sh. Receipt:
build/live-jellyfin-20261117/local-tests.log. LAN public API HTTP200, startup
wizard complete. No reboot, flash or physical disk writes.

## 2026-11-17 — remaining checklist executed, CRA fix, real throughput and image

## Delivery and performance checkpoint — 2026-11-17

PASS bounded real-footage HEVC Main8:288 frames of moving4K content decoded
and VIC-scaled;24 full4K frames CPU-exact. CRA seeking initially failed on absent
ST_FOLL placeholders. Fixed only unavailable following-reference retention;
missing current references still fail.48 frames sought at4.004s match continuous
frames96–143 exactly. Admission now probes the requested input seek position.

Cached UV plane download avoids byte-wise WC/GEM reads. All288 optimized output
hashes unchanged:15.387s ->11.671s (24.678fps with hashing,~32% improvement).
NVDEC/VIC plus CPUx264 ultrafast/4threads:288 frames in10.354s,27.815fps to null,
277557248 peak cgroup bytes,40C. Source is a12-second locally HEVC-encoded section
of the user's H2644K footage: B2/ref2/open-GOP/WPP; ultrafast disables SAO.
This is not arbitrary-codec, long-session,4K30/60, HDR or hardware-encoding proof.

PASS actual Jellyfin API: byte-identical Direct Play,96-frame HLS segment,
8s-forward/4s-backward/restart; received seek segments independently decoded,
zero workers after stop, clean kernel and temporary-library cleanup. Unsupported
scaling lists select CPU before output; next supported GPU job succeeds.
Current package /opt/shield-hevc-5d431b001b97, archive
build/hevc-delivery-20261117/addon-cached-uv/shield-hevc-runtime.tar.gz,
SHA256 5d431b001b971c00969eb6ffac9ad13ca91042d1a55857a249ff4e6400849417.

Next-image parity implemented: safe encoding defaults, THP policy, DRM autoload
and opt-in supported-vic-server boot profile. Exact inherited modprobe guard is
removed only on selection; unknown custom guards refuse. Host payload check
proves only bootargs differ, kernel/firmware/hardware tree unchanged. Final
factory image image-deploy/ passed fsck,1157 payload owner/hash checks and no
machine/SSH/live-Jellyfin identities. VM acceptance is pending below. No flash,
USB write or Shield reboot. Running service still uses volatile diagnostic-mask
bypass until an attended deployment changes that boot profile.

Resource audit: root2.5GiB free, journal24.3MiB/128MiB cap, transcodes256MiB tmpfs
(empty after cancellation), file logs32MiB tmpfs. Added web console256MiB pressure/
512MiB hard cap/no swap/128 tasks locally and live without restart. Private online
single-SQLite/config backup (~1.5MiB) passed disposable restore/integrity check;
never use this unique account/device state in reusable images. No failed units.
Full local regression198 PASS (166.509s);10 targeted tests after autoload guard
correction PASS. Current queue: HEVC_TASKS.md. Receipt root:
build/hevc-delivery-20261117/. Longer media/Main10, browser/concurrency, SSD/Wi-Fi,
attended storage/power and24/72h soak remain distinct acceptance tasks.

Commands (SSH target/key/known-host values stay private):
- Host minimal FFmpeg8.1.3 +Debian x265 headers compiled under host-tools after
  first configure failed because /usr/bin/pkg-config was absent; used the
  existing cached pkgconf and library path. Reference provenance JSON retained.
- Encoded12s at15s from supplied4K H264 clip, ultrafast x265 CRF24/B2/ref2/GOP48.
- python3 debian/benchmark-hevc-ssh.py --host <shield> --identity <key>
  --known-hosts <verified-hosts> --input build/hevc-delivery-20261117/real-main8-4k.mp4
  --output <fresh-build-output> --frames 288 --mode vic --hash-frames --run-on-shield
- Initial --seek 4.004 --frames 48 returned ENOENT at POC96. Fixed unavailable
  ST_FOLL retention and same-seek admission; full/seek frame hashes now match.
- Live API client initially used StartTimeTicks on dynamic HLS and got400;
  service correctly rejects that parameter. Changed test to seek by playlist
  segment index, then forward/backward/cancel/restart passed. No server API fix
  was necessary. Temporary API tokens revoked after tests.
- python3 debian/build-ffmpeg-hevc.py build/hevc-delivery-20261117/product-cached-uv
- prepare-hevc-runtime-addon.py, then install-hevc-runtime-ssh.py with explicit
  --install-on-shield and exact prior archive SHA; managed link switched
  atomically, previous packages preserved. No service restart or firmware change.
- benchmark-hevc-ssh.py --frames 288 --mode vic --encode --run-on-shield:
  27.815fps including startup, outputnull. Live API HLS/seek repeated after update.
- backup-jellyfin-ssh.py --backup-live: one online SQLite snapshot,23 files;
  private archive/disposable restore integrity PASS, no live restore/service stop.
- debian/build-boot.sh supported-vic-server and check-vic-server-payload.py:
  host structure/module pairing PASS; no device boot acceptance implied.
- DEBIAN_BOOT_PROFILE=supported-vic-server DEBIAN_HEVC_USE_FOR_JELLYFIN=yes
  DEBIAN_HEVC_RUNTIME_ADDON=<cached-uv-addon> DEBIAN_OUTPUT_DIR=<image-deploy>
  bash debian/build-vic-image.sh: regular-file USB image only. Earlier intermediate
  images retained until final verification, then can be discarded.
- FAKEROOTDONTTRYCHOWN=1 bash debian/test.sh:198 PASS/166.509s. Restricted standalone
  preparation run earlier failed artifact verification without fakeroot context;
  supported full suite passes.10 adapter tests PASS after exact-guard correction.

Final VM command: python3 debian/verify-prepared-vm.py
build/hevc-delivery-20261117/image-deploy/usb-disk-vic-test.img
build/hevc-delivery-20261117/vm --profile vic. PASS, Jellyfin/web200, zero failed
units, new identities generated in snapshot, free2730762240 bytes, clean exit0.
No hardware GPU/power/cboot conclusion. Backup ownership review found copy2 alone
would lose numeric owners in a future restore; fixed file/directory owner/mode
preservation and archive checks, reran private-backup-final successfully. First
backup was content-only evidence; use final archive.
Release: build/releases/shield-hevc-server-20261117T120536Z. Contains final USB
image, server boot wrapper, authenticated stock recovery rollback, receipts,
Windows read-only verifier and runbook. No live accounts/keys/logs/private backup.
No physical disk was written and no Shield flash/reboot was executed.

Final targeted adapter/staging/opt-in checks:11 PASS in1.009s, including refusal
of an unknown custom decoder guard before writing assets. Bundle hashes verified
by rereading every artifact, including the whole USB image. Removed only this
session's superseded image/ and image-final/ directories after retaining and
verifying image-deploy/ and the release. No private backups or source caches
were deleted.

## 2026-11-17 — sequential validation priorities started

Queue: AGENT/VALIDATION_QUEUE.md. Prepared unlooped120.036583s/2878-frame
Main8 and SDR Main10 from supplied4K footage on host (native FFmpeg8.1.3,
x265 ultrafast CRF26/B2/ref2/open-GOP48/WPP/SAO explicitly enabled;6Mbps VBV).
Main10 is an8-bit-source conversion, not HDR or native10-bit-camera footage.
Extended bounded benchmark to3600 frames/96MiB source/600s job deadline,
maintaining768MiB cgroup, no swap,65C thermal and2GiB free-space guard.
Main8 whole-stream NVDEC/VIC/x264 PASS:2878frames/99.420s=28.948fps,
294502400 peak cgroup bytes,45C monitor peak, no new kernel messages. Read-only
separate temperature sample reached45.5C. Memory medians after warmup273.5MiB
and last10samples280.9MiB; longer soak not inferred.
Main10 first24 run refused at POC5 after3 CPU-exact frames (-EOPNOTSUPP).
Review identified conservative3-reference guard versus actual4 retained
pictures.4K P010 five-surface pool is124723200 bytes, below unchanged128MiB
surface budget; sixth surface correctly refuses. Added explicit five-surface
layout check, four-reference admission for both depths, leaving256MiB GEM,
per-job timeouts and fault handling unchanged. Runtime rebuilding; hardware
acceptance remains pending. Host tiled-layout/legacy ARM64 mocks2 PASS.
Receipts: build/hevc-long-20261117/.

Full Main10 accepted after four-reference policy fix:2878frames in307.825s,
9.349fps,373.4MiB peak and43.5C; clean kernel/staging. Long-run memory medians
373.15MiB first10 samples after15s vs372.64MiB last10, no monotonic growth in this
run. 24-frame GPU seeks at60.06s/118.118s for both depths match CPU references;
Main10 first24 also CPU-exact with exercised low bits. Main8 whole-stream
28.948fps includes NVDEC/VIC/CPUx264; Main10 rate is decode/full-resolution
readback only. Command: benchmark-hevc-ssh.py --frames 2878 --mode decode
--run-on-shield with exact pinned Main10 input. Runtime installed version
39e8d1d05608, SHA25639e8d1d056080c1500504a6b8d15562654a864099624473a3a83160f5ebc4dde.
Full local suite199 PASS/106.623s. Priority1 complete with scoped evidence;
priority2 live AAC/subtitle/seek compatibility started. No physical writes/reboot.

Priority2 PASS automated: created30s Main8/AAC clip from real footage; initial
HLS/audio/subtitles/seeks worked but GPU route failed because generated command
used libfdk_aac. Observed audio args: codec libfdk_aac/ac2/ab256000 only. Added
strict native-AAC LC mapping with private/VBR/HE/ELD/multichannel fallback.
Repacked/atomically installed f6cc0aebc8f8; SHA256
f6cc0aebc8f8968d39cd510d676af344717be93e0e95f240b1867fa482a691a9.
Repeated actual live API PASS NVDEC/VIC, H2641080p/stereoAAC48kHz,21.3ms initial
A/V timestamp delta, SRT->VTT,24s/8s/restart and independent audio/video decode.
Priority3 PASS one transcode plus2 LAN range clients:323601004 exact bytes,
88 requests/47.939s; maxAPI0.114s/web0.034s/SSH0.413s, kernel unchanged/zero workers.
Priority4 final regular-file image rebuilt with new addon; offline and exact
ARM64 VM normal/media tests PASS. No physical writes. Priority5 read-only live
fsck result success; shutdown capture absent this boot and pstore empty, so do
not claim new physical power-cycle acceptance. Priority6 media absent/share
inactive and iw link not associated; pure media decisions8 tests PASS; exact
VM SMB1MiB upload/download, wrong-password and missing-drive guards PASS.
Priority7 prepared monitor-shield-ssh.py (host-side read-only,24/72h,60s cadence,
20MiB evidence cap, verified host key, reboot/restart/thermal/storage/HTTP gates).
Three unit tests and two-sample live smoke PASS; actual soak NOT started.
Final local suite203 PASS/113.159s. Android TV chosen by user; no active app
session yet. Prepared two30sAAC/SRT test clips (31981872 bytes total) in live
/var/lib/shield-client-validation and Shield Validation library. This is bounded
bring-up test media, not a production root-media share or reusable-image state.
New Main10 scaling request queued high priority. Downloaded Debian python3-pypdf
headers/tools only to build/ and read supplied X1 TRM chapter15: Table51 and
pixel-format register list show8-bitYUV/packed10-bitRGB, no P010/P016. No guessed
VIC command, firmware/kernel change or new hardware submission. Research/pages
in build/main10-vic-research-20261117; follow debian/MAIN10_SCALING.md.

Final local bundle: build/releases/shield-hevc-validated-20261117T160414Z.
Exact image passed offline fsck/payload ownership/identity checks and ARM64 VM
boot plus virtual-media SMB/missing-drive tests. All bundle artifacts, including
whole USB image, rehashed/read back after final docs synchronization. Removed
only superseded pre-AAC build/hevc-long-20261117/image; image-final and all
reference inputs, private backups and released artifacts retained. No device
flash, physical USB write, shutdown/reboot, Wi-Fi reconnection or actual soak
was launched. User-selected Android TV client validation library left available.

## Main10 readback optimization — 2026-11-17

PASS complete2878-frame Main10 stream with SIMD unpack and one persistent CPU
worker (two download partitions):147.790s/19.474fps,~373MiB peak,41C, clean kernel.
Previous full-stream9.349fps ->2.08x. First24 hardware frames CPU-exact; Main8
VIC single-frame hash unchanged. Still below real-time; no Main10 GPU scaling
claim. Profiling96 outputs/100 decoded frames: baseline NVDEC15.92ms, download
47.28ms,planar38.79ms; SIMD reduces planar to9.26ms, two workers reduce download
to25.43ms. Current accepted package defaults to2 workers; one-worker override
remains available. No new kernel, clock, firmware, reboot or disk write.
Regression206 PASS/110.579s plus12 packaging/adapter tests PASS after defaults.
Build reuse checks unchanged ABI/parser/executable; only private runtime code
is rebuilt. A current-product symlink keeps tests on the actual accepted build.
Receipts: build/main10-performance-20261117/. New VIC plane-format probe is
separate, synthetic operator validation only, not installed in Jellyfin.

## Main10 VIC byte-plane bridge — 2026-11-17

PASS isolated documented-format GPU probes: luma T_L8A8->L8 and chroma
R8G8B8A8->R8G8 using channel selection, preserving input P010 reference BOs.
These are byte views, not native P010 VIC support or invented register IDs.
Identity pixels exact; half-size synthetic luma/UV maximum error1 vs CPU area.
PASS real Main10 first-frame NVDEC/VIC1080p:53.340dB Y/58.462dB UV vs CPU
high-byte+rounded2x2-area reference. Explicit SDR policy truncates low2 significant
bits before filtering; HDR/gamut/tone mapping remains unsupported.
PASS complete2878-frame moving Main10 decode/VIC:102.544s/28.066fps,
372449280 peak cgroup bytes,35C, clean kernel and removed RAM staging.
Receipts: build/main10-performance-20261117/{main10-vic-frame,scaled-full}.
Command: benchmark-hevc-ssh.py --build build/main10-performance-20261117/scaled
--frames2878 --mode vic --profile --run-on-shield (normal CLI spacing).
Full encode, consecutive-frame quality and package gates still pending here.
No kernel/firmware/clock/boot changes. Current installed package remains bcc5ad482862;
new bridge is only explicitly RAM-staged. Local adapter now capability-gates
Main10 VIC and requires explicit8-bit output; startup preflight includes scaling.

Main10 bridge further gates PASS:8 consecutive real moving frames minimum
52.956dB Y/57.483dB UV,24-frame4.004s seek byte-identical to continuous scaled
output; original Main8 VIC hash unchanged. Full2878-frame NVDEC/VIC/CPUx264
80.589s/35.712fps,444551168 peak cgroup bytes,46.5C, clean kernel/RAM cleanup.
CPU frequency scaling remains ordinary; rates are whole-job observations.
209 local tests PASS/108.799s.13 adapter tests PASS. Optional7b4b6ab74762 package
installed atomically with priorbcc5ad482862 retained. Initial Jellyfin API test
library POST response timed out20s after creation; test data already cleaned,
orphaned test-only library removed. Fixed ownership-before-mutation and60s
library mutation timeout; repeated test pending. Fresh regular-file image built
with accepted addon; offline validation PASS; exact ARM64 VM running. No physical
USB write, firmware/kernel/reboot or user library change.

Repeated live HLS stalled at first segment, although Main10 NVDEC/VIC route was
selected. Read-only150s cgroup trace identified concurrent CPU FFmpeg image
extraction (~700MiB anonymous) plus GPU FFmpeg(~360MiB anon+145MiB DRMshmem).
Aggregate1561292800 bytes crossed MemoryHigh1468006400; memory.events high grew,
no OOM. Journal confirmed image-extraction timeout on the temporary test source.
No GPU fault/kernel change. Disabled image fetchers and image limits only for
new temporary acceptance library; preserved actual user libraries and memorycaps.
Added operational caveat to RESOURCE_POLICY; no speculative frame-buffer or
kernel allocation change. New exact image normal VM and SMB/media VM both PASS.

Final Main10 live API PASS: Direct Play exact; actual GPU Main10 VIC1080p HLS
H264/AAC48k stereo,21.333ms initial A/V offset, external SRT/VTT,24s/8s/restart,
independent received audio/video decode. Zero workers, clean kernel, removed
test library/media; Shield Validation library preserved; test token logged out
and private authfile deleted. Exact image normal/media VM PASS (HTTP200, zero
failed units, identities, SMB1MiB/credential/missing-drive guards). Prepared
build/releases/shield-main10-vic-20261117T171417Z with copied/hash-readback image,
unchanged server boot payload, rollback and exact evidence. No physical deploy.
One final bounded Main10 mixed-LAN workload being checked before consolidation.

Final mixed Main10 load PASS:71.738s,1NVDEC/VIC/x264 transcode+2LAN range clients,
268919831 exact bytes/73 requests, zero workers/kernel unchanged, AAC/SRT/seeks
PASS. Worst API9.546s is a responsiveness follow-up; web0.0301s/SSH0.4365s.
Final token logged out/deleted, temporary media/library absent; actual Shield
Validation retained. Rebuilt shared-helper isolated probe,2 operator tests PASS.
Final release artifacts rehashed/read back after docs/concurrency synchronization.
Physical boot/storage/clean power/Wi-Fi/registered SSD and Android TV/24–72h
acceptance remain open; no implicit reboot/deploy/physical USB writes performed.

## Appliance priorities, thumbnail fix and HDR baseline — 2026-11-17

Created AGENT/APPLIANCE_TASKS.md as current forward queue; cleaned NEXT to point
to it. Explicit HDR tone mapping and hardware encoding TODO (not supported).
Added HDR_TONEMAPPING.md with precision/metadata/reference/gamut/HDR10/HLG gates;
NVENC continues from existing host-only ABI/bootstrap/method review, no activation.

Read official Jellyfin MediaEncoder.cs/Program.cs/ConfigurationExtensions.cs;
verified imgExtractPerfTradeoff and thumbnail/keyframe literals in installed
UTF16 .NET assemblies. Enabled FFmpeg:imgExtractPerfTradeoff=true in live
logging.json with metadata-preserving atomic replacement/private /run backup,
no restart. Source configure-resources.sh defaults it while preserving explicit
case-insensitive/nested/flat overrides. Live-reloaded setting tested with actual
Screen Grabber enabled, not disabled-test shortcut. Poster generated alongside
Main10 GPU HLS/AAC/SRT/24s-8s-restart and2LAN range clients:302576333 exact bytes,
82requests/57.196s, sampled peak965304320 bytes,0 new memory.high/OOM kills,
LAN API max0.250629s/loopback0.049962s versus previous9.546s LAN spike. Kernel
unchanged/zero workers; user library retained and private token revoked/deleted.

Added probe-hdr-cpu-ssh.py (explicit verified SSH opt-in, CPU-only256MiB/15s job,
192x192 PQ neutral patches). Independent zscale/linear-float/Hable/BT709 PASS:
y[0,23,60,142,230,255], UV128, unchanged kernel. tonemapxBT2390 FAIL:
y[0,28,73,179,255,177], highest patch darkens. Peak10->100 did not resolve it.
Preserve negative receipt; metadata/options/implementation behavior needs review
before naming a bug. Global HDR remains off; no GPU command/kernel change.

Built regular-file image using existing7b4b6ab74762 HEVC addon and new policy:
DEBIAN_BOOT_PROFILE=supported-vic-server DEBIAN_HEVC_USE_FOR_JELLYFIN=yes
DEBIAN_HEVC_RUNTIME_ADDON=<accepted addon> DEBIAN_OUTPUT_DIR=<reliability/image>
bash debian/build-vic-image.sh. Offline fsck/payload/identity PASS; debugfs read
verifies thumbnail option true. Exact normal ARM64 VM PASS, HTTP200/zero failed
units/new identities; not Shield boot evidence. Local210 tests PASS/114.504s,
then7 resource/13 adapter/2 HDR tests PASS; final complete suite pending here.

Final full suite213 PASS/109.841s. Added portable explicit-opt-in CPU HDR probe
and two fixture/no-implicit-SSH tests; negative tonemapx run produces a structured
FAIL receipt rather than dropping evidence. Resource default preserves nested,
flat and case-insensitive explicit .NET overrides (7 resource tests PASS).
Prepared refreshed release with unchanged boot/HEVC package, exact new-image
normal VM/resource proof and clearly labeled prior media-VM evidence. No media
logic changed, so no claim of new exact-image virtual-media test. Live token
revoked/deleted, actual user validation library and temporary /run rollback
backup retained; primary services remain active. No restart/reboot/flash.

Refreshed release: build/releases/shield-reliability-20261117T183327Z. Whole image and all bundle artifacts
rehashed/read back after final docs synchronization. Boot/HEVC binaries unchanged;
new thumbnail default is the live-accepted substantive image change.

## Definition of complete and stateful/atomic OS plan — 2026-11-17

Read-only repository architecture audit: stage-runtime.sh, build-vic-image.sh,
build-rootfs.sh, make-usb-image.sh, config.sh, stage-hevc-runtime.py,
install-hevc-runtime-ssh.py and existing architecture/maintenance docs. Confirmed
single fixed darcy-root rootfs; overlays/addons, dated factory tar and a component
symlink switch rather than coherent OS/state transactions. Consulted official
RAUC basic/integration and systemd-sysupdate manuals; neither proves Shield boot
integration, and sysupdate manual labels it experimental.

Added debian/APPLIANCE_LIFECYCLE.md with a completion contract, proposed Debian
package boundaries, persistent-state ownership, signed inactive-slot trial/
mark-good/rollback, DB migration compatibility and kernel/root boot blocker.
C1–C8 include clean build/release manifest, package-owned first boot, persistent
configuration/identity/Jellyfin/media state, interrupt/recovery tests, real client,
SSD/Wi-Fi/cooling/storage/power/automatic-startup/soak, and maintenance handover.
HDR/NVENC remain explicit separate goals; whole roadmap cannot be closed by
silently deferring them. RAUC/external A/B+state is a candidate to evaluate only;
no new update framework, filesystem, partition or boot payload implemented.
APPLIANCE_TASKS/NEXT updated; architecture links distinguish design from current
implementation. Docs-only diff/link checks; no tests needed for unchanged code.
No SSH, live change, image build, reboot, flash or physical USB write this turn.

## C1/C2 package-owned platform implementation — 2026-11-17

Implemented debian/appliance/release.json as explicit target/version/file inventory,
shield_build/appliance.py and build-appliance-packages.py. Builds actual ARM64
shield-platform and exactly dependent shield-appliance0.1.0~dev1 without dated
factory archives. Owns standard /usr paths, vendor systemd units, /etc conffiles,
thermal/media/storage/SSH/boot/shutdown policy and newly compiled THP helper.
No copied identity/credentials/firmware/kernel/media/console closure. Excludes
Debian-owned apt/dpkg logrotate and sources to avoid ownership collisions;
configuration merge integration remains explicit TODO. Source/compiler and
payload/package digests recorded, root-owned deterministic archives/epoch/modes.

Initial broad source inventory accidentally included ignored Python bytecode;
build rejected UTF8 decode. Replaced it with the explicit reviewed inventory,
added generated-cache rejection. Static unit destinations move to /usr/lib, but
runtime-generated media mount paths stay in /etc (do not globally rewrite that
prefix in script contents). Final packages:
build/appliance-20261117/packages-reviewed/.

PASS4 behavioral tests: same-input byte equality with differing umasks, ARM64/
root ownership/no known identity payloads, bad paths/duplicate destinations/
version skew/generated-cache rejection, real disposable dpkg install, changed
conffile upgrade, reinstall/removal with operator config and unowned state kept.
Those empty-root ownership tests bypass deps only inside temporary directories.
No host dpkg database touched. Real dependency gate is separate ARM64 VM.

Extended verify-prepared-vm.py --appliance-packages (read-only9p input, snapshot
root) with vm-appliance-packages.py. It refuses edited legacy unit files before
mutation, adopts16 matching overrides only inside QEMU, installs/reinstalls both
packages with dependency checks, verifies /usr/lib vendor FragmentPath, executes
packaged storage guard, reloads units and restarts Jellyfin HTTP200. MachineID,
SSH host keys and test mutable state preserved; zero failed units/clean exit0.
PASS receipt: build/appliance-20261117/vm-packages/VM-CHECK.json. This VM hook is
not a live migration utility, full first-boot integration or atomic updater.

Dashboard reads bounded package-declared /usr/lib/shield/appliance-release.json;
version/kernel-match or unmanaged/invalid state explicit; atomic update status
not implemented, never inferred.2 identity tests PASS;7-card Chromium Ghostty/
realPTY/mobile/log download/reconnect/logout PASS, no JS errors. Initial isolated
identity test missed media_storage import path; corrected test setup, no runtime
fallback change. Node absent from host PATH; syntax checked with cached
Playwright Node and full browser regression instead. Console addon rebuilt only
locally from locked cached inputs; no live Shield/package/boot changes.

Full217-test regression PASS/114.784s before identity UI additions; final219
PASS/112.903s. C1/C2 remain IN PROGRESS: console/media packages, complete upstream
input closure, fresh image/first boot, live-safe legacy/state migration still
needed before switching supported deployment. No physical image or updater
promotion, reboot, flash or USB write performed.

## 2026-11-17 — package/state implementation checkpoint

Implemented appliance/full.json four-package manifest, explicit locked component
and license inputs, preserved accepted media bytes under /usr/lib, vendor units,
missing-only durable first-boot config/defaults and dashboard package identity.
`build-appliance-packages.py ... --manifest debian/appliance/full.json --input ...`
PASS; input mapping private build/appliance-20261117/full-inputs.json.
`verify-prepared-vm.py ... vm-full-setup --profile vic --appliance-packages ...`
PASS real dependency-enforced ARM64 install/reinstall; credentials/identity kept,
17 hash-matched legacy unit adoptions, console/Jellyfin200 and zero failed units.
`python3 -m unittest discover -s debian/tests` PASS226/127.229s before C3 changes.
`test_appliance_state` PASS5: private capped offline snapshots, exact version and
hash checks, normalized committed SQLite WAL, staged restore never mutates target.
Prepared clean mmdebstrap VM bootstrap from signed repos with separately verified
hardware kit; initial attempt FAIL after assembly, retry retains full traceback.
Prepared RAUC test-only signed dummy images; host signature validation PASS.
Initial native loop-slot service FAIL cannot match QEMU vda1; explicit lab boot
slot override added. No physical disk/Shield/recovery changes or automatic reboot.
State activation/account migration/source distribution/boot rollback remain gates.

Full repository entry point `bash debian/test.sh` PASS233/132.117s, including
new factory archive corruption/identity tests. Direct unittest invocation omitted
the required fixture/dependency PYTHONPATH (artifact fixture FAIL); sandbox-only
run additionally lacked fakeroot permissions. Those are retained as failed
invocations, not a passing full framework result. Signed-repository retries use
network-enabled disposable VMs; RAUC service package/D-Bus policy added after
observed service startup failure. Clean bootstrap and RAUC final VM pending.

## 2026-11-17 — RAUC VM and strict state policy

PASS build/appliance-20261117/vm-rauc-service/VM-CHECK.json, RAUC1.13 native
ARM64 QEMU: wrong key/corrupt/wrong board rejected without slot writes; valid
signed bundle installs into inactive loop-backed ext4, activeA and state marker
unchanged, candidate contents checked, next-primaryB/currentA verified. Clean VM
exit. Debian needs rauc-service for D-Bus ownership policy; reload policy before
starting the custom lab service. QEMU boot-slotA is explicitly overridden because
actual root is vda1, not a lab slot. No actual slot boot, rollback, interruption,
Shield selector or application DB transaction proof. No RAUC in appliance image.
PASS6 state tests after adding independent whitelist validation: forged snapshot
inventory cannot smuggle passwd/shadow or another unapproved path into staging.
The initial full implementation checkpoint c3621bd was pushed to main.

## 2026-11-17 — clean-root integration corrections

Confirmed native bootstrap failure: mmdebstrap restores/removes its temporary
policy-rc.d, so later unconditional unlink failed. Explicitly recreate the build
policy after mmdebstrap for chroot application installs, and safely remove it at
export. Reviewed retry running in bootstrap-reviewed using bootstrap-input-reviewed.
Factory resource review also found vendor apt/dpkg/accounting/Jellyfin transforms
must be applied to the clean root. Bootstrap kit now hashes and supplies existing
reviewed factory-only transforms and apt/dpkg policies; configure-resources uses
correct /usr vendor timer link for packaged roots. PASS8 resource tests including
vendor timer activation and existing rotation/ownership/custom-setting behavior.
C3 whitelist expanded to selected Jellyfin/Samba/iwd/SSH configuration and media
mount unit. PASS6 state tests with those paths preserved in staging. No active
restore, app account/DB migration, physical USB write or Shield changes.

## 2026-11-17 — offline account/configuration staging

PASS10 state tests: selected administrator/password-aging metadata is saved only
in private STATE.json, whole passwd/shadow/group and user private keys excluded;
selected authorized public keys captured. Different target UID/GID/name/group
mapping refuses before staging. No password/group/ownership application occurs.
Package file inventories supply old/new default hashes for conservative three-way
configuration selection: new untouched defaults retained; operator-only changes
preserved; concurrent changes require explicit merge and publish nothing. Target
root remains unchanged. C3 activation/persistent mounts/database migrations remain
pending. Receipt:build/appliance-20261117/state-merge-tests.log.

## 2026-11-17 — clean packaged factory image passes first boot

PASS bootstrap-reviewed/VM-CHECK.json: entirely fresh native mmdebstrap Debian13
ARM64 root,260 signed-repository packages, explicit hardware inputs, no factory
clone; export succeeds and VM powers off cleanly. PASS image/OFFLINE-CHECK.json:
284 package file hashes/modes/owners, fresh identity/database exclusion, ext4 fsck.
`make-usb-image.sh rootfs usb-disk-appliance` PASS GPT+whole partition hash.
PASS vm-clean-firstboot/VM-CHECK.json: exact new image boots with only paired
7.3.3-shield-vic-test modules; native FFmpeg/console dependencies pass, selected
/usr media ExecStart, unique machine ID/host keys, SSH active, web/Jellyfin200,
zero failed units,2882191360 root bytes free, clean exit. Generic QEMU only.
PASS full239 tests/127.343s (framework-state-merge.log). Server recovery payload
recheck PASS SHA230ba547c10dba55f0301180ea33e313f6474bf612b7a176a381e93f72389d9e,
unchanged kernel/firmware/hardware tree; no new device write authorization.
A separate fresh-image Samba VM now adds image/script SHA receipts and disposable
media transfer/absence checks; final private candidate packaging pending.

## 2026-11-17 — fresh-image Samba failure and correction

FAIL vm-clean-media: registration reached the separate ext4 media fixture but
could not create /etc/systemd/system/smbd.service.d/30-media-mount.conf. The old
overlay supplied the directory; package-owned vendor units do not. Fixed
shield-configure-media to create its mutable drop-in parent. Behavioral temp-/etc
registration test PASS (fake media provider/systemctl, fakeroot; no real mounts).
Full package version advanced to0.2.0~dev3; packages-dev3 rebuilt with locked
inputs. Base archive is the uninitialized mmdebstrap factory produced this turn,
not a live backup; optional explicit --factory-base validates identity/database/
package/kernel gates and records its hash plus original bootstrap receipt hash.
Native refresh/extract/dpkg/security update/sanitize/export runs in a separate
root inside QEMU. Source bootstrap remains the default, requiring no dated cache.
Bootstrap-dev3 prototype was superseded before export to correct provenance
wording and include full signed security upgrades; final run bootstrap-dev3-reviewed.
Dev2 image is not the final candidate; corrected-image Samba check pending.

## 2026-11-18 — corrected dev3 candidate complete

PASS240 local tests/134.368s (framework-dev3.log). Native verified-factory refresh
bootstrap-dev3-reviewed PASS with signed APT/no outstanding upgrades and explicit
parent factory/bootstrap hashes. image-dev3 archive284 package files, identity/
DB absence, ext4 fsck, canonical GPT and full partition hash PASS.
vm-dev3-media PASS: exact image/script SHA receipts, native runtime checks,
console/Jellyfin200, SSH, unique identity, zero failed units,2918436864 root bytes
free, one paired kernel tree; real1MiB Unicode SMB transfer hash matches, wrong
password refused, mounted-media account creation/order and absent-share/root
fallback checks PASS. Clean QEMU exit0. Generic VM only, no Tegra proof.
`prepare-appliance-release.py --image build/appliance-20261117/image-dev3 --vm
build/appliance-20261117/vm-dev3-media --bootstrap build/appliance-20261117/bootstrap-dev3-reviewed
--packages build/appliance-20261117/packages-dev3 --tests build/appliance-20261117/framework-dev3.log`
PASS: build/releases/shield-appliance-20261117T225250Z,20 artifact hashes/readback,
Windows-compatible names and archived deb hashes checked. Physical image SHA256
b3a1bc2a70eafb77cdb2661153aa18833b5b171d40b8bd1bf44ec51b797354bb.
No physical disk writes, device flashing or Shield reboot. Boot payload unchanged.
This is a fresh bring-up factory candidate; state restore activation, A/B updater,
HDR tone mapping, NVENC, source distribution and attended hardware gates remain.

## 2026-11-18 — dev3 physical root-mount failure: empty GPT arrays

User boot dump shows USB sda but no sda1. Read-only Windows inspection evidence
under Downloads/shield-usb-inspection-dev3 (private, not committed) inspected on
host. CONFIRMED primary and physical-end backup partition-entry arrays are both
entirely zero; headers/array CRCs are valid. This is an empty GPT, not evidence
that the expected root partition exists. At original image backup position an
older darcy-root entry remains (same bounds/type/name, differing partition GUID).
USB ext4 root first65536 bytes at offset1048576 match the dev3 image exactly,
including filesystem UUID. This supports intact root prefix, not whole-filesystem
health. Cause/timing of metadata replacement unverified. Old single-header fix
cannot restore empty entries. Next repair must reconstruct entries and consistent
primary/physical-end headers, with backups/dry-run/explicit physical-write approval;
alternatively rewrite verified whole image then inspect before Shield boot.
No physical writes or Shield commands performed by agent.

## 2026-11-18 — evidence-bound empty-GPT restoration prepared

User reports Etcher completed; metadata replacement timing/cause remain unknown.
Prepared build/usb-gpt-restore-dev3-reviewed from saved inspection and known dev3
image SHA. New tool Restore-UsbGpt.ps1 defaults to read-only; exact four-range
allowlist totals33792 bytes: backup entries/header then primary entries/header.
Preserves protective MBR and root, saves original metadata to native Windows
backup directory, requires full4GiB root SHA match to original image before any
write, rereads metadata, verifies every write. Known before/after states permit
safe retry; unknown/partial hashes refuse. No physical-disk commands run by agent.
PASS2 synthetic GPT tests: independent sfdisk validates both reconstructed tables,
MBR/root sentinels preserved; CRC/nonempty/root/geometry mismatches refuse.
PASS actual PowerShell7.7 Linux regular-file fixture (NOT Windows/USB): syntax,
dry-run no writes, apply33792 bytes verified by sfdisk, no-op repeat, interrupted
range resume, changed root refuses without writes, full root SHA preserved.
Receipts/logs private build/usb-gpt-restore-dev3-reviewed/TEST-CHECK.json.
Portable official runtime downloaded/checksummed under build only; startup needed
invariant globalization and build-local XDG cache/config/data, no system install.
Windows PowerShell5.1 execution/physical dry-run pending. Actual USB writes remain
explicitly gated; next user action is read-only dry-run, not -Apply.

## 2026-11-18 — user authorizes complete external USB replacement

Physical Restore-UsbGpt dry-run refused because actual4GiB root SHA differs from
factory despite matching first64KiB. No GPT write performed. Whole hash includes
unused filesystem blocks; corruption is not proven. Adapted read-only backup
helper with optional GeometryImage for captured entirely empty GPT, exact source
prefix/size gates and before/after metadata/prefix consistency. Actual PowerShell
regular-file test PASS backing up a deliberately differing4GiB root/readback;
no source writes. User then explicitly authorized overwriting USB contents, so
backup/preservation branch is no longer required before replacement.
Prepared build/usb-rewrite-dev3/write.json against known source image SHA and
31GB inspected target; full image data copied without sparse skipping, physical-
end backup GPT made consistent and MBR/primary committed last. New source image
bytes/partition geometry unchanged; only protective MBR/header adjusted to actual
disk size. Expected readback hash accounts for that normalization. No internal
Shield/Fastboot commands. Source validated before target opening; guarded USB
name/size/system/prefix checks; default dry-run, explicit -Apply for replacement.
PASS actual Linux PowerShell7.7 regular-file full rewrite: dry-run no writes,
complete normalized-image readback, independent sfdisk both GPT copies, entire
root SHA identical to source. Receipt build/usb-rewrite-dev3/TEST-CHECK.json.
Physical Windows run remains pending and belongs to user. User approval already
covers full external USB replacement; do not ask again for that same action.
After write: safely eject/reconnect and inspect BEFORE Shield boot to establish
metadata persistence. Root prefix/readback difference source-first64 hash is
expected after GPT normalization; current entries should match image and label
must be darcy-root. No agent physical disk writes occurred.

## 2026-11-18 — physical full rewrite reaches GPT readback failure

User ran authorized Write-UsbImage -Apply. Source SHA passed, data replacement
completed, complete normalized image-prefix SHA readback passed (otherwise earlier
line80 would throw), but subsequent per-GPT-range verification failed. Which
range/current physical bytes remain unknown with old generic error. No further
write advised. Next independent read-only Inspect-UsbImage uses its separate512-
byte-buffer handle to capture primary and physical-backup metadata while still
connected; distinguish actual changed sectors from writer readback behavior.
Do not infer drive failure/Windows interference yet or blindly repeat -Apply.
Writer error now reports range name/offset/expected/actual hash for future runs;
no new agent device operation. Current image on physical USB not accepted.

## 2026-11-18 — independent GPT read matches every planned byte

User independent Inspect-UsbImage after full rewrite: primary GPT CRC/array CRC
valid, entries exactly match dev3 image, label darcy-root, physical-backup header
CRC valid, root magic present. Agent inspected saved sectors and independently
hashed all3 planned regions: backup entries, backup header, primary prefix all
exactly match write.json. Expected normalized first64KiB hash9c364132... also
matches. Earlier generic writer GPT readback failure is NOT reproduced with the
independent512-byte-buffer handle; cause unproven, large sequential-buffer/raw
USB EOF behavior a lead, not confirmed drive failure. No further write advised.
User next: safely eject/reconnect then same read-only inspection; if same valid
entries/name/CRCs persist, boot USB via existing server recovery payload.
False first64k_matches_image is expected because headers/PMBR were intentionally
normalized to physical disk size. Local writer final checks now close data
handle and reopen a fresh read-only512-byte-buffer metadata handle. No agent
physical device command, no additional flash or format.

## 2026-11-18 — new packaged image physically booted; SSH login PASS

User requests login to running new version. Strict old host trust correctly
rejected changed first-boot identity. Authenticated bring-up web console read
only the public host key/build versions; offered SSH fingerprint matched that
public key. Separate ignored build/live-dev3-20261118/known_hosts established;
password login over strict SSH succeeded using FD input (not command arguments).
No authorized_keys edits, private key copying or reusable-image identity changes.
READ-ONLY HARDWARE PASS: kernel7.3.3-shield-vic-test; all four packages0.2.0~dev3;
root/dev/sda1 ext4 rw/noatime; root3.9G/950M used/2.8G available; zero failed units;
SSH/Jellyfin/web-console/thermal-guard active; wired routable address and Wi-Fi
interface down. Thermals CPU42.5C,GPU42C,PLL39.5C,memory42.5C at observed idle.
sudo-n available. Private full output/host trust under build/live-dev3-20261118.
This verifies first physical packaged-image USB/Ethernet/service boot, not GPU
workloads, real media disappearance, repeat power/storage durability or soak.
No OS setting change, device reboot, physical write or kernel flash by agent.

## 2026-11-18 — latest installed-build physical acceptance run

PASS read-only package audit/intentional SSH conffile difference, USB-root GPT
hashes/CRCs on Shield, root startup fsck Result=success; Ethernet1000full with
zero observed RX/TX errors/drops. Physical startup19.256s (kernel12.793+userspace
6.462), not controlled cboot benchmark. Current services healthy/no restarts.
PASS physical Chromium Ghostty/PTY, package identity, client panel/mobile,
current/previous/early log downloads and reconnect/logout; private screenshots.
PASS Main8 NVDEC/VIC288frames28.616fps/44C; Main10288frames26.257fps/44C.
PASS Main10 full2878frames NVDEC/VIC1080p +CPUx26434.246fps/84.039s,
peak448421888 cgroup bytes/55C; unchanged kernel, temp removed.24 seek hashes
exactly match prior accepted hardware output. Runtime/usr/lib/shield-hevc.
PASS live Jellyfin Main8/Main10 direct-byte/HLS1080p/AAC/SRT/poster/24-8-0s seek/
independent decode/cancel/cleanup; zero memory.high/OOM/HTTP failures. Main10
peak1066590208 bytes, worst loopback API58ms. Initial startup POST/User404 fixed
by required GET/Startup/FirstUser initialization before updating approved fresh
shield/shield user. No existing-account reset, no DB baked into factory.
Primary source: https://raw.githubusercontent.com/jellyfin/jellyfin/master/Jellyfin.Api/Controllers/StartupController.cs
PASS mixed Main10 HLS +2LAN Direct Play:313973332 exact bytes/85 range requests;
worst API77ms/web27ms/SSH800ms,16 health samples; zero remaining workers.
PASS bounded CPU fallback (H264, non-admitted small HEVC, unsupported hflip),
each2frames, not broad conformance. Actual service32MiB logs/256MiB transcodes
mount limits and8MiB x3 logging verified; logrotate debug parses. Physical absent
media guard/closed445 and unwriteable root underlay PASS; real SSD still pending.
PASS2-sample monitor smoke only; no24/72h claim. Android TV32MB two-clip SDR/AAC/
SRT validation library prepared with image fetchers disabled; human check pending.
Known PARTIALs: Wi-Fi scan2networks but generic NVRAM MAC, no association test;
network-based IWD randomization uses permanent MAC+SSID so is NOT a per-device
identity fix when that MAC is generic. Primary source:
https://kernel.googlesource.com/pub/scm/network/wireless/iwd/+/master/src/iwd.config.rst
Missing optionalRTL8168g firmware staged for futurebootstrap (firmware-realtek,
~19MiB installed; simulation only, not installed live or in immutable dev3 image).
One older8MiB corrupt .journal~ verified/preserved hash-matched on host; active
journals verify, remote old evidence not deleted, recurrence/power test pending.
regulator_ignore_unused intentionally explains console message; no rail changes.
Final observed rootfree2780815360,journals26206208,temps30–34C,zero failed units,
no test workers; only retained test library is Shield Validation. Latest source
regression242 PASS/126.243s. Private evidence build/live-dev3-20261118.
No reboot/flash/physical write; attended client/power/SSD/Wi-Fi/soak still open.

## 2026-11-18 — attended dev3 power-cycle started

User explicitly approved one poweroff and will restart manually. Saved baseline
to private build/live-dev3-20261118/powercycle-before.log; external root mounted,
zero failed units, shutdown capture/thermal guard active, PMIC handler registered.
Issued `sudo -n systemctl poweroff` over verified SSH; command returned0.
Physical poweroff, restart and next-boot filesystem/journal checks PENDING user
observation/restart. No second poweroff, reboot or disk write authorized here.

## 2026-11-18 — attended restart, HDMI and capture correction

PASS physical restart: new boot identity, root/dev/sda1 ext4 clean according to
fsck, zero failed units; Jellyfin/web/thermal/shutdown units active. Systemd
time14.176s(kernel5.959+userspace8.216), not full cboot-to-client timing.
PARTIAL shutdown: one approved poweroff command returned0; user restarted.
Physical LED-off/time/power-removal detail remains pending. Previous journal
ends near command acceptance, with no captured teardown; do not certify clean
shutdown from network return or filesystem clean alone.
FAIL journal durability: boot rotated corrupt system journal; user journal also
rotated on read/access. Three archived files fail verification; current system
and user journals verify. Four closed8MiB journals preserved privately in
build/live-dev3-20261118/restart-closed-journals.tar; nothing deleted/vacuumed.
Cause is unproven; investigate USB/write durability with attended capture.
FIXED execute permissions: packaged paths were correctly relocated, contrary to
initial commentary suspicion. Both shutdown capture and late hook were0644,
so active RemainAfterExit status did not prove ExecStop could run. Source modes
now0755; same two installed modes corrected. Explicit capture invocation PASS,
created mode0600 bounded26874-byte latest.log and fsynced it. This manual
invocation is not a completed shutdown capture. Real package extraction test
now asserts both0755 modes; all4 package tests PASS. Current immutable release
is unchanged; next build must incorporate mode fix. No service stop/reboot.
HDMI: inherited simpledrm framebuffer only, fb0 blank4(powerdown), no native
HDMI connector. Reviewed VIC profile disables both display controllers and
keeps Nouveau blacklisted; kernel says SOR missing output definition for heads.
This explains no supported native hotplug path, not the exact cause of signal
loss. Reversible write0 to fb0/blank accepted/read back0; user picture result
pending. No display-driver load, rail/clock/kernel change or further poweroff.
Private receipts:restart-*.log and restart-followup.py in current QA directory.

## 2026-11-18 — user observations close attended feedback

PASS user-observed autonomous physical poweroff: green LED went out by itself;
no cable pull needed. Elapsed time not provided. Subsequent manual startup and
network/services/root fsck already passed. This does not close journal durability
or unattended Linux re-entry; additional archived journal corruption remains open.
FAIL HDMI recovery: user confirms still no HDMI signal after fb0 unblank0.
Do not equate framebuffer state with a working connector or promise cable
replug recovery. Stable local HDMI console remains a separate display task;
SSH/web terminal remain available. No further poweroff/reboot authorized.

## 2026-11-18 — journal durability and boot-framebuffer investigation

PASS small online external-root file test: three8MiB patterns, each fsynced then
O_DIRECT readback SHA match;28.246s total; temporary files removed. New rotated
system/user journals verify. Old three damaged archives fail independent host
verification too; no deletion. First restricted host check could not create
scratch files(offset0/EROFS); correctly rerun with temporary-file access.
IMPORTANT correction: post-restart kernel shows ext4 journal recovery before
fsck clean. Root recovery succeeded, but clean previous unmount is NOT proven.
Affected final objects have zero-filled tails; incomplete persistence remains a
hypothesis. No new USB I/O error observed. Current profile disables THP for
journald as intended. Root cause/repeated shutdown durability remain OPEN.
Prepared1MiB fsynced0600 canary on external root plus host-side closed-journal
hashes:build/live-dev3-20261118/next-powercycle-baseline.json. Retained for next
separately approved powercycle; no automatic reboot.
SOURCE lead: matching sor.c tegra_sor_probe reparents output clock to safe clock
and resumes/suspends SOR while DCs are disabled. Live DRM has no active native
HDMI CRTC; unblank0 failed physically. Added isolated supported-vic-bootfb-test
profile disabling unused SOR nodes; only SOR1 status differs in compiled DT.
PASS local payload build/structure: kernel, firmware, U-Boot identical to server;
root/PMIC/NVDEC/VIC unchanged. Image12732416bytes,SHA256
97411737c5ed0509401eeaf47e8a3a3103952646a1732d52cacc52231a710145.
Artifact:build/boot-uboot-darcy-supported-vic-bootfb-test.img.
First build lacked mkimage on PATH; rerun with existing build/host-tools tools
PASS(no download). Direct unittest invocation lacked framework PYTHONPATH;
full configured `bash debian/test.sh` PASS243tests122.021s, no skips.
Compiled DT test verifies exact isolation against reviewed server.
No hardware flash/kernel swap/driver unbind/clock write/poweroff was performed.
Hardware HDMI preservation and next shutdown are PENDING explicit approval.
See debian/HDMI_DURABILITY_FOLLOWUP.md for acceptance/rollback and limitations.
Private receipts and logs:build/live-dev3-20261118/.

## 2026-11-18 — approved shutdown before optional HDMI deployment

User explicitly approved one shutdown. Saved current logs and canary checksum
to private build/live-dev3-20261118/bootfb-before-poweroff.log. Explicit bounded
shutdown capture and journal sync passed; `sudo -n systemctl poweroff` returned0.
Command receipt:bootfb-poweroff-command.json. Physical LED-off and next boot
checks pending. No Fastboot, flash, USB write or second shutdown executed.

## 2026-11-18 — bootfb hardware result

PASS user-observed HDMI: new recovery-only bootfb payload resolved signal loss.
SSH confirms BOTH SOR DT nodes disabled, same7.3.3-shield-vic-test kernel,
external root/dev/sda1, zero failed units, all server/guard services active.
Main10 NVDEC/VIC288/288frames PASS26.136fps,peak43.5C,381263872bytes; no health
errors/kernel changes; scratch removed. This bounded decode/scale test does not
include x264 encoding or supersede prior full-stream performance receipts.
PASS persistence comparison:1MiB fsynced canary and ALL5 closed-journal baseline
SHA256 values unchanged across shutdown/manual startup.
FAIL shutdown durability: ext4 journal replay again; two additional journals
which were active at shutdown now fail verification. Current journals verify;
old closed copies retain identical hashes. Preserve new archives in ignored
bootfb-new-damaged-journals.tar; no deletion or repair. This narrows observed
damage to active journal tails in this sample, not proof of a single root cause.
Shutdown capture file is readable from previous boot; it ends around manual
pre-shutdown invocation, so do not claim complete teardown evidence from it.
Reported startup27.086s(kernel12.485+userspace14.600), uncontrolled comparison.
No new kernel flash/poweroff by agent. Current user-deployed bootfb image is
12732416bytes,SHA97411737c5ed0509401eeaf47e8a3a3103952646a1732d52cacc52231a710145.
Private evidence:bootfb-live-diagnostics.log,bootfb-storage-comparison.json,
bootfb-journal-verify.log,bootfb-gpu-main10.json,bootfb-post-gpu.log under
build/live-dev3-20261118. Keep hardware cold/hotplug/multiple-cycle gates separate.

## 2026-11-18 — next-release HDMI selection corrected

User asked whether HDMI fix was staged for the next image. Audit found only
the optional profile was committed: prepare-appliance-release.py still selected
the old server payload. Corrected stager to require the accepted bootfb image
and freshly regenerate its structure check via --bootfb. Bundle filename stays
boot-hevc-server.img. Added --bootfb mode to existing checker (no extra checker
script): exact SOR-only DT delta plus bootargs, same kernel/firmware/U-Boot,
matching modules and wrapper checked. PASS actual bootfb receipt matches deployed
SHA97411737c5ed0509401eeaf47e8a3a3103952646a1732d52cacc52231a710145.
Legacy checker remains unchanged by default; syntax checks passed. No new full
root image/release assembled and no existing immutable bundle modified.

## 2026-11-18 — current-state documentation consolidated

User requested project docs/current state refresh. Replaced901-line active status
and appended acceptance timeline with current snapshots; retained original
chronological material in AGENT/archive/STATUS-through-20261118.md and
ACCEPTANCE-through-20261118.md. Updated top-level README, Debian build entry,
runbook, NEXT/roadmap/GPU/validation and recovery context. Corrected stale
no-HEVC/no-hardware-boot/old-release assertions at active entry points.
Current deployment remains dev3 root+separate bootfb recovery+live execute-bit
fix. HDMI PASS, bounded GPU/Jellyfin PASS; shutdown write durability OPEN with
active-journal damage. Next-release source selects accepted HDMI payload; no new
complete root image/bundle built. Kept actual-client/SSD/Wi-Fi/soak/state/atomic
update/source-license/HDR/NVENC gates explicit. No code/runtime/device change.

## 2026-11-18 — dev4 deployment bundle built and verified

User requested a new USB-deployable bundle. Advanced full manifest to0.2.0~dev4.
Built all4 packages with unchanged hash-locked console/media/license inputs;
actual package extraction confirms capture+late-hook0755. Prepared matching
modules/firmware bootstrap kit and ran clean native ARM64 mmdebstrap (no factory
reuse) inside disposable QEMU. Signed repositories,261 installed packages,
firmware-realtek20250410-2,Jellyfin12.4+deb13/systemd257.13-1~deb13u1; sanitized
factory archive exported, clean VM exit0.
PASS284 package-file/identity/ownership checks; NIC rtl8168g-2.fw present; ext4
fsck and GPT+full partition hash. PASS243tests136.977s(local-tests.log).
PASS exact-image vm-media: Jellyfin/web200, fresh identity, zero failed units,
2862362624bytes free, one paired module tree;1MiB Unicode SMB transfer hash,
wrong-password rejection, mount/account ordering and absent-media protection.
Late shutdown marker ran with root read-only; QEMU exited0. Generic VM only.
Release:build/releases/shield-appliance-20261118T131301Z. Includes accepted
HDMI boot-hevc-server.img, matching stock recovery, scripts/packages/checks.
USB4311744512bytes,SHA3a697666087ddbda48e978924d234b91da093d5448c5c4dff8db08b327c25c5e.
ZIP459871911bytes,SHA6dc4d23ec8dd0516d04f638185bd63bcc9023fd9b63f9484c6f34057f3c43554.
Portable PowerShell initially could not start (missing ICU/cache permissions);
required runtime env/invariant globalization and normal cache access fixed host
launch, then all bundle hashes PASS. ZIP CRC PASS; Windows Downloads ZIP copy
SHA readback PASS. No physical USB writes or live Shield changes/shutdown.
New factory image does not contain current Jellyfin DB/media/login keys; back up
before replacement. Kernel/boot matches already running HDMI payload, so no
additional flash needed there. Shutdown write durability remains explicitly OPEN.
Private receipts:build/appliance-20261118/BUILD_PLAN.json,RELEASE.json,logs and
bootstrap-native/vm-media; current live root stays dev3. No full atomic updates.

## 2026-11-18 — main README quick-start guide

Added hardware/host/recovery requirements and four-step bundle/source setup,
external USB imaging, guarded recovery-only payload installation and first-login
Jellyfin/Samba/verification guidance. Distinguishes fresh factory replacement
from state migration, existing matching payload from unnecessary reflashing,
inspection from full readback, and attended boot from automatic Linux startup.
No actual install/flash/disk write executed. README relative links and git diff
whitespace checks PASS; documentation-only, full test suite not repeated.

## 2026-11-18 — GitHub Actions CI foundation

User requested build/verify workflows and final-image artifact publication;
selected private GitHub release for reviewed external inputs. Added source CI
(PR/main/manual/reusable) and trusted-main image workflow. Actions pinned to
official immutable checkout/upload v7 commits, read-only token permissions,
no PR secrets/self-hosted runner, success-only image allowlist; failure phase
reports exclude SDK/raw VM logs. Dependabot tracks Actions updates.
Prepared private build/ci-inputs/shield-ci-inputs.tar.gz (1162 files), SHA256
279a80a3248208b29282f891b98d89ec7a7fe4608bbe8745413e15d222a3aee1.
Committed lock pins data hashes and hardware/component source fingerprints;
hydration rejects links/traversal/extras/missing/hash mismatch. Kit contains
paired kernel/modules/boot/firmware, six locked components and sanitized factory
VM builder; no stock recovery/live device backup. OS/packages rebuilt in CI,
hardware/media binaries imported explicitly, not a source-only claim.
PASS actionlint1.7.12 and shellcheck;9 new boundary/workflow tests. Existing
full-cache suite252tests143.003s PASS. Clean-cache probe initially failed missing
public VA headers, then HTTP test depended on cached Ghostty WASM. Declared VA
headers in CI installer and made HTTP unit fixture explicitly minimal valid
WASM (real Ghostty remains separate browser/VM acceptance). First pipeline also
leaked DEBIAN_OUTPUT_DIR into temporary fixture roots; fixed per-phase env.
Clean checkout250tests22.607s PASS,63 documented optional skips. Matching kernel
config, package build and bootstrap kit PASS; clean QEMU bootstrap IN PROGRESS
under build/ci-integration. No live Shield/USB/Fastboot action.
GitHub image activation still requires owner settings documented in debian/CI.md:
SHIELD_CI_INPUTS_REPOSITORY,SHIELD_CI_INPUTS_TAG,SHIELD_CI_INPUTS_TOKEN. No token
requested in chat or committed. Remote CI and full integration pending.

## 2026-11-20 — GitHub Actions continuation

PASS local isolated dev4 pipeline through publication staging, ext4 fsck and
exact-image ARM64 VM checks (image SHA256
dd1455c860d5d19fc9c0b79f9557968e891b7a2fa063786d982de25db0f45219).
`sha256sum -c SHA256SUMS` passed for all nine staged files. `actionlint`,
three workflow unit tests with PyYAML, and `git diff --check` passed.
Pushed `f953552` to origin/main. Unauthenticated Actions API returned HTTP 404.
Hosted source result, private release/tag setup and hosted image upload pending.

## 2026-11-23 — Actions workflow follow-up

`git pull --ff-only origin main` found main up to date at f953552. The image
job now runs the existing verification suite once through its build entry
point, reports inaccessible private input repositories explicitly, and names
artifacts by commit, run and attempt. The Debian job setup installs DT tools
and creates the OpenSSH runtime directory needed for policy validation.

PASS actionlint, ShellCheck, and isolated source tests (251 total, 61 optional
skips). Hosted failure logs and upload results remain unverified.

## 2026-11-23 — hosted configuration failure explained

The November 20 manual Actions run failed with an empty INPUT_TAG. Its
repository context was private and pointed to the project itself. The image
workflow now defaults both tag lookups to inputs-v1, with the existing
variable as an override, and reports the expected asset on download failure.
PASS actionlint and 10 focused CI tests. Hosted artifact remains pending.

## 2026-11-23 — resumed shutdown durability review

Read-only SSH on the same boot after more than five days: zero failed units,
Jellyfin/web/thermal guard active with zero restarts, 2.6 GiB root available.
Canary SHA-256 matches the retained baseline. Matching storage/journal error
lines were confined to the known startup replay/corruption in retained logs.
PASS bounded health check, not a continuous soak or shutdown acceptance.
Reviewed SCSI shutdown and kernel poweroff ordering. The USB queue reports
assumed write-through, so the SCSI shutdown cache sync is conditional and its
absence is not evidence of premature PMIC poweroff. Added the attended
same-image USB-stick/SSD comparison and acceptance criteria to
debian/HDMI_DURABILITY_FOLLOWUP.md. Private receipt:
build/live-dev3-20261118/20261123-durability-readonly.log. No hardware changes.

## 2026-11-23 — offline Jellyfin ownership preflight

Snapshots with Jellyfin files now record the service UID/GID. Restore staging
requires both IDs to match the target. Legacy Jellyfin snapshots without that
metadata must be recreated from the offline source. No account file or file
ownership is applied to the target. PASS all 11 offline state tests, including
matching IDs, mismatched IDs, legacy snapshot refusal and SQLite WAL handling.

## 2026-11-23 — unattended media and lifecycle verification

- PASS physical 4K SDR HEVC NVDEC on the installed dev3 bootfb profile.
  Compared 24 unscaled frames with CPU decode for each Main8/Main10 source
  at stream start and at a 24-second seek. All 96 frame hashes matched.
  Main8 NVDEC/VIC with CPU x264 encoded 2,878 frames at 38.40 fps, peak
  55 C. A 288-frame Main10 VIC retest passed at 26.45 fps, peak 42.5 C.
  Kernel logs stayed unchanged. Profiled hardware checks now require measured
  NVDEC time and, in VIC mode, measured VIC time.
- PASS actual Jellyfin Main8/Main10 Direct Play and HLS, AAC, external
  subtitles, seeks, and cleanup. The initial run lacked the volatile auth
  file. Authenticated with the existing account and revoked the test session
  after checking both libraries were cleaned up. Actual Android TV quality
  and broader stream conformance remain open. The supplied 1080p and 4K
  clips are H.264 High SDR and do not exercise this HEVC path.
- PASS private online backup: 39 files, one database. Disposable SQLite
  integrity and archive ownership checks passed. Live restore activation
  and cross-database atomicity remain open.
- PASS partial CycloneDX 1.6 inventory validated with the official schema
  using the 261-package dev4 build receipt. Both publishers include it in
  their checksum manifests. Embedded component and license coverage are
  incomplete. Existing release files were not altered.
- STARTED 24-hour read-only dev3 baseline monitoring, first two samples
  clear. Intended-storage soak acceptance still pending. PASS 254 local
  regression tests, 10 focused CI tests and diff whitespace checks.
  Private evidence lives under build/qa-20261123.

## 2026-11-23 — HDR10 throughput and NVENC compatibility investigation

- Ran the existing neutral PQ probe with a new `--implementation tonemapx-hable`
  option. Native PASS [0,21,54,135,255,255], chroma 128. The 877-code
  QEMU ramp confirmed the BT.2390 highlight reversal at both tested peak
  settings and ranges. Hable and zscale stayed monotonic.
- Verified Jellyfin's 4K60 HDR10 test clip against its published SHA256 and
  remuxed five seconds. Three bounded native FFmpeg runs measured CPU decode
  15.77 fps, decode/scale/Hable 13.63 fps and x264 output 11.52 fps. FFprobe
  confirmed 1080p yuv420p TV-range BT.709 output. No Jellyfin settings changed.
- Used FFmpeg `-bsf:v trace_headers` to identify default HEVC scaling matrices
  on the rejected original media. Re-encoded a 24-frame single-slice PQ fixture
  with `scaling-list=off:ref=2:bframes=0`. Compared with the existing
  `benchmark-hevc-ssh.py` remote harness (installed decoder, explicit profiling).
  PASS 24/24 exact 4K 10-bit frame hashes versus CPU, 395 ms NVDEC, zero VIC
  time, 39.5°C peak, unchanged dmesg. The actual clip still needs scaling-list
  implementation and the output path needs 10-bit-preserving optimization.
- Used `tar`, `dpkg-deb`, `readelf` and `strings` on NVIDIA's downloaded
  Jetson L4T R32.7.6 packages. Confirmed the `/dev/nvhost-msenc` and NvMedia
  dependency of the vendor encoder stack without running any vendor code.
  No hardware encode output, flash, reboot or physical disk writes.
- Private receipts under `build/hdr-investigation/` and
  `build/nvenc-research/vendor-32.7.6/`.

## HDR and NVENC follow-up

Built ABI 3 HEVC parser/runtime with `build-ffmpeg-hevc.py --vic-main10
--no-promote`; reused only hash-checked FFmpeg after runtime-only changes.
Passed 24/24 independent original HDR10 decode and exact 1080p PQ hashes.
Verified source-stream alpha VIC byte scaling with synthetic and real inputs
and compared candidate SDR output against installed output.
90-frame HDR10 to BT.709/x264 run improved from 11.52 to 21.78 fps, below
real-time 24 fps on the measured clip. Readback remains a major cost.
Packaged the optional runtime via `prepare-hevc-runtime-addon.py`.
Traced H.264 firmware calls in the Tegra210 vendor library using AArch64
objdump. Recorded observed word offsets, address relocations, and outstanding
layout work in NVENC_RESEARCH. Physical evidence is under
`build/hdr-investigation/`. No installation or device power cycle occurred.

Added opt-in `--tonemapx-dir` with the hash-locked Jellyfin FFmpeg v8.1.3-2
colorspace and ARM64 SIMD filter patches. The first standalone filter patch
experiment exposed shared colorspace dependencies. The reproducible recipe
consumes the required upstream sections with zero fuzz. Hardware validated
the resulting one-process NVDEC/VIC/Hable/x264/AAC pipeline on 300 frames of
the verified source retimed to 24 fps: 26.73 fps MP4 and 26.57 fps HLS, BT.709
output, timestamps within 0.1 ms, independent HLS decode PASS. Opt-in add-on
packaged and checksummed; live Jellyfin configuration was preserved.

## 2026-11-24 — NVENC buffer bounds and hardware availability

Traced R32.7.6 `libnvtvmr.so` H.264 allocation and submission against
`libnvrm.so` surface sizing and the vendor kernel's relocation code.
Matched its 121,088-byte encoder firmware to the staged firmware with
`cmp`. Added progressive H.264 core mapping plans, overlap and aperture
checks, and an IDR status/output bound check in `nvenc_buffers.py`.
`check-nvenc-abi.py` passed on native and QEMU ARM64.
Live installed Jellyfin FFmpeg `-c:v h264_nvenc` one-frame job failed before
encoding (missing libcuda.so.1, exit 255). Native modern DRM channel open
returned ENODEV for NVENC with the node disabled. NVDEC control succeeded.
No hardware submission changes were applied. See `debian/NVENC_RESEARCH.md`.

Recovered the vendor format-2 tile-write traversal and fixed setup-array
offsets. Built and verified the 256×256 tiled fixture and first-IDR host
range checks. Added a guarded optional Falcon idle observation, checked the
firmware DMA window, and corrected repeat-failure cleanup. First aggregate
link exposed a historical repository symlink in saved Kbuild paths.
Canonicalized saved source and include paths and required exactly one
source substitution. Rebuilt the readiness-only ARM64 DRM aggregate under
`build/nvenc-research/bootstrap-readiness-final/`.

## 2026-11-24 — NVENC Falcon readiness bundle

Ran `bash debian/build-nvenc-readiness-kernel.sh` with the
`build/nvenc-research/readiness-kernel-final` output and packaged it with
`bash debian/build-nvenc-readiness-bundle.sh`. The Tegra DRM build fixes
firmware cleanup before IOMMU detach and clears a failed Host1x channel.
An intermediate compiler error identified a missing firmware header.
After adding it, the 28-object aggregate and kernel rebuilt successfully.
The packaging check extracts the archive and FIT, compares bytes, verifies
the a04 DT and copies the boot wrapper from the known working Debian image.

Ran `python3 debian/check-nvenc-abi.py` and generated the 256×256 fixture
with `prepare-nvenc-input.py`. The ordinary R32.7.6 branch pairs motion
buffers at 0x1ce and 0x1cf. Recorded the observed 1,280-byte vendor
allocation and a conservative 17,408-byte reserve per buffer. Added guards
for nonoverlap, static full-picture slice coverage and setup table indexes.

Ran the bundle's PowerShell verifier and a no-disk ARM64 QEMU `virt` boot
using the package-extracted kernel and initramfs. The verifier passed, and
PID 1 reached the expected incomplete result on the generic machine.
The verified local bundle is `build/releases/shield-nvenc-readiness`.
The next physical test is firmware start, idle and suspend with a recovery
rollback available. Pending explicit approval. No live changes.

The user's HDMI photo subsequently confirmed the physical readiness pass.
The encoder at `544c0000.nvenc` joined IOMMU group 1, the Falcon started and
reached idle, and runtime suspend returned 0. Missing XUSB firmware and
wireless regulatory database messages are consistent with the minimal
initramfs inventory. No frame was submitted. The next hardware milestone
is one bounded 256×256 IDR encode after the setup and DMA review.

After the user reported Debian up, queried Jellyfin `/System/Info/Public`.
The endpoint returned server name `shield`, version `12.4.0` and completed
setup. SSH reached the expected pinned host but rejected the login, so
running kernel, root mount and failed-unit checks remain pending.

### First IDR preparation

Ran `debian/replay-nvenc-init-tables.py` with Unicorn 2.1.4 installed under
`build/nvenc-research/replay-python` and the pinned R32.7.6 library. It
captured all four initialization records in emulated RAM. Replayed the
motion allocation and relocation branches and confirmed that initial IDR
uses the reference-slot method 0x1cb while inter frames rotate 0x1ce/0x1cf.
Corrected the host mapping envelope and regenerated the 256×256 fixture.
Fed the new envelope through focused mapping tests and ABI checks. The
firmware's actual DMA and complete per-frame settings remain open.

### First IDR feed replay and acceptance preparation

Extended `debian/replay-nvenc-init-tables.py` with emulated feed-table writes
and intercepted method calls for one 256×256 IDR. The captures under
`build/nvenc-research/idr-feed-checked` verify the shifted addresses against
`h264_idr_dma_bindings()` in the host code. The call interception ends
before actual Host1x submission. Earlier picture header and rate-control
preparation are outside that replay.

Ran `debian/check-nvenc-idr.py` with host FFmpeg 7.0.2 against an x264
one-frame control and four rejection fixtures. Ran the ABI and focused
NVENC tests. Reviewed the retained dev3 monitor samples and recorded a
partial result. Consolidated open work in `AGENT/NEXT.md`. No live changes.

### First IDR picture and rate-control setup

Extended the pinned R32.7.6 Unicorn replay from 0x310f8 and 0x2d4ac to cover
creation and feed writes to the full 5,376-byte setup. Captured the
constant-QP method value 0x1903 and the output allocator's chroma-format-1
branch. Updated the host planner to 394 bytes per macroblock, with rounding
and the vendor minimum. Native and AArch64 ABI checks agreed with the
fixture and rejected alternate rate/header state in focused tests.
Ran the replay twice and compared complete outputs. Kept the next
Host1x job and hardware acceptance open. No live changes.

Compared the host's 42-word method body with the vendor graphics library
writers in isolated emulated RAM. Ten relocation slots matched after
substituting mock IOVAs. Private harness and receipt are
`build/nvenc-research/idr-cqp-falcon-graphics.py` and `.json`. The method
body has no class or syncpoint setup. Those remain part of the driver job.

## 2026-11-24 — Internal eMMC migration

Parsed the retained a04 Linux `lsblk --json` inventory and compared
partition totals with the eMMC size. Verified the authenticated stock boot
and recovery images with `sha256sum` and compared the boot payload against
the LNX read-back prefix with `cmp -n`. Extracted the deployed HEVC boot
FIT and decompiled the a04 DTB with `dtc`; an isolated edit changed
only `root=PARTLABEL=darcy-root` to `root=PARTLABEL=UDA`.

Extracted the 4 GiB dev4 root from the verified USB image, updated the
fixture fstab with `debugfs` and grew the regular file to the archived UDA
geometry with `truncate`, `e2fsck -f -p` and `resize2fs`.
An initial one-sector fixture geometry mismatch was caught before populating
the virtual disk. Derived the GPT partition length from the root file size
and verified with `e2fsck -f -n`. Ran the adapted
`verify-prepared-vm.py` harness on the disposable GPT image. PASS QEMU virt
boot from the virtual UDA partition, Jellyfin and web console HTTP 200,
zero failed units and orderly guest shutdown. Local receipts are under
`build/internal-storage-review/`. PENDING Shield validation and explicit
approval for any internal storage write. No physical device was accessed.

## Permanent Debian eMMC migration preparation

The user clarified that retaining Android apps and settings is unnecessary.
Repacked the dev4 USB boot wrapper with only the FIT device-tree root
argument changed, using `dumpimage`, `fdtput`, `mkimage` and
`mkbootimg`. Verified the extracted wrapper, FIT components, checksum
manifest, `e2fsck -f -n` and root byte comparison to the successful
QEMU fixture. Host-only candidate under
`build/internal-storage-review/emmc-candidate/`. Assigned a unique
filesystem UUID on the regular-file copy with `tune2fs -U random`.
Verified it with `blkid`, checked ext4 with `e2fsck -f -n`, and copied
it into the disposable GPT fixture. PASS repeat QEMU run with matching
FIT kernel and initramfs, zero failed units, both HTTP endpoints and
clean virtual shutdown. No Shield access or writes performed.

## eMMC upgrade policy

Recorded that the initial eMMC deployment can start fresh. Reviewed the
package maintenance and RAUC slot prototype before documenting the
single-root maintenance path and the separate signed image-update goal.
Used `git diff --check` to validate documentation edits. No new updater
code or hardware tests.

## Temporary pause of GitHub Actions

Moved both workflow definitions outside `.github/workflows/` and updated
their test lookup and reactivation docs. Verified originals using
`git show` and `cmp`, ran `actionlint` on both paused paths, and ran
`python3 -m unittest discover -s debian/tests -p test_ci_workflows.py -v`
with local PyYAML. No GitHub settings were changed.

## Clean eMMC deployment audit

Used strict read-only SSH and checked `findmnt`, `lsblk`, `blockdev` and
sysfs geometry, holders and device health on the running USB build.
A key-only connection did not authenticate. The previously documented
temporary bring-up login worked with pinned host verification. Checked
rescue tools under sudo's PATH and confirmed Python LZMA. Rehashed the
candidate, extracted both FIT device trees and verified root selection.
Padded the raw filesystem to the reported UDA boundary, compressed it,
and rehearsed streaming, flush, complete readback and read-only fsck on a
regular file. Reproduced that digest via Python LZMA. The portable
PowerShell verifier initially lacked ICU, then passed with
`DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=1`. The kit is in `build/internal-storage-review/deployment-kit/`.
No Fastboot command or physical write was performed.

## Attended eMMC migration checkpoint — normal boot

User ran Windows `Verify-Session.ps1`, confirmed native Fastboot identity
and limits, approved and ran `fastboot flash boot` for the verified
`boot-usb-rescue.img`. The transcript shows two successful writes of
the same image. Normal startup reached the existing Debian USB.
User supplied `uname -r`, `findmnt`, `lsblk` and
`systemctl --failed` output confirming the matching kernel, USB root
and zero failed units. UDA remains unmounted. Independent SOS USB
startup and any UDA write remain pending.

## Attended eMMC migration checkpoint — recovery evidence

The user supplied photos of two distinguishable boot paths. Debian
reached tty1 and showed Ethernet at 1 Gbps full duplex. An NVENC
readiness console identifies itself as RAM-only, reaches its expected
PASS and does not demonstrate a USB-root boot. Attempted read-only
SSH to identify SOS and LNX by hashing their image prefixes, but the
last known address was unreachable. No write attempted. If Recovery
selected the NVENC diagnostic, replace SOS with the verified USB
rescue payload after specific approval, then retest.

## Attended eMMC migration checkpoint — SOS rescue

User supplied Step 3 Linux checks. Read-only SSH confirmed USB root,
2.6 GiB free, and `head -c 12732416 | sha256sum` matched the USB boot
wrapper in both slots. The longer SOS prefix did not match the NVENC
diagnostic. `lsblk` and sysfs confirmed UDA geometry with no mounts or
holders. Next is compressed archive staging and explicit approval for
UDA replacement.

## Attended eMMC migration checkpoint — UDA write

After confirming the transferred XZ checksum and explicit user approval,
the user ran the guarded LZMA writer from the USB system. The process
wrote only UDA and reported exactly 12,195,347,968 bytes. Following buffer
flush, whole-partition `sha256sum` matched the pinned transport digest.
The read-only `e2fsck -f -n` passed. Userdata now holds Debian. No boot
slot was flashed during this step. The next approval is for the SOS trial.

## Attended eMMC migration checkpoint — physical SOS trial

After separate approval the user verified and flashed
`boot-emmc-trial.img` to `recovery` in native Windows Fastboot. The
subsequent `uname`, `findmnt`, `lsblk`, `systemctl --failed` and `df`
output verified Linux booted its writable root from physical UDA with
zero failed units and 9.6 GiB available. LNX still points to USB. Next
restore SOS to the verified USB rescue payload and exercise that route
before promoting eMMC to normal boot.

## Attended eMMC migration checkpoint — service readiness

On the SOS eMMC trial, the user ran `ip -br -4 addr`,
`systemctl is-active ssh jellyfin`, and loopback `curl` checks.
Wired IPv4 and both services were active, Jellyfin answered its public
information endpoint with the first-start wizard pending, and the
dashboard returned HTTP 200. No writes or power changes in this check.

## Attended eMMC migration checkpoint — restore SOS rescue

After approval for restoring the verified USB rescue payload to SOS,
the user reported `findmnt`, `lsblk` and `systemctl --failed` results
from the recovery boot. USB root was active, UDA was unmounted, and
there were zero failed units. Read-only SSH confirmed both boot
partition prefixes match the pinned USB payload. Next switch LNX to
the eMMC payload after explicit approval.

## Attended eMMC migration checkpoint — normal startup

After approving promotion of the verified eMMC wrapper to LNX, the user
reported normal USB-free Debian startup. The checks `uname -r`,
`findmnt`, `lsblk`, `systemctl --failed`, `systemctl is-active ssh jellyfin`,
and an HTTP request to Jellyfin's public API passed. The fresh system
uses writable UDA root and retains verified USB rescue in SOS.
A controlled reboot and repeated poweroff/cold starts remain pending.

## Attended eMMC migration checkpoint — controlled reboot

Before and after the approved `sudo systemctl reboot`, the user checked
the boot ID, mounted root, failed units, SSH/Jellyfin and filtered
kernel log. PASS changed boot ID, eMMC root and both services up,
zero failed units, and no matching ext4 recovery or MMC/I/O errors.
Cold-poweroff persistence verification remains pending.

## Attended eMMC checkpoint — persistence and subsequent boot

The initial pasted canary command did not create the file. The user
reran `dd` with `conv=excl,fsync`, then `sync -f` and `sha256sum`.
The next reported hash matched. The subsequent boot ID changed, with
ext4 mounted read-write on UDA and no entries in the targeted boot
kernel log query. Awaiting the user's observation of physical LED-off
and restart before counting this as a cold-poweroff pass.

The user then confirmed the green LED went out autonomously and the
Shield was manually restarted. Count the recorded canary, boot ID,
UDA root and clean kernel query as the first confirmed eMMC cold cycle.
A repeat cycle remains pending.

## Attended eMMC checkpoint — second poweroff initiated

The user authorized one shutdown over the web console while monitoring
the Shield. Authenticated via the normal console endpoint, opened its
terminal, verified the expected boot identity, UDA root and synced
canary, then queued `sudo -n systemctl --no-block poweroff`. Systemd
accepted the command and the subsequent dashboard HTTP probe timed
out. Awaiting physical poweroff and cold-start results.

## Attended eMMC checkpoint — verification after second poweroff

The user reported the Shield back up. Through the authenticated web
terminal, checked boot identity, root source, canary, failed units,
SSH/dashboard/Jellyfin, HTTP health and free space. Ran targeted
`journalctl` queries for ext4 recovery and replay, MMC/I/O errors and
journal damage, plus `journalctl --verify`. PASS the canary, all three
journals, and absence of matching error messages. `lsblk` showed only
eMMC disks. The prior shutdown capture service stopped successfully.
PENDING the second physical LED-off observation and longer soak.

The user confirmed the green LED went out for the web-console shutdown.
The already verified USB-free startup, canary and journal checks now
close the second attended eMMC poweroff/cold-start cycle.

## Start of the 24-hour eMMC service soak

Verified UDA root and Jellyfin HTTP readiness through the web console,
which also provided the current installation's public SSH host key.
Jellyfin setup was incomplete, so the run is a service baseline until
actual playback is exercised. SSH key authentication was unavailable
on the clean image. Used the existing temporary login through a local
wrapper with strict host-key checking. No account or device changes.
`monitor-shield-ssh.py --smoke-check --monitor-shield` passed two samples.
Started a detached `--hours 24 --monitor-shield` run at 12:32 UTC on
2026-11-24. Private samples and eventual receipt are in
`build/emmc-soak-20261124T123104Z/24h/`. First sample had no alerts.

## NVENC Host1x gather preparation

Disassembled and replayed the pinned vendor syncpoint selector and
prefix stores with Unicorn, then validated the full 44-word gather
for the static IDR. Three synthetic cases exercised the prefix.
Added exact page-rounded DMA windows, guard-page and directional
validation while reusing existing static IDR bindings. The first
refactor test caught a missing plan local and was corrected. A stale
readiness test fixture lacked current cleanup changes. Reran with
`SHIELD_NVENC_TEST_BUILD=build/nvenc-research/readiness-kernel-final/bootstrap`;
all 24 focused checks passed. Two replay directories diffed identical.
The full local suite passed all 268 tests after selecting a hash-matched
HEVC fixture and enabling the host facilities for fakeroot and loopback.
Reviewed Host1x CDMA timeout/cancellation and retained the explicit
NVENC reset/engine mapping lifetime gate. No hardware job submitted.

## NVENC idle reset and restart diagnostic

Added a separately opted-in Tegra210 reset pulse and Falcon reload to
the bootstrap generator, holding runtime PM and sharing the released
CAR reset handle with PMC. Used the existing ARM64 kernel builder and
packaged with `build-nvenc-readiness-bundle.sh ... reset`. Verified FIT
and stock/USB recovery artifacts, manifest in PowerShell, and generic
QEMU init fail-closed behavior with the extracted kernel and ramdisk.
Reset image SHA-256
`b3de57784221dbb02a0e255825e4353a89438f20697aa00864b1d47d16b060d6`.
Focused 25 and full 269 tests passed. Traced and emulated selector
propagation through the pinned NvMedia wrappers and TVMR constructor.
No device access, flash, or encode submission was performed.

## Prepare the attended NVENC reset hardware session

Copied the sealed test bundle to Windows Downloads and ran the
PowerShell verifier against the copied files. Read-only SSH
`findmnt` and boot-prefix `sha256sum` checks confirmed mounted UDA,
the eMMC LNX image and the USB SOS rescue image. The active soak had
200 successful samples without alerts. Preserve the running boot
until the soak finishes or the user approves ending it early and
the exact recovery-slot flash. No device changes were made.

## Extend storage monitoring during the eMMC soak

Updated the local `monitor-shield-ssh.py` for future runs. It records
the root block name and writability, detects root changes, and counts
ext4 recovery, MMC and block I/O faults. It tolerates files disappearing
during journal rotation. Four focused tests passed. The existing
pinned SSH setup passed a separate two-sample smoke check, with
`mmcblk0p33` writable, zero storage faults and HTTP 200. The in-flight
24-hour run continued under the original code with 204 good samples
at the check. Full local suite passed 270 tests. No device
configuration, boot slot or service changed.

## Reconcile the final completion matrix

Updated the appliance roadmap and C1–C8 matrix to reflect the deployed
eMMC root, successful attended durability checks, tested USB rescue
and active service soak. Separated the open application-state and
transactional updater work from the completed fresh installation.
Refreshed the current status header and marked older USB sections as
historical. Documentation only. No device or workflow changes.

## Prepare the NVENC test frame and capture checks

Generated the 256×256 NV12 fixture with `prepare-nvenc-input.py`,
verified the tiled allocation and the replayed QP 28 picture setup,
and staged a hashed manifest. Added the raw allocation and optional
per-plane PSNR checks to `check-nvenc-idr.py`. The first FFmpeg
configuration attempt found an in-tree config in the cached source.
Built a CPU H.264 decoder in a fresh build directory from the clean
cached FFmpeg tree. The software control decoded to identical bytes
from the raw, trimmed and separate-SPS/PPS forms. Wrong completion
range and swapped chroma were rejected. Full local suite passed 274
tests. No device access or hardware frame submission.

## Implement the NVENC first-frame IOMMU preflight

Added the isolated driver preflight with eight simultaneously reserved
DMA windows, permission-specific mappings and unmapped guards. Built
with `bash debian/build-nvenc-readiness-kernel.sh build/nvenc-research/guarded-dma-kernel`.
Packaged with `bash debian/build-nvenc-readiness-bundle.sh build/nvenc-research/guarded-dma-kernel build/releases/shield-nvenc-dma dma`.
The exact unpacked kernel and initramfs booted in QEMU and printed the
expected INCOMPLETE on generic hardware. Full local suite PASS, 276 tests.
The vendor caller disassembly traced the selector to attribute `0x201e`.
Selector timing and DMA submission remain pending the hardware path.
No device writes or service interruption during the eMMC soak.

## Materialize the fixed IDR gather inside the driver

Ran `bash debian/build-nvenc-readiness-kernel.sh build/nvenc-research/idr-prepare-kernel`
then packaged with `bash debian/build-nvenc-readiness-bundle.sh build/nvenc-research/idr-prepare-kernel build/releases/shield-nvenc-idr-prepare idr-prepare`.
The first package attempt tried to re-create the initramfs device node on
the host. Restricted extraction to the regular files being compared;
unprivileged packaging and byte checks then passed. Ran the focused
`test_nvenc_*.py` suite, 31 tests passed. The prepare path loads both
fixtures, uses the driver-allocated syncpoint and IOVAs, and emits the
gather CRC. No physical writes, resets or submissions were performed.

## Stage the combined NVENC diagnostic on Windows

Copied the sealed `shield-nvenc-idr-prepare` bundle to Windows Downloads
and verified all files there with PowerShell. Used pinned SSH to read
`uname -r`, root mount, failed units and Host1x/NVENC state. Host1x was
active, NVENC disabled in the live device tree, and Debian remained on
writable UDA. The 24-hour soak continued without a reboot or device change.

## Preserve surround audio on the accelerated Jellyfin path

Read the running server's FFmpeg capability list and package version
over pinned SSH. Added 6/8-channel bitrate-only AAC-LC routing and
selected-input audio decoder checks. Ran 15 adapter tests and ARM64
QEMU audio-only HLS conversions with independent channel checks. The
first LFE test used an out-of-band frequency and was corrected to
60 Hz. Historical binary provenance blocked direct addon regeneration
after later runtime source changes. Reused the hash-locked dev4 addon
and replaced only the two Python files and their manifest hashes.
Built and checked dev5 packages with `debian/appliance/full-surround.json`.
No device configuration or playback settings changed.

## Stage surround routing as the next full image default

Promoted the full profile to dev5 and removed the separate surround
manifest. The package imports verified native media components and
takes the two Jellyfin entrypoints from the checkout, recording their
bytes in both receipts. Ran the adapter and appliance component suites.
Built with `build-appliance-packages.py --manifest debian/appliance/full.json`,
then ran `prepare-appliance-bootstrap.py` with the local kernel, modules
and firmware inputs. All four packages match the prior candidate byte for
byte. The hosted SDK source check still rejects earlier NVENC/HDR recipe
changes. No source repin, image build or deployment was required for the
verified local staging.

## Stage the dashboard upload panel for dev6

Added a sequential browser queue with destination selection and progress.
The server checks the authenticated session and registered media mount,
streams into an anonymous ext4 file and publishes with an atomic link
that refuses duplicates. Interrupted uploads can be selected again.
Local HTTP and package tests passed. The Chromium GUI binary was missing
host libraries. Used cached browser libraries and Chromium headless shell
for a successful two-file upload. Built and verified the dev6 bootstrap
kit through the canonical full appliance recipe. No live changes.

## Stage experimental Jellyfin HDR10 to SDR

Added explicit admission for a Hable 1080p HLS request with PQ/BT.2020
Main 10 input. The launcher supplies VIC mode 2 and preflights the same
tone-mapping filter before starting the job. Initial fixture admission
found that MP4 duration rounding reported 24.048 average fps for nominal
24 fps. Kept the 24 fps nominal cap with a 0.5 percent average tolerance.
Validated actual fixture routing and two BT.709 frames under QEMU.
Built the hash-locked optional dev7 profile and verified the package and
bootstrap inputs. No live service or disk state was changed.

## Add nested media browsing and folder creation

The upload panel now shows the current destination, browses child
folders, and creates a subfolder on the registered ext4 drive.
Read and write operations walk directory descriptors without following
symlinks. Ran the web-console tests and a Chromium two-level creation
and upload flow. Built and verified refreshed dev8 and dev9 bootstrap
kits with the usual package and bootstrap builders. No device changes.

## Prototype and exercise durable A/B trial metadata

Added the RAUC lab selector with a single pending attempt bound to a boot
identity, explicit confirmation, fallback and atomic fsynced replacement.
Ran four host tests. Created fresh test-signed inputs with
`prepare-rauc-vm.py`, then used `verify-prepared-vm.py --rauc-test` on the
reviewed disposable ARM64 builder snapshot. RAUC 1.13 rejected invalid
bundles and installed a valid bundle to a loop slot. Simulated identity
turnover exercised fallback and promotion while preserving the active
image and state marker. QEMU exited 0. Checked the UDA space budget and
reviewed U-Boot config for its current selection limitations. No Shield
access, live configuration or physical writes.

## Boot real fixture roots and isolate update state in QEMU

Ran `verify-rauc-boot-vm.py` with the reviewed ARM64 kernel and extracted
Debian Python runtime. The first trial used orderly boots. The interrupted
run exposed serial printk text after the JSON receipt and a retained
SQLite rollback journal after replacing a database file alone. Fixed the
serial parser and staged new DBs in distinct generation directories,
then promoted the directory pointer before arming the trial. The final
run performed real A/B/A/B/B boots. It recovered A and its original DB
after the hard QEMU stop, then retained confirmed B. Both root images
were byte-identical and final read-only fsck passed. No Shield access.

## Refresh the Shield boot console

Read the live fb0 name and dimensions over the existing pinned SSH connection.
The Shield uses simpledrmdrmfb at 1920×1080. Keep the firmware mode and the
kernel's built-in Terminus font for early boot. The Debian factory bootstrap
uses console-setup and fonts-terminus to select Terminus 12×24. It preserves
the console-setup configuration in refreshed roots. The packaged tty1 drop-in
retains previous screen contents at the getty transition.

Ran `python3 debian/prepare-boot-console.py build/boot-console/reviewed-payloads`
with the local Android image, DT and U-Boot tools. Verified the separate eMMC
and USB artifacts against their known bases and recorded SHA-256 in
`BOOT-CHECK.json`. Only the FIT's boot arguments changed semantically.
The final ARM64 serial log demonstrated colored service descriptions, threshold
5 and retained informational kernel logs. It also showed a clean shutdown.
No device writes or reboots were performed.

The final `verify-prepared-vm.py --profile vic --bootstrap-appliance` run
exported the dev10 factory root under `build/boot-console/final-factory/vm`
and shut down cleanly. Compared its cached PSF2 font with Debian's source PSF
and verified the enabled setup unit and the packaged tty1 drop-in. Nine
appliance tests passed. The full host suite recorded two existing GPU fixture
errors, described in AGENT/TESTS.md.

## Connect signed installation, full appliance roots and Jellyfin health

Added `debian/verify-rauc-appliance-vm.py` and the appliance lab init and
systemd health gate. Used the dev4 factory archive and the dev10 console
factory archive with the paired `7.3.3-shield-vic-test` kernel. The input
command is recorded in `debian/APPLIANCE_BUILD.md`. Simulated offline RAUC
installation against the dpkg status from both factories and downloaded
their 15-package closure from signed Debian APT metadata.

The first run exposed a Jellyfin JSON casing assumption. The second reached
Jellyfin HTTP and SQLite readiness but exposed missing RAUC dependencies.
The third reached RAUC and showed that a user-owned plain bundle on a read-only
ext4 volume fails RAUC's ownership checks. The final run reused the verified
signed bundle and A image from the third preparation, rebuilt the lab input
volume with root ownership, and booted fresh B and state image files.

PASS `build/atomic-updates/appliance-run-4/APPLIANCE-UPDATE-CHECK.json`.
The isolated QEMU process installed B from A, rolled back after B failed the
health gate, reinstalled B, marked it good after Jellyfin readiness and booted
B again. The original A database hashes, unchanged A slot, exact signed B
digest, retained Jellyfin ID and clean shared state fsck all passed.
Both roots used Jellyfin 12.4.0. The failed B boot was a deliberate systemd
mask and controlled reboot. No physical device access occurred.

## Fit the dashboard summary cards on one row

Changed the summary grid to give each card an equal-width column on desktop.
Reduced card padding and allowed long values to wrap. The two-column mobile
layout applies at 750 px and below. Ran the local Chromium
`debian/web-console/browser-test.py` against current static files and the cached
Ghostty assets. Built the dev10 components with
`debian/build-appliance-packages.py --manifest debian/appliance/full.json` and
verified the packaged CSS against source. No live Shield change was applied.

## Apply the green dashboard theme

Replaced the blue palette with graphite surfaces, neutral text and green
accents for primary actions, focus, connection state and upload progress.
Ghostty reads its background, foreground and cursor colors from the shared
stylesheet. Ran `debian/web-console/browser-test.py` in local Chromium with
the source assets and cached Ghostty runtime. Built dev10 components with
`debian/build-appliance-packages.py --manifest debian/appliance/full.json`
and compared the packaged stylesheet and client script with source. The live
Shield was unchanged.

## Refresh the HEVC and NVENC test artifacts

The HEVC packaging test used a November 17 build that predated changes in
the parser, runtime ABI header and private runtime. Packaging correctly
rejected the old source hashes. The NVENC test used a November 13 generated
source tree that predated the guarded teardown.

Ran `python3 debian/build-ffmpeg-hevc.py build/codec-fixture-refresh/hevc
--vic-main10 --no-promote` and `python3 debian/prepare-nvenc-bootstrap.py
--output build/codec-fixture-refresh/nvenc`. Packaged the HEVC runtime and
decoded the small Main8/Main10 fixtures with QEMU user mode. Ran all five
NVENC bootstrap checks against refreshed source. Retained the prior HEVC
target and archived the stale NVENC tree under
`build/nvenc-research/bootstrap-integration-legacy-20261113`. Updated both
default local fixture links to the fresh outputs. No device operations ran.

PASS the full `FAKEROOTDONTTRYCHOWN=1 bash debian/test.sh` run. Both
formerly failing checks executed and passed with the default paths.

## Refactor codec build and packaging tools

Separated HEVC receipt publication, runtime cross-build, FFmpeg source
patching and configure/make. Centralized streaming receipt verification
for HEVC packaging and reuse and for the NVENC preserved kernel and draft.
Separated NVENC source patch staging from saved Kbuild command rewriting
and compilation. The saved command must have the expected object output
before it runs.

Ran `build-ffmpeg-hevc.py` with `--vic-main10 --no-promote`, with
`--runtime-only-from build/codec-refactor/full`, and with
`--tonemapx-dir build/hdr-investigation`. Ran
`prepare-nvenc-bootstrap.py --output build/codec-refactor/nvenc-final`.
Compared generated files and QEMU-user software frames with the previous
fixture. The first archive reproducibility check exposed a manifest mode
inherited from umask. Fixed the mode and verified identical archives.
The full suite passed with the new fixtures. No physical device access.
The private CI input kit remains subject to repinning when CI resumes.

## Validate the refactored codec binaries on the Shield

Used the pinned eMMC SSH endpoint to confirm the VIC kernel, eMMC root,
working thermal and storage guards, and Jellyfin HTTP health. The first
transport attempt reused the read-only monitor wrapper, which consumed
standard input for authentication. Used a separate file descriptor for
authentication to leave benchmark input intact.

Ran `benchmark-hevc-ssh.py --build build/codec-refactor/full --frames 1
--hash-frames --profile --run-on-shield` in decode and VIC modes for each
of the Main8 and Main10 4K fixtures. Both full-resolution frame hashes
matched software. Staged `build/codec-refactor/hdr` in RAM and bounded the
previous HDR check to 24 and 120 frames. The 120-frame run reached 24.86 fps,
preserved video timestamps and produced limited-range BT.709 video with AAC.
Kernel log checks passed and the temporary directories were removed.

Read back the LNX and SOS image prefixes and checked the host and Windows
copies of the idr-prepare bundle. The running DT disables NVENC, so the
attended recovery test remains pending. The eMMC soak had 1,080 samples
with zero alerts at this check. The short codec workloads overlapped it.
No partition writes, reboot or service restart occurred.

## Confirm NVENC preflight and restore

The operator reported the staged idr-prepare diagnostic's expected final
PASS line and booted Debian from eMMC again. The follow-up pinned SSH check
used `head -c 12732416` and `sha256sum` on LNX and SOS, `findmnt`, failed
unit status, and Jellyfin `/health`. PASS both reviewed prefixes, normal
eMMC root, zero failed units and HTTP 200. The startup journal recorded
completion in about 20 seconds, consistent with the operator's initial 503.
The first real encoder submission remains open.


## NVENC one-frame recovery candidate and build cleanup — 2026-11-25

Added one private Host1x job for the fixed 256×256 IDR, guarded DMA cleanup,
bounded status/bitstream readback and export to an explicitly marked USB stick.
The driver quarantines mappings and power if queue retirement or engine reset
cannot be established. Encoder userspace interfaces remain closed.

- PASS `bash debian/build-nvenc-readiness-kernel.sh build/nvenc-first-submit/kernel`.
- PASS `bash debian/build-nvenc-readiness-bundle.sh build/nvenc-first-submit/kernel build/releases/shield-nvenc-idr-submit idr-submit`.
- PASS inspected exact wrapper and FIT content. Diskless QEMU boot skipped USB
  export when the hardware capture marker was absent. A local file harness
  passed copy bounds and overwrite refusal. Independent FFmpeg smoke on the
  software control passed. See `build/nvenc-first-submit` for receipts.
- PENDING approved recovery-only hardware run, capture decode, and SOS restore.

Removed 17.55 GiB of superseded NVENC kernel source and object trees from
the original readiness, failed-header, reset, DMA and IDR-prepare builds.
Verified each retained release manifest before deleting. Preserved the
current build, released images, recovery kit, pinned inputs and test receipts.
Windows C: free space rose from 3.1 GiB to about 17 GiB. No manual VHDX
compaction was needed. Paths and allocated bytes are recorded in
`build/cleanup-20261125/removed-allocated-bytes.txt`.

Follow-up PASS all 286 local tests with loopback and PRoot available. The
restricted first pass failed on those host restrictions. Windows reported
39 GiB available on the later follow-up check. Pushed source and notes in
`91b2d89`; the experimental image is a local artifact.


## USB-free NVENC frame capture — 2026-11-25

Added a recovery-only LAN export with wired DHCP, pinned Ethernet firmware
and a one-download endpoint. It serves the 128-byte status header followed
by the bounded bitstream only after hardware completion and runtime suspend.
The wired listener is limited to the received Ethernet address and 180 seconds.

PASS `bash debian/build-nvenc-readiness-bundle.sh build/nvenc-first-submit/kernel build/releases/shield-nvenc-idr-submit-lan idr-submit-lan`.
PASS loopback transport, capture framing, independent software decode and
packaged generic ARM64 DHCP boot. The first QEMU invocation omitted the
NIC wiring and was corrected. See `build/nvenc-first-submit/qemu-lan-corrected`
and `lan-transfer.log` under the same build directory. No live device action.


## First NVENC one-frame LAN hardware attempt

Operator verified and flashed `boot-nvenc-idr-submit-lan.img` to recovery.
HDMI reported the 44-word gather with CRC32 `b5806727` and syncpoint 1
starting at 0. Host1x CDMA timed out with hardware count 0 and target 1.
The job reported `target=1 observed=0 cancelled=1 result=-11`.
Runtime PM suspend returned 0. The diagnostic stopped before publishing
any capture. The console's DMA preflight error is the outer submission
error and does not identify an IOMMU mapping failure. DHCP and LAN export
were not confirmed by the supplied photo.

The operator reported a successful return to Debian. Pinned SSH verified
`7.3.3-shield-vic-test`, writable ext4 on `/dev/mmcblk0p33`, zero failed
units, and Jellyfin `/health` HTTP 200. The first 12,732,416 bytes of SOS,
read with `head -c` and hashed with `sha256sum`, exactly matched the
bundled `boot-vic-bootfb-rollback.img`.


## NVENC Host1x transport retry

PASS local ARM64 kernel and LAN bundle build using
`bash debian/build-nvenc-readiness-kernel.sh build/nvenc-transport-retry/kernel`
and `bash debian/build-nvenc-readiness-bundle.sh build/nvenc-transport-retry/kernel build/releases/shield-nvenc-transport-retry idr-submit-lan`.
The diagnostic SHA-256 is
`bee387eca17c203b72cde3f17de1364d386e64adc2e81db335b43fe80fe1cf20`.
PASS 31 focused NVENC regressions and mocked submission sequencing.
A failed transport job skipped IDR, cancellation skipped capture and
quarantine held the channel. The successful mock published once.
PASS generic ARM64 VM acquired DHCP and withheld the capture endpoint
without hardware completion.

PASS physical Host1x immediate-increment transport on the NVENC channel.
FAIL physical encode. On the operator's HDMI photo the IDR started at 1
and reported `target=2 observed=1 actual=1 cancelled=1 result=-11`.
Runtime PM suspend returned 0. The diagnostic withheld the capture.
The control establishes command delivery with the Host1x class. The
photo does not isolate encoder class selection, Falcon methods, DMA
execution, or completion signaling.

The operator returned the Shield to normal boot. Pinned SSH confirmed
`7.3.3-shield-vic-test`, writable ext4 on `/dev/mmcblk0p33`, zero failed
units and Jellyfin HTTP 200. Read-only `head -c 12732416` and
`sha256sum` on SOS confirmed the reviewed USB rescue image prefix.


## NVENC class control and timeout snapshot — 2026-11-26

PASS `bash debian/build-nvenc-readiness-kernel.sh build/nvenc-class-retry/kernel`
and `bash debian/build-nvenc-readiness-bundle.sh build/nvenc-class-retry/kernel build/releases/shield-nvenc-class-retry idr-submit-lan`.
Diagnostic SHA-256
`72f371b128ea059e062cee1fb71e4bc7529196d6ba9329c0b36c9cc2003f5141`.
PASS all 31 NVENC regressions, mocked class and IDR gating and timeout
snapshot sequencing, and generic diskless ARM64 DHCP/negative-export boot.
The first mock failed before exercising the driver because its logging stub
did not evaluate read arguments. Corrected the stub and reran successfully.
Operator verified the class-retry image hash and flashed SOS successfully.
The Shield reached the diagnostic's final INCOMPLETE banner. The supplied
photo shows only the tail of the console. It omits the class-control and
IDR counters and the Falcon snapshot, so the failing stage is unknown.
No capture was reported. A recording from the start of recovery boot
can preserve the earlier lines with the same image.

PASS rescue restore after the class retry. The first SSH attempt timed
out. After the operator reported normal boot, pinned SSH confirmed writable
ext4 on `/dev/mmcblk0p33`, zero failed systemd units, Jellyfin health
HTTP 200 and an exact hash match over the reviewed USB rescue image
length in SOS.


## NVENC failed-run LAN capture — 2026-11-26

Built `build/releases/shield-nvenc-log-retry` in `idr-submit-lan` mode
with the unchanged class-retry kernel and updated initramfs. Image SHA-256
`c5095a186d51cf98d746202a9b7128eeaa8e99f9df832c167984e1dd3602ef4d`.
The diagnostic keeps a 16 KiB selected log in RAM, offers it by LAN on
incomplete hardware runs, and reprints the collected syncpoint/Falcon
summary after transfer or timeout. The success path still exports a frame.

PASS 31 NVENC regressions, USB init cross-build, LAN bundle verification,
and diskless ARM64 VM DHCP and one-shot failure-log download. The VM
refused the frame URL and the downloaded log contained both IP configuration
and the INCOMPLETE message.

PASS physical DHCP and one-shot failure-log download. Retrieved 2,642 bytes
via HTTP from the HDMI address and kept the log in the ignored
`build/nvenc-log-retry/hardware/nvenc-idr.log`. The Host1x control reached
1 and the NVENC class control reached 2 without cancellation. The IDR
needed 3, stayed at 2, and was cancelled with result -11. Falcon before
reset reported idle 0, CPUCTL 0x20, ITFEN 0x3, and DEBUGINFO 0.
After reset, the guarded status buffer contained picture index 1,
errors 0x2, and bits 53032. Runtime suspend returned 0.
The nonzero status proves firmware wrote the picture status. The
meaning of 0x2 and the expected completion signaling remain open.
No frame passed validation or was exported.

PASS rescue restore after the physical log retry. The initial SSH attempt
timed out during startup. The follow-up pinned SSH check found writable
ext4 on `/dev/mmcblk0p33`, zero failed units, and an exact match over the
first 12,732,416 bytes of SOS. Jellyfin returned HTTP 503 during startup
and HTTP 200 on the readiness follow-up.


## Vendor OP_DONE completion retry — 2026-11-26

The R32.7.6 NvRmStreamFlush zero-flag branch emits a condition-1 syncpoint
increment after the encoder command body. Bounded ARM64 replay verified
the two words for three syncpoint IDs. The H.264 vendor result reader at
0x320f8 checks the upper 30 status bits as microcode errors. Low status
2 was observed on hardware with a zero value in that field. The precise
low-status label is unresolved. The retry appends OP_DONE, requires an
exact one-step physical counter before and after reset, and permits
only status words 0 and 2 with all IDR range checks intact.

PASS 31 focused tests, mocked submission suffix and quarantine, and
independent software control. The host checker rejected low status 2 by
default and decoded the same control with the explicit Tegra210 option.
PASS ARM64 kernel and LAN payload under
`build/releases/shield-nvenc-opdone-retry` with image SHA-256
`b54bbb34a6ee2cd62eee4ccdad535ae7eb2b2af86f74b4722739163fa19c0018`.
The initial packaging poll expired just before the kernel finished.
Repackaging against the completed reviewed kernel passed. PASS diskless
ARM64 QEMU DHCP and failure-log download. PENDING physical completion
and independent decode of the Shield output.


## OP_DONE retry on Shield hardware — 2026-12-13

User flashed `boot-nvenc-idr-submit-lan.img` (SHA-256 `b54bbb34…0018`) to
recovery from native Windows Fastboot and booted it with Ethernet. The agent
downloaded the 2,387-byte `nvenc-idr.log` from `http://<shield-ip>:8081`
into the ignored `build/nvenc-opdone-retry/hardware/` (SHA-256 `0f4b83cf0c4c5a77cc436092bb092c85765b2763279056ca384ec0ca92a0cb9d`).

PASS Host1x control (syncpoint 1 to 1) and NVENC class control (2 to 2).
PASS fixed IDR with OP_DONE: target 3, observed 3, actual 3, not cancelled,
result 0. The firmware completion reported index 1, status 0x2, 53032 bits,
type 3, slices 28 and byte range 0..6629. FAIL capture: the kernel check
required slices == 1 and returned -EIO, so no frame was exported. Every other
completion bound passed. Runtime suspend returned 0. The picture setup
requests one static slice over all 256 macroblocks, so the meaning of the
word read as a slice count is unresolved.

PASS rescue restore. The user flashed `boot-vic-bootfb-rollback.img` to
recovery and booted normally. Pinned-host-key SSH (bring-up password) found
kernel 7.3.3-shield-vic-test, writable ext4 on `/dev/mmcblk0p33`, system
running, zero failed units, Jellyfin health HTTP 200, no ext4/MMC/I/O kernel
errors, and SOS's first 12,732,416 bytes hashing to the rollback image
(`97411737…0145`).

Slice-field retry: the kernel now admits 1..256 in that word, logs it, and
keeps every other bound. `h264_bitstream_window` takes `max_slice_field`
(default 1). `check-nvenc-idr.py --allow-t210-slice-field` opts into 256
and still requires exactly one IDR slice NAL plus a software decode. PASS 32
focused NVENC tests.

Slice-retry build: the first attempt stopped because `rg` is no longer
installed. `debian/build-nvenc-readiness-kernel.sh` now uses `grep -qx` for
the same exact-line Kconfig checks. PASS `bash debian/build-nvenc-readiness-kernel.sh
build/nvenc-slice-retry/kernel2` and `bash debian/build-nvenc-readiness-bundle.sh
build/nvenc-slice-retry/kernel2 build/releases/shield-nvenc-slice-retry idr-submit-lan`.
Diagnostic image SHA-256
`a7b1519b8663e8bfaddc1a31f47074fa86cdc807919c0c6e18bdfba613006f33`; rollback
identical to the previous bundle. The kernel source contains the 1..256
bound. The initramfs (SHA-256 `a7b005d7…c188`) is identical to the VM-tested
OP_DONE payload. SKIPPED ARM64 QEMU boot: qemu-system-aarch64 is not
installed on this host. PENDING physical run.

## First hardware H.264 frame from NVENC — 2026-12-13

The user flashed the slice-retry `boot-nvenc-idr-submit-lan.img` (SHA-256
`a7b1519b…6f33`) to recovery and booted it with Ethernet. The agent
downloaded the 6,758-byte `nvenc-idr.bin` from `http://<shield-ip>:8081`
(SHA-256 `2ecce5ae…aeb3`) into the ignored `build/nvenc-slice-retry/hardware/`.
Split into the 128-byte `STATUS.BIN` and the 6,630-byte `FRAME.264`
(SHA-256 `c31f484f…fad5`).

Completion: index 1, status 0x2, 53032 bits, type 3, num_slices 28,
bytes 0..6629. The vendor header names offset 18 `num_slices`. The
bitstream holds exactly 28 IDR slice NAL units (about 240 bytes each)
and no SPS/PPS. Slicing differs from the requested single static slice.
The cause is not yet established.

`debian/make-nvenc-parameter-sets.py` writes the 21-byte SPS/PPS implied
by setup words 0x14011542 (Baseline, level 2.1, 4:2:0, POC type 0,
log2_max_frame_num 4, log2_max_poc_lsb 8, frame_mbs_only) and 0/0x40
(CAVLC, zero offsets, deblocking control present). Max reference frames 1
and direct_8x8_inference 1 are assumed and do not affect IDR slice parsing.

The checker now accepts N IDR slice NAL units under `--allow-t210-slice-field`,
where N is the reported num_slices.
PASS `python3 debian/check-nvenc-idr.py FRAME.264 --status STATUS.BIN
--picture-index 1 --allow-t210-status-2 --allow-t210-slice-field
--parameter-sets params.264 --ffmpeg build/nvenc-research/idr-software-decoder-native/ffmpeg
--reference-nv12 build/nvenc-research/first-frame-test/input-tight.nv12 --min-plane-psnr 30`:
strict (`-xerror -err_detect explode`) software decode of one progressive
256×256 frame. Y/U/V PSNR 41.852/50.630/50.409 dB versus CPU x264
47.154/56.408/56.258 dB. Swapped-chroma comparison gives 11.40 dB. Decoded
SHA-256 `ddbfee4c…1004`. The default options still reject this
completion. PASS 32 focused NVENC tests.

Scope: one fixed 256×256 constant-QP IDR from a RAM-only diagnostic
kernel. This is not sustained encoding, P frames, other resolutions,
userspace API, FFmpeg/Jellyfin integration or production use.

PASS rescue restore after the first-frame run. The first SSH attempt
found no route while the Shield was still booting. Once port 22 opened,
pinned-host-key SSH found kernel 7.3.3-shield-vic-test, writable ext4 on
`/dev/mmcblk0p33`, system running, zero failed units, Jellyfin health
HTTP 200, zero ext4/MMC/I/O kernel errors, and SOS's first 12,732,416
bytes matching the rollback image (`97411737…0145`).

## Repeated fixed IDR round — 2026-12-13

`debian/nvenc-idr-submit.c` now encodes the fixed IDR eight times on one
channel without a reset between frames. It poisons the bitstream and status
buffers with 0xA5 before frames 2–8 and validates each completion after its
OP_DONE fence retires, before the next submit. Each frame is appended to the
debugfs blob `nvenc-idr-repeat` as a record: `NVR1`, frame number, elapsed
microseconds and size, then the 128-byte completion and the bitstream. The
LAN init serves it as `nvenc-repeat.bin`. The new `debian/check-nvenc-repeat.py`
checks every record with the single-frame rules and reports identical
bitstreams and timing. The host mock `debian/tests/nvenc-repeat-mock.c`
compiles the real kernel source against stubs; it caught a retirement
callback deleted while editing. PASS 38 NVENC tests. PASS the repeat checker
on a synthetic eight-record capture built from the 13 Dec hardware frame.
PASS kernel and bundle `build/releases/shield-nvenc-repeat`, image SHA-256
`c1dbff52089b62f1ea7f4b6d0d5a906c36f8012daf3ed30d0da3e1c95d5b8601`.
PENDING physical run.

PASS repeated fixed IDR on Shield hardware (13 Dec). The agent downloaded
the 54,192-byte `nvenc-repeat.bin` (SHA-256 `78eeb0c2…27b5`) into the
ignored `build/nvenc-repeat/hardware/`. `check-nvenc-repeat.py` passed all
eight records. Each record had status 0x2, 53032 bits, 28 slices and the
reported range 0..6629. Each passed the strict software decode at Y/U/V
41.852/50.630/50.409 dB, and all eight decoded pictures were identical.
Encode times (submit to retired fence) were 444, 447, 430, 425, 421, 419,
420 and 421 µs: median 423 µs, roughly 2,300 such frames per second at
this 256×256 size. Syncpoints stepped exactly once per frame.

Frames 2–8 are byte-identical to each other. Frame 1 differs only at
offset 6629, which held 0x00 there and the 0xA5 poison in frames 2–8. The
encoder does not write that byte. 53032 bits is exactly 6629 bytes, so the
vendor `last_valid_byte_offset` points one past the data on this firmware.
The emitted bitstream is therefore deterministic. Next: size output from
the bit count (`ceil(bits/8)`, at most `last + 1`) instead of `last + 1`.

PASS rescue restore after the repeat run: pinned SSH found writable ext4 on
`/dev/mmcblk0p33`, zero failed units, Jellyfin HTTP 200, zero storage kernel
errors and the SOS prefix matching `boot-vic-bootfb-rollback.img`.

## Consolidated NVENC session with first P frames — 2026-12-13

The 28 slices are explained. The vendor setup sets `pic_control.max_slice_size`
(offset 368) to 256 bytes. The firmware inserts a slice at that size: 6630 bytes
across 28 slices is about 237 bytes each. The proven setup is byte-identical to
the vendor feed output.

P-frame path from R32.7.6 `libnvtvmr.so` disassembly (0x2e4a8–0x2e9b8,
0x2fab0, 0x2f534, 0x30294). The feed writes `pic_type = vendor kind − 1`,
so P is kind 1. Inter pictures (kind ≤ 2) add the ME predictor pair 0x1ce/0x1cf
from `session+10704`, toggling `session+9788` each frame. For each reference
list entry, Tegra210 (chip 6) emits one relocation at method 0x100 + DPB slot,
the luma base; chroma follows from the layout, as with 0x1cc. NVIDIA's
`clc9b7.h` names 0x730/0x74c `SET_OUT_REF_PIC_LUMA/CHROMA` and has no separate
reference-input method below 0x780, which is consistent. The control word
(0x1903) does not depend on picture type. Feed inputs for P: `l0` from
`session+12372` (slot × 2 + field), the DPB at `session+12672` (0x70 bytes per
entry, used flag at +4, POC at +32), the current POC at `*(session+14856)+40`,
`frame_num` from +10888 and POC lsb from +10904. The non-reference flag comes
from settings +3698.

`debian/prepare-nvenc-session.py` replays the feed with the whole code segment
mapped. It refuses any imported call or any write outside the setup and the
stack. It reproduces the strict IDR replay byte for byte. It generates QP
20/28/36 IDR setups, a whole-buffer slice-limit variant and two non-reference P
setups. Those differ from the IDR only in l0, temporal distance,
dist_scale_factor, frame_num, POC and flags (0x20). Re-tiling input 0
reproduces the hardware-tested input.

The kernel now runs an eight-frame session plan with five inputs, eight
setups, two reconstruction and motion slots and the predictor pair. Frame 0's
gather is word-for-word the hardware-tested IDR gather. Frames are sized from
the completion bit count. Anomalies are flagged without stopping. Records and
the log are always published and served as `nvenc-session.bin`.
`debian/check-nvenc-session.py` decodes the IDRs alone and the P chain after
its IDR, and compares each frame with its source. PASS 40 NVENC tests,
including a mock of the real loop (clean, anomaly, stale, cancelled and hung
sessions) and the gather test. PASS the init `-Werror` host compile.
PASS `bash debian/build-nvenc-readiness-kernel.sh build/nvenc-session/kernel`
and `bash debian/build-nvenc-readiness-bundle.sh build/nvenc-session/kernel
build/releases/shield-nvenc-session idr-submit-lan`. Diagnostic image
SHA-256 `234b792bdce4b1bdd7cd0cbbe614322ac3f60081f800f186e6f5e3498eb94091`.
PENDING physical run.

PARTIAL session on Shield hardware (13 Dec). Downloaded the 76,697-byte
`nvenc-session.bin` (SHA-256 `b9332ea1…9361`) into the ignored
`build/nvenc-session/hardware/`. All six IDR frames recorded clean (status
0x2, type 3, index 1) and decoded strictly:

| Frame | Test | µs | Bytes | Slices | Y/U/V dB |
| --- | --- | --- | --- | --- | --- |
| 0 | proven setup, bit-count size | 451 | 6629 | 28 | 41.85/50.63/50.41 |
| 1 | max_slice_size 100864 | 423 | 3976 | 1 | 42.78/48.49/48.47 |
| 2 | detail QP 20 | 693 | 28874 | 128 | 41.42/46.95/50.75 |
| 3 | detail QP 28 | 499 | 13999 | 64 | 34.64/45.22/45.74 |
| 4 | detail QP 36 | 427 | 7590 | 32 | 31.47/38.87/36.64 |
| 5 | scene QP 28 | 454 | 9999 | 43 | 37.56/47.87/47.87 |

Bit-count sizing gives exactly 6629 bytes for frame 0. The whole-buffer slice
limit yields one slice and 40% fewer bytes. Size and quality fall
monotonically with QP. FAIL P frames: neither was submitted. The private
gather allocator in `shield_build/nvenc_bootstrap.py` admits only 2-, 4- and
46-word jobs and rejected the 55-word P job with -EINVAL. The session stopped
after an orderly channel stop and reset, with runtime suspend 0. The mock had
stubbed that allocator. The allocator now also admits 55 words.
`tests/test_nvenc_gather_sizes.py` ties the allowed sizes to the IDR and P
method counts.
Rebuilt as `build/releases/shield-nvenc-session2` (kernel source contains the
55-word allowance), image SHA-256
`f787d2a144eb3f4c40776c42661c56db0f0cbeb474ae0a8ecf483feedcc33f9b`. PENDING physical run.

PASS session on Shield hardware (`shield-nvenc-session2`, image
`f787d2a1…3f9b`). Downloaded the 97,685-byte `nvenc-session.bin` (SHA-256
`d6125413…1bfe`) into the ignored `build/nvenc-session/hardware2/`. All 8
frames were recorded clean, `check-nvenc-session.py` exited 0 and runtime
suspend was observed. The IDR frames 0–5 reproduce the previous run's sizes and
PSNR bit for bit. Frame 0 took 5193 µs, the first-frame warm-up; the others took
415–687 µs.

First hardware P frames: completion type 0, picture index 2 and 3, status 0x2,
OP_DONE syncpoints 9 and 10. The bitstreams are non-IDR slices (NAL type 1,
nal_ref_idc 0, slice_type P, frame_num 1, POC 2/4). The chain IDR(5)+P(6)+P(7)
decodes strictly, at Y/U/V 37.69/46.63/44.85 and 37.71/47.47/46.92 dB against
the shifted inputs.

OPEN: no effective motion prediction yet. The P frames are 10025 and 10142
bytes against 9999 for their IDR, in 43–44 slices. The first coded macroblock
is intra in 86 of 87 slices, and no slice begins with skipped macroblocks.
The encoder produces valid P syntax but almost certainly codes nearly
everything intra. Suspects: the 0x100 reference base, the reconstruction
layout it points at, the ME predictor buffers, or motion-search settings in
`md_control`/`me_control` copied from the IDR setup.

## In-place dev10 package upgrade on the eMMC Shield — 13 Dec 2026

First, PASS restore check after the NVENC session2 run: kernel
`7.3.3-shield-vic-test`, root `/dev/mmcblk0p33` ext4, `running`, zero failed
units, Jellyfin `/health` 200, SOS prefix equals the rescue
`97411737…0145`, and no kernel storage errors.

At the user's request and choice ("Upgrade in place"), the four
`build/web-console/green-theme-packages` packages (`0.2.0~dev10`: green
dashboard theme, single-row cards, media uploads and folders, surround AAC
routing) replaced `0.2.0~dev4` on the running eMMC root. No flash or image
write. SHA-256: platform `0706aad0…6da`, console `e8a11562…cda9`,
media-runtime `bb706464…ff74`, appliance `db2faef3…2d10`. They were verified on
the device after `scp`, followed by a clean `dpkg --dry-run`, then
`dpkg --force-confdef --force-confold -i` with all four (exit 0, `dpkg --audit`
empty). The dev4 packages were kept in `/var/cache/shield-rollback/` for
`dpkg -i` rollback.

PASS after upgrade: `running`, zero failed units, Jellyfin `/health` 200,
SSH active, and the web console restarted on :8080 with HTTP 200. The served
`index.html`, `style.css` and `app.js` match the repository source byte for
byte. smbd remains disabled by design until a media drive is registered.
NOT done: the boot-console kernel command line (needs an attended LNX payload
change), and playback acceptance of the dev10 media runtime on hardware.
PENDING the next cold boot with dev10.

## Native Linux host Fastboot detection — 17 December 2026

The host is now native Ubuntu (not Windows/WSL). Installed the `fastboot` package
(1:34.0.5); the existing `android-udev-rules` already covers vendor 0955. First attempts
showed no USB enumeration at all (cable/port). After re-plugging, the Shield enumerated as
`0955:b442 NVIDIA Corp. Fastboot` and `fastboot devices` listed it (serial withheld).
Read-only queries only: `product t210ref`, `unlocked Yes`, `secure No`,
`version-bootloader 1.0`, `max-download-size 0x02000000`, boot and recovery partition
size `0x1980000`, `oem dtbname` `tegra210-darcy-p2894-0050-a04-00.dtb`. This matches the
recorded a04 unlocked state. No flash, boot, erase, reboot or other write was issued.

## Open-source preparation scrub — 17 December 2026

Scanned the working tree and full git history for private keys, tokens, personal
identifiers, device serials and network addresses. No private keys, SSH login keys or
API tokens were found (CI uses `secrets.SHIELD_CI_INPUTS_TOKEN` by reference only).
Replaced in the working tree: maintainer home/Windows user paths (now `<repo>`,
`<you>`, `<archive-dir>`), the Fastboot serial (`<shield-serial>`), and LAN addresses
(`<shield-ip>`, `<candidate-ip>`). Kept: the generic Broadcom NVRAM placeholder MAC
(not device-unique) and public SHA256 artifact hashes. `DEBIAN_TIMEZONE` now defaults
to UTC (overridable). Documented the public bring-up credentials, regulatory domain,
a security contact route and an NVIDIA trademark disclaimer; added a contributor
copyright line. PENDING: git history still contains the replaced values and needs a
rewrite or fresh squashed history before publication. `bash debian/test.sh`: 182
pass, 83 skipped, 14 ERROR solely from missing `cc`/`g++` on the new host.
