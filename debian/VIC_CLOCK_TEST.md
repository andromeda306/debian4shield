# Isolated VIC parent-clock hardware candidate

Hardware update 2026-11-16: PLL_P at 408 MHz confirmed during bounded H264 work.
Eight-frame CPU/GPU comparisons PASS for both clips; median of three 48-frame
VIC downloads: 42.84 fps at 1080p and 12.10 fps at 4K. Peak 51 C, no engine faults.
These do not establish sustained transcoding, HEVC, encoding or power-cycle
durability. See AGENT/CURRENT_GPU.md for current evidence; preparation notes
below describe the build-time gates.


2026-11-16. Local preparation only until PAYLOAD-CHECK and module receipts pass.
The normal server profile and existing releases remain unchanged.

## Bundle usage

Extract the ZIP and select only usb-disk-vic-test.img for whole-disk USB imaging;
never send the whole-disk image to Fastboot. This image is a clean factory reset:
it does not restore personal Jellyfin configuration from the damaged backup.
Initial console account shield/shield, web console port8080, Jellyfin port8096
when booted with the normal server control payload. Change the temporary password
after bring-up. New machine/SSH host identity is generated on first boot.
Packages retain the consolidated signed-APT snapshot from November14; this
experiment does not combine clock testing with an unrelated package upgrade.
Keep the verified old raw backup independently. Enable the imager's full write
validation; a first64KiB inspection alone is not a complete write verification.
If the same stick again loses metadata, switch to another test drive instead of
repeatedly repairing it. This image does not fix or certify the USB controller.

The separate recovery payload is boot-vic-test.img. boot-server-rollback.img
retains the prior normal server kernel; both have matching modules in this USB
image. Verify-Session.ps1 checks local manifest files only. Firmware/partition
tables/Android userdata must remain untouched. The test does not add automatic
startup; select Boot recovery kernel in the Shield menu after the separately
reviewed recovery-slot flash. Do not use fastboot boot.

With the VIC payload, Jellyfin is intentionally masked and tegra_drm remains
manual; an inactive Jellyfin service is expected in this diagnostic profile.
Do not alter production acceleration settings to make a benchmark run.

Earlier hardware samples showed VIC stuck at19.2MHz during NVDEC/VIC work, while
NVDEC ran408MHz. Matching clk-periph.c delegates rate selection to the current
parent divider; vic_probe requests maximum rate without selecting a parent.

Use a board/profile-scoped assigned-clock parent rather than the earlier global
CAR init-table proposal. Matching drivers/base/platform.c applies assigned clock
settings before attaching the PM domain and calling the VIC probe. Only the
experimental a04 VIC node selects PLL_P and an initial204MHz. The existing probe
then requests its maximum: expected408MHz from this fixed parent, not guaranteed
until measured. PLL frequency/voltage tables are unchanged; actual voltage,
firmware behavior and thermal stability remain hardware gates.

Candidate kernel7.3.3-shield-vic-test combines preserved PMIC poweroff support
with decoder PMC/NVJPG patches and DRM_TEGRA_STAGING. Profile inherits manual
tegra_drm activation, disabled 3D/display/encoding and a masked Jellyfin service.
It does NOT make production Jellyfin hardware acceleration available.
HEVC/encoding remain unproven. No performance multiplier promised: CPU mapping,
copies and absent encode integration can still dominate.

Build host artifacts only:

```bash
bash debian/build-vic-kernel.sh
bash debian/build-boot.sh supported-vic-test
DEBIAN_BOOT_PROFILE=supported-vic-test bash debian/stage-modules.sh
python3 debian/check-vic-payload.py
```

Fresh output paths are required. Never reuse old decoder modules with the new
kernel. Do not load modules into the host. The builder retains the preserved
baseline and never applies the global vic-clock-review patch.

Hardware deployment must use the reviewed recovery wrapper and matching staged
modules together. Preserve server recovery rollback and authenticated stock
recovery. Do not flash boot/DTB/firmware/partition tables for this test.
The user requested preparation for hardware deployment, not an unreviewed image
or an implicit physical USB write. Confirm exact payload before manual Windows
recovery-slot deployment. The current USB has inconsistent inode aliases: back
it up and assess a copy offline first. Do not overwrite the only damaged copy or
run GPU tests on a root filesystem with unresolved metadata corruption.

Acceptance after safe deployment: inspect new release/module vermagic, clocks
before/under bounded GPU workload, PM errors, exact decoded pixels and measured
same-input VIC/download timings. Sample CPU/GPU temperatures and fan tach; abort
on kernel faults or thermal guard issues. Retain normal server as the control.
Generic ARM64 VM boots do not validate Tegra clocks, engines or PMIC sequencing.
The VM uses generic virt hardware and its own command line, leaving the Tegra
drivers inert. Successful VM Jellyfin readiness does not override the physical
VIC profile's intentional Jellyfin mask.

Benchmark the VIC path with SHIELD_CPU_DETILE unset first; the newer direct CPU
detile path bypasses VIC and cannot by itself demonstrate this change. Compare
both paths using the same clip, frame count and pixel reference. Keep decoder
throughput distinct from CPU-download throughput and real Jellyfin transcoding.
Retain the known H264 candidate's geometry/job limits. Do not infer HEVC support
or encoding from a higher VIC clock or an FFmpeg compiled-codec list.
