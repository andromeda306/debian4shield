# Retained shutdown evidence — 2026-11-09

Read-only investigation of the running Shield. No shutdown, reboot, module
change, repair, journal rotation/vacuum or hardware-register access was issued.

## What survived

The unchanged USB retains two boot IDs: the previous normal headless boot and
the current GPU-test boot. Journals consume about32.9MiB, below their128MiB cap.
MaxRetentionSec=0 prevents the large RTC/NTP jump from expiring old entries.
The previous boot starts with a wrong April RTC date and later corrects to
November; use boot IDs and monotonic timestamps rather than calendar order alone.

The last readable previous-boot record is normal completion of
shield-storage-guard.service at10:22:41, monotonic5331.615769s. Searches of the
retained records did not find the shutdown request, service-stop sequence,
filesystem-detach/sync completion, KVM exit or final Power down messages.
This does not establish that those operations never happened; their messages
may not have reached usable journal entries.

The next boot at10:23:07 reports:

```
EXT4-fs (sda1): recovery complete
```

It also reports rotation of a damaged system journal, followed later by a damaged
user journal. In the checked kernel source, the ext4 message is conditional on
orphan cleanup or a journal-recovery flag. It is evidence that recovery was
needed, not proof of an irreparably damaged filesystem or a defective USB stick.
No USB I/O-error explanation was established by the inspected records.

## Verification and private preservation

Raw copies of all five journal files and both boot snapshots are saved privately
under device-info/live-shield-20261108/shutdown-journals-20261109.tar and its
extracted sibling directory. SHA256 receipts are in SNAPSHOT.json. Each source
file was read twice identically during capture. No journal was repaired/deleted.

Stable host-side verification results:

| Journal | Result |
|---|---|
| Current system | PASS |
| Current user | PASS |
| Earliest archived system | PASS |
| Later archived system | FAIL: invalid object at byte999424 |
| Archived user | FAIL: invalid object at byte579136 |

The first restricted host verification failed because systemd could not create
its scratch file, with Read-only file system at offset0 for every file. That is
an environment failure, not corruption evidence. The repeated host check with
temporary-file access produced the results above. An online verification of the
actively written system journal also failed transiently; its stable copy passes.
Do not infer ongoing corruption solely from the live-reader result.

The previous-kernel snapshot is about38KiB and ends in early boot, as expected
for shield-capture-boot. It is not a shutdown capture. Both /sys/fs/pstore and
/var/lib/systemd/pstore are empty. Ramoops is registered with a2MiB RAM area and
console support, but RAM cannot be relied on after physical power removal.

## What Power down proves, and what it does not

The kernel logs Power down after kernel_shutdown_prepare, power-off preparation,
CPU migration and syscore shutdown, then invokes kmsg_dump and machine_power_off.
That narrows the observed hang to the final hardware power-off path. This kernel
function does not itself prove filesystems were synced/unmounted; the reboot
syscall source explicitly requires its caller to handle synchronization.

The earlier assurance that this message alone proved a clean disk shutdown was
too strong. We have no retained final unmount proof, and the next mount required
recovery. Do not treat SSH loss, LED state or this single message as sufficient
filesystem evidence in future attended tests.

## A separate configuration lead, not a confirmed fix

The live PMIC node is /i2c@7000d000/pmic@3c, compatible maxim,max77620. It lacks
system-power-controller. The built-in MAX77620 driver registers its power-off
handler only when that property is present. The live DT instead configures PSCI
over SMC, with firmware advertising PSCIv1.1 during boot.

This is a credible path to review, not proof of the hang's cause or permission
to set a property/write a PMIC register. Compare board-specific stock behaviour,
handler ordering, PMIC configuration and secure-firmware requirements first.
The NVDEC/NVJPG fixes are unrelated to this power-off investigation.

Next useful evidence is an explicitly attended shutdown capture that saves
pre-shutdown state before journald stops, plus a way to retain the final console
output without relying on cold-power RAM retention. Any new boot experiment
requires its own reviewed payload and approval. Internal eMMC migration remains
a separate future project; it is not authorized by discussing its feasibility.
