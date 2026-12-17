# Completion contract and appliance lifecycle

Design proposal and implementation queue, 2026-11-17. This is not implemented
A/B support, deployment approval or a claim of power-loss-safe updating.
Debian 13 ARM64 on internal eMMC is the deployment target. The external
slot design below remains a prototype. See the
[internal storage update path](INTERNAL_STORAGE.md#updates-after-installation)
for the single-root installation and its recovery path.

## What complete should mean

A supported appliance can be installed from one identified release, configured
once, updated and recovered without knowing the research history or replaying
manual patches. Its advertised media workloads work in the user's Android TV
client, and its configuration/media survive replacement of the OS.

The core appliance release and advanced media capabilities have separate
acceptance matrices. Keep HDR tone mapping and hardware encoding explicit TODOs;
neither may be described as delivered. Closing the whole requested roadmap
requires delivering them or the user's explicit acceptance of a reduced scope.
Do not turn experimental GPU research into a dependency of routine recovery.

## Starting gaps and current closure

- Legacy `stage-runtime.sh` and `build-vic-image.sh` retain the earlier overlay
  and cached factory-tar workflows for old releases. The new full.json prototype
  packages platform/console/media/profile and bootstraps a fresh ARM64 root from
  signed repositories. Its archive, ext4/GPT and generic ARM64 first boot passed.
  Exact local addon/firmware inputs are still required: source-to-addon recipe
  closure, complete corresponding source, historical repository snapshots and
  hardware packaging remain release gates. See APPLIANCE_BUILD.md.
- `make-usb-image.sh` builds one ext4 partition named darcy-root. Both
  `debian/config.sh` and generated fstab require PARTLABEL=darcy-root.
- The installed HEVC updater stages a version directory and replaces a symlink.
  This is component activation, not an OS/database/kernel transaction; it also
  needs explicit durability review before promising power-cut atomicity.
- Factory images deliberately exclude live state. Reimaging is consequently not
  an upgrade that preserves Jellyfin users/libraries, networking and identity.
- The recovery-slot boot payload and external root are separate artifacts.
  Kernel/module pairing is checked, but there is no demonstrated automatic
  A/B boot selection, attempt accounting or OS rollback on this Shield.
- VM checks do not prove cboot behavior, physical storage durability or automatic
  restart after a failed boot. Current physical-write restrictions still apply.

## Recommended direction

Keep Debian and systemd. Deliver ordinary Debian packages inside a versioned,
image-based OS release. Preserve state outside replaceable system images.
Build scripts remain on the development host; normal operation uses installed
services/configuration and one documented update interface. Package hooks should
be small, idempotent and retryable. Reducing file count is not the acceptance
criterion; removing undocumented runtime orchestration is.

Implemented prototype package boundaries:

- shield-platform: hardware policy, thermal/storage/shutdown services and helpers;
- shield-media-runtime: reviewed FFmpeg/HEVC runtime, adapter and private libraries;
- shield-console: dashboard, terminal, local assets and dependency closure;
- shield-appliance: versioned profile/defaults and exact package dependencies.

Kernel/modules are a release-paired artifact with separate hardware promotion.
Use Debian conffiles/drop-ins, sysusers/tmpfiles and explicit migrations where
appropriate. Declare ownership, dependencies, licenses and config compatibility;
do not silently overwrite custom configuration. Do not bake credentials or host
identity into a package. dpkg/APT installation alone is not power-cut-atomic OS
updating; packages are inputs to the image, not a substitute for its transaction.

## Proposed storage/state contract

Use external system slots A/B plus persistent state and an independently
registered media filesystem. Size these from measured updates, rollback and
Jellyfin headroom on the actual SSD; do not assume the4GiB experimental root
or a32GB stick is an adequate permanent layout. No in-place repartitioning is
authorized by this design.

| Data | Ownership and update behavior |
|---|---|
| OS binaries, package database, kernel-matched modules, defaults | Per system slot/release; replace together. Never share /var/lib/dpkg across slots. |
| Host keys, machine identity, admin accounts/access policy | Per device, stable across upgrades, excluded from factory artifacts; explicit restore policy. |
| Ethernet/Wi-Fi settings, media registration, Samba accounts | Persistent managed configuration/credentials, mounted before dependent services. |
| Jellyfin users, DB, library configuration, plugins and metadata | Persistent application state with quotas and migration/snapshot compatibility contract. |
| User overrides | Versioned persistent configuration merged against release defaults; conflicts explicit. No blind persistent bind-mount of all /etc. |
| Media | Registered separate filesystem, preserved across updates and unavailable when absent. |
| Journals, transcodes, caches, temporary files | Individually bounded/reclaimable; never an unbounded persistent overlay. |
| Release/update records and pre-migration snapshots | Durable bounded state, with retention and independent off-device backup. |

Prefer read-only system slots once writable paths are enumerated and tested.
Do not put a generic writable overlay over the entire root: it can hide fixes
and make the actual release indeterminate. State on the same drive is not a
backup and does not protect against drive failure.

## Atomic update and rollback contract

1. Lock updates; check board/kernel compatibility, signatures, power/storage
   conditions and free space, including snapshot and rollback reserves.
2. Write only the inactive external slot; authenticate and verify the complete
   candidate. The active slot remains bootable. No automatic raw internal writes.
3. Prepare a bounded, durable trial-boot record. Demonstrate interrupted writes
   cannot select an incomplete image. fsync/rename assumptions and boot-state
   redundancy must be tested on the actual chosen storage.
4. Boot the candidate with a limited number of attempts. Keep fallback reachable
   when networking or userspace never starts. An updater cannot repair a boot
   chain that never reaches its slot selector.
5. Mount persistent state, quiesce applications and take consistent pre-migration
   snapshots. Migrate under a recorded state-machine transition before opening
   services to users. Updates stop/serialize playback at a documented boundary.
6. Mark good only after identity/state mounts, thermal protection, network/SSH,
   web/Jellyfin and required storage checks pass. An absent optional media SSD
   should leave its share unavailable, not cause an endless rollback loop.
   GPU health tests must be bounded; a health probe must not hang boot.
7. On failure, select the last known-good OS AND a compatible application state.
   A shared Jellyfin DB upgraded by a new release may not work with the old one.
   Snapshot restore, backward-compatible migration or per-release state must be
   chosen explicitly. OS rollback alone is not application rollback.
8. Retain the known-good release and enough pre-migration state until promotion;
   protect active/rollback slots from cleanup. Reject concurrent/partial updates.

Signed updates establish authenticity; SHA256SUMS alone only detects corruption.
A trusted update verification PUBLIC key belongs in the OS. This is separate
from the user's request not to embed SSH login keys; private signing/login keys
never enter reusable images. Define key rotation, expiry and recovery policy.

### Boot integration is the critical first gate

Current root discovery is fixed. Two partitions both named darcy-root would be
ambiguous and are not a solution. A/B requires slot-specific stable identifiers
and either a reviewed initramfs/root selector or boot-stage selection. Persistent
attempt accounting, watchdog behavior and fallback must work before userspace.
A same-disk file selector cannot be treated as safe merely because rename is
atomic at runtime; storage flush and crash recovery matter.

There is also only one presently used internal recovery payload. Full OS+kernel
atomicity requires a proven way to select paired external kernel/root generations,
or a separately justified stable bootstrap with a compatibility policy. A/B root
slots alone cannot roll back a failed internal kernel flash. Do not claim full
atomic kernel upgrades or introduce routine internal flashing as an updater hook.

Prototype the selector and interrupted-update state machine with regular-file
images/VMs first. Then present a concrete attended hardware plan with existing
working recovery rollback. Automatic power-on into Debian, failed-boot fallback,
Android fallback and whether Android rewrites custom recovery must be tested on
the actual device. No UEFI, fw_setenv-safe location or persistent U-Boot bootcount
backend is assumed on this board.

### Updater selection

RAUC is the preferred candidate to evaluate: signed image bundles, redundant
slots and explicit bootloader integration fit this proposal. It does not supply
Shield boot support or repartition existing storage. A custom integration is
possible but still must satisfy the gates above.

systemd-sysupdate is an alternative for whole-resource A/B transfers; its current
manual labels it experimental. Neither tool makes shared-state migrations or
this device's boot fallback correct automatically. Avoid maintaining a bespoke
full updater if a supported framework meets the proven boot/storage contract.
Choose after a short boot-selector feasibility prototype, not before it.

Primary documentation reviewed:
- https://rauc.readthedocs.io/en/latest/basic.html
- https://rauc.readthedocs.io/en/latest/integration.html
- https://www.freedesktop.org/software/systemd/man/latest/systemd-sysupdate.html

## Completion gates and deliverables

| ID | Deliverable | Acceptance |
|---|---|---|
| C1 | One supported product/profile and release specification | Clean Debian host builds signed/hashed package and image inventory without dated build-directory dependencies; explicit licensed firmware acquisition; exact versions/provenance/SBOM. |
| C2 | Package-owned runtime and first boot | No post-flash manual patches for normal operation; unique identity; bring-up/production access choice; dashboard reports actual OS/kernel/media-runtime/config versions and pending/reverted release. |
| C3 | Persistent state and import/export | Migrate existing install after verified backup; preserve users/library/network/SSH identity/media registration; restore onto a fresh image in a disposable test, then attended hardware. |
| C4 | Transactional OS updates | Signed inactive-slot install, compatibility/space checks, trial/commit/rollback, kernel pairing, serialized updates and bounded snapshot retention. No in-place live-file-copy upgrade path. |
| C5 | Recovery and corruption tests | Interrupted download/write/activation/migration/mark-good all recover to coherent old or new state; reject bad signatures/wrong board/full state; exact Android/recovery and dead-network rescue procedures. First VM, then approved hardware. |
| C6 | Appliance workload acceptance | Android TV actual SDR Main8/Main10 playback, audio/subtitles/seeks; unsupported/HDR fallback explicit; documented stream/bitrate/concurrency limits, thermal/cooling and permanent SSD/Wi-Fi evidence. |
| C7 | Unattended operation | Repeat clean poweroff/start, approved failed-boot/power-loss recovery, automatic Debian entry, capped logs/cache, alerts and24/72h soak on intended deployment. |
| C8 | Maintenance and handover | Security-update/rebuild cadence, kernel support policy, dependency/license tracking, offline release/restore copies, one install/update/rollback guide and current support matrix; research scripts clearly separated. |
| M1 | HDR tone mapping | Follow HDR_TONEMAPPING.md, resolve CPU anomaly, real HDR10 quality/metadata/performance/client gates; independent GPU/HLG/Dolby Vision claims. |
| M2 | Hardware encoding | Follow NVENC_RESEARCH.md, validated interface/driver and independently decoded stream output, rate control/conformance/resource/recovery gates before Jellyfin integration. |

Implementation order: C1/C2 packaging and manifest, C3 state contract/migration,
C4/C5 VM boot-selection/update prototype, then attended C5/C6/C7 and C8 release
handover. M1/M2 remain separately tracked work; do not silently drop them from
what the user ultimately requested. A design checklist is not a passed test.
