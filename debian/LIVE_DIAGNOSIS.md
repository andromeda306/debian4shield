# Live a04 findings — 2026-11-08

This supersedes guesses based on the earlier black-screen photographs. Raw
evidence is PRIVATE under `device-info/live-shield-20261108/`; do not commit or
redistribute it. It contains addresses, device identifiers and embedded NVIDIA
DTB data. No credentials, SSH keys, Wi-Fi profiles or media were collected.

## Established on the running Shield

- Linux7.3.3-shield-candidate and its running config exactly match the host build.
  The live FDT differs from the supplied FDT only in18 bootloader/runtime
  properties: serial, command-line tag, memory banks, framebuffer reservations,
  initramfs pointers, and embedded cboot DTB/EMC data. Fan properties match.
- USB SuperSpeed storage enumerated, `sda1` appeared at3.788s and ext4 root
  mounted at3.992s. Live GPT header and array CRCs are valid, pointerLBA2;
  ext4 error counters are zero. Package audit and installed-file verification
  returned no discrepancies. This is not a full USB endurance test.
- Wired r8169 Ethernet linked at1Gbps/full duplex at15.2s. Captured NIC errors
  and PCIe correctable/nonfatal counters were zero. SSH, Ghostty web terminal,
  journal and early-kernel downloads were tested against the actual device.
- systemd took over the Tegra watchdog at6.14s with a60s timeout; PID1 holds
  `/dev/watchdog0`. Missing watchdog sysfs attributes are explained by
  `CONFIG_WATCHDOG_SYSFS` being disabled, not by an inactive watchdog. Do not
  open/close its device to investigate it. Reset/recovery behaviour is untested.
- Actual cpu/gpu/pllx/mem temperatures were approximately40–46.5C during the
  initial idle monitoring interval. Guard active, no protection thresholds
  changed. Fan tachometer reached about2250–2290RPM with increasing interrupts.
  Observed startup ramp0->117->1436->2050->2199->2228RPM over five seconds,
  cooling the CPU from46C to43C. Individual zero samples do not prove a stall.
- On this board PWM is inverted:255 means fan off;190 is the first active
  cooling step. Cooling state changes and fan start/stop were observed naturally,
  without PWM writes, heat generation or stress tests. High-load cooling remains
  untested. CPU WFI and cpu-sleep states have substantial usage counts; schedutil
  and the2014.5MHz cap remain enabled. No CPU/voltage/idle changes were made.
- A separate37-sample, three-minute natural cooling observation (5s spacing)
  recorded CPU41.5–45C, PWM190/255 and tachometer0–2287RPM;8samples had nonzero
  RPM. This confirms cycling without a deliberately generated heat load.
- Ramoops registered its2MiB region. Both current pstore and archived records
  were empty when read. This does not prove there were no prior crashes.

## Concrete faults and corrections

1. USB partition discovery: primary GPT pointed at an all-zero array atLBA2016,
   while correct entries remained atLBA2 and in backups. This explains Linux
   `sda:` without `sda1` despite Windows showing the backup partition. Explicitly
   approved one-sector header repair restored discovery. Actor/timing of the
   metadata alteration is unknown. Inspector now checks actual primary CRCs and
   pointed entries; Windows execution of the newest CRC-reporting version is
   pending. Never rely only on Get-Partition or on a whole-prefix hash mismatch.
2. Network-online: Wi-Fi remained no-carrier/configuring while Ethernet was
   routable, delaying boot by about120s. Installed a drop-in using
   `--any --timeout=30`, retaining both network profiles. Actual service restart
   succeeded with Wi-Fi still disconnected; zero failed units afterward. No
   network-manager restart or reboot. Next-boot duration remains to be measured.
3. Missing early logs: dmesg retained boot from0s while journal started around32s.
   RTC0 initially set time near1970, PID1 advanced to its April build epoch,
   then NTP jumped to November. RTC1 currently reads year2000. The14-day journal
   retention could vacuum early files after that jump; this causal explanation
   is supported by timing but has not been reproduced in a controlled clock-jump
   test. Changed age retention to0, retaining128MiB/16MiB file caps,512MiB
   keep-free and5s sync. No RTC or system-clock writes were made.
4. Added `shield-capture-boot.service`: saves current/previous kernel snapshots
   (2MiB each) after root and modules, with boot IDs, independent of wall-clock
   retention. It is enabled/live-tested and exposes a fixed authenticated web
   download. Cannot record a panic before root mounts. One-second diagnostic
   sync was already stopped by the user; it is not a production default.
5. Future image preparation: canonical GPT first-usableLBA34 while keeping root
   atLBA2048. A regular-file sfdisk experiment verifies that geometry. It avoids
   describing the alignment gap as GPT-reserved space; Windows round-trip and
   new-image boot are still required. This is not a proven explanation of the
   software that relocated the original pointer.
6. Fresh-build module selection now follows the explicit supported profile,
   with separate staging cache. Candidate modules staged and fan module hash
   matched the current image. Baseline rootfs builds require explicit comparison
   opt-in. Native VM scripts now preserve profile selection, avoid a rejected
   symlink output directory, and test the selected SSH access mode. A complete
   new signed-APT bootstrap/container run is still pending.
   Module cache receipts now bind release, config SHA256 and Image.gz SHA256;
   changing a kernel/config without changing its release string is rejected.
   The supported kernel build command selects the candidate builder and can
   configure from scratch instead of requiring an old compiled baseline.
7. Future network profiles prefer wired routes (metric100) over Wi-Fi(metric600),
   for DHCPv4 and IPv6 RA. Not applied to the running interfaces while monitoring.
8. Missing/invalid sensor reporting in the software guard is fixture-tested;
  86C cap/92C reboot behaviour remains unchanged. This source improvement was
   not installed over the healthy live guard.

## Actual Android read-back backups

Read-only backups of DTB(4MiB), LNX(26.7MiB) and current SOS(26.7MiB) were streamed
directly to private host files, without writing internal storage or reading
userdata/key partitions. The LNX prefix matches all11,044,132bytes of the
authenticated stock9.2.4 boot image. DTB contains an exact match for the official
a04 DTB. Current SOS prefix matches all12,732,416bytes of the installed Linux
diagnostic image; **it is not stock recovery**. Hashes and manifests accompany
the backups. These are not a full Android/userdata backup and grant no approval
to flash Android boot, DTB or firmware. Existing stock-recovery-only rollback
approval is unchanged.

## Important unresolved issues

- Wi-Fi firmware loads and scanning works, radio is unblocked, but no association
  test. The current address is the generic NVRAM placeholder. A stable unique
  per-device address must be established before treating Wi-Fi as a reliable
  fallback. Iwd's network randomization derives from SSID and permanent address,
  so it is insufficient when both are shared. Do not bake one user's address
  into reusable images. No radio/address changes were made during monitoring.
- Bluetooth firmware patch is absent, display-related I2C remains deferred,
  and PMC says no i2c-thermtrip node. SoC critical trips are programmed and guard
  readings work; these lines are not evidence of a thermal shutdown. Do not
  remove protection to suppress warnings. GPU remains intentionally disabled.
- Earlier post-systemd HDMI loss is a separate failure from the proven GPT
  root panic. Current network/idle success does not establish its original cause.
- No stress, suspend, Wi-Fi association, power-cut, watchdog-trigger or reboot
  test. Jellyfin is still intentionally masked for this boot; Samba is safely
  unavailable without a registered media filesystem. Persistent crash recovery
  still goes through U-Boot's diagnostic/Fastboot path and is not server-ready.
- Next kernel source enables watchdog sysfs for observability; Kconfig acceptance
  was checked in a separate output directory. No new kernel image was compiled
  or installed during this live inspection. Keep the hardware-tested
  kernel/module pair while validating userland fixes.

## Evidence and reproduction

`sudo python3 debian/collect-live-diagnostics.py` prints a private bounded JSON
snapshot; redirect it to a private host file. It reads logs/sysfs/DTB/config and
fixed diagnostic commands, never watchdog devices, raw MMIO or internal eMMC.
The collector reports missing optional utilities instead of installing them.
It does not directly open internal block devices; lsblk may probe filesystem
metadata. The three separately authorized read-back backups above are outside
the collector's inventory operation.
`debian/inspect-running.sh` provides a shorter readable report.

Kernel logs: `sudo dmesg --color=never`. Persistent snapshots:
`sudo cat /var/lib/shield-bootlogs/current-kernel.log`. The web console now has
**Early kernel log** alongside current/previous journal downloads. Restarting
the web service invalidated a browser session during the initial test; rerun
after readiness passed all real-device PTY/mobile/download/logout checks.

Official settings references: [journald size/age retention](https://manpages.debian.org/trixie/systemd/journald.conf.5.en.html),
[iwd address randomization](https://manpages.debian.org/trixie/iwd/iwd.config.5.en.html).
