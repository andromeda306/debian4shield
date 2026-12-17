# Attended GM20B test — preparation, not flash authorization

The current server works with its GPU disabled. This experiment changes only
the GPU node status and kernel command line in a separate recovery payload.
The kernel, U-Boot, initramfs and USB root remain the same. It temporarily masks
Jellyfin, keeps tegra_drm/lm90 blocked, and requires manual Nouveau activation.
Rendering success would not establish hardware video decoding or encoding.

## Before the hardware session

Verify this folder with Verify-Session.ps1. Keep boot-working-headless.img and
the authenticated stock-9.2.4-recovery.img accessible in native Windows Fastboot.
The verifier checks the gpu-tools.tar.gz archive; the stage script separately
checks every extracted dependency. Do not rewrite the USB disk for this test.

While the normal headless server is running, copy gpu-tools.tar.gz to its home
directory, extract into a new directory, and run `python3 stage-gpu-tools.py`.
It checks files and the live board/disabled-GPU state without writing. Review
its output, then use `sudo python3 stage-gpu-tools.py --install` to stage the
private Mesa prefix, GM20B firmware and explicit manual-load guard. There is no
ldconfig, driver load, service restart, initramfs update or boot modification.
The installer refuses existing files with different contents.

The recovery flash is a separate action requiring specific user approval.
No Fastboot command here is implicit authorization. Never flash DTB, Android
boot, firmware tables or userdata. Do not use fastboot boot or relock.

## After a separately approved GPU-test recovery boot

Keep a person at the device and a Windows Fastboot recovery path available.
SSH loss, a userspace timeout or an extinguished LED does not prove shutdown.
The previous hardware poweroff stalled; manual power removal was required.
A GPU bus hang may defeat timeout and end at Fastboot after watchdog reset.

1. Confirm SSH, root mount, thermal guard, temperatures, GPU node status and
   boot command line. Jellyfin should be masked for this boot. Confirm
   `/etc/modprobe.d/90-shield-gpu-manual.conf` contains both `blacklist nouveau`
   and `install nouveau /bin/false`; verify Nouveau remains unloaded.
2. Save `sudo journalctl -b -k --no-pager` to the host before activation.
   Start host-side collection of temperatures and kernel journal over SSH.
3. Only during the approved attended session, load once with
   `sudo /usr/sbin/modprobe --ignore-install nouveau`. Save all resulting kernel
   logs. Stop if firmware, IOMMU, timeout, GPU fault or thermal errors appear.
4. Check `/dev/dri/renderD*` and its sysfs driver; select the Nouveau render node
   explicitly. Do not assume renderD128 if multiple devices exist. Run as root
   with per-command `LD_LIBRARY_PATH=/opt/shield-gpu-test/lib` and
   `GBM_BACKENDS_PATH=/opt/shield-gpu-test/lib/gbm`, never global linker
   configuration. The GBM path is required because the compiled-in default
   points at the host build prefix. First run `timeout 20` with gpu-headless-check and
   the selected render node. It must report GM20B/NV12B and correct readbacks.
5. If clean, run gpu-video-filter with the same node and arguments
   `64 36 32 18 8`, then gradually test `1920 1080 1920 1080 120` and
   `3840 2160 1920 1080 120`. Bound each run, collect stdout/stderr and journal,
   monitor temperature, and stop at 75 C or any fault. Never silently accept
   software rendering. No clock, voltage or powergate writes are part of this.
6. Test actual compressed input only after synthetic correctness passes. Decode
   to NV12 using CPU FFmpeg into a pipe to `gpu-video-filter ... --stdin-nv12`;
   cap frame count and both processes. No large raw files on the USB root.
   Capture producer/consumer failures and total pipeline wall time separately.

Do not unload the active GPU driver as a recovery experiment. An attended return
to the known working headless recovery payload is the fallback. Restoring that
payload disables the GPU again and removes the temporary Jellyfin boot mask.
Static tools and the manual-load guard can remain without affecting Jellyfin.
Stock recovery is Android rollback material, not the Linux headless fallback.

## Evidence boundaries

Software/QEMU shader tests validate the harness only. Constant-color known
answers validate BT.709 conversion and repeated transfers, not spatial resize
accuracy or real-video output quality. Nearest scaling differs from FFmpeg's
default bicubic scaling. The real-input test currently consumes frames and
checks GL errors; it does not compare each real frame to a CPU reference.
See GPU_BENCHMARKS.md before drawing performance conclusions.
