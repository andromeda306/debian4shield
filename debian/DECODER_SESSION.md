# Separate NVDEC/VIC experiment — not hardware verified

This kit changes the kernel release to7.3.3-shield-decoder. It includes matching
modules, private VA-API libraries, NVDEC/VIC firmware, and a tiny MPEG2 fixture
with CPU NV12 frame hashes. It does not enable a desktop, 3D GPU, NVENC or NVJPG
client. The NVJPG power domain remains available as the decoder's required parent.
Both coupled PMC/domain fixes are included. The shutdown candidate is separate.

## Before requesting a recovery flash

Verify top-level files using Verify-Session.ps1. Extract decoder-addon.tar.gz
as the normal user into a fresh private directory on the existing USB root.
Run `python3 install-decoder-tools.py` for a check-only pass. After review, use
`sudo python3 install-decoder-tools.py --install` to stage inert dependencies.
The script preserves old modules, refuses conflicting files, keeps2GiB free,
and installs a manual tegra_drm guard first. No driver load, boot modification,
service restart or physical-disk write is performed.

Do not flash before this staging succeeds. Neither file verification nor the
previous GPU-test approval authorizes a new decoder kernel. Obtain approval for
boot-decoder-test.img specifically. Native Windows Fastboot is user-operated;
only recovery may be written. Never flash the Android DTB/boot/firmware tables,
erase userdata, relock or use fastboot boot. No raw USB rewrite is required.

## Attended hardware gates

1. Boot the separately approved image using the existing USB. Confirm the new
   release, root mount, Ethernet/SSH, thermal guard and kernel log before work.
   Jellyfin is intentionally boot-masked; Nouveau is kernel-blocked and GPU DT
   disabled. tegra_drm must initially remain unloaded, with its install guard.
   Both display controllers are disabled to avoid taking over the display.
2. Stream kernel logs and thermals to the host. Then, only during the approved
   attended session, load `sudo /usr/sbin/modprobe --ignore-install tegra_drm`.
   Check for firmware errors, IOMMU faults, domain errors, timeouts or resets.
   A userspace timeout cannot guarantee recovery from a hardware bus hang.
3. Identify the tegra render node using sysfs and DRM driver identity. Do not
   assume a node number. Use only per-command variables:
   `LD_LIBRARY_PATH=/opt/shield-decoder-test/lib:/usr/lib/jellyfin-ffmpeg/lib`,
   `LIBVA_DRIVERS_PATH=/opt/shield-decoder-test`, `LIBVA_DRIVER_NAME=tegra`.
   No global linker or Jellyfin hardware-acceleration setting changes.
4. First decode only the eight-frame MPEG2 fixture. Force VA-API frames and
   use `hwdownload,format=nv12` into framemd5. An explicit VA-API device and
   hardware-frame download must fail if hardware decoding is unavailable;
   a profile list or silent software fallback is insufficient.
5. Compare all eight frame sizes/hashes to the CPU reference. Capture the exact
   FFmpeg command, exit code, renderer/driver path and post-test kernel log.
   Stop on any mismatch/fault, temperatures75C or timeout. Keep files bounded
   under tmpfs. H.264 is a later gate and explicitly experimental in this driver;
   do not proceed directly to 4K, HEVC, concurrent jobs or unattended workloads.

## Fallback and acceptance limits

Do not unload active GPU/video drivers as a recovery experiment. Keep native
Windows Fastboot available and use boot-working-headless.img for Linux fallback
after an attended shutdown/bootloader transition. Old modules remain intact, and
that image disables GPU/video drivers and removes the Jellyfin boot mask.
Stock9.2.4 recovery is Android restoration material, not the Linux fallback.

Hardware poweroff is unresolved; the decoder fixes do not fix it. Do not infer
clean disk shutdown from the last Power down message alone. Preserve shutdown
evidence before any power removal. A panic/reset may stop in Fastboot.

The kernel has passed generic ARM64 VM userspace/HTTP/poweroff checks. The driver
has passed compilation, limited ABI and mocked lifecycle checks. None emulates
Tegra engines or proves hardware decoding. No NVENC, HDR, codec-transcoding,
zero-copy pipeline or Jellyfin integration claim is made by this kit.

## Current deployment preparation — 2026-11-13

The fresh server USB already contains the matching decoder modules, firmware,
private libraries and reference fixture. Do not reinstall the addon or rewrite
USB merely to switch kernels. The newest decoder payload starts root read-only
so systemd can check ext4. This payload's boot behavior is not yet Shield-tested.
The server kernel was inspected live: DRM_TEGRA_STAGING is disabled, no decoder
render node exists; do not try to force tegra_drm into that boot.

`decoder-smoke.py --mode cpu` passed natively on Shield, eight decoded frames
matching the stored CPU hashes. The native library-loader rejection and selected
IOCTL/structure ABI checks also pass without engine access. None proves decode.

After the attended kernel/driver/render-node gates above, use:

```sh
python3 decoder-smoke.py --mode vaapi --device /dev/dri/renderDXXX
```

Replace the node with the verified tegra render node. This explicitly requests
VAAPI frames and hardware download, compares all eight frame sizes/hashes,
limits execution to20seconds and rejects temperatures>=75C. No software fallback
is accepted. The CPU smoke elapsed time includes startup and is not decoder
throughput. Do not enable Jellyfin transcoding from a successful profile list.

Shutdown-cycle testing is paused at user request. The decoder kernel still lacks
the separate PMIC patch: preserve the remediated boot-server.img as the preferred
server rollback. A recovery flash/kernel switch needs explicit approval and
user-operated Windows Fastboot. Do not automatically reboot, load drivers or
assume the new decoder profile inherits the server's physical poweroff result.
