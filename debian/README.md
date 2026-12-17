# Debian 13 on Shield TV 2017

This layer reuses the repository's Shield hardware work and replaces its Arch
root filesystem. Read [../DEBIAN_PORT.md](../DEBIAN_PORT.md) first. No script in
this directory unlocks, flashes, repartitions, or writes a physical disk.
The existing upstream installation scripts are **not** the Debian workflow.

## Current deployment and build entry point

As of18 November2026, the deployed dev3 package-owned appliance uses the VIC
kernel with the separately tested bootfb/SOR-isolated recovery payload. Main8
and Main10 SDR hardware HEVC decode/scale plus CPUx264 work through Jellyfin.
The historical generic defaults below do not select that packaged release path.
Use [APPLIANCE_BUILD.md](APPLIANCE_BUILD.md) for the current image/release workflow,
[STATUS.md](../AGENT/STATUS.md) for deployed/staged differences, and
[the acceptance matrix](../AGENT/LATEST_BUILD_ACCEPTANCE.md) for exact limits.

HDMI works on the bootfb profile. Shutdown durability remains unresolved: active
journals were damaged and ext4 replayed after poweroff. A fresh dev4 bundle, `shield-appliance-20261118T131301Z`, has passed local,
offline and exact-image VM checks; physical deployment is pending. Its
`boot-hevc-server.img` is the accepted bootfb payload. HDR tone mapping/NVENC unsupported.

## Generic source defaults (separate from packaged appliance)


- Debian 13 `trixie`, ARM64, systemd, external ext4 root only.
- Wired DHCP via systemd-networkd; DNS via systemd-resolved; time via timesyncd.
- Initial bring-up login: **`shield` / `shield`**, at the console or over SSH,
  with passwordless sudo. Root SSH is disabled. No SSH login key is baked in.
  `DEBIAN_ACCESS_MODE=key-only` selects the production alternative.
- Jellyfin from its official repository, configured through Debian's `extrepo`.
- No desktop or Bluetooth service. Generic rootfs defaults do not enable the
  separately packaged HEVC runtime. Hardware encoding remains unsupported.
- Wi-Fi tools (`iwd`, `iw`), Debian firmware, and separately inspected Darcy
  firmware/NVRAM/CLM. Actual radio association and MAC identity need hardware
  validation. Firmware extraction from 9.2.1 does **not** approve Android downgrade.
- Thermal guard, 60-second systemd watchdog, bounded persistent journal.
- Headless server with tested PMIC power-off profile by default; diagnostic/GPU profiles stay explicit.
- Bounded logs/transcodes, memory limits and a root/cache free-space guard.
  See [RESOURCE_POLICY.md](RESOURCE_POLICY.md).
- Samba media transfers with a UUID-pinned separate ext4 filesystem; the share
  stays unavailable if its drive is missing. Web console shows the backing drive
  and offers previous-boot logs. See [SAMBA.md](SAMBA.md) for registration,
  credentials, logging limits and serial-capture caveats.

Optional overrides go in ignored `debian/config.local.sh`. Example:

```bash
DEBIAN_HOSTNAME=shield
DEBIAN_ADMIN=shield
DEBIAN_TIMEZONE=UTC
```

Wi-Fi software is enabled by default. The three Darcy files belong in ignored
`device-info/wifi-firmware/`; the payload builder requires them. The supplied
official 2017 9.2.1 archive has been inspected read-only for these files, with
provenance recorded. It is not approved for restoring the installed 9.2.4 OS.
No SSID or Wi-Fi password is baked in. Once booted, discover the interface with
`sudo iwctl device list`, then use `sudo iwctl station INTERFACE connect "SSID"`
and enter the Wi-Fi password interactively. Networkd performs DHCP.

**Default credentials.** The default `bringup` access mode creates user `shield`
with the publicly known password `shield`, and enables SSH password login, the
Samba account and the web console with that same password. This is meant only for
first boot on a trusted LAN. Change it immediately with `passwd`, or set
`DEBIAN_INITIAL_PASSWORD` in `debian/config.local.sh` before building. For
anything exposed beyond a trusted network, build with `DEBIAN_ACCESS_MODE=key-only`.

Set `WIFI_COUNTRY` (root `config.sh`, ISO 3166 code) to your own regulatory
domain, and `DEBIAN_TIMEZONE` (default `UTC`) as needed.

## Build files in Debian WSL2

Current hardware evidence and corrections: [LIVE_DIAGNOSIS.md](LIVE_DIAGNOSIS.md).
The explicit fallback `supported-headless` profile uses the 7.3.3 candidate kernel and
matching module cache, with GPU and optional sensor isolation retained. It
removes the passwordless diagnostic shell, forced sync and Jellyfin boot mask.
`supported-terminal` remains an explicit diagnostic alternative. Historical
7.2 profiles are comparison-only and require `DEBIAN_ALLOW_BASELINE=yes` for
rootfs builds. Run `bash debian/stage-modules.sh` for the selected profile.
The Shield booted the poweroff kernel and completed one attended shutdown on
2026-11-13. Changing local defaults does not rewrite existing release artifacts.

See [ARCHITECTURE.md](ARCHITECTURE.md) for the refactored structure and validation
boundaries. `bash debian/verify.sh --payloads` is the local validation entrypoint.
Set `DEBIAN_OUTPUT_DIR` to a new directory under `build/` to preserve existing
artifacts. No script automatically deploys these files.

Run from the repository root. Host setup installs packages and asks for sudo;
other commands build local files and may download sources/packages.

```bash
debian/host-setup.sh --install
debian/preflight.sh
debian/build-boot.sh uboot
debian/build-boot.sh kernel
debian/build-boot.sh payload
debian/build-rootfs.sh --build
python3 debian/artifact-report.py
```

The rootfs builder needs functioning subordinate UID/GID mappings and ARM64
binfmt registration. Check `/etc/subuid`, `/etc/subgid`, and
`/proc/sys/fs/binfmt_misc/qemu-aarch64`. User-mode QEMU executes package scripts;
it does not test the Shield kernel, hardware, or boot chain. In a restricted
Codex environment these facilities may be unavailable even when WSL supports
them. Run the build in an ordinary configured Debian WSL terminal in that case.

Outputs:

- `build/boot-uboot-probe.img`: diagnostic U-Boot image.
- `build/boot-uboot-darcy-system.img`: kernel, DTB, firmware and U-Boot wrapper.
- `build/debian/rootfs.tar`: configured rootfs with numeric ownership.
- `build/debian/rootfs.img`: ext4 filesystem image, not a whole-disk image.
- `build/debian/SHA256SUMS`, `artifact-report.json`: local integrity records.

Existing rootfs outputs are not overwritten. Archive a previous build before
rebuilding. Boot builds use the upstream scripts' reset/clean behavior under
`vendor/linux` and `vendor/lineage-u-boot`; do not keep edits there.

The firmware-only initramfs has no `/init`. Root-critical drivers must be built
in; `check-kernel.sh` checks the resulting configuration. The kernel discovers
the USB partition through `root=PARTLABEL=darcy-root rootwait=30` and starts
systemd from its ext4 filesystem. The internal DTB partition is not involved in
the Linux DTB build.

## Windows preparation

Keep Fastboot in native Windows PowerShell. `windows/Inspect-Shield.ps1` only
queries a device already in Fastboot; `windows/Verify-Artifacts.ps1` checks
local files against the generated report. Neither script changes the device.

```powershell
.\debian\windows\Inspect-Shield.ps1 -Serial YOUR_SERIAL
.\debian\windows\Verify-Artifacts.ps1 -RepositoryPath C:\path\to\copied-repository
```

These PowerShell helpers still require validation on Windows. Unsupported
getvar queries are reported, rather than guessed. The artifact report does not
constitute recovery approval or proof that the images will boot.

## Production SSH provisioning without a baked-in key

With `DEBIAN_ACCESS_MODE=key-only`, the tar/image contains no administrator
public key, private key, host key, or usable account password. Choose your own
login key on your PC. During the
separately approved USB deployment, supply only its `.pub` file either:

- as `/etc/shield/authorized_keys` on the deployed ext4 root; or
- as `authorized_keys` at the root of a separate filesystem labelled
  `SHIELDSETUP` (for example, a small FAT provisioning partition).

On first boot the provisioner validates the public key and installs it into
the administrator's home with directory mode 0700 and file mode 0600. It mounts
optional provisioning media read-only. SSH fails to start if no valid key is
available; there is no default password. Existing authorized keys are preserved
on subsequent boots. Remove provisioning media afterwards; rotate keys through
normal account administration. Private keys never go onto the Shield image.
The Shield generates its own unique SSH host keys on first boot.

In default bring-up mode, SSH needs no provisioning media or key: use the
temporary account password. Unique host-key generation still happens on boot.

## Local tests

```bash
debian/test.sh
```

Tests use Python unittest, real ext4 images and optional PRoot filesystem
isolation. `sshd -T` parses the policy without starting a daemon. Explicit
QEMU-user execution checks ARM64 userspace separately from binfmt registration.
Some tests require fakeroot/ptrace outside a restrictive sandbox. Install
`openssh-server` and `proot` on the test host, or supply those tools on PATH,
to enable the optional tests. No test uses a physical disk or Shield.

The HEVC packaging and NVENC bootstrap tests use optional generated fixtures.
After changing the codec sources, rebuild them into fresh directories and
point the tests at those outputs:

```bash
python3 debian/build-ffmpeg-hevc.py build/hevc-test-refresh --vic-main10 --no-promote
python3 debian/prepare-nvenc-bootstrap.py --output build/nvenc-research/bootstrap-test-refresh
SHIELD_HEVC_TEST_BUILD=build/hevc-test-refresh \
SHIELD_NVENC_TEST_BUILD=build/nvenc-research/bootstrap-test-refresh \
  debian/test.sh
```

HEVC packaging verifies the recorded source and binary hashes. Rebuild the
full FFmpeg fixture when its parser or runtime ABI header changes. For a
private runtime change, `--runtime-only-from` checks the previous FFmpeg
binary, parser and ABI before reusing the binary. The addon archive uses
normalized ownership, modes and timestamps so packaging the same verified
payload again produces the same checksum.

For a native ARM64 rootfs build when the host lacks namespace/binfmt support,
the preparation also supports a disposable Debian cloud VM. It needs QEMU ARM,
AAVMF firmware, genisoimage and a checksum-verified official Debian ARM64 base
image at `build/debian-vm/base.qcow2`. Then stage modules, prepare and run it:

```bash
debian/stage-modules.sh
debian/prepare-vm.sh
debian/run-vm.sh
```

The builder VM sees a small read-only input tree and a writable output directory.
It built the archive using signed Debian packages. Its planned nested nspawn
service test did not complete and is not validation evidence.

The stronger direct-image smoke test uses a disposable GPT disk/overlay and
**the actual patched target kernel plus firmware-only initramfs**, booting QEMU's
virtual ARM64 board. This validates kernel/userspace pairing, external partition
lookup, services, SSH and Jellyfin HTTP readiness. It does not use the Shield
DTB or test Tegra hardware/cboot. Generic-kernel comparison is available through
`DEBIAN_SMOKE_KERNEL=generic`.

```bash
debian/smoke-vm.sh --prepare
debian/smoke-vm.sh --run
```

The current prepared attempt is `build/debian-smoke-initial`, also reached via
`build/debian-smoke`. Bring-up mode boots without SSH provisioning media; connect
with the initial password. Only localhost ports 22222/18096 are forwarded.
Results include a successful normal reboot with persisted machine identity,
SSH host key and Jellyfin identity. The base delivered image is unmodified.

For deployment gates and first-boot checks, read [DEPLOYMENT.md](DEPLOYMENT.md).
For live SSH/log diagnostics, read [LIVE_DEBUG.md](LIVE_DEBUG.md). The upstream
review is in [UPSTREAM_AUDIT.md](UPSTREAM_AUDIT.md), and GPU options are assessed
in [GPU_ROADMAP.md](GPU_ROADMAP.md). `gpu-inspect.sh` is an optional inventory
helper, not an acceleration enabler.
Actual paired CPU/GPU results and the repeatable filter harness are documented
in [GPU_BENCHMARKS.md](GPU_BENCHMARKS.md). The separate mainline NVDEC/VA-API
experiment, coupled power-domain fixes and hardware acceptance gates are in
[DECODER_BRINGUP.md](DECODER_BRINGUP.md). Rendering success does not imply a
working video decoder or faster Jellyfin transcoding.

## Later device and disk work: not authorized by preparation

1. Establish matching Android restoration artifacts and exact partition sizes.
2. Review boot headers: inherited values come from 9.1.1 and are unverified on
   the installed 9.2.4 firmware.
3. Obtain separate approval for unlocking, explicitly accepting Android's
   factory reset. No userdata preservation claim includes that reset.
4. Obtain separate approval for experimental recovery-slot writes. Do not use
   `fastboot boot`, flash DTB, or touch low-level firmware.
5. Select and approve the exact external disk and a Windows/WSL access method.
   The ext4 image must go inside a GPT partition named `darcy-root`, not over
   the entire disk. Filesystem label is also `darcy-root`. Grow ext4 offline
   after writing. No writer is provided until disk access is established.
6. Test recovery-slot Linux boot and USB root before any boot-slot installation.
7. Validate normal reboot, cold boot, USB link, Ethernet, thermals, SSH and
   watchdog behavior. Do not assume Ethernet or USB 3 speed.
8. Establish Android restoration, crash retry policy and known-good update
   artifacts before deploying as an unattended server.

## Jellyfin acceptance

The image enables the packaged Jellyfin service. On the isolated/trusted LAN,
complete the first-run wizard at `http://SHIELD_IP:8096` before exposing access
to other users. Add `/srv/media`; grant the `jellyfin` group read/traverse access
to media. Hardware acceleration remains disabled. In each Jellyfin user policy,
disable video/audio transcoding if strict Direct Play is wanted; some clients,
audio formats and subtitle types will then fail rather than transcode.

Check `systemctl status jellyfin`, `journalctl -u jellyfin`, and the dashboard's
playback details for representative files and clients. Test scanning and
subtitle behavior under the 3 GB memory limit. No Jellyfin administrator,
library, or first-run completion is fabricated in an offline image.

No firewall service is enabled by this preparation. SSH and Jellyfin should
initially be used only on a trusted LAN. No Internet-facing deployment is
configured. `nftables` is available for the later chosen LAN policy.

## Known operational limitation

The inherited U-Boot crash behavior may show logs then enter Fastboot after a
panic/watchdog reset. A missing USB root can also reach this path. Normal
reboots are treated differently. This is useful for bring-up but is not yet an
unattended server recovery policy. No automatic Android fallback exists.

Read-only Windows Fastboot identified this device as **p2894-0050-a04**. The Debian
profile now builds a separate a04 candidate with TMP451 monitoring and a
stock-matched 9.2.4 header. Authenticated matching stock restore images exist;
physical behavior remains untested. Use HARDWARE_SESSION.md and BOARD_A04.md. Never flash the internal DTB partition.

Kernel updates must keep the FIT kernel and rootfs modules from the same build.
Do not run upstream `17-update-system.sh` for Debian: it assumes Linux Fastboot
and replaces modules before completing the boot-image update.

## Windows USB image

`bash debian/make-usb-image.sh` wraps rootfs.img into a regular GPT disk image
at build/debian/usb-disk.img, with full partition integrity verification. This
does not write a physical disk. Use that whole-disk image with a Windows image
writer; see [USB_PREPARATION.md](USB_PREPARATION.md). Keep rootfs.img for manual
partition deployment only. Neither image bypasses the Shield recovery gate.

The current boot-only a04 hardware-session ZIP is recorded in AGENT/RELEASE.md.
It supersedes the original a08 boot images; the already-written USB is unchanged.

## Current bring-up correction

Earlier exported a04/first-debug builds enabled an external TMP451 with a forced
range assumption. Stop using those old images for further tests. The current
source defers this optional sensor; see SHUTDOWN_REVIEW.md. The terminal image
adds an early physical tty9 shell, runtime-only Jellyfin mask and one-second
persistent journal synchronization. SoC thermal/fan/watchdog protection stays.
Build with `bash debian/build-boot.sh terminal`; no USB-root rewrite is needed.
This terminal/logging behavior is VM-tested, not yet physically validated.

Web console implementation, deployment limits and tests: [WEB_CONSOLE.md](WEB_CONSOLE.md). Uses Ghostty-derived browser WASM and an unprivileged PTY service.

## Default shutdown update — 2026-11-13

New local builds default to `supported-poweroff-test` (the existing profile name
is retained for artifact compatibility). It keeps headless server behavior and
uses the a04 PMIC handler that passed one attended physical poweroff. The next
server package exposes it as `boot-server.img`; `boot-working-headless.img`
remains the original fallback. Repeated shutdown and clean next-boot filesystem
checks remain pending. Decoder/GPU profiles remain separate and do not yet
include this PMIC patch; no combined-kernel hardware success is implied. Old
release images are unchanged.

Current hardware decoder milestone: [H264_STATUS.md](H264_STATUS.md). Both user
H264 samples decoded successfully in bounded tests; CPU-download throughput
remains insufficient for useful4K transcoding. Latest local suite:155 tests PASS.

Latest consolidated image: build/releases/shield-consolidated-20261114T165745Z.
See [CONSOLIDATED_RELEASE.md](CONSOLIDATED_RELEASE.md) for contents and limits;
new full image is host/ARM64-VM verified, Shield boot pending.

Optional stream-driven hardware HEVC and VIC processing is implemented in
[HEVC_RUNTIME.md](HEVC_RUNTIME.md), including the installed adapter, CPU fallback
and opt-in next-image staging. This is separate from the older fixture probes.
