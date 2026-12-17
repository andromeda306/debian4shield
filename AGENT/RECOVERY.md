# Recovery and device safety — 18 November 2026

## Current device context

The user unlocked this a04 Shield and performed specifically approved
recovery-only Linux payload deployments in native Windows. Debian is running
from external USB with the HDMI-preserving bootfb payload. Android system/vendor
and internal userdata are not Linux installation targets. These completed actions
do not authorize another flash, reboot, poweroff, disk write or relock.

Matching stock9.2.4 recovery-only rollback material is authenticated and retained;
this is not proof of a complete low-level backup or a tested full Android restore.
Keep existing server rollback available. Shutdown write durability is unresolved;
preserve logs and application state before further attended tests. Older locked-
device/missing-image observations below are historical, not current blockers.

## Current result

Matching NVIDIA full OTA now located; exact stock boot extracted and recovery
reconstructed with recipe hash verification. Whole-file signature verifies
using the actual installed trusted key. Final restoration review and device
operation approval remain; matching-image/authenticity blocker is resolved.
See [STOCK_RECOVERY.md](../debian/STOCK_RECOVERY.md) for current evidence and URL.
Earlier missing-image observations below are historical, not the current result.

## Earlier inputs

- User's Shield: 2017 16 GB `darcy`, P2897/P2894, Android 11, Experience 9.2.4,
  build 33.2.0.400, January 2026 security patch; locked bootloader.
- Windows Fastboot works. `product=t210ref` is expected at this layer and is
  not sufficient board identification by itself.
- Upstream config pins recovery **9.1.1** and derives boot-image header values
  from it. Public NVIDIA catalog search found **9.2.1**, not a verified 9.2.4
  restoration package. Neither older version is approved as a fallback.
- No original boot/recovery partition backups have been obtained from this
  device. No current anti-rollback counters or firmware compatibility evidence.
- A user-downloaded official 9.2.1 archive is available at Windows Downloads
  and has SHA256 `b58b91891f9e12a9769fa5fc0ef235d0793fb15226f226fff178e794b9fc2821`.
  Selected files were extracted under `vendor/firmware-reference/` as data only.
  It supplied Wi-Fi calibration/firmware; it is **not** a 9.2.4 restoration backup.
- Native Windows read-only queries confirmed locked state and size limits.
  DTB name is a04. The earlier statement that no device commands were run is
  historical: read-only inventory now ran; no reboot/unlock/flash was requested.
- 9.2.1 recovery header retains configured load offsets/page size/header v1,
  but patch level is 2025-03 (upstream wrapper still uses 2022-04). This is not
  evidence that either header is correct for installed 9.2.4.

## Credible paths to investigate

1. NVIDIA-provided matching 2017 16 GB recovery package, with provenance/hash.
2. Authenticated full darcy 9.2.4 OTA containing or reconstructing complete stock
   boot/recovery images. Inspect exact target build and update instructions.
3. Existing privileged read-only access to installed raw partitions. Production
   ADB is not assumed to have access. Do not unlock/root first to obtain the
   backup needed before unlocking.

Readable vendor firmware is useful for drivers but is not a restoration backup.
An incremental OTA is not standalone without its exact source images. Generic
AOSP rollback documentation does not prove Shield-specific behavior.

## Required before device changes

- Verified matching restoration artifacts for every partition we propose to
  replace, with sizes/hashes and independent physical Windows Fastboot access.
- Review of header values, actual partition limits, board identity and rollback
  risks for this firmware. Do not use a marketing-version comparison alone.
- A narrowly scoped restoration plan that restores only changed boot/recovery
  partitions, preserves Android system/vendor and avoids prohibited partitions.
- Explicit user approval for the exact unlock/flash operation. Unlocking erases
  Android accounts/apps/settings even when Debian root stays on USB.

No DTB, bootloader/BCT/TOS/EKS/staging/partition-table writes; no internal
userdata installation; no `fastboot boot`; no blind NVIDIA `flash-all`; no
relocking with custom images. Recovery-slot boot remains experimental.

## Primary references inspected

- https://developer.nvidia.com/tools-downloads
- https://developer.nvidia.com/shield-open-source
- https://support-shield.nvidia.com/android-tv-release-notes/9.2.4/
- https://source.android.com/docs/core/ota/nonab/block
- https://source.android.com/docs/security/features/verifiedboot/verified-boot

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

## Actual partition read-back now available — 2026-11-08

Supersedes historical statements that no actualboot/DTBbackupswereobtained.
Withuser-authorizedrootSSHinspection, streamedread-onlyDTB/LNX/currentSOSto
privatehostfilesunderdevice-info/live-shield-20261108/android-partition-backups/.
Nointernalwrites, userdata orkeypartitionsread. LNXpayloadprefixexactlymatches
all11044132bytesofauthenticatedstock9.2.4boot; DTBcontainsofficiala04DTBexactly.
CurrentSOSprefixmatches12732416byteLinuxsupported-terminalpayload, NOTstock
recovery. Fullpartitionhashes/lengthsandcatalogproofsaved. Thesearepartial
recovery-relatedbackups, notfullAndroid/userdatarestorationtest. Stillneverflash
Androidboot/DTB/lowfirmwarewithoutnewexplicitapproval; recovery-onlystockrollback
approvalpersists. Copyprivatesnapshottoindependentstoragewhenavailable.

## Internal eMMC project

Permanent Debian is the target. Preserve physical Fastboot, exact stock
LNX/SOS images and a tested USB Debian rescue path. The existing UDA
protection remains in force until a specific destructive migration is
approved. Replacing UDA erases Android apps and settings. See the
[migration plan](../debian/INTERNAL_STORAGE.md) for the staged approvals
and boot recovery checks.
