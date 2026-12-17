<p align="center">
  <img src="assets/logo.svg" alt="debian4shield — Debian 13 on the NVIDIA SHIELD TV 2017" width="720">
</p>

# debian4shield

Debian 13 (trixie) ARM64 for the NVIDIA SHIELD TV 2017 (Darcy, board
P2894-0050-a04), built as a headless Jellyfin media server with hardware
HEVC decoding.

**Debian now runs from the Shield's internal storage.** It replaces Android on
the internal eMMC and starts on its own at power-on with no USB drive attached.
A tested USB-root Debian stays in the recovery slot as a rescue system, and the
stock Android boot/recovery images are kept for a full restore.

> **Experimental.** Verified on one a04 unit. Unlocking the bootloader erases
> Android, and installing to internal storage replaces Android completely.
> Read [recovery constraints](AGENT/RECOVERY.md) before touching a device.

## What works

| Area | State |
|---|---|
| **Boot and storage** | ext4 root on internal eMMC (Android `UDA` partition, about 11.4 GiB) with unattended normal startup. External USB root also supported. USB rescue system in the recovery slot. |
| **eMMC reliability** | Write verified by full readback checksum. Ordinary reboot and two attended poweroff/cold-start cycles with no ext4 replay or MMC errors. 24-hour service soak on one boot: 1,440 samples, zero alerts. |
| **System** | Kernel 7.3.3 with Shield patches, systemd, Gigabit Ethernet, SSH, thermal and storage guards, bounded logs. HDMI text console on the firmware framebuffer. |
| **Jellyfin** | Direct Play, and HLS transcoding of Main8/Main10 SDR HEVC using **NVDEC decode + VIC 4K→1080p scaling** with CPU x264 encode (34 fps on a full Main10 sample). 5.1/7.1 AAC surround on hardware routes. AAC, subtitles and seeking checked. |
| **HDR10** | Direct Play to HDR-capable clients. Optional profile: NVDEC + 10-bit VIC + CPU tone mapping to SDR H.264 at about 25 fps on 4K HDR10 test clips. |
| **Web dashboard** | Authenticated status dashboard and terminal on port 8080, media uploads into nested folders on a registered media drive. |
| **File sharing** | Samba share on a separately registered ext4 media drive. The share stays offline if the drive is missing. |
| **Updates** | In-place package upgrades on the device (`0.2.0~dev10` running). Signed RAUC A/B updates with Jellyfin health-gated rollback are rehearsed in ARM64 QEMU only. |
| **NVENC (research)** | A diagnostic kernel encodes fixed 256×256 H.264 IDR and P frames on the hardware that decode correctly. Not yet usable for transcoding. |

**Not done yet:** a usable hardware encoder, Wi-Fi validation (the board
ships a generic MAC), native KMS/HDMI hotplug, long multi-day soak with real
clients, and production atomic updates on the device. See
[NEXT](AGENT/NEXT.md) for the full list.

## Requirements

- NVIDIA SHIELD TV **2017, standard 16 GB**, tested board **P2894-0050-a04**.
  Other models and revisions are not validated.
- Storage: the internal eMMC for permanent use (**erases Android**), or an
  external USB drive (SSD preferred). A USB stick for the rescue system.
  Keep media on a separate registered drive or network share.
- Wired Ethernet with DHCP for first access. HDMI and a USB keyboard help with
  recovery.
- A PC with Fastboot and a USB-A-to-USB-A **data** cable in the rear port
  nearest HDMI. The documented procedure uses native Windows PowerShell;
  native Linux Fastboot has passed read-only device checks.
- A Debian 13 build host (native or WSL2).
- Stock recovery material matching your installed Android version before
  unlocking. See [stock recovery](debian/STOCK_RECOVERY.md).

## Installation overview

No prebuilt images are published. You build images from source, plus NVIDIA
firmware you obtain yourself.

1. **Build.** On a Debian 13 host, inspect and run the host setup, then follow
   [the appliance build workflow](debian/APPLIANCE_BUILD.md):

   ```bash
   git clone https://github.com/andromeda306/debian4shield.git
   cd debian4shield
   bash debian/host-setup.sh --install
   ```

2. **Prepare a USB root first.** Write the image to a USB drive with full
   readback verification ([USB preparation](debian/USB_PREPARATION.md)) and boot
   it from the recovery slot. This becomes your rescue system.
3. **Check the device.** With the Shield in Fastboot:

   ```
   fastboot -s <serial> getvar product     # expect t210ref
   fastboot -s <serial> getvar unlocked    # expect Yes
   ```

4. **Move to internal storage.** Follow the
   [internal storage checklist](debian/INTERNAL_STORAGE.md#clean-deployment-checklist):
   write and verify the eMMC image, test it from the recovery slot, restore the
   USB rescue to recovery, and only then switch normal boot (LNX) to eMMC.
5. **Log in and configure.** Find the DHCP address, then use
   `ssh shield@SHIELD_IP`, the dashboard at `http://SHIELD_IP:8080` and
   Jellyfin at `http://SHIELD_IP:8096`. Change the default password (see
   [Security](#security)) and register media storage via the
   [Samba guide](debian/SAMBA.md).

Never flash DTB, bootloader, BCT or partition tables, never relock with custom
images installed, and do not use `fastboot boot` (upstream reports a freeze).
Ongoing maintenance is covered in [MAINTENANCE](debian/MAINTENANCE.md).

## Documentation

- [debian/README.md](debian/README.md): build configuration and options.
- [AGENT/STATUS.md](AGENT/STATUS.md): current verified state with evidence.
- [AGENT/LATEST_BUILD_ACCEPTANCE.md](AGENT/LATEST_BUILD_ACCEPTANCE.md): acceptance matrix.
- [DEBIAN_PORT.md](DEBIAN_PORT.md): chronological development log.

## Layout

- `debian/`: Debian image builders, runtime services, diagnostics, media work and tests.
- `scripts/`: shared local source-fetch, kernel, U-Boot and payload builders.
- `config.sh`, `kernel/`, `patches/`, `rootfs/`, `tools/`: board support and pinned hardware inputs.
- `AGENT/`: verified state, runbooks, test results and handoff notes.

`build/`, `vendor/`, `backups/` and `device-info/` are local, ignored inputs and
artifacts. Keep private keys, device identifiers and restricted firmware out of Git.

## Continuous integration

GitHub Actions are temporarily paused. When enabled, Source CI tests pull
requests and main pushes in a clean Debian 13 container. The image workflow
builds packages and a fresh ARM64 OS, verifies the exact image in QEMU, then
uploads a compressed USB image, matching boot payload and checksums as an
Actions artifact. Image builds use a pinned private input kit for the reviewed
kernel/firmware/media components; they are not complete source-only builds.

Follow [CI setup](debian/CI.md) to upload the prepared kit to a private GitHub
release and configure its tag (and repository/read token if stored separately).
Source CI needs no input secrets. See the setup guide for re-enabling the
workflows. No CI job flashes or contacts a Shield. Generic VM success does not certify physical durability.

## Validation

```bash
bash debian/test.sh
```

The suite runs about 280 host-side tests (some need a C/C++ compiler and are
skipped without optional tools). It never touches a physical disk or device.
Host tests, ARM64 VM tests and Shield hardware results are recorded separately.

## Security

The bring-up image uses a publicly known default login (`shield` / `shield`)
with SSH password authentication. Change it on first boot or build with
`DEBIAN_ACCESS_MODE=key-only`; see [debian/README.md](debian/README.md).
Report security issues privately via GitHub security advisories, not public issues.

## Disclaimer

This is an unofficial community project, not affiliated with or endorsed by
NVIDIA. NVIDIA and SHIELD are trademarks of NVIDIA Corporation. Unlocking the
bootloader erases Android data, and flashing custom payloads can leave the
device unbootable. Use at your own risk.

## License

The project as a whole is released under the [MIT License](LICENSE). This covers
the build scripts, Debian packaging, services, web console, tests and
documentation unless a file says otherwise. The project is forked from
omarchy-shield by marcho78, whose MIT notice is retained.

Patches and sources derived from other projects keep the license of the project
they modify. The MIT license does not relicense them:

| Path | Modifies | License |
|---|---|---|
| `patches/linux/`, `debian/patches/decoder-kernel/`, `debian/patches/poweroff-kernel/`, `debian/patches/vic-clock-review/` | Linux kernel | GPL-2.0 |
| `kernel/dts/`, `debian/dts/` | Linux device trees | GPL-2.0 (per-file SPDX) |
| `debian/nvenc-*.c` kernel diagnostics | Linux kernel | GPL-2.0 (per-file SPDX) |
| `patches/u-boot/`, `debian/patches/u-boot/` | U-Boot | GPL-2.0+ |
| `patches/mesa/` | Mesa | MIT |
| `debian/patches/vaapi-tegra/` | [vaapi-tegra-driver](https://github.com/cyndis/vaapi-tegra-driver) | MIT |
| `debian/ffmpeg/vf_scale_shield.c` and FFmpeg integration | FFmpeg | LGPL-2.1-or-later |

Where a file carries an `SPDX-License-Identifier`, that identifier is
authoritative for that file.

**Not included and not redistributable:** NVIDIA firmware, stock OTA/recovery
images and other proprietary blobs. The build fetches or reads them from sources
you supply (see [debian/STOCK_RECOVERY.md](debian/STOCK_RECOVERY.md)); they are
excluded by `.gitignore` and must never be committed. Built images combine
components under the licenses above plus Debian's packages, each under its own
license.
