# NVIDIA research downloads

2026-11-06: User offered manual NVIDIA Developer downloads. All commands remain
within the Linux host. No device operations are authorized.

Official release page: https://developer.nvidia.com/embedded/linux-tegra-r3276

Useful optional inputs, from the **Jetson Nano, Nano 2GB, and TX1** column:

1. T210 Driver Package (BSP):
   https://developer.nvidia.com/downloads/embedded/l4t/r32_release_v7.6/t210/jetson-210_linux_r32.7.6_aarch64.tbz2
2. T210 Driver Package Sources:
   https://developer.nvidia.com/downloads/embedded/l4t/r32_release_v7.6/sources/t210/public_sources.tbz2

URLs verified against links on NVIDIA's official release page. These enable
inspection of legacy proprietary GPU/multimedia libraries and kernel interfaces.
They are optional research inputs, not prerequisites for the mainline build.

NVIDIA lists TX1/Nano support, not Shield support. This release uses kernel 4.9
and an Ubuntu 18.04 sample filesystem; R32 is end of life. Compatibility with
Debian 13/mainline 7.2 is unproven. Do not execute bundled flashing tools or
install its bootloaders, BCTs or DTBs. Archive inspection only.

Defer the sample Ubuntu filesystem, SDK Manager and CUDA toolkit until an
actual dependency is identified. JetPack 5/6/7 and Orin packages are not the
appropriate generation. The existing 9.2.1 Shield archive need not be downloaded
again and is not a verified restoration package for installed 9.2.4.

Recovery priority remains an official Shield TV 2017 16 GB 9.2.4 package or an
NVIDIA-confirmed restoration procedure for that installed version. No verified
package URL is established. Jetson packages do not resolve this blocker.

## Received and inspected (2026-11-06)

Both user-supplied archives are accessible read-only via `/mnt/c/Users/<you>/Downloads`.
Archive traversal completed without executing package code. Local inventory JSONs
are in ignored `build/nvidia-research/`. SHA-256 records establish local identity,
not independent NVIDIA signature verification.

- `public_sources.tbz2`: 162171868 bytes; SHA-256 `8e2d10fb5a582ab9802d4014740a54140bc204fcdcc29794bfa020a856d807c7`; 45 archive entries.
- `Jetson-210_Linux_R32.7.6_aarch64.tbz2`: 279353831 bytes; SHA-256 `865717eed7076babd3c193fc39bc7df41cc457b554059d374c624c42bcde0212`; 254 archive entries.

BSP contains ARM64 packages for multimedia, GStreamer, 3D core, CUDA support,
and kernel 4.9.337-tegra. Sources include V4L2 libraries, NVIDIA video4linux2
GStreamer plugin and kernel sources. Selected source archives staged for
inspection only. No packages installed and no boot/firmware changes made.
Kernel interface and Debian ABI compatibility still need analysis; these files
do not establish working Shield video acceleration. No additional NVIDIA
download is required for this first inspection.
