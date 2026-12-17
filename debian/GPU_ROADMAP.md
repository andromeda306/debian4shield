# Current outlook — 2026-11-14

The current measurements and limits are in [H264_STATUS.md](H264_STATUS.md).
The older roadmap below is historical where it says hardware H264 is unproven.

H264 offload now works, but a useful server pipeline must avoid expensive CPU
reads and also encode the output. Native playback and server transcoding are
different workloads: playback can pass decoded device buffers to the display;
transcoding needs decode, conversion/scaling and an encoder. NVDEC/VIC are
specialized video blocks; shader rendering benchmarks do not measure their
capacity. Tegra shares physical DRAM, yet layouts, uncached CPU mappings, copies
and waits still incur substantial overhead.

Our short4K test measures27.4fps with frames on device versus13.1fps after the
best tested CPU download. No reliable full-transcode rate is proven. Improving
VIC's19.2MHz inherited parent is promising but remains a local proposal, not a
measured speedup. Longer term, correct buffer sharing into processing/encoding
is the useful route.1080p decode/download looks feasible;4K transcoding remains
uncertain until hardware encoding and shared-buffer interoperability work.

NVIDIA's R32.7.4 Jetson example explicitly demonstrates decode-to-EGL with no
extra memory copy and DMA-BUF capture buffers:
https://docs.nvidia.com/jetson/l4t-multimedia/l4t_mm_00_video_decode.html
That supports the pipeline design, not compatibility of Jetson libraries with
this Debian/mainline Shield or a measurement of Shield Android internals. The
native stack's expected advantage is mature integration and buffer handling;
we have not instrumented Android to assign a numerical performance gap.

GPU research is paused while the user prepares to deploy the consolidated image.

---

# Shield GPU and multimedia research

## Live prerequisite review — 2026-11-08

Read-only execution of `gpu-preflight.py` on the actual running Shield found
the GPU node disabled, Nouveau kernel-blacklisted, no render node, and all 15
GM20B firmware files absent. This is deliberate diagnostic isolation plus a
missing userspace prerequisite, not evidence of a newly observed GPU crash.
The live DTB already describes the fuse clock. The exact matching 7.3.3 source
already includes the project's fuse-clock and cache/synchronization patches.
Do not reapply old research patches or copy their old live-state claims here.

`prepare-gpu-firmware.py` authenticates Debian trixie's InRelease with the
archive keyring, verifies Packages.xz and package size/SHA256, and extracts
firmware on the host without running maintainer scripts. The verified package
is firmware-nvidia-graphics 20250410-2, SHA256
`1ec5cf5a9532e1b93bd927c8085c4026abb61cd40ef899785de0fa7d37f49643`.
All 15 requested GM20B files are present. `make-gpu-firmware-addon.py` exports
only those blobs, provenance and license, dereferencing Debian's sibling gm200
deduplication symlinks within the authenticated extraction. About 164 KiB of
firmware replaces the need to ship the entire unrelated GPU firmware package.
The addon is staged only; it neither enables drivers nor proves they work.

`build-mesa-isolated.sh` replaces the Arch makepkg dependency with a native or
cross Meson build into a private prefix, preserving all seven project patches.
It disables X11/Wayland, Vulkan, LLVM, VA-API and Rusticl for the initial
EGL/GLES/Nouveau/Tegra path. It never installs globally or runs ldconfig.
`prepare-gpu-sysroot.py` authenticates Debian ARM64 development libraries for
cross compilation; no ARM64 execution or Shield testing is implied by a build.

`gpu-headless-check.c` is an optional, manually invoked known-answer test on
an explicit render node. It avoids KMS/display ownership, refuses software or
non-GM20B renderers, and checks 32 repeated RGBA clear/readbacks. Its separate
`--software-check` mode validates the harness on a host/VM and reports that
hardware is NOT verified. It does not test shaders, compute or video codecs.
Run it under a timeout only after an attended, controlled driver bring-up.

The current kernel's `module_blacklist=nouveau` prevents a simple manual module
load from enabling this boot. A separately reviewed boot profile and optional
rootfs driver guard are needed for an attended experiment. Do not remove the
blacklist globally, force-bind the disabled node, use raw register probes, or
load the historical gpu-power-probe module on the working server. New recovery
flashing still requires explicit approval. Keep the working headless image and
matching stock recovery available before testing. Existing thermal monitoring
continues without GPU workloads or control changes.

Next experiment: verify firmware and isolated ARM64 library dependencies,
prepare a distinct GPU-test boot/rootfs pair with automatic Nouveau loading
blocked in modprobe configuration, review its DTB delta, then obtain approval
for the specific hardware change. Confirm driver initialization and render node
before the short headless test; inspect faults/thermals before increasing work.
Hardware video decoding/encoding remains a separate unimplemented pipeline.

2026-11-06. Hardware video acceleration is not enabled in the server image.
The goal is to use GM20B where it helps, while maintaining a working SSH/server
baseline. Graphics/compute and the separate NVDEC/NVENC video engines require
different software interfaces; success in one does not establish the others.

## Ranked avenues

| Path | Verified evidence | Next acceptance gate |
|---|---|---|
| Patched Mesa tegra + nouveau OpenGL/EGL | Upstream demonstrated accelerated rendering; seven patches apply cleanly to the pinned source | Build isolated ARM64 Mesa, then confirm GM20B renderer and correct headless EGL rendering |
| OpenGL ES compute shaders | Mesa tegra forwards compute-state/grid/shader-buffer/barrier operations to nouveau | ES 3.1+ context, known-answer SSBO compute test, repeated cache-coherency and stability tests |
| Rusticl OpenCL | Gallium-based route exists; not built by upstream recipe, which disables LLVM | Build with matching LLVM/libclc/SPIR-V/Rust dependencies, enumerate GM20B, run correctness tests before performance |
| Mainline host1x NVDEC | Current Linux source includes tegra210-nvdec and firmware request nvidia/tegra210/nvdec.bin | Valid firmware, usable host1x userspace interface, codec implementation and FFmpeg/Jellyfin integration |
| Proprietary L4T multimedia/CUDA | User-supplied R32.7.6 T210 BSP contains multimedia/3D/CUDA packages | Separate downstream kernel/ABI port and Shield board support; not drop-in mainline libraries |
| NVK Vulkan / Vulkan Video | Pinned Mesa excludes Tegra by default; latest docs expose experimental controls | Research only; enumeration override is not proof of correctness or a usable video path |
| Remote transcoding | Could offload work to another server | Optional fallback only; does not exploit Shield GPU or prove Shield superiority |

For a headless server, EGL/compute does not inherently require a desktop.
Prioritize a small headless test over installing a full GUI.

## Mesa source results

Pinned source: Mesa 26.2.5, SHA256
`794b3d1729075dae7ebd47c7283b7ca0cdb5dec668f7f11cc0a5d82f6138a0a5`.
All seven patches under patches/mesa apply with `patch --batch --fuzz=0 -p1`.
Results and patch hashes: `build/mesa-audit/patch-results.json`.
This is patch applicability, not successful compilation or GPU execution.

The Arch recipe selects tegra/nouveau/softpipe, disables Vulkan, LLVM and VA-API,
and builds desktop EGL/GL/GLES support. It must be replaced with a Debian build
recipe, not run through makepkg on Debian. Keep the fixes even for headless EGL:
resource wrapping, framebuffer operations and synchronization still matter.

Mesa's tegra_context.c forwards compute state, launch_grid, shader buffers and
memory barriers; tegra_screen.c copies the GPU compute capabilities. This is
a concrete reason to test ES compute before attempting the larger OpenCL stack.
It is not a correctness claim about GM20B execution.

In nvk_physical_device.c, nvk_is_conformant rejects non-discrete devices;
nvk_create_drm_physical_device rejects these unless the developer override is
set. Current Mesa documentation describes Tegra-specific coherent-map debugging
and experimental video. Therefore "unsupported by default, experimental and
unverified" is more precise than "there can never be Vulkan on Tegra."
Do not enable the override or Vulkan Video for production.

Rusticl needs LLVM/libclc, matching SPIR-V LLVM translator, Rust and bindgen.
Its documented opt-in reflects remaining stability issues. Before integrating
it into Jellyfin, prove supported operations, actual GPU execution and benefit
for a specific task; OpenCL presence alone does not enable video codecs.

## Mainline video gap

The checked Linux source contains drivers/gpu/drm/tegra/nvdec.c and T210 nodes;
the DRM module includes nvdec.o. The built configuration disables
CONFIG_DRM_TEGRA_STAGING (the userspace HOST1X interface), and the current early
firmware inventory supplies XUSB/Wi-Fi, not NVDEC firmware. Do not infer a usable
decoder from a DT node or driver alone. CONFIG_VIDEO_TEGRA_VDE is disabled and
is a different driver, not a one-switch solution for this pipeline.

No tegra210 NVENC implementation was found by compatible-string search under
the checked kernel drivers. Standard FFmpeg NVENC/CUDA options are not evidence
that Jetson/Shield's legacy multimedia interfaces are supported.

## L4T archive findings

Both received archives were traversed and hashed, with selected packages/source
archives extracted as data. No maintainer script, installer or flashing utility
was executed. Provenance: [NVIDIA_DOWNLOADS.md](../AGENT/NVIDIA_DOWNLOADS.md).

- BSP: kernel 4.9.337-tegra and 32.7.6-20241104234540 ARM64 packages.
- Multimedia depends on version-coupled L4T core/CUDA/multimedia-utils and an
  older desktop/multimedia dependency set, including libpcre3.
- Core's preinst checks the SoC and boot-control state. Passing that check would
  not establish Shield board or mainline kernel compatibility.
- The 3D package postinst changes EGL library configuration and runs ldconfig.
  Installing these packages could replace the working graphics path.
- NVIDIA V4L2 source names `/dev/nvhost-nvdec`, `/dev/nvhost-msenc` and VIC;
  it uses NvBuffer/NvBufSurface APIs. These are not the mainline DRM render-node
  interface. A container cannot manufacture absent kernel interfaces.
- R32.7.6 is NVIDIA's final R32/JetPack 4 release, based on Ubuntu 18.04. It
  supports TX1/Nano, not an official Shield Linux BSP. Its legacy/EOL status is
  a material maintenance cost for an always-on server.

Jellyfin-FFmpeg PR #653, "Add Nvidia Jetson support", was open and unmerged
when checked through GitHub's API. Its author describes testing on Jetson NX,
not this T210 Shield. It is a useful reference, not available verified support.
Snapshot: `build/nvidia-research/jellyfin-pr653.json`.

## Experiment isolation and proof

Keep optional GPU libraries in a separate staging root/prefix, with per-command
library/driver selection and a known-good baseline. Do not globally alter the
dynamic linker or Jellyfin environment. Preserve SSH/network access while GPU
tests run. Do not auto-overclock GPU/EMC or use raw MMIO writes.

Run `bash debian/gpu-inspect.sh` for inventory after a controlled hardware boot.
It avoids the known-broken powergate debugfs reader. Missing commands and failed
probes are reported, not called passes. It does not enable acceleration.

Required proof for each claimed capability:

1. Correct device/renderer: GM20B/nouveau, not llvmpipe/softpipe/lavapipe.
2. Known-answer output, repeated transfers/barriers, and no GPU/IOMMU faults.
3. For video: supported codec/profile/bit-depth plus actual frames decoded or
   encoded through the device; compare output to a CPU reference as appropriate.
4. Measure CPU/GPU load, memory, temperature, power and sustained throughput.
5. Verify the exact Jellyfin-generated command and actual client playback path.
6. Repeat under server load and over a long soak before making it the default.

CPU-only virtualization can validate packaging and failure handling, not these
hardware execution requirements. A full optional Mesa/OpenCL/downstream port
remains further engineering work; it is not a gate for first Direct Play boot.

## Primary references

- [Mesa NVK](https://docs.mesa3d.org/drivers/nvk.html)
- [Mesa Rusticl](https://docs.mesa3d.org/rusticl.html)
- [NVIDIA R32.7.6](https://developer.nvidia.com/embedded/linux-tegra-r3276)
- [NVIDIA legacy multimedia guide](https://docs.nvidia.com/jetson/archives/l4t-archived/l4t-3276/Tegra%20Linux%20Driver%20Package%20Development%20Guide/multimedia.html)
- [Jellyfin-FFmpeg Jetson PR](https://github.com/jellyfin/jellyfin-ffmpeg/pull/653)
- [Jellyfin NVIDIA acceleration](https://jellyfin.org/docs/general/post-install/transcoding/hardware-acceleration/nvidia/)


## 2026-11-08 preparation result

Native and AArch64 isolated Mesa builds and packaged software-only QEMU harness
PASS. Verified GM20B-only firmware and optional private libraries/test addon are
prepared. supported-gpu-test payload host check proves only GPU-status/bootargs
delta, same U-Boot/kernel/initramfs; automatic aliases remain blocked. Nothing
was installed/loaded on the live GPU. The server refactor keeps GPU disabled.
Actual CPU/media results are in MEDIA_PERFORMANCE.md; they are not GPU proof.


## 2026-11-09 staging update

Static firmware/private Mesa/probes and manual-load guard now installed live.
GPU remains disabled and Nouveau unloaded; Jellyfin HTTP readiness unchanged.
Explicit software-only shader checks pass on native/QEMU/actual ARM64. The
attended hardware kit and procedure are in GPU_SESSION.md; benchmark scope and
upstream comparison in GPU_BENCHMARKS.md. No GPU-test flash is authorized yet.


2026-11-09 GPU HARDWARE VERIFIED (short tests): approved GPU-test recovery
flashed by user, booted existing USB, manual Nouveau load successful. Actual
NV12B renderer passes32clearreadbacks and repeatedBT709shaderknownanswers.
1080p filterstage~41fps;4K->1080p25..27fps (CPUupload/fullRGBAreadback included).
Realcompressedinput CPUdecode->GPUfilter functionalPASS bothclips, overallonly
~10.6/12.9fps shortcold/warmmixedruns; no codecacceleration/speedup/soakclaim.
Peak49.5C,no newGPUfaultobserved. Set GBM_BACKENDS_PATH to private lib/gbm;
compileddefaultpointsathost and LD_LIBRARY_PATH alone is insufficient.
GPU currentlyloaded;Jellyfin runtime-masked by testboot intentionally. NoGPU
unload/clockchanges/newUSBwrite. CurrentuserjournalverifyPASS;earliercorruption
warningcauseunresolved. Knownhardwarepoweroffhangpersists. See latestledger.
