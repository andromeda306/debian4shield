# GitHub Actions: source checks and verified USB images

Both GitHub Actions workflows are temporarily paused on `main`. Their
definitions are retained under `.github/workflows-paused/`. To resume,
move `ci.yml` and `image.yml` back to `.github/workflows/`, remove this
pause notice and update the README. Local CI checks remain available.

## What runs when enabled

- **Source CI** runs on pushes to main, pull requests and manual dispatch. A
  Debian13 container installs declared dependencies, lints workflows/shell,
  runs the clean-checkout test suite and builds reproducible platform packages.
  Optional historical hardware/research tests report skips; those are not passes.
  PR jobs receive no private input token and never run on a self-hosted machine.
- **Build and verify USB image** runs for relevant main pushes once configured,
  or manually from main. It downloads the reviewed
  private kit, verifies its committed whole-archive/per-file pins, runs the source
  test suite as part of the image build and rebuilds all
  four packages and bootstraps a new Debian ARM64 root from signed repositories.
  The builder's old root is only a disposable VM environment, not the target OS.
- The exact resulting GPT image boots in another disposable ARM64 VM. Gates:
  fresh identities, package/runtime loading, Jellyfin/web readiness, paired
  modules, Samba transfer/hash/authentication, media mount ordering and absent-
  media root protection. Filesystem/GPT/ownership checks and clean VM exit are
  required. Compression is independently read back before artifact upload.
- The image artifact contains `usb-disk-appliance.img.xz`, the matching
  `boot-hevc-server.img`, checksums, PowerShell verifier, provenance and a
  partial CycloneDX inventory (`SBOM.cdx.json`).
  It excludes the private kit, builder disk, raw guest logs, stock Android
  recovery and application/SSH identity. Artifact retention is14days.

Hardware, firmware, console and media binaries are **reviewed imports**. This
workflow builds the packages and Debian OS, not every hardware/runtime binary
from source. `BUILD-PROVENANCE.json` says so. Committed source fingerprints stop
hardware/console/media edits from silently shipping stale imported binaries.
Rebuild/review the affected components and refresh the kit/pins after such edits.
APT resolution is signed/current, not a fully pinned snapshot/reproducible OS.
Tegra/cboot/HDMI/GPU/physical USB durability remain separate hardware gates.

## One-time private input setup

A kit has been prepared locally as `build/ci-inputs/shield-ci-inputs.tar.gz`.
Its pins live in `debian/ci/inputs.lock.json`; no firmware or image is committed.
Keep the kit private. It contains a sanitized factory builder, reviewed paired
kernel/modules, firmware/initramfs, the accepted boot payload and six locked
component/license inputs. It contains no stock recovery or live-device backup.
Confirm redistribution rights/source obligations for the resulting image before
publishing artifacts; complete corresponding-source closure remains project work.

1. Store the kit in a **private** repository. If this project is private, you
   can use its own Releases; otherwise create a separate private repository,
   for example `YOUR_ACCOUNT/shield-ci-inputs`. Upload the kit as an asset of a versioned
   release, for example `inputs-v1`. Keep the asset name exactly
   `shield-ci-inputs.tar.gz`. With your own authenticated GitHub CLI:

   ```bash
   gh release create inputs-v1 build/ci-inputs/shield-ci-inputs.tar.gz \
     --repo YOUR_ACCOUNT/shield-ci-inputs --title 'Reviewed Shield CI inputs' \
     --notes 'Private checksum-pinned build inputs; no live device state.'
   ```

2. In this project's **Settings → Secrets and variables → Actions**, add:

   | Type | Name | Value |
   |---|---|---|
   | Variable | `SHIELD_CI_INPUTS_REPOSITORY` | Input repository; omit to use this project if it is private |
   | Variable | `SHIELD_CI_INPUTS_TAG` | Optional release tag override. Defaults to `inputs-v1`. |
   | Secret | `SHIELD_CI_INPUTS_TOKEN` | Required only for a separate repository: fine-grained **Contents: read** token scoped to that input repository |

   A private project's own `inputs-v1` release needs no Actions variables or
   secrets. The workflow reads it with its automatically supplied read-only
   GITHUB_TOKEN. The
   downloader also verifies that the chosen input repository is private.
   A separate private input repository gives stronger separation: ordinary
   readers of this project cannot read its release assets through the project's
   normal read token. Same-repository assets follow that repository's visibility.
   Do not put a separate token in Git, a workflow input or an input archive. The normal
   `GITHUB_TOKEN` remains contents-read only; no release/write permission is
   needed for Actions artifact upload. Secret access is restricted to the
   trusted-main image workflow; checkout does not persist credentials.

3. Open **Actions → Build and verify USB image → Run workflow**, select main.
   Subsequent relevant main pushes also build images. If the release or asset
   is missing, the download step reports the expected repository, tag and
   filename. Source CI runs independently.

4. Download `shield-usb-<commit>-<run-id>-<attempt>` from the successful run's artifacts.
   Extract the outer Actions ZIP, then decompress the `.img.xz` before imaging
   USB if the chosen writer does not support XZ directly. Verify checksums first.
   This is a fresh factory installation, not a state-preserving update.

GitHub's official [artifact guide](https://docs.github.com/en/actions/tutorials/store-and-share-data)
explains upload/download and retention. Actions are pinned to commit SHAs;
Dependabot proposes GitHub Actions updates without automatic merging.

## Refresh or reproduce the input kit

Inspect `debian/ci/input-kit.py` before execution. Supply a local JSON recipe
with these explicit repository-relative paths:

```json
{
  "builder_image": "build/reviewed-image/usb-disk-appliance.img",
  "builder_archive": "build/reviewed-image/rootfs.tar",
  "kernel_build": "build/vic-research/kernel-candidate/build",
  "modules": "build/debian-modules-vic",
  "boot_image": "build/boot-uboot-darcy-supported-vic-bootfb-test.img",
  "initramfs": "build/system-supported-vic-bootfb-test/initramfs.cpio.gz",
  "components": "build/reviewed-component-paths.json",
  "decoder_firmware": "build/decoder-research/firmware",
  "wifi_firmware": "device-info/wifi-firmware"
}
```

The components JSON maps the six names in `debian/appliance/full.json` to the
reviewed archives/license files. Their hashes must match that manifest.
The builder archive must pass the factory identity/database checks; never use a
live USB backup. Export to a fresh path, review and commit the new lock, then
upload the new kit to a new private release tag and update the Actions variable:

```bash
python3 debian/ci/input-kit.py export --recipe build/ci-inputs/recipe.json \
  --output build/ci-inputs/shield-ci-inputs.tar.gz
```

Locally, after installing the declared Debian13 dependencies in an isolated
container, the same build entry points are:

```bash
python3 debian/ci/input-kit.py hydrate --archive build/ci-inputs/shield-ci-inputs.tar.gz \
  --output build/ci-sdk
python3 debian/ci/build-image.py --sdk build/ci-sdk --output build/ci-image
```

The input pin must match before extraction; unexpected files, links, traversal,
size violations and incomplete kits fail closed. VM and publication failures
abort the build. Only `build/ci-image/publish/` is uploaded as the image artifact on success.
Fixed top-level phase logs are available as a separate failure report; raw VM
console logs and the SDK are excluded. Do not
replace that allowlist with `build/**`. No step discovers or writes a physical
USB disk, invokes Fastboot, or contacts the Shield.
