# Mainline Tegra210 video decoder work — 2026-11-09

The working Nouveau graphics path and the fixed-function NVDEC video engine
are separate. Rendering is hardware verified; decoding is not. Do not select
Jellyfin NVIDIA/CUDA acceleration merely because the NV12B renderer works.

## A concrete mainline route

The experimental [Tegra VA-API backend](https://github.com/cyndis/vaapi-tegra-driver)
targets Tegra210/186/194 through Host1x. Its README lists MPEG2 and very
experimental H.264 with known issues. The reviewed commit is
`49a56d392a21ef3ff9ed848b6b98293572d14eba` (2021-07-22). No supported HEVC,
encoding, modern maintenance or reliable Shield operation is established.

The old code is unsuitable for this headless server unchanged: it opens card0
implicitly and references X11/DRI2 presentation functions. On the current Shield,
card0 is not the Nouveau render node. Our experimental patch:

- duplicates the DRM file descriptor explicitly supplied by libva;
- checks that the DRM driver is `tegra` before engine IOCTLs;
- disables display presentation and removes the X11 symbol dependency;
- supplies a missing C++ array include and reports the current libva ABI;
- rejects null or invalid displays before allocating engine objects.

`build-tegra-vaapi.sh` cross-builds into an isolated host directory, with
undefined symbols rejected at link time. An ARM64 QEMU loader test resolves the
library and checks invalid-display rejection without opening hardware. A separate
test-only DRM shim and /dev/null descriptor exercise initialization, profile
queries and termination eight times, checking that the caller retains its FD.
Both pass. The shim is never installed on the Shield. This is compilation and failure-handling evidence, not successful decode.
No VA-API plugin or multimedia firmware was installed on the live Shield.

## Kernel prerequisites and an important reset hazard

The current 7.3.3-shield-candidate configuration disables
`CONFIG_DRM_TEGRA_STAGING`. In the checked source, that gates the Host1x channel,
buffer and synchronization IOCTLs this backend requires. The running test also
kernel-blacklists tegra_drm. Removing only a userspace blacklist cannot supply
missing kernel interfaces.

Upstream published [two coupled fixes](https://lore.kernel.org/all/20261015-b4-t210-pd_nvdec-nesting-v1-0-39a36b622eac@nvidia.com/)
for Tegra210: NVDEC depends on NVJPG's power domain, and the PMC must register
all power domains before linking dependencies. Applying only the DT change can
leave the PMC deferring forever. Neither fix is present in our original 7.3.3
source. They must be reviewed and applied together before decoder activation.

The experimental patches live in `patches/decoder-kernel/`, separate from the
normal kernel patch set. They apply without fuzz. The patched PMC compiles
against the exact existing kernel build flags; a host-compiled a04 DTB proves
that NVDEC's parent phandle equals NVJPG. These are host checks only.

`build-decoder-kernel.sh` preserves the working source/output and creates an
isolated build with both fixes, Host1x enabled, and a distinct
`-shield-decoder` release. Matching modules must accompany any future kernel.
Do not copy just its kernel or replace live modules under the current release.
It does not create a reviewed boot/rootfs kit, install modules or flash anything.

## Firmware provenance

Host-only firmware is pinned to official linux-firmware commit
`bdeb9f0f93f18d10b281217e66e81838527ce55a`. Its
[commit description](https://kernel.googlesource.com/pub/scm/linux/kernel/git/firmware/linux-firmware/+/bdeb9f0f93f18d10b281217e66e81838527ce55a)
adds Tegra multimedia firmware sourced from L4T. NVDEC's WHENCE version is
l4t-r32.7.6. Files and their Git blob identities were checked against the pinned
official tree, with SHA256 receipts and the license under LICENSES/LICENCE.nvidia.
This is not a signed Debian-package provenance claim.

NVDEC:128000 bytes, SHA256
`7b5ac5ad66dad47e77f2a056991e422dd2630fa17e0a57a5874af492efa0f909`.
VIC firmware is also staged. NVJPG/NVENC blobs were saved for research, but
having those files does not establish a usable encoder driver or API.
Everything remains under ignored `build/decoder-research/firmware/`.

## Next hardware acceptance gates

1. Complete kernel and matching-module validation. Prepare a separate boot kit
   with explicit driver guards and a host-verified NVDEC/NVJPG dependency.
   Keep display ownership isolated when enabling tegra_drm for Host1x; avoid
   reopening the earlier HDMI problem. Preserve the working headless fallback.
2. Obtain approval for that exact new recovery experiment. Existing Nouveau
   test approval does not authorize flashing a different decoder kernel.
3. During an attended test, confirm `tegra` render-node ownership, firmware
   initialization and kernel health before invoking VA-API. No raw power/control
   writes, register pokes, clock changes or automatic driver activation.
4. Start with the generated eight-frame MPEG2 fixture and compare downloaded
   NV12 frame hashes to its CPU reference. Then test H.264 conservatively,
   checking output correctness before throughput and real Jellyfin integration.
5. Keep HEVC/encoding and zero-copy transfer as separate capabilities. Prove
   each before advertising it. A VA-API profile list alone is insufficient.

The alternative [nvtegra FFmpeg series](https://ffmpeg.org/pipermail/ffmpeg-devel/2024-May/328549.html)
implements more codecs but was written for Switch/Horizon and L4T. Its nvhost/
nvmap interfaces are not our mainline DRM UAPI. It is useful algorithm/command
reference material, not a drop-in backend. Legacy L4T libraries remain a separate
downstream-kernel/board-support project; do not install their maintainer scripts
or replace the working Mesa libraries.


## Local evidence and build state

Selected Host1x channel/buffer/syncpoint IOCTL numbers and two submission
structure sizes match the checked kernel headers under AArch64. This is a
limited ABI check, not proof that every ioctl or engine command works.
The loader test and selected ABI comparison are reproduced by the host builder.

An eight-frame128x72 MPEG2 fixture and CPU NV12 framemd5 reference were generated
under ARM64 QEMU in build/decoder-research/fixtures. They are not hardware-decoded
results. The kernel build runs separately under build/decoder-research/
kernel-candidate; BUILD.json exists only after successful Image.gz/modules
completion. A running build or separately compiled PMC object must not be
reported as a complete decoder kernel or a flash-ready boot kit.


## Completed kernel/VM gate

The full7.3.3-shield-decoder Image.gz and modules build completed. Its configuration
has exactly two changes from the working candidate: Host1x enabled and the release
suffix. Both tegra-drm and Nouveau module versions match the new release. USB-root
configuration checks pass. This is separate from the coupled PMC/DT source fixes.

ARM64 QEMU virt boot with a disposable factory-root overlay reached the new
kernel, zero failed units and actual Jellyfin12.4.0 HTTP200, then cleanly powered
off with QEMU exit0. The first short readiness poll expired during clean-image
migrations, and its outer timeout ended that VM before manual poweroff; a fully
automated repeat passed at174.78s readiness. That emulation time is not a Shield
performance result. Both VMs are stopped. No decoder hardware was emulated and
no decoder module, firmware or kernel was installed on the running Shield.

Evidence:kernel-candidate/BUILD.json, CONFIG-MODULE-CHECK.json and
vm/HTTP-CHECK.json under build/decoder-research. A deployable decoder boot/root
module kit and its specific hardware approval are still future gates.


## First attended hardware decoder attempt — 2026-11-13

User confirmed decoder boot after approved recovery transition. Strict-key SSH
PASS:7.3.3-shield-decoder,rootrocmdline,Jellyfinbootmasked,matchingtegra module.
Initialfailedshield-capture-bootservice15stimeout (oldUSBunit) remediedwith
RAM-only60stimeoutoverride,restartPASS/zero failedunits. Sourcealready60s.
Bootlogs show EXT4 recoverycomplete BEFOREdriveractivation and damaged system+
userjournals rotated; rootfsck reports success,not proof priorcleanunmount.
Preserve this separate reboot/storage issue; norepair/vacuum/GPTwriteperformed.

Attended manual sudo modprobe --ignore-install tegra_drm PASS. Waitedforasync
registration:card1+renderD128,render sysfsowner /sys/module/tegra_drm. Nouveau
stillunloaded. Kernel initialized tegra1.0.0; SORmissingoutputdefinition noted
withdisplayheadsdisabled. No newIOMMUfault/reset/engine timeout inpostchecks.
CPU8framefixture smokePASS (1.56sincludingstartup,not throughput).
FirstVAAPIattemptfailedinitializationwithoutsoftwarefallback. Verboseprobe
foundJellyfinlibva2.24hardcodeddriverpaths ignoring LIBVA_DRIVERS_PATH;
Jellyfinupstreamdocker-build.sh explicitly patches this secure_getenv expression.
Local/private env LD_LIBRARY_PATH insufficient:ldd showedbundledJellyfinlibraries.
Per-testsubprocess LD_PRELOAD absoluteprivate libva/libva-drm/libdrm confirmed
lddusesprivatecopies; no global linker/package/library replacement.

Withprivateoverride,FFmpegVAAPI processEXIT0 and explicit hardwareframes+
hwdownload produced exactly8framemd5rows, but(size,hash)comparison FAIL against
CPUreference. STOPPEDfurthercodec/hardware submissionsatcorrectnessgate.
Noactualdecodedframehashesretainedbyoldgenericmismatch exception; donot invent
pixelcomparison/rootcause. Newsourceharnessprintsboundedactual/expected rows,
command+stderr onmismatch andhardware_verified:false forfuturedeliberatediagnosis.
Do notenableJellyfinacceleration/claimcorrectdecode/advanceH264/HEVC/benchmark.
No driverunload,reboot,clock/powerwriteornewflash. tegra_drm remainsloaded;
Jellyfinremainsintentionallybootmasked. Posttest44..44.5C,zero failedunits,
root2.7GiBfree. Host monitorsbounded;shortattemptlogs mayempty becauseSSH
monitor startupnotcompletedbeforerunended; postdmesg/temperaturechecks retained.
Evidenceprivate decoder-driver-activation,decoder-mpeg2-{cpu,vaapi,postcheck},
decoder-vaapi-init,decoder-private-vaapi-{smoke,postcheck}-20261113 logs.

Changed debian/decoder-smoke.py withperprocessprivateLD_PRELOAD andmismatch
receipts; newunitregressionverifiesno success on mismatch,retained hash/size
andstderr evidence,explicit hardwaredownload andunchangedparentenvironment.
Targeted2testsPASS. Initialfull83tests1error(bootcapturefakerootownership);
retrywithFAKEROOTDONTTRYCHOWN=1 running84tests, finalreceipt tofollow.
ImmutableWindowskitandreleasefiles unchanged; sourceharnessfix was executed
viaSSHstdin only. Needuserspace/outputdiagnosis next beforemorehardwaretests.
