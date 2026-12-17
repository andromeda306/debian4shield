# Matching 9.2.4 stock material found

2026-11-06. **No unlocking, flashing or restoration is authorized by this file.**
This is restoration material obtained from NVIDIA, not a read-back backup of
the Shield. Installed OTA trust-key matching now passes; final restoration
review and explicit device-operation approval remain.

## Provenance and exact target

The APK copied by the user from the installed Shield is com.nvidia.ota 2.1.0,
versionCode 2100. APK SHA256:
`331ca0d34ca8b7e51297d9a96e922e12c2a2194f8169a156ebd6fc24ff95064d`.
Offline DEX inspection found the public endpoint:

https://ota.nvidia.com/ota/availableRom.php

A read-only metadata query for Darcy upgrades from the known 9.2.1 reference
fingerprint, with full_ota=1, returned Experience 9.2.4 for the exact installed
fingerprint. No serial number/hash, MAC or credentials were sent. The current-
build query returned no upgrade; the public searchRom.php route returned 404.
Internal/beta endpoints were not contacted. The app was never executed locally.

Official package URL:

https://ota-downloads.nvidia.com/ota/productionBL-droid-signed-darcy-full_ota-13961458_4387.0822_76B4A5.zip

- Size: 1,067,694,046 bytes, matching the public service response.
- MD5: `65dc61d4c38b048b5c162436252fa9fd`, matching the service response.
- Locally computed SHA256:
  `b865494c3e459c2dd08c0452e948c8d595d13a57f1384d3a1f485228dec677ac`.
- post-build: `NVIDIA/darcy/darcy:11/RQ1A.210105.003/13961458_4387.0822:user/release-keys`.
- pre-device: darcy; SDK 30; security patch 2026-01-05; OTA type BLOCK.
- System/vendor transfer lists contain only new/zero/erase, consistent with
  standalone full filesystem data rather than a source-dependent incremental.

Receipt, metadata and original package are in ignored `build/ota-analysis/`.

## Cryptographic and reconstruction checks

Whole-file Android OTA signature verified using OpenSSL CMS and the Android 11
RecoverySystem signed-byte layout. The signer certificate equals the package's
META-INF/com/android/otacert. Its SHA256 fingerprint is:

`C29EA632EA15EC535F1C10DB2F667438CCB9B61F0B2D95FD698F18CE1CA16BD7`.

The user then copied /system/etc/security/otacerts.zip from the running Shield.
Its sole certificate exactly matches this signer. Whole-file CMS verification
was repeated using only that externally supplied installed certificate
(-nointern), and passed. This supplies the independent installed trust anchor.
Neither MD5 nor ZIP CRC alone establishes authenticity. Evidence is under
build/ota-analysis/installed-trust/ and signature-check.json.

Vendor filesystem reconstructed offline from the full transfer list/Brotli
data; e2fsck -fn passed. Extracted install-recovery.sh was **read as text**, never
run. Its boot source SHA-1 matches boot.img from this same signed package.
BSDIFF40 reconstruction produces the exact size/hash required by that recipe:

| Image | Bytes | SHA256 |
|---|---:|---|
| boot.img | 11,044,132 | a1111a6924a5bdffa8e88c960219b299a7b80d4690bffe92e415c6afb29ddd75 |
| recovery.img | 20,575,528 | ebe2fc16c2b82114712f18bd78781b63c8d4b9a52de2294239b08a817098341d |

Recipe source boot SHA1: `48916fb58d1d1492ee1da227f64b01e0a495f5bb`.
Recipe target recovery SHA1: `baec8f3a73215a4cd473035d88ea375a44c7fe74`.
Patch size 9,563,574 bytes equals the user's listing on installed Android.
Matching size alone does not prove installed patch byte identity.

Both images fit the device's previously confirmed 25.5 MiB boot/recovery limit.
Recovery header: Android 11, header v1, page size 2048, kernel address 0x00991680,
ramdisk address 0x01989680, tags 0x00989780, patch level 2026-01. These offsets
match inherited wrapper layout; the Debian custom wrapper is now aligned
to 2026-01 and tested against this stock layout. Header comparison
does not itself prove custom-kernel execution under cboot.

Repeat offline reconstruction (fresh output required):

```bash
python3 debian/reconstruct-recovery.py \
  --source build/ota-analysis/stock-9.2.4/boot.img \
  --patch build/ota-analysis/stock-9.2.4/recovery-from-boot.p \
  --recipe build/ota-analysis/stock-9.2.4/install-recovery.sh.txt \
  --output build/ota-analysis/stock-9.2.4/recovery-reproduced.img
```

That repeat passed with identical SHA256. The helper uses bounded regular-file
inputs/output, verifies recipe source/target hashes, refuses overwrite and never
executes the shell recipe. Malformed/truncated patch and output-limit tests pass.
Full local suite after this change: 17 tests passed.

## Board evidence improved

The package's update blob contains both a04 and a08 stock Darcy DTBs. Extracted
as data only. Each decompiled tree matches its 9.2.1 counterpart apart from
nvidia,dtbbuildtime. Thus the previous a04/a08 sensor/mapping comparison also
applies to these 9.2.4 references. A mainline a04 candidate has now been built and source-reviewed; physical
behavior remains unverified; do not substitute either downstream binary as a Linux DTB.
No internal DTB or bootloader write is permitted.

## Narrow restoration plan to finalize

1. Installed OTA trust-key comparison: PASS. Package, signature checks and stock
   images/checksums are preserved separately from the tested USB, on the host
   workspace volume. A second physical storage copy is still desirable.
2. a04 candidate/header host review is complete; see BOARD_A04.md and the exact
   manual procedure in HARDWARE_SESSION.md. Physical validation is pending.
   Initial experiments remain recovery-slot only, not boot slot.
3. Confirm physical Windows Fastboot/menu access and explicitly approve unlock
   with its factory reset, then separately approve any recovery-slot write.
4. If a custom recovery-slot test fails, the intended restoration is only the
   matching stock recovery image to the confirmed recovery/SOS partition, using
   independently accessible Fastboot. Stock boot remains untouched for Android.
   Actual restoration commands/procedure require final device-specific review.
5. If boot were ever changed later, keep its paired matching stock image too.
   Do not make that change during initial recovery-slot experiments.

This avoids a downgrade. It is not proof of every rollback/failure scenario.
Do **not sideload this full OTA or execute its updater**: its script writes
system/vendor/boot and stages blob/bmp firmware, exceeding our allowed scope.
No flash-all, DTB/BCT/TOS/EKS/staging/partition-table/userdata writes or relocking.
Android's normal recovery regeneration is useful but not the sole fallback.

Android signature-layout reference:
https://android.googlesource.com/platform/frameworks/base/+/refs/heads/android11-release/core/java/android/os/RecoverySystem.java
