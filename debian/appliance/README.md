# Appliance package prototype

First C1/C2 implementation: a versioned source specification and actual ARM64
Debian packages. This directory does not yet define a complete OS dependency
closure, state migration or atomic updater. Do not install the prototype on the
running Shield or assume it replaces the existing supported image workflow.

Build locally (no cache/factory archive required for these packages):

```
python3 debian/build-appliance-packages.py build/appliance-packages
```

Requirements: Python3, dpkg-deb/xz and an ARM64 C compiler (cross GCC on x86).
`release.json` is the explicit file/target/version inventory. The platform
package includes bounded service/resource/network/SSH policy, thermal/media/
boot/shutdown helpers and the small THP launcher. The appliance profile pins
its platform dependency and carries installed release identity metadata.
No firmware, kernel, media runtime, web dependency closure, credentials, machine
identity or live database is silently imported from build directories.

Files use /usr/sbin, /usr/lib/shield, /usr/libexec and vendor systemd directories.
Configuration under /etc is declared as conffiles. Debian-owned apt/dpkg
logrotate files and the distribution sources file are excluded to avoid package
ownership collisions; their build-time merge policy still needs integration.
Generated /etc/systemd/system media mount configuration remains mutable. Only
static unit destinations move to /usr/lib/systemd/system. Old host staging
commands remain unchanged until deliberate image migration is validated.

Build metadata records source/artifact hashes and compiler identity; archives
are root-owned and deterministic across repeated builds/different umasks using
SOURCE_DATE_EPOCH. This is same-input binary reproducibility, not a claim that
all Debian/upstream packages or the entire OS are reproducible yet.

No maintainer script starts services, provisions accounts or edits application
databases. Preset policy is included but image activation/first-boot integration
is still pending. Package conffile semantics do not provide atomic OS updates.
Existing /etc systemd overrides can shadow vendor units: do not deploy without
reviewing/adopting them and preserving operator edits. A live migration tool
must preflight all ownership/config conflicts before changing anything.

Validation:

```
python3 -m unittest discover -s debian/tests -p test_appliance_packages.py
python3 debian/verify-prepared-vm.py <regular-build-disk.img> <fresh-build-evidence> \
  --profile vic --appliance-packages build/appliance-packages
```

The dpkg unit test uses an otherwise-empty temporary root with dependency checks
bypassed solely to test file ownership/conffile upgrades/reinstall/removal.
This is NOT dependency acceptance. The explicit VM hook uses real ARM64 dpkg
with dependencies enforced, adopts only hash-matching old unit files inside the
snapshot, reloads units and verifies Jellyfin restart/identity/state preservation.
Its migration logic is intentionally not offered as a live updater.

Next: package media/console with complete license/dependency provenance, declare
fresh rootfs input closure, integrate first boot and legacy adoption, expose
release identity on the dashboard, then persistent-state/transaction gates.

The dashboard now reads /usr/lib/shield/appliance-release.json and shows the
package-declared OS profile and whether the running kernel matches it. Missing
or invalid metadata is explicit; it never invents an installed release or claims
slot/atomic-update health. The source/addon UI has this change; the running
Shield and previously released USB images have not been changed by this work.

Validated checkpoint: build/appliance-20261117/packages-reviewed/ and
vm-packages/VM-CHECK.json. Real ARM64 dependency-enforced install/reinstall,
16 known legacy unit adoptions in the snapshot, packaged storage guard execution,
Jellyfin restart/HTTP200, preserved identity/keys/test state and clean VM shutdown
PASS. Thermal hardware and actual Shield boot remain separate evidence.
