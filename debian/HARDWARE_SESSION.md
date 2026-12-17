# First Shield hardware session — review before approval

This is a manual procedure for native Windows PowerShell. It is **not executed
by preparation**. No unlock or flash has been approved for this session yet.
The user originally required explicit approval for each destructive operation.

## What is ready and what is still experimental

Authenticated matching 9.2.4 stock boot/recovery material is preserved. The OTA
whole-file signature verifies using the Shield's installed trusted key. The a04
candidate is compiled, with matching U-Boot identity, stock-matched boot header,
TMP451 monitoring and retained SoC fan/throttle/thermal guard. Local tests pass.
Physical cboot, a04 sensor/fan, Ethernet, USB and recovery behavior remain untested.
Fastboot communication and partition sizes were confirmed, but **write access
on this unit has not been demonstrated**. After an approved unlock, recovery
writing is expected from upstream's same-model experience, not guaranteed. A
rejected write must stop the experiment. No harmless Fastboot dry-run proves
write capability. Within Linux-only scope the agent never performs these writes;
the user runs any approved device command in native Windows PowerShell.

The USB already written by the user remains valid: root filesystem, kernel and
modules did not change. Only the boot payload/DTB/header changed. Successful
USB writer read-back validation still needs confirmation. Keep the USB aside
for the diagnostic probe; attach it only for the later Linux system test.

## Prepare the PC and Android before approving unlock

1. Copy/extract the complete hardware-session ZIP onto the Windows PC, **not
   onto the USB being tested**. Preserve another independent copy of the stock
   images where practical. The workspace backups are not independent storage.
2. From that directory, verify all files with `Verify-Session.ps1 -Directory .`. It only
   reads local files. Alternatively compare Get-FileHash output with manifest.json.
3. Back up/export Android accounts, app settings and personal files while stock
   Android works. Unlocking factory-resets those data. Authentication keys,
   DRM/account state and application-private data are not backed up by this
   project. Original Android partitions were not readable through ordinary ADB.
4. Keep a wired USB keyboard at the Shield's port nearest HDMI, and the known
   PC data cable at the farthest port. Keep HDMI connected and record the screen.
5. In PowerShell select the actual authorized device serial from `adb devices -l`:

```powershell
$ShieldSerial = 'YOUR_ACTUAL_SERIAL'
adb -s $ShieldSerial shell getprop ro.product.device
adb -s $ShieldSerial shell getprop ro.build.fingerprint
fastboot --version
```

Expected product darcy and installed fingerprint ending
13961458_4387.0822:user/release-keys. Do not proceed on a different device/build.
All following commands use that explicitly selected serial; no first-device
autoselection. Check `$LASTEXITCODE` after each native command. Stop on any
unexpected error; never blindly continue through failed writes.

## Stage A — unlock only, after explicit approval

**This factory-resets Android user data. It is not authorized by writing the USB.**
When the user explicitly approves the reset/unlock, enter the bootloader:

```powershell
adb -s $ShieldSerial reboot bootloader
fastboot devices
fastboot -s $ShieldSerial getvar product
fastboot -s $ShieldSerial getvar unlocked
fastboot -s $ShieldSerial oem dtbname
```

Expected t210ref, locked No, board tegra210-darcy-p2894-0050-a04-00.dtb.
Reconfirm recovery capacity 0x1980000 and download limit 0x02000000:

```powershell
fastboot -s $ShieldSerial getvar partition-size:recovery
fastboot -s $ShieldSerial getvar max-download-size
```

Only after explicit unlock approval:

```powershell
fastboot -s $ShieldSerial oem unlock
```

Confirm on the TV using the wired keyboard: NVIDIA documents X/Y to navigate
and A to select. Arrow/Enter operation in the ordinary menu does not guarantee
those keys work at the unlock confirmation. Let Android finish its reset/setup,
re-enable USB debugging and reauthorize the PC. Then return to the bootloader
and verify `getvar unlocked` reports Yes. An error message is not evidence of a
successful unlock; verify actual state. Do not flash during an incomplete reset.

## Stage B — diagnostic recovery-slot write, separately approved

Verify the bundle first and confirm the selected device is unlocked. For the
first experiment use only the U-Boot probe, not Linux:

```powershell
fastboot -s $ShieldSerial flash recovery .\probe-a04.img
```

Require both transfer and write success. Do not use fastboot boot. On the TV
select **Boot recovery kernel** directly. A normal Android boot may regenerate
stock recovery over the probe, requiring a later separately approved rewrite.

Capture U-Boot's screen: reported cboot board filename must be a04, plausible
3 GiB memory/carveouts, framebuffer information, and probe ramdisk CRC must be
**6b05be7e**. No Linux is expected; "Nothing to boot" is normal for the random
probe ramdisk. Do not type arbitrary U-Boot commands. Stop on wrong identity,
corrupted ramdisk, unexpected memory layout, hang or missing diagnostic output.

If Fastboot no longer responds, disconnect the PC USB cable and power, then
cold-start stock Android normally, as already exercised on this unit. Reconnect
and reauthorize ADB if necessary, then use `adb -s $ShieldSerial reboot bootloader`
to return to Fastboot. If neither normal Android nor Fastboot is accessible,
stop: a separate model-specific recovery investigation is needed. Do not assume
an untested physical key sequence, alternate low-level mode or partition write
will rescue it. Normal Continue should still select the untouched Android boot.

## Rollback — exact recovery image, approved as part of a test session

Keep this command available **before** any diagnostic recovery write. If a
recovery write/test fails but Fastboot remains accessible, stop testing and
restore only the matching stock recovery after approval:

```powershell
fastboot -s $ShieldSerial flash recovery .\stock-9.2.4-recovery.img
```

Require successful transfer/write. Select **Continue** to boot stock Android.
Confirm its original fingerprint, normal settings and authorized ADB when set up.
Optionally exercise the stock recovery UI later, without wipe/update actions,
only as a separate agreed validation step. Do not claim restoration succeeded
from a host checksum alone. No general ability to recover every failure is
promised; physical Fastboot access is essential.

The included stock boot image is an extra safeguard; **do not flash boot** in
this first session. Its stock contents remain untouched by the test. Never
flash DTB, staging/blob, BCT, TOS, EKS, firmware or partition tables. Never
overwrite internal userdata or relock with custom images.

## Stage C — Linux recovery-slot test, after probe review and separate approval

Only after inspecting the actual probe evidence, attach the prepared USB at
the host port nearest HDMI (use a suitable hub for the keyboard if needed).
With verified Fastboot/board/state and explicit approval:

```powershell
fastboot -s $ShieldSerial flash recovery .\debian-a04.img
```

Select **Boot recovery kernel** directly; keep HDMI recording and wired
Ethernet connected. Do not boot Android in between. Expect external root lookup
by PARTLABEL=darcy-root. If root does not appear, rootwait is 30 seconds; a panic
may reboot, display saved logs for about 60 seconds, then stop in Fastboot.
Avoid repeated blind power cycles. Restore stock recovery if the test fails.

Use shield/shield for console/SSH; root SSH is disabled. Immediately confirm
external root, free space, network, firmware logs, actual fan operation and all
temperature sensors. The TMP451 should appear through lm90/hwmon; SoC CPU/GPU/
memory sensors remain the main protection. Stop load tests on missing fan,
unreasonable readings or rapid heat rise. Check hardware watchdog takeover.

Only then check Jellyfin HTTP, Wi-Fi/MAC, USB speed, repeated boots and isolated
GPU inventory. Do not install permanently to boot, enable overclocks, hardware
transcoding or unattended operation during this session. See LIVE_DEBUG.md and
DEPLOYMENT.md for further acceptance.

## Explicit approval boundaries

Suggested first approval: unlock/reset and then the diagnostic recovery write,
with exact stock recovery rollback allowed on test failure. These are separate
destructive actions and must both be clearly approved. Linux payload flashing
waits for probe evidence. No low-level firmware writes are included in approval.
