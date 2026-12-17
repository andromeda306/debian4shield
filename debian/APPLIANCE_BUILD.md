# Package-owned appliance prototype

The four ARM64 packages are `shield-platform`, `shield-console`,
`shield-media-runtime` and `shield-appliance`. `appliance/full.json` defines their
versions and exact addon/license input hashes. This is a local prototype;
previous released images and the running Shield are unchanged.

`build-appliance-packages.py OUTPUT --manifest debian/appliance/full.json`
requires six explicit `--input NAME=PATH` arguments: `console`, `media`,
`ffmpeg-source`, `x264-copyright`, `drm-copyright`, `nvdec-header`. Missing or
changed inputs fail before output creation. Input archives are not downloaded
implicitly. `BUILD.json` records source and binary input hashes. Components use
vendor paths under `/usr`; operator configuration remains dpkg conffiles.

`prepare-appliance-bootstrap.py --help` describes the next input preparation
step. It checks matching kernel/modules and allowlisted firmware, and produces
an explicit kit. `verify-prepared-vm.py BASE_IMAGE OUTPUT --profile vic
--bootstrap-appliance KIT` uses a disposable ARM64 VM to create a new mmdebstrap
root from signed Debian/Jellyfin repositories. BASE_IMAGE supplies only the VM
builder environment; its filesystem is not cloned into the new root. Package
versions and repository index hashes are recorded. Reviewed factory-only
transforms bound vendor logrotate/Jellyfin settings; these are local conffile
changes rather than overlapping package ownership. Repository resolution is
current, not a fully snapshot-pinned reproducible OS build. Native bootstrap,
fresh-root boot and physical acceptance have separate results.

## Boot console

On the Shield, U-Boot reads the Linux command line from the FIT device
tree. With the reviewed eMMC and USB rescue boot images available, run
`python3 debian/prepare-boot-console.py build/boot-console/candidate` from
the repository root. Use a new output directory and put the build's
`mkbootimg`, `unpack_bootimg`, `mkimage` and `fdtput` on `PATH`.
The command creates two candidates and records their hashes and root selectors
in `BOOT-CHECK.json`. The eMMC candidate selects `PARTLABEL=UDA`. The USB
candidate selects `PARTLABEL=darcy-root`. Use the storage-specific deployment
and rollback procedure in [INTERNAL_STORAGE.md](INTERNAL_STORAGE.md).

```text
loglevel=5 printk.time=1 systemd.show_status=yes systemd.log_color=1 systemd.status_unit_format=description
```

The screen shows timestamped kernel warnings and errors, followed by colored
systemd status with readable unit descriptions. Use `journalctl -b -k` for
the full kernel log or `journalctl -b` for the boot journal.

The factory root installs Debian's console font support and applies Terminus
12×24 when console-setup starts. The built-in Terminus font covers early boot,
and the console retains the firmware's HDMI mode. The tty1 login prompt
preserves the preceding messages. To change the font on a running installation,
run `sudo dpkg-reconfigure console-setup` and select **Terminus** and **12x24**.

The initial profile retains the approved temporary `shield` / `shield` bring-up
access. No reusable login keys, SSH host keys, machine identity or initialized
Jellyfin database belong in the factory archive. Production provisioning is a
separate incomplete gate. First-boot application setup writes missing defaults
atomically and preserves existing operator settings; it does not migrate an
application database. Kernel/modules/firmware are separate checked inputs.

The full image profile builds the Jellyfin launcher and adapter from the
repository. Their hashes are recorded in the package receipt and the runtime
manifest. The existing locked media archive supplies the native binaries and
libraries, which are imported byte for byte. The dev5 full image profile therefore
includes [multichannel AAC routing](MEDIA_PERFORMANCE.md#surround-sound) with
the existing input kit. Included license
texts and provenance do not replace the requirement to supply complete matching
corresponding source before distributing GPL binaries. The host build still
needs those reproducible media/console input recipes and dependency snapshots.

# Offline state preparation

`prepare-appliance-state.py --help` exposes explicit offline snapshot and
restore-stage operations. Inputs/outputs must be under the repository's build
area. The reviewed `appliance/state-policy.json` limits state to 128 MiB/4096
files and enumerates configuration, application, networking and identity paths.
Logs, caches, transcodes and media are excluded. Snapshots are private, hashed,
and record ownership; staged restoration does not alter the source or a target
root. Exact installed application-version matching is required. SQLite backups
normalize committed WAL state in a private copy and undergo quick_check.

Selected administrator metadata and authorized public keys are retained privately,
without copying whole account databases or login private keys. Staging refuses a
different target name/UID/GID/primary group or missing supplementary groups.
Package inventories support conservative three-way configuration selection:
retain new defaults when untouched, preserve source operator changes when only
those changed, and stop for a simultaneous default/operator change. Unowned
configuration still needs explicit policy review.

This is not a deployable migration: password/group application, manual resolution
of conflicting conffiles, persistent mount layout, target ownership application,
database upgrade/downgrade policy and activation remain incomplete. Never use
whole passwd/shadow copies to transfer one appliance account.

# Signed-update laboratory

`prepare-rauc-vm.py` generates disposable signing keys and dummy ext4 bundles
under build only. `verify-prepared-vm.py ... --rauc-test FIXTURES` can exercise
RAUC in an isolated ARM64 VM with loop-backed dummy slots. Test keys never ship
in an image. The VM explicitly identifies its lab slot; no Shield boot selector
is implemented. Plain signed bundles are used because the tested Shield kernel
lacks dm-verity. Successful installation into an inactive dummy slot does not
prove boot trials, full OS/database rollback or survival of a physical power cut.
RAUC is not enabled on the Shield or in the factory profile.

The lab backend keeps a committed slot and a candidate in a separate
journaled filesystem. It persists a one-attempt trial and binds confirmation
to its boot identity. A fresh boot identity after a failed trial selects the
committed slot. A repeated lookup in the same trial returns the same choice.
The RAUC interface reports a pending candidate as selectable, so the boot
state reported to RAUC is distinct from application health. The lab harness
supplies synthetic boot identities, with real early boot and health marking
still to implement. [RAUC custom backend interface](https://rauc.readthedocs.io/en/stable/integration.html#custom-bootloader-backend-interface).

`verify-rauc-boot-vm.py` adds a separate five-boot rehearsal using the
same selector with the kernel's real boot IDs. Its initramfs switches
into one of two read-only ext4 roots and bind mounts that root's
versioned state. Each B attempt uses a fresh database directory so the
previous attempt's rollback journal or WAL stays with its database.
On the interrupted B trial QEMU is killed after the SQLite fixture
migrates. The following boot returns to A and its original database.
A second B trial confirms its boot ID and persists
across another boot. This experiment uses fixture roots with a shared
kernel. Combining signed install with production roots, Jellyfin
service health and watchdog fallback remains a separate step.

```bash
python3 debian/verify-rauc-boot-vm.py \
  --kernel build/ci-sdk-validation/kernel/arch/arm64/boot/Image \
  --sysroot build/vic-research/image/stage \
  --output build/atomic-updates/root-boot-isolated
```

### Signed update rehearsal with full appliance roots

`verify-rauc-appliance-vm.py` takes two checked factory archives, a paired
kernel and its OverlayFS module, host RAUC tools and an offline directory of
Debian ARM64 RAUC packages with their missing dependencies. It signs the B
filesystem with a disposable key and starts one QEMU process with networking
disabled. Each reboot uses a disposable writable overlay over the selected
appliance filesystem. The guest sees the test certificate and signed bundle.
The signing key stays in the private host work directory.

The first A boot checks Jellyfin and stages a signed RAUC installation into B.
The first B boot deliberately masks Jellyfin and leaves the candidate
unconfirmed when HTTP health fails. The next boot returns to A and compares
its frozen database hashes before starting systemd. A reinstalls B with fresh
cloned Jellyfin data and configuration. The second B boot checks both Jellyfin
HTTP endpoints and SQLite integrity before calling RAUC mark-good. A final
reboot checks that B stays committed and that Jellyfin retains its server ID.
`APPLIANCE-UPDATE-CHECK.json` records the boot IDs and slot digests.

```bash
python3 debian/verify-rauc-appliance-vm.py \
  --root-a build/appliance-20261118/bootstrap-native/exchange/rootfs.tar \
  --root-b build/boot-console/final-factory/vm/exchange/rootfs.tar \
  --kernel build/ci-sdk-validation/kernel/arch/arm64/boot/Image \
  --overlay-module build/ci-sdk-validation/modules/usr/lib/modules/7.3.3-shield-vic-test/kernel/fs/overlayfs/overlay.ko \
  --tools-root build/appliance-20261117/rauc-host/root \
  --rauc-debs build/atomic-updates/appliance-input/offline \
  --output build/atomic-updates/appliance-rehearsal
```

To prepare the offline directory, extract `var/lib/dpkg/status` from each
factory tar and use it as `Dir::State::status` in a simulated APT install of
`rauc rauc-service` with `APT::Architecture=arm64` and
`--no-install-recommends`. Download the packages listed on the `Inst` lines
from signed Debian trixie APT metadata. The host RAUC directory contains the
host executable and its `mksquashfs` dependency.

This uses a shared kernel and matching Jellyfin versions. A real Jellyfin
schema upgrade, watchdog-triggered rollback and power cuts during a slot
write remain separate checks.

## Checked factory refresh and private candidate packaging

A clean mmdebstrap build is the default. During development,
`prepare-appliance-bootstrap.py --factory-base ARCHIVE ...` can explicitly reuse
an uninitialized factory archive that passes package/identity/database checks
and matches the kernel. This does not accept a live USB backup. The native VM
extracts it into a separate root, installs the new versioned packages, rechecks
signed APT dependencies, sanitizes identities and exports it again. Receipts
record the parent factory/archive hash and `verified-factory-refresh` mode;
this is not reported as another from-scratch build or a state migration.

`prepare-appliance-release.py --image IMAGE_DIR --vm VM_EVIDENCE --bootstrap
ASSEMBLY_EVIDENCE --packages PACKAGE_DIR --tests TEST_LOG` packages the private
candidate only after archive/filesystem, exact-image VM, package and reviewed
SOR-isolated server boot-payload checks. The Windows verifier and complete artifact hashes
are included. Debian package filenames are kept inside appliance-packages.zip;
no installer runs automatically. This command never writes a device.

### HDMI payload selected for the next release

As of2026-11-18 the release stager requires the hardware-tested
`supported-vic-bootfb-test` payload and validates it using
`check-vic-server-payload.py --bootfb`. Build it with
`bash debian/build-boot.sh supported-vic-bootfb-test` before release staging.
The bundle still names it `boot-hevc-server.img`; the SOR isolation preserves
boot-framebuffer HDMI while leaving the VIC kernel unchanged. The legacy
server checker remains available without --bootfb for rollback verification.
Existing immutable release bundles have not changed. Fresh dev4 bundle
`shield-appliance-20261118T131301Z` now distributes these fixes and Realtek
firmware. It passed clean bootstrap, offline, local and exact-image VM checks;
physical deployment and shutdown durability acceptance remain open.

Snapshots containing Jellyfin state record the source Jellyfin service UID/GID.
Restore staging requires matching IDs in the target root. If the IDs differ,
ownership migration needs separate review. Recreate older snapshots that lack
the recorded IDs from their offline source before staging Jellyfin state.

The local release stager and CI image publisher include `SBOM.cdx.json` in
their checksummed bundles. Its CycloneDX 1.6 inventory covers installed dpkg
package versions and the boot payload, and identifies the exact USB image by
SHA-256. Embedded components, license data and the dependency graph are
incomplete.
