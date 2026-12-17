# Terminal-first diagnostic: local access and persistent logs

Use **debian-a04-terminal.img**, not either earlier a04/debug image. The prior
external sensor initialization contained an unsafe assumption; see
SHUTDOWN_REVIEW.md. No USB filesystem rewrite is needed.

## What this boot changes

- Leaves the optional TMP451 unprobed; removes forced range configuration and
  blacklists lm90. No commands reprogram or disable the chip's hardware alarms.
- Isolates inherited GPIO KEY_POWER input for this diagnostic.
- Retains SoC critical/throttle protection, fan driver/guard and watchdog.
- Keeps the firmware/simpledrm console; GPU/nouveau/tegra-drm remain disabled.
- Starts a physical **root debug shell on tty9**, reached with Ctrl+Alt+F9.
  This shell needs no password. SSH root-login policy is unchanged. This is a
  temporary diagnostic facility, not a production configuration.
- Pauses Jellyfin for this boot through a runtime mask; network/SSH can start.
- Flushes journald to /var/log/journal on the existing USB and requests sync
  every second. This reduces lost-log windows; a hard cutoff can still lose
  the final messages, and failures before journald/root mount are not captured.
- Kernel and modules are unchanged. Uses rootwait90 for the hub swap.

The logging service comes from a systemd runtime credential in the boot command
line. It does not need installation into the USB image. The full command line
including the U-Boot tag fits the kernel's 2048-byte limit. This behavior was
tested against the rootfs's actual systemd 257.13 in an ARM64 VM.

## Before the next hardware boot

Verify the new bundle in Windows with Verify-Session.ps1 -Directory . and obtain
approval for the distinct terminal image's recovery-only write. Do not unlock
again, write Android boot/DTB/firmware, or sideload the full OTA. Existing exact
stock recovery rollback remains available.

For a cold reset, orderly poweroff is preferred if a console/SSH responds.
Otherwise stop the failed attempt before moving the USB. Disconnect the Shield
DC supply, PC USB and hub from the Shield so no USB power path remains; wait
20 seconds. This permits sensor power-on reset but does not itself prove its
register state. Removing power from a mounted root risks unflushed data; preserve
the existing drive and do not repair/reimage it blindly.

Connect the keyboard directly to the near-HDMI port, hold A+B while restoring
power, then release at Fastboot. Keep root USB ready on the hub. Confirm unlocked
Yes, then after approval and verified filenames:

```powershell
fastboot -s $ShieldSerial flash recovery .\debian-a04-terminal.img
```

Require Sending/Writing OKAY. Select Boot recovery kernel directly. Move keyboard
to the prepared hub and connect hub + root USB + keyboard to the port nearest
HDMI during the 90-second wait. Keep Ethernet and PC cable on their usual ports.
Do not boot Android between flashing and selecting recovery.

## Obtain the terminal first

After kernel/systemd startup, press **Ctrl+Alt+F9**, then Enter. Expect a root
shell from debug-shell.service, even if the ordinary login never appears. If
the keyboard requires Fn for function keys, use its actual F9 key combination.
Do not disconnect mounted root to reconnect the keyboard. If the screen still
goes black or the unit loses power, stop and preserve logs/ending; do not repeat
blind boots. Photos are a fallback, not the intended primary evidence.

## At the root shell: preserve logs before changing anything

```bash
uname -r
cat /proc/cmdline
findmnt /
systemctl is-active debug-shell shield-log-sync darcy-thermal-guard
journalctl --list-boots
umask 077
mkdir -p /var/log/shield-debug
journalctl -b -1 --no-pager > /var/log/shield-debug/previous-boot.txt
journalctl -b --no-pager > /var/log/shield-debug/current-boot.txt
dmesg > /var/log/shield-debug/current-kernel.txt
journalctl --sync
sync
```

If no previous journal survived, report that fact rather than inferring no prior
boot. Kernel/user logs are also retained in normal binary journal format under
/var/log/journal; they can be read from a read-only host copy if the Shield
becomes unreachable. Do not run filesystem repair on the only copy first.

Then collect current facts:

```bash
systemctl --failed --no-pager
journalctl -b -u systemd-logind -u darcy-thermal-guard --no-pager
ip -brief address
ip route
ethtool eth0
for z in /sys/class/thermal/thermal_zone*; do
    printf '%s ' "$(cat "$z/type")"
    cat "$z/temp"
done
```

No stress tests, clock changes, I2C writes, raw MMIO or protection bypass. Check
actual fan behavior against readings. The next decision should follow the logs:
orderly poweroff/input event, thermal critical event, watchdog reset, PCIe/USB
errors, or stable running system with a display/network problem.

## Approved failure rollback

If the test fails, return to the independently accessible native Windows
Fastboot path and restore **only** the authenticated matching stock recovery
under the existing rollback approval:

```powershell
fastboot -s $ShieldSerial flash recovery .\stock-9.2.4-recovery.img
```

Require transfer/write OKAY, then Continue to stock Android. No boot, DTB or
low-level firmware write is involved. Never relock with custom images present.
