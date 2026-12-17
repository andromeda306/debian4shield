# Upstream review and Debian acceptance map

Reviewed 2026-11-06 against upstream main
`a24df60536d11524baeb85720f6cdd6fc6a1c2a2`; `git ls-remote` confirmed the
same revision. This covers README, docs/install, findings, lessons, benchmarks,
timeline, config, source/recovery/build/install/update scripts, kernel, patches,
rootfs, and the Mesa recipe. Upstream observations describe its tested device,
not successful tests on this user's Shield.

## Boot dependency map

```text
existing cboot + Android firmware (internal, retain)
  -> Android image wrapper containing gzipped patched U-Boot
  -> FIT containing patched Linux + project DTB + firmware-only initramfs
  -> built-in USB host/storage + ext4 + partition discovery
  -> external GPT partition named darcy-root
  -> /sbin/init -> systemd -> networkd/resolved/iwd/SSH/Jellyfin
```

The initramfs has no /init. The kernel mounts the root directly. Early XUSB
firmware is necessary, despite the absence of an initramfs userspace. All
root-critical drivers must remain built in. Modules in rootfs match the FIT
kernel release. Ordinary Debian initramfs generation is not part of this path.
No Arch init system is required: upstream also uses systemd. Debian boots
without a desktop stack.

## Reuse, changes and remaining gates

| Upstream component/finding | Debian treatment | Remaining verification |
|---|---|---|
| Source pins and checksums | Retain hardware pins; local Debian profile overrides userland | Moving signed APT packages are not bit-reproducible; preserve manifests |
| Legacy host setup | Separate apt-based host setup, local extracted tool fallback | Ordinary host setup is separate from restricted Codex environment |
| Recovery unpacker | Inspect archive as data; no flash-all invocation | 9.2.4 restoration and downgrade/rollback policy unresolved |
| Patched Lineage U-Boot | Built and invariant checks passed | Actual cboot handoff and board RAM-code/timing validation |
| Gzipped Android image wrapper | Built; size/header layout checked | Installed 9.2.4 header expectations remain unknown |
| Recovery-slot boot workaround | Experimental route only; no fastboot boot | Requires recoverability and separately approved unlock/write |
| Linux kernel and seven patches | Built with matching modules; target kernel boots QEMU virt | Tegra hardware, secure monitor and peripheral behavior |
| a08 DTB | Retained and explicitly marked experimental | Actual device is a04; see board review below |
| GPU fuse-clock, progress, fences and cache fixes | Retain all relevant kernel patches | GM20B functional and stress tests on actual hardware |
| Tegra Mesa wrapper fixes | Seven patches apply to pinned 26.2.5 with zero fuzz | ARM64 Mesa build/runtime and GPU correctness still experimental |
| Legacy desktop rootfs | Replaced with minimal Debian ARM64 | No Arch userspace requirement |
| Upstream module/firmware installation | Staged matching modules; manifests, depmod and integrity checks | Firmware load logs on physical devices |
| BCM4354 SDIO Wi-Fi | iwd/iw + Debian firmware + NVIDIA Darcy NVRAM/CLM aliases | Association, regulatory behavior and unique MAC |
| Ethernet driver discovery only | DHCP configured; wired link is not assumed | PHY/link, Gigabit negotiation, sustained transfers |
| Upstream USB 2 SSD result | No assumption of USB 3 throughput | Correct cable/port, SuperSpeed negotiation, UAS and power stability |
| Fan/thermal fixes and guard | Retained; service starts in VM | Fan polarity/rails and sensor/trip response on a04 |
| Watchdog/panic returns to Fastboot | Documented operational limitation | Bounded retry and recovery policy before unattended use |
| EMC timing handoff + refresh fixes | Retained; no clock-setting automation | Validate this board/RAM code; no automatic 1600 MHz setting |
| Internal install and USB writer | Never invoked; no Debian physical disk writer | Exact external disk must be selected/approved |
| Update scripts | Not reused: unsafe ordering and Linux Fastboot assumptions | Paired kernel/module rollback protocol required |
| Jellyfin | Official packages, actual HTTP readiness tested | Media/client compatibility, throughput and operational soak |
| Upstream desktop/audio/Netflix work | Optional; omitted from server image | Does not establish server transcoding or DRM support |

## Board revision review

Native Windows read-only inventory previously reported
`tegra210-darcy-p2894-0050-a04-00.dtb`. Current project Linux DTB and U-Boot
labels target a08. The comparison of a04/a08 trees extracted from the official
9.2.1 reference found matching selected regulator voltage/boot-state properties,
but different external thermal sensor enablement and thermal cooling mappings.
The a04 enables the NCT72 at I2C address 0x4c plus Tboard/Tdiode zones; a08
disables them and moves several mappings to AO. Detailed comparison is in
ignored `build/debian-tests/board-a04-a08.json`.

Mainline has `onnn,nct72` support in drivers/hwmon/lm90.c; the built kernel has
CONFIG_SENSORS_LM90=m. That makes an a04 sensor port plausible, but downstream
thermal/DVFS bindings cannot be copied blindly into mainline. The present
project DTB lacks that external sensor. It still describes SoC thermal zones.
Neither source comparison nor the presence of those zones establishes safe
physical fan/sensor behavior. No DTB was silently renamed or claimed a04-ready.

Next board-specific work needs confirmation against the installed firmware
and a controlled, recoverable hardware test. Use a separate candidate DTB and
preserve the baseline. Never flash the internal Android DTB partition.

## Critical details carried forward

- `fastboot boot` freezes this platform according to upstream. Do not use it.
- Unlock factory-resets Android user data. External root does not avoid this.
- Android can restore recovery on normal boot, but this is not an independent
  restoration backup and does not guarantee recovery from every failure.
- Never execute bundled flash-all, or write bootloader, BCT, TOS, EKS, staging,
  partition tables or internal userdata. Do not relock custom firmware.
- U-Boot needs gzipping and the FIT must fit both the 25.5 MiB partition and
  32 MiB download limits. Both sizes were previously confirmed read-only.
- Initial rootfs must have over 2 GiB free for the tested Jellyfin version.
  The first 1.5 GiB attempt failed; the corrected 4 GiB image passed.
- The initial account intentionally permits password SSH/console access;
  root SSH remains disabled. This is distinct from production key-only mode.
- Avoid `/sys/kernel/debug/powergate`: upstream reports an oops in its reader.
- Thermal guard's GUARD_DRY_RUN still writes CPU frequency caps. Do not use it
  as a harmless host test. No guard/MMIO/clock manipulation was run locally.
- Firmware NVRAM includes a placeholder MAC. iwd network randomization derived
  from permanent MAC/SSID does not by itself solve duplicate placeholder MACs.
- User's host environment is Debian WSL2; current commands stay on Linux.
  Previously confirmed native Windows Fastboot remains the planned device tool.

## Platform comparison

Upstream reports usable accelerated OpenGL, Geekbench 6 317/854, 6.7 W idle,
and 25/28 MiB/s SSD transfers on a USB 2 link. Its graphics/memory results often
use EMC 1600 MHz and CPU 2014.5 MHz; those are not our measured defaults.
It has no physical Ethernet benchmark or GPU compute result. Its short CPU/
memory stress results do not establish unattended server reliability.

Do not promise superiority to a Raspberry Pi 4B from shader counts or graphics
benchmarks. Compare identical media/client workloads, SSD, Gigabit network,
codec paths, clocks, thermals and power. Direct Play server capacity is mostly
storage/network/CPU work and does not exercise the GPU heavily.

Upstream references: installation (archived hardware reference),
findings (archived hardware reference),
lessons (archived hardware reference),
benchmarks (archived hardware reference).
