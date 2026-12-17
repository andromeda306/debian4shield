# Backups

Local snapshot before changing access/Wi-Fi policy:

`backups/20261106T140638Z-pre-bringup-wifi/`

- `repository.bundle`: complete original Git history; `git bundle verify` passed.
- `source.tar.gz`: current source/handoff files including uncommitted work;
  excludes build/vendor/recovery/device-info, private overrides and tool metadata.
- Clean validated key-only `rootfs.tar`, 4 GiB `rootfs.img`, checksum file, and
  built boot/probe artifacts. Copies use reflinks/sparse preservation where possible.
- `BACKUP.json` records hashes and explicitly states no Android partition backup.
- `BACKUP-SHA256SUMS` verified successfully for source, Git bundle and metadata.

Private read-only Fastboot inventory:
`device-info/fastboot-readonly-backup.txt` (1,088 bytes). It records variables and
partition sizes; **it is not a firmware/partition backup**. No raw Android image
has been read. The device remains locked in Fastboot.

These backups are on the workspace volume and do not protect against loss of
that volume. A second copy on separately selected storage is still desirable.
Never unlock or flash just to obtain the backup required before unlocking.

Additional host-validated bring-up snapshot: `<repo>/backups/20261106T184853Z-host-validated-bringup`.
Includes current source archive, verified Git bundle, rootfs tar/image and boot
images, hashes and metadata. Still local-volume only; no Android backup. The
whole-disk USB wrapper was prepared afterward and is separately checksummed.

Matching 9.2.4 stock-material snapshot: `<repo>/backups/20261106T192323Z-matching-stock-9.2.4`.
Contains full official OTA, public metadata receipt, signature evidence and
stock boot/recovery/patch/recipe with hashes. This is not a device read-back
backup; installed trust matching and restoration approval are pending.

Installed OTA trust proof snapshot: `backups/20261106T202033Z-installed-ota-trust`.
Includes original device trust ZIP, exact certificate match and repeated whole-
file verification receipt. SHA256SUMS covers the files. Prior stock snapshot
retains its historical pending-trust metadata; this supplemental snapshot
records the now-completed comparison. Both remain on the workspace volume.

Latest pre-hardware a04 snapshot: `backups/20261106T203420Z-a04-pre-hardware`.
Current source tar/Git bundle, a04 hardware-session ZIP, artifact report, U-Boot
and compiled Linux DTB are checksummed. Rootfs unchanged; matching stock/OTA
material remains in earlier snapshots. Local volume only; no device backup.

## Corrected terminal review snapshot

`backups/20261106T225732Z-terminal-shutdown-review` contains source/handoff, terminal ZIP, VM receipt and 21-test log. SHA256 manifest verified at creation; same workspace volume, not independent storage. No device/partition backup performed.

## Ghostty console snapshot (2026-11-07)

`backups/20261107T073259Z-ghostty-web-console`: source, portable add-on, rootfs hash report, ARM64 VM/browser receipts, screenshot and tests. Manifest verified. Existing rootfs/USB artifacts unchanged; same-volume snapshot, not independent storage or device backup.

Reviewed supported-release snapshot: `backups/20261107T123542Z-reviewed-supported-release`. Source, release ZIP and exact-image receipts, checksum manifest verified. Same workspace volume; no physical Android/USB partition backup or device write performed.

Samba/storage/logging snapshot: `backups/20261107T162920Z-samba-storage-logs`. Current source/handoff, final private release ZIP and verification receipts; same workspace volume, not independent storage or a device backup. Manifest verified at creation. No physical USB/Shield write.

Live hardware diagnosis snapshot: `backups/20261108T170004Z-live-hardware-diagnosis`. Source/handoff, PRIVATE diagnostic evidence and actual DTB/LNX/current-SOS read-back backups, repair metadata and verification logs. Same workspace volume; no userdata/key partition backup. Thermal monitoring continues in its live JSONL after this snapshot. Checksum manifest verified at creation.

Refactor/media snapshot: `backups/20261108T220301Z-refactor-media-tests`. Source, PRIVATE live diagnostics and actual partition read-backs, runtime helper, test/media receipts and candidate manifest. SHA256 manifest verified. Same volume only; candidate images remain in the recorded release folder. No live machine identity was cloned into an image.
