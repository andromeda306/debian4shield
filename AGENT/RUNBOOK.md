# Current package-owned appliance workflow — 18 November 2026

Read [STATUS](STATUS.md), [RECOVERY](RECOVERY.md) and
[the acceptance matrix](LATEST_BUILD_ACCEPTANCE.md) before acting.
Build instructions: [APPLIANCE_BUILD.md](../debian/APPLIANCE_BUILD.md).
Hardware follow-up: [HDMI_DURABILITY_FOLLOWUP.md](../debian/HDMI_DURABILITY_FOLLOWUP.md).

Current root release is`shield-appliance-20261117T225250Z` (dev3). Current live
recovery payload is`boot-uboot-darcy-supported-vic-bootfb-test.img`; kernel/modules
remain7.3.3-shield-vic-test. SSH, web8080 and Jellyfin8096 are available.
New verified dev4 bundle:`build/releases/shield-appliance-20261118T131301Z`.
Windows Downloads ZIP is available; physical dev4 deployment is pending.

For the next release, build the bootfb payload using the existing local host
tools on PATH, then validate it:

```bash
bash debian/build-boot.sh supported-vic-bootfb-test
python3 debian/check-vic-server-payload.py --bootfb
bash debian/test.sh
```

Use the package/bootstrap/image/exact-image VM sequence in APPLIANCE_BUILD.md.
`prepare-appliance-release.py` requires explicit validated inputs and now selects
this HDMI-preserving payload as`boot-hevc-server.img`. Do not reuse a VM receipt
from another root image or assume a successful package build is a Shield boot.
Existing bundles remain immutable; preserve their rollback artifacts.

Shutdown write durability is the active blocker. Keep the running Shield up;
only an explicitly approved attended cycle may interrupt it. Compare retained
canary/closed-journal hashes and capture final console lines at the next cycle.
Windows Fastboot and physical USB writes belong to the user under exact approval;
never use fastboot boot, DTB/internal partition flashing or internal userdata.

The older consolidated/overlay runbook below is historical reference, not the
current packaged-release procedure.

---

The lower-level notes below are historical. Their older artifact names and a08
release procedure are not the current deployment path.

# Local preparation runbook

Run from repository root. These commands build/test local files; none flashes a
device or writes a physical disk. Upstream install/update scripts are excluded.

## Ordinary configured Debian WSL terminal

```bash
debian/host-setup.sh --install
debian/preflight.sh
debian/build-boot.sh uboot
debian/build-boot.sh kernel
debian/build-boot.sh payload
debian/build-rootfs.sh --build
debian/test.sh
python3 debian/artifact-report.py
python3 debian/artifact-report.py --verify
```

Rootfs bootstrap on x86 requires ARM64 binfmt plus functioning subordinate
UID/GID mappings. This Codex environment lacks those and cannot supply an
interactive sudo password. Missing tools were instead downloaded as Debian
packages and extracted into ignored `build/host-tools/root`, without host
installation. Tests discover those tools automatically. Builds can use:

```bash
export PATH="$PWD/build/host-tools/root/usr/bin:$PATH"
export PYTHONPATH="$PWD/build/host-tools/root/usr/lib/python3/dist-packages"
export LD_LIBRARY_PATH="$PWD/build/host-tools/root/usr/lib/x86_64-linux-gnu"
```

Use appropriate execution/network approval when the sandbox blocks package
downloads, fakeroot, ptrace or VM networking. Do not infer a tool failure is an
image failure without checking the execution environment.

## Existing validated archive -> ext4

```bash
debian/make-rootfs-image.sh
```

Requires `build/debian/rootfs.tar`; refuses an existing final image. Preserve
an old image under a distinct filename before a deliberate rebuild. Defaults:
at least 4096 MiB, plus calculated Jellyfin headroom. Filesystem population uses
fakeroot, preserving numeric owners without mounts or disk devices.

## Native ARM64 build VM fallback

See `debian/prepare-vm.sh`, `run-vm.sh`, `vm-guest.sh` and DEBIAN_PORT.md. The
official Debian generic ARM64 cloud base is in `build/debian-vm/base.qcow2`,
SHA512-checked against Debian's HTTPS listing. Its virtual work disk is separate.
Shared-file archive/image I/O proved slow. The completed archive was copied to
`build/debian/rootfs.tar`; final ext4 population was done natively on the host.
The builder VM has been shut down. Partial duplicate output is not final evidence.

## Direct image smoke VM

The default uses the actual target kernel Image plus the firmware-only system
initramfs on QEMU virt. The Shield DTB/cboot/hardware are not emulated. Generic
6.12.115 comparison inputs remain available with DEBIAN_SMOKE_KERNEL=generic.

```bash
debian/smoke-vm.sh --prepare
debian/smoke-vm.sh --run > build/debian-smoke/console.log 2>&1
```

Preparation creates regular GPT disk/overlay files and separate public-key
provisioning media. It refuses an existing test disk. `DEBIAN_SMOKE_NAME` can
select a separate `build/<name>` attempt. Current `build/debian-smoke` is a
symlink to `debian-smoke-initial`; the first attempt is `debian-smoke-undersized`.
The default image and rootfs tar are never personalized by the VM.

```bash
curl -fsS --max-time 10 http://127.0.0.1:18096/System/Info/Public
ssh -p 22222 \
  -o UserKnownHostsFile=build/debian-smoke/known_hosts shield@127.0.0.1
```

Use `StrictHostKeyChecking=accept-new` on the first connection to a newly
prepared disposable attempt. Default bring-up mode uses password shield/shield without provisioning media.
The generated login key is only used for production-mode provisioning tests,
never included in reusable images. After checks:

```bash
ssh -p 22222 \
  -o UserKnownHostsFile=build/debian-smoke/known_hosts \
  shield@127.0.0.1 'sudo -n systemctl poweroff'
```

## Windows later

`debian/windows/Inspect-Shield.ps1` is read-only; `Verify-Artifacts.ps1` checks
local files. Neither has been validated on Windows yet. No flash procedure is
authorized or supplied. Read RECOVERY.md before any device operation.

## Stage reviewable release files

After the suite passes, refresh and verify the artifact report:

```bash
python3 debian/artifact-report.py
python3 debian/artifact-report.py --verify
python3 debian/prepare-release.py
```

This stages regular files under build/releases/<UTC timestamp>, with checksums
and deployment/research notes. It refuses to overwrite an existing directory.
No disk/device access occurs. The result remains experimental and a08-labelled;
read debian/DEPLOYMENT.md before selecting any hardware operation.
