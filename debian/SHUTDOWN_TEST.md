# Attended Shield power-off experiment

Readiness verified 2026-11-13: live candidate, active/enabled shutdown-capture,
manual capture PASS (25,694 bytes, root:root0600, no temporary residue), unit
verification PASS. Both installed scripts and poweroff modules.dep match host
staging hashes. All release SHA256SUMS PASS. Poweroff payload structure and
mock callback PASS; earlier QEMU result does not exercise the Shield PMIC.
Physical shutdown remains unverified. No shutdown/reboot/flash was executed.

Use native Windows PowerShell. These are prepared commands, not authorization
to execute a flash. First obtain explicit approval for the experimental recovery
flash. Keep the USB unchanged; no USB rewrite or Android boot-slot change.

```powershell
$Bundle = 'C:\Users\<you>\Downloads\shield-prepared-20261113T134822Z'
powershell -NoProfile -ExecutionPolicy Bypass -File "$Bundle\Verify-Session.ps1" -Directory "$Bundle"
$ShieldSerial = '<serial from fastboot devices>'
# Once physically in fastboot, confirm the intended unlocked device:
fastboot -s $ShieldSerial getvar product
fastboot -s $ShieldSerial getvar unlocked
# Only after approval for this specific experiment:
fastboot -s $ShieldSerial flash recovery "$Bundle\boot-poweroff-test.img"
```

Select Boot recovery kernel, with the existing root USB connected. After login:

```sh
uname -r
sudo journalctl -b -k --no-pager | grep -F 'experimental Darcy PMIC poweroff handler registered'
systemctl is-active shield-shutdown-capture.service
systemctl --failed --no-pager
```

Require 7.3.3-shield-poweroff and registration message; otherwise stop before
shutdown. Arrange an attended visible console capture. Only when ready for the
approved physical test run `sudo systemctl poweroff`. Record elapsed time and
final messages, especially late shutdown marker, Power down and Darcy PMIC
messages. SSH loss/HDMI darkness alone is not proof of electrical power-off or
successful unmount. Do not use raw PMIC writes. No automatic repeated tests.

Linux rollback in native Windows fastboot, under approval:

```powershell
fastboot -s $ShieldSerial flash recovery "$Bundle\boot-working-headless.img"
```

This restores the Linux recovery entry, not Android recovery. Keep Android's
boot/DTB/firmware/userdata untouched. Never relock with a custom recovery.
After next boot preserve /var/lib/shield-shutdown/latest.log and previous journal
before another shutdown overwrites the latest capture. Cold power loss can erase
ramoops, so retain console evidence externally where possible.

## First hardware result

2026-11-13: user reports successful physical power-off with verified poweroff
kernel. One attended pass; supplied console ends during root read-only remount.
Final remount/PMIC lines absent. Next-boot journal/filesystem checks and repeated
cycles remain pending. See AGENT/TESTS.md for evidence limits.
