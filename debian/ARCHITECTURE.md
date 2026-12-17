# Debian port structure

C1/C2 package prototype now exists under [appliance/](appliance/README.md):
standard-path ARM64 platform/profile debs, explicit version/source inventory,
conffile/reproducibility tests and disposable ARM64 dpkg/service acceptance.
The legacy image workflow below remains active until full component/first-boot/
state migration integration; no atomic updater is implemented.

The proposed completion/packaging/state/atomic-update design is in
[APPLIANCE_LIFECYCLE.md](APPLIANCE_LIFECYCLE.md). It describes future work;
the staging/addon architecture below is the currently implemented mechanism.

The Debian layer owns the operating system, packaging and validation. The
upstream `kernel/`, `patches/`, `tools/` and selected `scripts/` remain the
hardware-support base. Arch package recipes are reference material, not Debian
installation paths. Existing command paths remain compatible.

## Build and verification

- `config.sh` is the single boot-profile table. The default is
  **supported-poweroff-test**, using the a04 PMIC power-off kernel/module cache.
  This kernel completed one physical power-off; repeated clean storage cycles
  remain pending. `supported-headless` is the preserved original fallback.
  `supported-terminal` adds intrusive bring-up diagnostics; `supported-gpu-test`
  is an isolated experiment. Legacy profiles remain explicit comparisons.
- `build-boot.sh` orchestrates the existing U-Boot/kernel/FIT builders. Profiles
  derive their kernel builder, source/output and module cache from one family
  selection; rootfs and payload share that selection.
- `shield_build/` contains host-only integrity, signed Debian repository and
  bounded FDT helpers. Command scripts import libraries, not each other.
  Artifact verification remains enabled under `python -O`.
- `stage-runtime.sh` applies the runtime overlay, verifies the native helper,
  and configures resource policy. Bootstrap and remix use the same staging path.
  `configure-resources.sh` changes only a staged root, preserves custom logging
  settings and never installs machine identities or enables hardware.
- `prepare-vm.sh` stages kernel-matched modules, the console addon and explicit
  Wi-Fi firmware allowlist. `INPUT-SHA256.json` records its frozen inputs.
  `DEBIAN_VM_DIR` selects an isolated directory inside `build/`; old VMs and
  reviewed releases are preserved.
- `verify.sh` runs local regression checks. `--payloads` also checks the prepared
  headless/GPU/decoder/poweroff image structures. It never launches a VM, connects to a device,
  downloads packages or authorizes a write. Cached Debian signatures are checked
  offline when the cache is available. Run in a shell permitting loopback and
  PRoot ptrace for the corresponding integration tests.

## Runtime

- `overlay/` contains the small deployed system policy. `rootfs/` contributes
  the hardware thermal guard. Host build libraries/tests never enter the image.
- `web-console/server.py` owns HTTP authentication, sessions and PTYs.
  `system_info.py` coalesces dashboard requests; `network_info.py` reads sockets,
  routes and neighbours; `console_process.py` bounds diagnostics to 2 MiB and
  reaps timed-out/cancelled subprocesses. Assets and dependencies remain local.
- One information snapshot is shared by all browsers for five seconds. Socket
  and neighbour lists are capped. No network scan, reverse lookup, root helper
  or Jellyfin API key is needed for the connection panel.
- `media_storage.py` owns separate-drive identification and UUID checks. The
  protected media underlay and per-connection Samba check prevent missing-media
  writes from falling through onto root.
- Resource limits are documented in [RESOURCE_POLICY.md](RESOURCE_POLICY.md).
  Diagnostic services remain separate from normal server operation.

## Promotion boundaries

Source checks, local tests, ARM64 VM checks and physical Shield checks are
different evidence. No build or verifier flashes a device. A new image must
start from a clean archive, never a clone of live keys, IDs, credentials,
journals, Samba state or registered media UUIDs. GPU experiments do not promote
themselves into the headless default. Actual kernel, firmware, recovery or disk
writes retain their separate approval requirement.

## Current supported entrypoints

Use `build-boot.sh` for the selected profile, `build-prepared-image.sh` for the
clean USB filesystem, `check-prepared-image.py` for archive/filesystem checks,
`verify-prepared-vm.py` for disposable VM boots, and `prepare-server-release.py`
for packaging. The latter consumes the test log from that build directory.
Older prepare-release/reviewed-release and addon/session builders remain explicit
research/recovery tools; they are not extra stages of the normal server build.
Do not remove them merely because they predate the current entrypoints: they
retain distinct rollback, signed-dependency or hardware experiment evidence.

Each newly prepared image stores its decoder-payload-manifest.json beside its
archive. Offline checks use this frozen input rather than a dated release path.
Older build directories can provide --decoder-manifest explicitly. Critical
checks use unconditional require/checked helpers and remain active under -O.

This refactor changes host orchestration and documentation. It does not silently
rewrite reviewed releases, rebuild kernels, merge decoder and PMIC experiments,
remove firmware, or delete backups. Diagnostic services are already excluded
from normal activation except bounded boot/shutdown evidence and thermal/storage
protection. Optional decoder modules and private libraries remain inert.
