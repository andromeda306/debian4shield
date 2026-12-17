> Superseded for further hardware tests: use TERMINAL_BOOT.md and the new
> debian-a04-terminal.img. Earlier exported first-debug images enabled TMP451
> with an unvalidated range setting. Do not boot those old images again.

# Console-first diagnostic after transient Ethernet and black HDMI

The ordinary a04 image has mounted external USB root and started Debian13
systemd on the real Shield. It has not demonstrated stable networking, SSH or
completed login. The user reported a startup IP/transient router lease, followed
by black HDMI/unlit case LED and loss of same-subnet Windows connectivity.
Shutdown/reset, a kernel stall and Ethernet failure remain possible. No captured
panic, shutdown or thermal message establishes the cause yet.

The new **debian-a04-debug.img** is an isolated recovery-slot candidate:

- Same kernel, modules, firmware and USB root. No USB rewrite.
- GPU node disabled and nouveau/tegra_drm module loading blocked. Firmware
  simpledrm console stays enabled; this is a diagnostic isolation, not a proven fix.
- Verbose kernel/systemd status on HDMI, no console blank timeout.
- Root wait extended to 90 seconds for the USB hub/cable swap.
- Thermal trips/fan/guard, panic behavior and watchdog remain enabled.
- Separate output directory; ordinary image remains available unchanged.

Build locally: `bash debian/build-boot.sh diagnostic`. Output:
build/boot-uboot-darcy-debug.img. Diagnostic regression checks and the complete
suite passed (20 tests). No claim of successful hardware execution is made.

## One observed test using the hub

Follow the existing device-selection, hash verification and recovery-only scope
in HARDWARE_SESSION.md. Do not unlock again or write boot/DTB/firmware. The agent
stays Linux-host only; Windows commands are user-run. A new diagnostic image is
not authorized merely by the presence of this bundle; confirm its use before
the device write. Previously approved stock recovery rollback remains available.

1. If still reachable, use an orderly Linux shutdown. If no console/SSH/device
   control is reachable, power removal may be necessary; it can lose logs/dirty
   the mounted filesystem. Do not pull the root USB while the Shield is powered.
2. With power off, prepare the hub with the existing Debian USB. Keep the
   keyboard directly in the Shield port nearest HDMI for known-working cboot
   navigation. Ethernet and PC data cable (farther port) should be connected.
3. Hold keyboard A+B while restoring power; release at Fastboot. Avoid normal
   Android boot between flashing and recovery selection; Android may regenerate
   stock recovery. Verify unlocked Yes and the current diagnostic bundle hashes.
4. After specific recovery-test approval, in the extracted bundle directory:

```powershell
fastboot -s $ShieldSerial flash recovery .\debian-a04-debug.img
```

5. Require Sending/Writing OKAY. Start a phone recording. Select Boot recovery
   kernel directly. Move the keyboard to the prepared hub and connect the hub's
   upstream cable to that same Shield port nearest HDMI, so **both keyboard and
   USB root** reach Linux. Rootwait is now 90 seconds. Linux USB hub/HID support
   is built in; Fastboot hub support is not assumed.
6. Watch continuously for the last message before any blackout/reset. If a login
   appears use shield/shield. Ctrl+Alt+F2 can request a different text console.
   Do not reconnect the keyboard by removing mounted root. Keep thermal protection
   on, do not start stress tests, and observe fan behavior against actual readings.

## At a working console: collect evidence first

```bash
uname -r
findmnt /
cat /proc/cmdline
sudo journalctl --list-boots
sudo journalctl -b -1 --no-pager -n 120
sudo journalctl -k -b --no-pager -n 120
systemctl --failed --no-pager
ip -brief link
ip -brief address
ip route
sudo ethtool eth0
```

Previous-boot journal may be unavailable if it was not flushed before failure;
that absence does not prove root never mounted. Look for explicit thermal,
watchdog, panic, shutdown/power-off, USB/I/O or PCIe/r8169 errors before choosing
a fix. Resolved/timesyncd starting alone does not prove link/DNS/NTP success.

For a persistent private copy on the existing root filesystem:

```bash
mkdir -p -m 700 "$HOME/shield-debug"
sudo journalctl -b -1 --no-pager > "$HOME/shield-debug/previous-boot.txt"
sudo journalctl -b --no-pager > "$HOME/shield-debug/current-boot.txt"
```

If networking responds, check ssh/Jellyfin services and log in remotely before
running optional GPU experiments. This image deliberately does not exercise GPU
rendering. If it also loses console/network, preserve the recording and USB;
read journals from a read-only host copy before another rewrite/repair.

## Existing GPT warning

Backup GPT at LBA8421375 matches the 4 GiB+16 MiB image's original end. The
31 GB physical USB ends at LBA60620799, hence the warning. Root mounted afterward;
this did not prevent the observed boot. Repair/grow later after backup and exact
external-drive selection. Never repair the Shield's internal partition table.
