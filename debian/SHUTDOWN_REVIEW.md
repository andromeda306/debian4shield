# Premature shutdown review and corrected terminal baseline

2026-11-06. The Shield has mounted USB root and started systemd. It has not
demonstrated sustained operation or a working local login. Driver/PHY discovery
and transient network observations are progress, not a completed server boot.

**Retire the previous a04 and first debug bundles for further testing.** They
enabled an external sensor without validating its hardware alarm state. Do not
interpret the earlier "monitoring only" description as register-read-only.
Authenticated stock recovery/boot files in those bundles remain valid.

## 1. External TMP451 initialization — actual unsafe assumption corrected

Our a04 addition enabled ti,extended-range-enable. In the pinned lm90.c,
lm90_init_client reads configuration, sets range bit 0x04 when requested, starts
conversions and changes conversion rate. It does not simultaneously translate
all existing alarm-limit registers. Thus probe is not passive monitoring.

TI documents a 64-degree offset in extended encoding. If the chip still has
standard-mode reset limits, changing only the range can reinterpret a local
THERM limit of 85 C as 21 C, or the remote limit of 108 C as 44 C. These are
conditional examples, **not measured values from this Shield**. We have neither
the actual pre-probe registers nor proof that THERM wiring caused power-off.
This is nevertheless an unsafe configuration assumption introduced by this port.

Corrected policy: remove the forced-range property and leave the optional chip
disabled/unprobed until its state, limits and board wiring are read/validated.
The terminal diagnostic also blacklists lm90 against accidental probing.
Its hardware configuration/alarms are left alone; no register writes disable it.
The independent SoC temperature sensors, critical shutdown/throttle, fan and
userspace thermal guard remain. Cold power removal is needed before comparing
boots because previous sensor state might survive a warm reset.

Sources: drivers/hwmon/lm90.c:lm90_init_client in the pinned kernel;
[TI TMP451 datasheet](https://www.ti.com/lit/ds/symlink/tmp451.pdf), sections on
temperature encoding, configuration and local/remote THERM limits.

## 2. GPIO power key and logind — additional missed shutdown path

Mainline tegra210-p2894.dtsi enables /gpio-keys/key-power on active-low GPIO X7
and reports KEY_POWER. Debian logind defaults to HandlePowerKey=poweroff.
The authenticated stock Darcy tree marks GPIO keys disable-on-recovery-kernel;
mainline does not implement that NVIDIA-specific policy automatically.

A spurious power-key event could therefore request an orderly shutdown during
systemd startup. **No captured input event or logind shutdown message proves
that this occurred.** The terminal diagnostic disables only the inherited GPIO
key node to isolate it. USB keyboard/HID, logind login handling, thermal protection
and watchdog remain. Later inspect logs/input events before deciding permanent
power-key policy; do not call this a confirmed fix.

## 3. Watchdog — coherent configuration, live ownership unverified

U-Boot arms WDT0/timer5 for 150 seconds. The built-in Tegra watchdog driver uses
the same pair; systemd requests 60 seconds once it opens the watchdog. Arithmetic
and selected registers match. But driver probe does not explicitly advertise
the inherited running state via WDOG_HW_RUNNING, so CONFIG_WATCHDOG_HANDLE_BOOT_ENABLED
alone is not proof the core feeds the bootloader's timer during handoff.

If PID1 does not take ownership, the inherited countdown can still expire. A
consistent loss near 150 seconds or 60 seconds after takeover would be relevant.
No actual timing/reset reason was captured. Retain watchdog protection and
collect its owner/status and previous boot logs; do not disable it to hide a hang.

## 4. Fan and SoC thermals — runtime validation still essential

- pwm-fan, LM90 and Tegra soctherm modules exist in the matching USB root.
- pwm-fan reads the highest supplied cooling state as its initial PWM, so the
  descending inverted table ending in 1 is internally consistent with the
  project's measured fan polarity; the driver does not simply initialize 255.
- It is still modular: actual probe/supply/IRQ success and fan behavior have not
  been demonstrated on this a04 unit. Root/module presence is not hardware proof.
- The hot-trip bug fix is present and programs hot_trip->temperature, rather
  than waiting until critical shutdown. Missing-thermtrips fallback messages
  describe configured critical thresholds, not measured overheating.
- The guard caps at 86 C and requests reboot at 92 C; actual readings/events
  remain unknown. Driver errors or a real thermal excursion need logs.

## 5. Other leads and what the evidence rules out

| Lead | Current finding / next evidence |
|---|---|
| CPU DFLL/voltage or cpuidle | Uses upstream's stock-frequency cap and common board settings; actual a04 stability is untested. Avoid tuning until logs/terminal exist. |
| USB/hub/power or filesystem I/O | Root mounted RW through USB3. Later resets/I/O errors still possible; preserve journals and check kernel messages. |
| Ethernet/PCIe fault only | PHY attaches, but capture lacks carrier/IP. Windows same-subnet failure is real; it does not prove whole-system power-off. |
| Graphics | First diagnostic blocked nouveau/tegra_drm yet still went black. Normal modesetting is not the sole established explanation. Simpledrm/color/clock issues remain possible. |
| Case LED | PWM clock shares the lightbar; its state is not a reliable uptime indication. |
| Jellyfin/service load | Not a reason to skip system-level diagnosis. Masked for the terminal test to focus on base boot. |
| GPT warning | Backup header is at the original image end on a larger disk. Root mounted afterward; not an explanation for the observed later loss. |
| Wrong RAM total | Exact banks sum to 3036 MiB, consistent with 3 GiB minus carveouts. No 6 GiB memory bug was demonstrated. |
| General scheduled shutdown | No custom scheduled shutdown found. Explicit relevant paths are guard/SoC thermals, watchdog and input/logind power handling. |

## Evidence-driven next test

Use the terminal image, root + keyboard on the hub, Ctrl+Alt+F9 for an early
physical root shell. Keep systemd, udev, SoC protection and fan startup. Journals
flush to the existing USB and sync every second via a runtime-only service.
Do not switch to init=/bin/bash: that would bypass the modular fan/thermal service
startup and watchdog ownership we are trying to preserve.

The shell/logging/Jellyfin-mask behavior is tested in an ARM64 VM using the
actual kernel/rootfs. This does not validate sensor registers, GPIO levels,
HDMI, USB keyboard or power on the Shield. Only the next controlled hardware
test can establish whether these corrections yield a stable terminal.
