# Debian on the Shield's internal eMMC

The goal is automatic Debian startup with the system, Jellyfin metadata and
configuration on eMMC. A network library can keep bulk media off the boot
drive and allow operation with the USB ports empty. Debian is the intended
permanent OS. Android dual boot and Android app/settings retention are
outside the migration goal.

## What the current evidence supports

The retained Darcy a04 Linux inventory lists 33 partitions on a
15,758,000,128-byte eMMC. Their sizes account for all but 34,304 bytes of
the device, including space occupied by metadata or alignment. No
practical unallocated space remains for another Debian partition.

| Existing partition | Size | Role |
| --- | ---: | --- |
| LNX | 25.5 MiB | Normal Android boot image |
| SOS | 25.5 MiB | Recovery boot image |
| APP | 2 GiB | Android system |
| vendor | 768 MiB | Android vendor filesystem |
| CAC | 256 MiB | Android cache |
| UDA | 11.36 GiB | Android userdata |

The local candidate kernel has the Tegra SDHCI driver, MMC block devices,
GPT and ext4 built in. The a04 Debian FIT device tree enables the
non-removable eMMC controller. Historical Linux logs show the controller
and all 33 partitions enumerating. An offline copy of the deployed-style
FIT device tree takes `root=PARTLABEL=UDA` as a boot argument with no other
device-tree change. The shipped image continues to specify
`root=PARTLABEL=darcy-root` in both its boot payload and fstab.

The upstream Darcy port also identifies UDA as the eMMC root target.
Using it through that procedure replaces Android userdata. This evidence
supports a Debian appliance conversion. The userdata write remains a
separate destructive operation requiring explicit approval. [Upstream Darcy installation notes](https://github.com/marcho78/omarchy-shield/blob/main/docs/install.md#10-install)

## Deployed state

PASS first normal LNX startup with USB disconnected. Debian mounted
`/dev/mmcblk0p33` (UDA) as writable ext4 and reached SSH and the Jellyfin
public API with zero failed units. SOS was restored to the verified
USB rescue image and boot-tested before the final LNX change.
PASS one controlled reboot with a new boot ID, unchanged eMMC root and
no matching ext4/MMC/I/O errors in the new kernel log. PASS one cold
poweroff/startup with the LED going out on its own, a new boot ID,
a matching synced 1 MiB canary and no matching storage errors.
PASS a second physical poweroff and cold start. The user confirmed
autonomous LED-off after the web-console shutdown. The canary still
matched and all three journal files passed verification. No USB disk
or matching storage errors were present. PENDING longer appliance
soak and usage checks.
Jellyfin is awaiting its first-run setup.

### Unattended storage checks

The host-side monitor samples once a minute over pinned SSH. In addition
to service, temperature and free-space checks, new runs record the
actual root block device, detect a read-only remount and flag ext4
recovery, MMC timeouts and other storage errors from the current kernel
log. Rotating an old journal while sampling does not invalidate the
sample. The 24-hour run started with the earlier monitor and retains its
original criteria. Use the new checks for the 72-hour configured-server
run and exercise the intended media and client during that window.

## Clean-deployment checklist

The sequence keeps one verified way to boot Debian from USB while testing
the other boot slot. The clean deployment starts with factory defaults.
Keep the current USB intact for rescue and skip application-state import.

| Gate | Evidence or required result |
| --- | --- |
| Target identity | P2897 Shield TV 2017, p2894-0050-a04. Current Linux reports the expected model. Before writes, reconfirm the physical Fastboot device, product `t210ref`, unlocked state and exact a04 board. |
| Write boundaries | Live Linux confirms a 15,758,000,128-byte eMMC with 512-byte logical sectors. SOS is `mmcblk0p16`, LNX is `mmcblk0p18`, and both are 26,738,688 bytes. UDA is `mmcblk0p33`, starts at LBA 6,958,272, spans 23,819,039 sectors and is exactly 12,195,347,968 bytes. It was unmounted with no block holders during the initial rescue preflight. Recheck these conditions before any future image write. |
| Storage health | eMMC reported life-time estimates `0x01 0x01` and pre-EOL `0x01`. These are device-reported indicators. Full partition readback and attended cycle results are recorded separately. |
| Staged pair | The trial uses the clean dev4 factory root and the accepted a04 HDMI-preserving kernel/firmware baseline. Stock 9.2.4 LNX/SOS and the USB rescue payload have pinned hashes. The raw internal filesystem has its own UUID. Linux boot arguments and fstab both use GPT `PARTLABEL=UDA`. |
| Transfer | The compressed installation file expands to the exact UDA size. Use a verified local file on the USB rescue system, a separate transfer drive or a verified LAN copy. Neither the 12 GiB raw image nor its expansion needs to be stored in RAM. |
| Attended hardware | PASS UDA write/readback, SOS eMMC trial, restored SOS USB rescue, and USB-free normal boot. PASS one ordinary reboot and two attended USB-free poweroff/cold-start cycles. |

### Order of operations

1. **Prepare the rescue kit.** Copy the kit to the Windows host and verify
   it with `Verify-Session.ps1 -Directory .` from its directory. Keep an
   independently available copy of the stock 9.2.4 boot/recovery files.
   Retain the working USB and test access using HDMI, keyboard/controller
   and native Windows Fastboot. Check DHCP/Ethernet and the rescue login.
   [Matching stock material](STOCK_RECOVERY.md) ·
   [Normal boot and rollback](AUTOBOOT.md)
2. **Prove automatic boot while the root remains on USB.** After explicit
   approval, put `boot-usb-rescue.img` in Fastboot `boot` (LNX), leaving
   SOS available. Boot normally, confirm the root is still the USB
   `darcy-root` partition, then separately confirm the physical recovery
   entry still boots USB. If normal startup fails, return to the verified
   USB recovery path and stop before touching UDA. The authenticated
   stock LNX image remains available for attended recovery.
3. **Write UDA from the running USB system.** This requires explicit
   destructive approval. From the booted USB system, verify the input
   hash, check UDA's parent/label/start/size, require it writable and
   unmounted with no consumers, and check that root is still USB.
   Stream the decompressed bytes directly to the verified UDA partition
   without sparse writes, require the pipeline to succeed, flush, and
   hash the complete partition independently. Require the expected
   SHA-256 from `TRANSPORT-CHECK.txt` and an offline read-only ext4 check.
   A mismatch stops the procedure before boot. The previous Debian USB
   and the partition table stay in place. The UDA write erases all data in
   Android userdata. The observed Fastboot max download is 32 MiB,
   so the large root image is transferred through Linux.
4. **Trial the internal root in SOS.** With LNX still booting USB, obtain
   approval to put `boot-emmc-trial.img` in Fastboot `recovery` (SOS).
   Select the recovery entry and confirm root resolves to `mmcblk0p33`
   using the expected filesystem UUID, with no USB root required for
   this boot. Check console, SSH, wired networking, Jellyfin startup and
   the web console. On failure, boot LNX with the rescue USB and collect
   logs before any further change.
5. **Promote eMMC to normal boot.** Restore `boot-usb-rescue.img` to SOS
   and verify that recovery boots from USB. With rescue established,
   obtain approval to put `boot-emmc-trial.img` in LNX. Verify a normal
   cold start with USB disconnected without selecting Recovery. Confirm
   that the physical rescue entry remains accessible if needed.
6. **Accept the appliance.** Test a reboot and at least two orderly
   poweroff/cold-start cycles. Record physical poweroff, canary and
   closed-journal hashes, and check for ext4 replay, new journal damage
   or MMC errors. Check SSH host identity from the local console, replace
   the temporary credentials, set up a new Jellyfin admin and use a NAS
   or other separately mounted library for media. Verify the Android TV
   client, a bounded HEVC playback check, thermal guard, disk headroom and
   the intended Ethernet/Wi-Fi path. Keep at least 2 GiB free for Jellyfin;
   USB-free boot testing is distinct from unattended crash recovery.

### Read-only checks at the first attended session

In the running Debian USB console:

```bash
findmnt -nro SOURCE,OPTIONS /
lsblk -b -o NAME,SIZE,RO,PARTLABEL,START,MOUNTPOINTS /dev/mmcblk0
sudo blockdev --getsize64 /dev/mmcblk0p33
ls -A /sys/class/block/mmcblk0p33/holders
```

In native Windows PowerShell, after confirming physical menu access and
setting `$ShieldSerial` to the serial shown by `fastboot devices`:

```powershell
fastboot devices
fastboot -s $ShieldSerial getvar product
fastboot -s $ShieldSerial getvar unlocked
fastboot -s $ShieldSerial oem dtbname
fastboot -s $ShieldSerial getvar partition-size:boot
fastboot -s $ShieldSerial getvar partition-size:recovery
fastboot -s $ShieldSerial getvar partition-size:userdata
fastboot -s $ShieldSerial getvar max-download-size
```

Expected capacities are `0x1980000` for both boot and recovery and
`0x2d6e63e00` for userdata. Stop on a mismatch, unclear serial, missing
independent rescue, storage I/O errors, or an in-use UDA. Keep GPT, DTB,
staging, bootloader, firmware, Android system/vendor and all other
partitions outside the migration. Keep the bootloader unlocked.

The capacity check under `build/internal-storage-review/` uses a regular
file with one virtual UDA partition sized from the retained inventory.
The verified dev4 root image was copied and grown offline. It passed
read-only fsck and has about 9.57 GiB available before guest startup,
excluding reserved blocks. The virtual partition is a disposable test
device. It carries none of the Shield's Android partitions or data.

The QEMU ARM64 guest mounted the virtual UDA partition as ext4 and reached
multi-user mode with zero failed units. Jellyfin and the web console both
returned HTTP 200. The guest had 10,239,205,376 bytes free (9.54 GiB) and
the late shutdown hook observed the root remounted read-only before QEMU
powered off. These checks cover the resized Debian filesystem and
userspace on virtio. See Deployed state above for the separate physical
eMMC boot and shutdown evidence.

Host-only candidate files are staged in
`build/internal-storage-review/emmc-candidate/`. The candidate boot wrapper
keeps the existing U-Boot, kernel, initramfs and Android header fields. The
only device-tree change is the root label. The sparse ext4 file matches the
root bytes used in a repeat successful VM trial with its own filesystem
UUID, distinct from the factory USB image. The kernel and initramfs from
the candidate also matched the QEMU test inputs byte for byte.
The deployment kit in `build/internal-storage-review/deployment-kit/`
contains the paired trial and USB rescue boot images, authenticated
stock images, `root-uda.ext4.xz`, a PowerShell verifier and verification
receipts. The compressed stream appends 3,584 zero bytes to the ext4
image to match UDA to the last sector. The live USB rescue has Python's
`lzma` module for streaming XZ, although it has no `xz` executable.
The rescue also has `dd`, `sha256sum`, `blockdev` and `e2fsck`.


## Updates after installation

- **Routine Debian fixes.** Use APT in place from the signed Debian
  repositories. Review proposed changes and check space, then verify SSH,
  Jellyfin and the dashboard after the update. This requires neither USB
  media nor Fastboot. Keep kernel activation under separate review.
  [Debian Handbook](https://www.debian.org/doc/manuals/debian-handbook/sect.regular-upgrades.en.html)
- **Shield platform, dashboard and media runtime.** Install the reviewed
  application and platform packages as a coordinated release once the
  package path is promoted. Check versions, dependencies and service
  health. Take an off-device Jellyfin snapshot before a database migration
  and retain the previous package set and its compatible state.
- **Kernel, DTB or early initramfs changes.** Test a release-paired boot
  payload and modules together. The first implementation requires an
  attended boot payload change, with the previous matching release and
  an independent rescue path retained. APT does not replace the FIT
  embedded in LNX. Keep SOS available for recovery.
- **Full image replacement.** Until a transactional updater is proven,
  boot the rescue environment with UDA unmounted, verify the release and
  restore the matching OS and any state to keep. This is the recovery or
  clean reinstallation route. Do not write a factory filesystem over a
  mounted root. Keep new Jellyfin data, networking and access state backed
  up off-device once the eMMC installation has been configured.
- **Future unattended OS releases.** Prototype two image generations
  and a separate writable state area within UDA, with a stable boot
  selector and signed bundles. Measure space including two releases,
  snapshots and Jellyfin headroom. Require trial boot, health-based
  promotion, failed-boot fallback and power-cut evidence before enabling
  it. RAUC has installed an inactive slot in QEMU. The Shield has no
  verified automatic rollback backend.
  [Appliance lifecycle](APPLIANCE_LIFECYCLE.md) ·
  [RAUC boot integration](https://rauc.readthedocs.io/en/stable/integration.html)

### Internal A/B feasibility

A future early Linux selector could use the UDA ext4 filesystem as a
container for two separately mounted root images and writable state.
The reviewed U-Boot build has `ENV_IS_NOWHERE`, with persistent bootcount,
the MMC command, and ext4 disabled. The early Linux approach would reuse
the eMMC and ext4 support already used to boot Debian.

The 11.358 GiB UDA filesystem image and two 4 GiB root images leave at
most 3.358 GiB before outer filesystem overhead and reserve. Jellyfin's
cache startup threshold alone is 2 GiB free. A production layout needs
real measurements including the two roots, retained database snapshots,
and cache headroom. Keep media on the separate drive.

The first boot prototype can keep the verified kernel fixed and require
both roots to carry its matching modules. New kernels need a verified
paired handoff. The current config includes kexec-file support with kernel
signature enforcement disabled. A kexec design needs verification at the
handoff and physical restart/watchdog evidence. Keep SOS USB rescue
available.
