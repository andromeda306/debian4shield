<p align="center">
  <img src="assets/logo.svg" alt="debian4shield — Debian 13 on the NVIDIA SHIELD TV 2017" width="720">
</p>

# debian4shield

Debian 13 ARM64 on external USB storage for the NVIDIA Shield TV 2017
(Darcy P2894-0050-a04), developed as a headless Jellyfin server.

Start with [setup and build instructions](debian/README.md),
[current verified status](AGENT/STATUS.md), and [recovery constraints](AGENT/RECOVERY.md).
Development progress is recorded in [DEBIAN_PORT.md](DEBIAN_PORT.md).

## Quick requirements

- NVIDIA Shield TV **2017, standard 16 GB**, tested board **P2894-0050-a04**.
  Other Shield models/revisions are not validated.
- External USB storage: a 32 GB flash drive for experiments; an SSD is preferred
  for permanent use. Keep media on a separately registered filesystem.
- Wired Ethernet/DHCP for initial access; Wi-Fi association and its generic MAC
  identity still need validation. HDMI and a USB keyboard are useful for recovery;
  a compatible hub allows keyboard and storage access together.
- A PC with ADB/Fastboot and a working USB-A-to-USB-A **data** cable in the
  Shield's rear port nearest HDMI. The documented device procedure uses native
  Windows PowerShell. Native Linux Fastboot (Ubuntu `fastboot` package with
  `android-udev-rules`) has detected the device and answered read-only queries;
  Linux flashing has not been exercised. Builds run on Debian (native or WSL2);
  WSL USB passthrough is not required.
- Backups and authenticated stock recovery matching the installed Android
  version. For this device that is **9.2.4**, not the older public9.2.1 image.

This is an experimental installation with unresolved shutdown write durability.
Bootloader unlocking factory-resets Android data. Read
[recovery constraints](AGENT/RECOVERY.md) before modifying a device.

## Quick setup and installation

### 1. Obtain or build a verified bundle

No prebuilt images are published. Images, NVIDIA firmware and private build
artifacts are not included in Git; you build them from source and from firmware
you obtain yourself. Bundle names in the [status notes](AGENT/STATUS.md) refer
to the maintainer's local builds.

For a source build, use Debian/WSL2 and inspect the setup script first:

```bash
git clone https://github.com/andromeda306/debian4shield.git
cd debian4shield
bash debian/host-setup.sh --install
```

Then follow [the package-owned build workflow](debian/APPLIANCE_BUILD.md).
It requires explicit, hash-checked hardware and media inputs; host setup alone
does not build an image. Do not use the upstream Arch installation scripts.

Extract the bundle. In Windows PowerShell, set `$Bundle` to the directory
containing `Verify-Session.ps1`, then verify it:

```powershell
$Bundle = 'C:\path\to\extracted-bundle'
powershell -NoProfile -ExecutionPolicy Bypass -File "$Bundle\Verify-Session.ps1" -Directory "$Bundle"
if ($LASTEXITCODE -ne 0) { throw 'Bundle verification failed; stop.' }
```

### 2. Prepare the external USB

Back up its contents and current Jellyfin settings first. This is a **fresh
factory image**, not an in-place upgrade or automatic state restore.

Write **`usb-disk-appliance.img` as a whole-disk image** to the intended external
USB drive; this erases that drive. Do not copy the file onto a formatted volume.
Confirm the disk's identity and use full write/readback verification. The included
`Write-UsbImage.ps1` requires a fresh disk-specific plan from
[prepare-usb-rewrite.py](debian/prepare-usb-rewrite.py); never reuse another disk's
plan. `Inspect-UsbImage.ps1` provides read-only GPT/filesystem evidence, not a
substitute for complete-image verification. Do not boot if verification fails.

### 3. Install the recovery boot payload, if needed

Only proceed on the reviewed a04 device with an unlocked bootloader, matching
restoration material and approval for the recovery write. Unlocking is a
separate recovery-reviewed step; these commands do not unlock the device.
In **native Windows PowerShell**, substitute your Fastboot serial:

```powershell
$ShieldSerial = 'YOUR_SHIELD_SERIAL'
fastboot -s $ShieldSerial getvar product
fastboot -s $ShieldSerial getvar unlocked
```

Require `product: t210ref` and `unlocked: Yes`; these checks do not establish
the board revision by themselves. After reviewing the verified bundle:

```powershell
fastboot -s $ShieldSerial flash recovery "$Bundle\boot-hevc-server.img"
```

Require successful sending/writing results. Attach the prepared USB and select
**Boot recovery kernel** using the tested Fastboot menu procedure. Keep Android
as fallback. Never flash DTB/bootloader/partition tables/internal userdata,
relock with custom images, or use `fastboot boot`.

If the matching HDMI-preserving payload is already installed, a USB-only image
refresh does not require another flash. Automatic Debian boot after reset is
not established; attended recovery-menu selection remains the tested route.

### 4. Connect and configure

- Find the DHCP address on the local console or router. Console/SSH bring-up
  login: **`shield` / `shield`**, with passwordless sudo.
- SSH: `ssh shield@SHIELD_IP`; web dashboard/terminal:
  `http://SHIELD_IP:8080`; Jellyfin setup: `http://SHIELD_IP:8096`.
- Create the Jellyfin administrator/library. Register separate media storage
  using [the Samba guide](debian/SAMBA.md); missing media must not fall back to
  the root filesystem. Prefer Direct Play. HDR tone mapping/NVENC are unsupported.
- Check `systemctl --failed --no-pager`, `findmnt /` and available root space.
  Follow [the validation runbook](debian/VALIDATION_RUNBOOK.md) before unattended
  use. Change temporary access credentials for permanent operation; no SSH login
  keys are baked in, and host keys are generated uniquely on first boot.

## Project status — December 2026

Debian and Jellyfin run on the tested a04 Shield from external USB storage.
The local HDMI login console now works alongside hardware HEVC decoding/scaling.
This remains an experimental port: **shutdown write durability is unresolved**.
Results apply to the tested device, profiles and finite workloads.

| Feature | Verified scope |
|---|---|
| Debian13 ARM64 | External ext4 root, systemd, Gigabit Ethernet, SSH and authenticated web dashboard/terminal. Android retained as fallback. |
| Jellyfin | Direct Play and actual Main8/Main10 SDR HEVC HLS with AAC, text subtitles and seeking. Android TV visual/lip-sync acceptance remains pending. |
| Hardware media processing | Tegra NVDEC decoding + VIC 4K→1080p scaling. One full Main10 sample achieved 34.25 fps with **CPU x264 encoding**. |
| NVENC (research) | A RAM-only diagnostic kernel encoded fixed 256×256 H.264 IDR and P frames that decode correctly. Motion prediction, userspace and Jellyfin integration are not done; no usable hardware encoder yet. |
| HDMI console | User-tested SOR isolation preserves firmware framebuffer and local login; native KMS/hotplug is not established. |
| Runtime safeguards | Thermal/storage guards, bounded journals/logs/transcodes and missing-media root-write protection checked. Long-term operation remains unproven. |
| Validation |243 local tests passed; real ARM64 VM, physical Shield and browser results are recorded separately. |

Remaining priorities:

- **Shutdown durability:** autonomous poweroff works, but subsequent boots replay
  ext4's journal and active journal files develop damage. Closed-journal and
  canary checksums survived; diagnosis and repeated clean-cycle acceptance remain open.
- **Deployment acceptance:** permanent SSD/Samba workflow, Wi-Fi identity and
  association/fallback, actual Android TV playback and24/72-hour soak.
- **Appliance lifecycle:** complete source/license/rebuild closure, state restore
  activation and durable boot/update rollback. RAUC is a VM laboratory prototype;
  no production atomic updater or unattended Linux re-entry is claimed.
- **Further media capabilities:** HDR tone mapping and hardware encoding remain
  unsupported. Broader decoder conformance is a separate gate.

The maintainer's device runs packages `0.2.0~dev10` with kernel
`7.3.3-shield-vic-test` and the separately deployed bootfb recovery payload.
See [current status](AGENT/STATUS.md) for the latest per-artifact evidence.

See the [acceptance matrix](AGENT/LATEST_BUILD_ACCEPTANCE.md),
[prioritized tasks](AGENT/NEXT.md) and
[HDMI/durability investigation](debian/HDMI_DURABILITY_FOLLOWUP.md).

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

Build scripts create local artifacts. Hardware deployment requires the reviewed
procedure for the exact device and image. NVENC development is experimental;
there is no verified hardware encoder yet.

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
