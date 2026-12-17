# HEVC-enabled Debian server candidate

This is an opt-in candidate for the existing external USB installation.
It preserves Android and uses only the separately approved recovery-slot boot
mechanism. It does not change cboot/default Android boot selection or prove
unattended re-entry into Debian after reset. Packaging does not authorize a physical USB write or flash.

- `usb-disk-hevc-server.img` is the whole external USB disk image, for a disk
  imaging tool. Never pass it to Fastboot or install it into internal userdata.
- `boot-hevc-server.img` is the separate recovery-slot boot payload. It uses the
  reviewed VIC kernel/modules and PMIC tree, with Jellyfin's diagnostic mask
  and Tegra DRM modprobe blacklist removed. Nouveau/display remain isolated.
- `stock-9.2.4-recovery.img` is authenticated matching recovery-only rollback.
  Read STOCK_RECOVERY.md; never use flash-all, older recovery, fastboot boot,
  internal Android/DTB/bootloader/partition writes, or relock with custom images.

Preserve logs and back up the current USB root before replacing it. Verify the
bundle using native Windows PowerShell (no device writes):

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "$Bundle\Verify-Session.ps1" -Directory "$Bundle"
```

A fresh image generates new SSH host keys and machine identity. Verify the new
fingerprint through the console; never accept an unexpected key blindly. Initial
OS console/SSH access remains the documented bring-up password. Jellyfin is a
fresh instance: create its account in the browser. The live test account/database,
API tokens, SSH login keys and private backups are deliberately absent.

Expected kernel: `7.3.3-shield-vic-test`. Web console: port8080; Jellyfin:8096.
Jellyfin uses `/opt/shield-hevc/bin/ffmpeg`, HWA type None, CPUx264 ultrafast/
4threads, with HDR disabled. Supported Main8 exact4K->1080p jobs use NVDEC/VIC;
Main10 decoding preserves precision but scaling stays CPU. Direct Play and
unsupported jobs retain installed FFmpeg. Driver admission failures before
output use CPU fallback; midstream faults fail rather than restart a stream.

After attended deployment collect:

```sh
uname -r
systemctl --failed --no-pager
systemctl is-active jellyfin darcy-thermal-guard shield-storage-guard.timer
findmnt /
ls /dev/dri
sudo journalctl -b -u systemd-modules-load -u jellyfin --no-pager
```

Software rollback on the SAME working kernel needs no flash: restore
`JELLYFIN_FFMPEG_OPT="--ffmpeg=/usr/lib/jellyfin-ffmpeg/ffmpeg"` in
`/etc/default/jellyfin`, then restart Jellyfin deliberately. Changing to a
CPU-only boot profile additionally requires reviewing/removing the selected
`/etc/modules-load.d/shield-hevc.conf`; do not blindly pair unrelated old boot
images and the new rootfs. Preserve the previous complete working bundle/USB
backup for whole-profile rollback. No kernel rollback was exercised by packaging.

Acceptance: full unlooped120-second Main8 and SDR Main10 clips,2878 hardware
frames each. Main8 NVDEC/VIC/CPUx264 to null28.948fps; Main10 decode/full4K
readback9.349fps, below real time. Main10 four-reference correction respects
the128MiB five-surface pool. Sampled first/mid/end frames equal CPU output.
Live HLS with AAC/external text subtitles, seeking and mixed LAN load passed.
Native AAC handles the observed stereo bitrate-only FDK request; other audio
profiles keep fallback. Human Android TV playback and longer soak remain open.
Main10 GPU scaling is next high-priority research, not part of this package.
Main10 SDR is not HDR; no tonemapping/NVENC claim. See HEVC_RUNTIME.md and
VALIDATION_RUNBOOK.md for current scopes and attended acceptance.

Host checks and a disposable ARM64 VM pass do not establish Shield boot,
unattended startup, GPU operation, clean poweroff or USB durability for this new
bundle. Those require the next attended deployment. Never run automatic reboot
or power-loss tests. Logs/transcodes are bounded; production libraries and
longer transcodes need a registered external media SSD and revised storage plan.
