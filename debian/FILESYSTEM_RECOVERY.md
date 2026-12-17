# Offline filesystem remediation after the power-off test

2026-11-13: physical poweroff succeeded once, but the next boot replayed ext4
and rotated corrupted journals. Two unrelated paths report inode131136 with
linkcount1. Do not run e2fsck against mounted Shield root, delete the anomalous
files, or assume the PMIC fix guarantees clean storage teardown.

Private streamed configuration/log backup is preserved on the host; Jellyfin
and APT timers stopped for this session. RAM-only capture ExecStop override
prevents overwriting the suspicious file. These live containment changes reset
at boot. SSH, networking and thermal protection remain running.

Next step requires user moving root USB to Windows after attended shutdown.
Keep it disconnected from Shield while imaging. Re-identify the USB disk number;
previously General USB Flash Disk 31,037,849,600bytes was Disk3. Do not assume
that number is unchanged. Administrator PowerShell is required for reads.

Use Inspect-UsbImage.ps1 with build/prepared-20261113/usb-disk-prepared.img and
a fresh output directory, then Backup-UsbRoot.ps1 with that NEW inspection JSON.
Preserve the output image and JSON/SHA receipt. Do not use the older Nov13 backup
as a substitute for this current state. No Windows format/initialize/repair.

On the Linux host, operate only on the backed-up REGULAR partition image:

```sh
# Set to the newly verified backup partition image, not any /dev device.
BackupImage=/absolute/path/to/new-rootfs.img
RepairImage=/absolute/path/inside/repository/build/rootfs-repair-working.img
sha256sum "$BackupImage"
e2fsck -fn "$BackupImage" > /tmp/shield-fsck-before.log 2>&1
cp --reflink=auto --sparse=always -- "$BackupImage" "$RepairImage"
e2fsck -f -p "$RepairImage" > /tmp/shield-fsck-repair.log 2>&1
```

Review exit statuses:0 clean,1 corrected,2 corrected/reboot requested,4 errors
remain,8 operational error. A diagnostic -n can report inconsistencies from an
unreplayed journal; interpret with the repair-copy journal replay. If preen
cannot resolve safely, stop and review the report before any interactive repair.
Re-run e2fsck -fn on the repaired copy, require clean result, inspect recovered
configuration and directory links, and compare source file hashes against clean
build archives. Do not auto-write repaired image to USB. A repairable filesystem
does not certify the flash media. Prefer fresh reliable SSD and clean validated
image plus selective application restore if metadata damage is extensive.

Physical disk rewrite requires separate explicit approval and identity checks.
Next hardware validation needs retained final read-only/unmount evidence and
multiple clean cold boots. No mounted fsck, badblocks destructive test, raw PMIC
writes or bulk-write benchmark is part of this procedure.

## Verified offline result and fresh-build correction

The native-Windows backup passed both Windows readback and independent Linux
SHA256. Journal replay on a separate working copy resolved the bitmap/count
issues; preen corrected the remaining inode131136 link count to2. A subsequent
full read-only fsck passed. This confirms structural repair only: the wrong
capture-to-journal alias survives as a valid hardlink. It does not recover the
intended capture, prove sound USB media, or explain the interrupted metadata.
Deploy a clean filesystem rather than that repaired copy.

The old kernel command line requested root rw. Debian's root-fsck unit has
ConditionPathIsReadWrite=!/, so that policy bypassed its root check. New server
payload starts root ro; systemd checks it before the regular writable remount.
This is a boot-check correction, not proof that it fixes the original power-off
write-loss cause. The immutable original headless fallback keeps its old policy.
