# Current state — 24 November 2026

This is the current handoff. Earlier checkpoints are retained in
[the status archive](archive/STATUS-through-20261118.md) and the chronological
[implementation log](../DEBIAN_PORT.md); their pending claims may be superseded.

## Native Linux host Fastboot — 17 December 2026

PASS read-only detection from a native Ubuntu host (`fastboot` 1:34.0.5 with
`android-udev-rules`): `0955:b442`, `unlocked: Yes`, DTB a04. No write issued.
Linux-host flashing remains untested. Repository scrubbed of personal paths,
the device serial and LAN addresses ahead of open-sourcing; git history still
contains them (see DEBIAN_PORT.md).

## Latest NVENC result — 13 December 2026

- PASS: the consolidated session (`build/releases/shield-nvenc-session2`, image
  `f787d2a1…3f9b`) encoded 8 clean frames on the Shield. These were six IDRs (bit-count
  sizing, a single-slice variant, QP 20/28/36, a moving scene) and the first two
  P frames. All decode strictly. OPEN: the P frames are IDR-sized and mostly
  intra, so motion prediction is not yet effective. The SOS restore check after
  this run is PENDING. See `DEBIAN_PORT.md`.

## eMMC packages upgraded to dev10 — 13 December 2026

PASS in-place `dpkg` upgrade of the four Shield packages from `0.2.0~dev4` to
`0.2.0~dev10` on the running eMMC root (green dashboard, uploads, surround).
Services, Jellyfin and the dashboard are healthy, and the served assets match
source. dev4 rollback packages are in `/var/cache/shield-rollback/`. PENDING
reboot with dev10, dev10 playback checks and the boot-console LNX payload.

## Earlier staged diagnostic

- **NVENC one-frame candidate staged** under
  `build/releases/shield-nvenc-idr-submit`. The RAM-only recovery image
  requests one fixed 256×256 H.264 IDR. It can export the firmware completion
  header and bounded bitstream to an explicitly marked FAT32 USB drive.
  The kernel and bundle build, export file bounds, independent software
  control and diskless generic boot passed. Physical submission, export and
  decoded output remain pending. The active eMMC server was left running.


### USB-free NVENC capture

- The RAM-only LAN variant is staged at
  `build/releases/shield-nvenc-idr-submit-lan`. It uses wired DHCP and
  serves one download for up to 180 seconds after encoder success.
  The running eMMC kernel does not include the encoder diagnostic.
  The first Shield run reached Host1x submission. Syncpoint 1 stayed
  at zero, the job was cancelled and runtime suspend returned 0.
  No capture was exported. Pinned SSH verified the restored USB rescue
  prefix, normal eMMC boot, zero failed units and Jellyfin HTTP 200.
- The retry in `build/releases/shield-nvenc-transport-retry` adds a
  Host1x-only control job and gates the IDR on a real syncpoint increment.
  On hardware the Host1x control increment passed. The encoder job
  was cancelled at 1 of 2, runtime suspend returned 0 and no frame
  was exported. Pinned SSH verified the second SOS restore and normal
  eMMC boot, with zero failed units and Jellyfin HTTP 200.
- The class retry adds a four-word NVENC control between the proven Host1x
  transport and the IDR. On error it distinguishes the syncpoint stage,
  shows Falcon state before reset, and reports bounded IDR status after
  reset when an IDR was attempted. The first class-retry boot ended
  INCOMPLETE. The supplied photo shows the final banner only. The
  class-control and IDR results remain unknown. Pinned SSH verified
  restored rescue, normal eMMC boot and Jellyfin HTTP 200.
- The log retry at `build/releases/shield-nvenc-log-retry` uses the
  same class-retry kernel. Failed tests offer `nvenc-idr.log` over LAN
  and reprint the important lines on HDMI. ARM64 VM download confirmed.
  Physical log download passed. Host1x and NVENC class controls passed.
  The IDR stayed at syncpoint 2 of 3 despite firmware writing picture
  status (index 1, errors 0x2, 53032 bits). Pinned SSH verified rescue
  restore, normal eMMC boot and Jellyfin readiness.
- The OP_DONE retry appends the two-word completion command confirmed
  in the R32.7.6 flush replay. The H.264 vendor result reader treats the
  upper 30 bits as microcode errors. The diagnostic admits the observed
  low status 2 only after the hardware fence and bounds checks.
  On hardware (13 Dec) the IDR **completed**: syncpoint 3/3, not
  cancelled, status 0x2, 53032 bits in bytes 0..6629. The kernel then
  rejected the reported slice field (28, expected 1), so nothing was
  exported. Rescue restore, eMMC boot and Jellyfin 200 verified over SSH.
- The slice retry at `build/releases/shield-nvenc-slice-retry` admits
  1..256 in that field. The host checker needs `--allow-t210-slice-field`
  and requires exactly that many IDR slice NAL units plus a software decode.
- **PASS first hardware H.264 frame (13 Dec).** The slice retry exported
  6,630 bytes holding 28 IDR slices. With the SPS/PPS from
  `debian/make-nvenc-parameter-sets.py`, it decoded strictly to the
  256×256 source at Y/U/V 41.9/50.6/50.4 dB. This covers one fixed
  constant-QP IDR only: no sustained, P-frame, userspace or Jellyfin
  encoding. The unexpected 28-way slicing is unexplained.
- **PASS eight repeated IDRs (13 Dec).** No reset between frames and
  poisoned output each time. All eight decode identically, at a median of
  423 µs per frame. The encoder never writes the byte at the reported last
  offset, so frames must be sized from the bit count. Next: sizing fix,
  then varied input and P frames.

## Deployed system

- Debian 13 ARM64 boots normally from ext4 `PARTLABEL=UDA` on internal
  `/dev/mmcblk0p33`. SOS retains the tested USB rescue image. The stock
  boot/recovery images are retained for a separate Android restore.
- Clean dev4-derived eMMC image. Kernel `7.3.3-shield-vic-test` and its
  matching modules are installed. Jellyfin was still at its first-run
  wizard when the read-only 24-hour soak began.
- One reboot and two full attended poweroff/cold-start cycles passed.
  See [the deployment record](../debian/INTERNAL_STORAGE.md#deployed-state)
  and [the completion matrix](APPLIANCE_TASKS.md) for remaining gates.
- HDMI local login works after user deployed the SOR-isolated payload. Both
  native display controllers and unused SOR clients are disabled; the firmware
  framebuffer supplies the console. Native KMS/HDMI hotplug is not established.
- Wired Gigabit Ethernet, SSH, web dashboard/terminal on8080 and Jellyfin on8096
  work. Zero failed units at latest check; thermal/storage guards active.
- Temporary bring-up account `shield / shield`; no login keys baked into images.
  Unique machine/SSH host identity is generated on first boot. Production access
  hardening remains a separate gate. No reboot/shutdown is currently authorized.

## Verified scope

See [the acceptance matrix](LATEST_BUILD_ACCEPTANCE.md) for evidence and limits.
Main8/Main10 SDR HEVC NVDEC/VIC1080p and actual Jellyfin HLS/AAC/SRT/seek tests
passed. Full Main10 sample:2878frames,34.246fps with CPUx264,55°C peak.
Post-HDMI-change regression:288frames decode/scale26.136fps,43.5°C; no encoding
in that short run. One GPU transcode plus two Direct Play LAN clients passed.
This is not arbitrary-codec conformance, HDR tone mapping or hardware encoding.
Latest full local framework:243tests PASS in136.977s; ARM64 VM and Shield
hardware evidence remain separate. Dashboard browser/real PTY checks passed.

## Historical USB shutdown investigation

Autonomous physical poweroff was user-confirmed. However subsequent boots replay
ext4's journal and journals active at shutdown develop damaged tails. A clean
fsck result after replay does NOT establish a clean previous unmount.

Three8MiB fsync/O_DIRECT online readbacks passed. A fsynced1MiB canary and all
five previously closed-journal hashes survived the latest cycle unchanged.
Two newly damaged active-journal archives were preserved. Current journals
verify. Root cause is unresolved; do not delete evidence to obtain a green check.
Shutdown helper/hook executable permissions were corrected in source and live;
manual bounded/fsynced capture passes, but final teardown evidence is incomplete.
See [the investigation](../debian/HDMI_DURABILITY_FOLLOWUP.md).

## Historical dev4 USB bundle verification

`build/releases/shield-appliance-20261118T131301Z` contains a fresh dev4 factory
image, tested HDMI recovery payload, authenticated stock recovery, packages,
checksums/verifier and USB inspection/backup/writer tools. Windows ZIP copy:
`C:\Users\<you>\Downloads\shield-appliance-20261118T131301Z.zip` (about439MiB).

- All four packages0.2.0~dev4; clean native ARM64 mmdebstrap from signed repos,
  not a clone of the running Shield. Kernel/media runtime unchanged.
- Executable shutdown capture/late hook included; Realtek firmware20250410-2
  installed, with rtl8168g-2.fw verified in the archive. HDMI payload SHA matches
  the one already running; no further kernel flash required on this Shield.
- Archive/identity/ownership checks, ext4 fsck, GPT+partition hash and exact-image
  ARM64 VM pass. VM: Jellyfin/web200, zero failed units, fresh identities, one
  paired module tree, Samba transfer/auth/absence and clean shutdown/late hook.
-243 local tests PASS136.977s. Bundle PowerShell hashes and ZIP CRC pass;
  Windows Downloads copy SHA verified. No physical USB write/device interruption.

USB image SHA256:
`3a697666087ddbda48e978924d234b91da093d5448c5c4dff8db08b327c25c5e`.
ZIP SHA256:
`6dc4d23ec8dd0516d04f638185bd63bcc9023fd9b63f9484c6f34057f3c43554`.
Factory bring-up login remains shield/shield. Current application state/media/
keys are absent; back up before replacement. Physical dev4 boot and shutdown
write durability remain separate open gates. Existing bundles/live system unchanged.
Private build receipts:`build/appliance-20261118/`.

## CI pipeline — local image PASS, GitHub verification pending

The isolated build completed package/OS assembly, ext4 verification, exact-image
ARM64 VM smoke and publication staging. Staged SHA256SUMS passed. Commit
`f953552` enabled using a private release in the same repository and was pushed
to GitHub main. Workflow lint and three focused workflow tests passed. The
unauthenticated GitHub Actions API returned 404, so hosted results are unverified.
Configure the private input release and tag per [CI setup](../debian/CI.md),
then verify hosted source checks and the uploaded image artifact.

## Historical USB-era acceptance checklist

1. Diagnose and resolve shutdown/USB write durability; attended final-console
   evidence and repeated clean cycles. Preserve original server rollback.
2. Actual Android TV quality/lip-sync/subtitle/seek checks (`Shield Validation`
   library prepared), real SSD/Samba disappearance behavior and backup/restore.
3. Correct generic Wi-Fi MAC, test association/fallback, then24/72h operational soak.
4. Complete source/license/build-input closure and production maintenance handover.
5. Activate tested state restore/migration and implement durable boot trial/fallback
   before claiming atomic OS+database updates. RAUC is VM laboratory evidence only.
6. HDR tone mapping and NVENC remain unsupported, with separate delivery gates.

Private receipts: `build/live-dev3-20261118/`. Do not commit raw logs, addresses,
keys, media, firmware or images. Use [NEXT](NEXT.md), [RUNBOOK](RUNBOOK.md) and
[RECOVERY](RECOVERY.md). Physical USB writes/flashes/power cycles require explicit
approval; native Windows owns Fastboot. No internal-storage deployment is approved.

## 2026-11-18 — main README quick-start guide

Added hardware/host/recovery requirements and four-step bundle/source setup,
external USB imaging, guarded recovery-only payload installation and first-login
Jellyfin/Samba/verification guidance. Distinguishes fresh factory replacement
from state migration, existing matching payload from unnecessary reflashing,
inspection from full readback, and attended boot from automatic Linux startup.
No actual install/flash/disk write executed. README relative links and git diff
whitespace checks PASS; documentation-only, full test suite not repeated.

## 2026-11-23 — Actions workflow follow-up

`git pull --ff-only origin main` found main up to date at f953552. The image
job now runs the existing verification suite once through its build entry
point, reports inaccessible private input repositories explicitly, and names
artifacts by commit, run and attempt. The Debian job setup installs DT tools
and creates the OpenSSH runtime directory needed for policy validation.

PASS actionlint, ShellCheck, and isolated source tests (251 total, 61 optional
skips). Hosted failure logs and upload results remain unverified.

## 2026-11-23 — hosted configuration failure explained

The November 20 manual Actions run failed with an empty INPUT_TAG. Its
repository context was private and pointed to the project itself. The image
workflow now defaults both tag lookups to inputs-v1, with the existing
variable as an override, and reports the expected asset on download failure.
PASS actionlint and 10 focused CI tests. Hosted artifact remains pending.

## 2026-11-23 — resumed shutdown durability review

Read-only SSH on the same boot after more than five days: zero failed units,
Jellyfin/web/thermal guard active with zero restarts, 2.6 GiB root available.
Canary SHA-256 matches the retained baseline. Matching storage/journal error
lines were confined to the known startup replay/corruption in retained logs.
PASS bounded health check, not a continuous soak or shutdown acceptance.
Reviewed SCSI shutdown and kernel poweroff ordering. The USB queue reports
assumed write-through, so the SCSI shutdown cache sync is conditional and its
absence is not evidence of premature PMIC poweroff. Added the attended
same-image USB-stick/SSD comparison and acceptance criteria to
debian/HDMI_DURABILITY_FOLLOWUP.md. Private receipt:
build/live-dev3-20261118/20261123-durability-readonly.log. No hardware changes.

## 2026-11-23 — offline Jellyfin ownership preflight

Snapshots with Jellyfin files now record the service UID/GID. Restore staging
requires both IDs to match the target. Legacy Jellyfin snapshots without that
metadata must be recreated from the offline source. No account file or file
ownership is applied to the target. PASS all 11 offline state tests, including
matching IDs, mismatched IDs, legacy snapshot refusal and SQLite WAL handling.

## 2026-11-23 — unattended media and lifecycle verification

- PASS physical 4K SDR HEVC NVDEC on the installed dev3 bootfb profile.
  Compared 24 unscaled frames with CPU decode for each Main8/Main10 source
  at stream start and at a 24-second seek. All 96 frame hashes matched.
  Main8 NVDEC/VIC with CPU x264 encoded 2,878 frames at 38.40 fps, peak
  55 C. A 288-frame Main10 VIC retest passed at 26.45 fps, peak 42.5 C.
  Kernel logs stayed unchanged. Profiled hardware checks now require measured
  NVDEC time and, in VIC mode, measured VIC time.
- PASS actual Jellyfin Main8/Main10 Direct Play and HLS, AAC, external
  subtitles, seeks, and cleanup. The initial run lacked the volatile auth
  file. Authenticated with the existing account and revoked the test session
  after checking both libraries were cleaned up. Actual Android TV quality
  and broader stream conformance remain open. The supplied 1080p and 4K
  clips are H.264 High SDR and do not exercise this HEVC path.
- PASS private online backup: 39 files, one database. Disposable SQLite
  integrity and archive ownership checks passed. Live restore activation
  and cross-database atomicity remain open.
- PASS partial CycloneDX 1.6 inventory validated with the official schema
  using the 261-package dev4 build receipt. Both publishers include it in
  their checksum manifests. Embedded component and license coverage are
  incomplete. Existing release files were not altered.
- STARTED 24-hour read-only dev3 baseline monitoring, first two samples
  clear. Intended-storage soak acceptance still pending. PASS 254 local
  regression tests, 10 focused CI tests and diff whitespace checks.
  Private evidence lives under build/qa-20261123.

## 2026-11-23 — HDR10 and hardware encoding

PASS 24/24 byte-exact 4K PQ Main 10 NVDEC frames on a constrained re-encode.
The original Jellyfin HDR10 sample hits the decoder's scaling-list guard.
CPU Hable passed the neutral smoke test, but the actual 4K60 CPU transcode
ran at 11.52 fps. Current SDR VIC processing remains SDR-only.
The Jetson Nano encoder packages reference legacy `/dev/nvhost-msenc` and
vendor libraries. The Debian NVENC prototype remains host-only and blocked
on firmware methods and reconstruction layout. See
[HDR tone mapping](../debian/HDR_TONEMAPPING.md) and
[NVENC research](../debian/NVENC_RESEARCH.md).

## HDR decoder and scaling follow-up

PASS original 4K HDR10 sample on the ABI 3 candidate. NVDEC matches 24/24 full
10-bit CPU-reference frames with default scaling matrices. Exact 1080p PQ box
output matches 24/24 independent frame references. The isolated VIC byte
scaler differs by at most 3/2/2 codes in Y/U/V across eight real HDR frames.
Full 1080p Hable/x264 diagnostic reached 21.78 fps on 4K60. Production Jellyfin
HDR and real-time performance gates remain open. NVENC static review now
identifies H.264 application, execute, and address methods from the Tegra210
vendor library. Reconstruction layout and hardware output remain pending.

PASS bounded 24 fps single-process HDR-to-SDR acceptance. Reproducible
Jellyfin tonemapx build processed a 300-frame retimed test clip with AAC at
26.73 fps to MP4 and 26.57 fps to HLS. Relative input/output video timestamps
matched. Installed FFmpeg independently decoded all seven HLS segments.
Candidate add-on under `build/hdr-investigation/pq-tonemapx-addon/`.

## 2026-11-24 — NVENC allocation bounds

Matched the R32.7.6 encoder firmware to the staged Debian firmware byte for
byte. Recovered the vendor's tiled reconstruction and H.264 core buffer
allocation sizes. Native/ARM64 tests cover the descriptor, 32-bit IOVA bounds
and completion readback. Live FFmpeg NVENC failed at CUDA initialization.
Native Host1x NVENC open returned ENODEV with the DT node disabled. A
kernel/driver candidate and verified constrained submission are still needed.

## 2026-11-24 — NVENC Falcon readiness bundle

PASS local ARM64 build and verification of the RAM-only recovery bundle
`build/releases/shield-nvenc-readiness`. Kernel is
`7.3.3-shield-nvenc-readiness`. The archive has only the diagnostic init
and pinned NVENC firmware. Its DT disables eMMC and the other Host1x DRM
engines and inherits the HDMI boot-framebuffer settings. The bundle
includes the working Debian rollback and authenticated Android recovery.
Generic ARM64 QEMU launches the exact packaged kernel and reports the
expected incomplete outcome without Tegra hardware.

PASS host-side checks for the two alternating motion allocations and
static IDR slice selectors. PENDING on-Shield Falcon idle, actual DMA bounds,
first-frame table presets and encoded packets. No live service or device
change was made. See [NVENC readiness](../debian/NVENC_READINESS.md).

### Shield hardware result

PASS attended HDMI capture of the RAM-only readiness diagnostic. NVENC
joined IOMMU group 1, the Falcon reached idle, and the runtime suspend call
returned 0. PENDING Debian rollback confirmation, encoder submission, DMA
validation and an independently decoded H.264 output.

The user reported Debian back up after restoring recovery. The pinned SSH
host key matched, and Jellyfin's public endpoint returned server `shield`
with setup complete. SSH login was unavailable, so the running kernel,
root mount and failed-unit count remain unverified.

### First IDR preparation

PASS offline replay of the Tegra210 H.264 creation-default tables and
initial IDR motion relocation. The isolated IDR uses one 16 KiB
reference-motion buffer at 256×256. Host mapping checks follow this path.
PENDING feed-time table values, confirmed DMA directions, and hardware
submission. Debian and Jellyfin were left running.

### First IDR feed replay and acceptance preparation

PASS offline per-frame table replay for one synthetic 256×256 static IDR,
the 14-method sequence, and all 10 shifted DMA bindings against the host
range plan. PASS software validation of an x264 fixture and a synthetic
successful completion. The picture header, rate-control state and a
driver-owned Host1x submission remain pending. No Shield or service change.

The retained dev3 soak samples cover 5 h 39 min of one boot, 340 successful
HTTP checks, zero alerts and zero reported GPU faults. Minimum root free
space was 2,702,053,376 bytes. PENDING the full-duration soak on the
intended deployment and storage.

### First IDR picture and rate-control setup

PASS complete 256×256 Baseline 4:2:0 constant-QP picture fixture and
14-method replay. The control value is 0x1903, and the validated
bitstream capacity is 100,864 bytes. PASS native and ARM64 C ABI checks.
PENDING driver-owned Host1x job and physical DMA and encode acceptance.

## 2026-11-24 — Internal eMMC migration

Internal eMMC root with automatic startup is an active workstream.
The saved a04 inventory shows 11.36 GiB of Android UDA and no practical
unallocated space. PASS the disposable UDA-sized ARM64 VM boot and
Jellyfin/web console health checks. Stock 9.2.4 boot and recovery files
were verified locally. PENDING attended normal LNX boot and stock rollback
with the USB root first. Physical migration requires an explicit decision
to replace Android userdata and a data recovery plan. The current Shield
and released USB configuration were left in place. See
[internal storage](../debian/INTERNAL_STORAGE.md).

## Internal eMMC appliance candidate

Debian is the intended sole OS. PASS local repack of the known a04 boot
wrapper with UDA as its root, byte comparison of the staged root with
the VM fixture, and candidate bundle checksums. PASS the repeat VM run
using a dedicated eMMC filesystem UUID, matching kernel and initramfs,
zero failed units and Jellyfin and web console HTTP 200. PENDING Debian
state export and attended boot and recovery tests. No physical writes.

## eMMC installation and maintenance scope

The first eMMC installation can start from factory defaults. Existing
Debian and Jellyfin state does not need migration. The documented
maintenance plan uses in-place package updates, attended matched kernel
promotion and offline full-image recovery. PENDING signed image updates
with an internal boot selector and verified rollback. No device change.

## GitHub Actions pause

Source CI and image-build triggers are paused on main. The definitions
are preserved under `.github/workflows-paused/`. See
[CI operations](../debian/CI.md) for reactivation.

## Clean internal deployment audit

PASS current Shield read-only inventory. Running root remains USB, UDA
is unmounted and has no holders, and the board and geometry match the
staged pair. Stock boot/recovery and the compressed full-partition image
are staged under `build/internal-storage-review/deployment-kit/`. PENDING
attended native Fastboot confirmation, LNX-to-USB startup, explicit UDA
write approval, physical readback, and SOS/LNX eMMC boot and durability.
No Shield state was changed. See [the checklist](../debian/INTERNAL_STORAGE.md).

## Normal LNX boot with USB root

PASS Windows kit verification, native Fastboot a04/product/unlocked
checks and partition sizes, and attended normal LNX startup with the
verified USB-root payload. The user reported ext4 on `/dev/sda1`
(`darcy-root`), kernel `7.3.3-shield-vic-test`, and zero failed units.
PENDING an independent SOS-to-USB boot before the UDA write.

## Recovery check pending

The photo set includes a RAM-only NVENC diagnostic as well as Debian
console output. The current SOS payload could not be confirmed remotely.
Confirm which screen followed the recovery selection or identify SOS
by read-only hash. UDA write remains pending a verified SOS-to-USB boot.

## SOS USB recovery verified

PASS user-reported Step 3 USB root and zero failed units. Read-only
SSH confirmed both LNX and SOS match the verified USB rescue payload.
UDA matched the expected geometry and had no mounts or active block
holders. PENDING archive staging and explicit UDA overwrite approval.

## Physical UDA image verified

PASS approved write of the exact 12,195,347,968-byte Debian image to UDA.
The user's full partition readback matched the pinned SHA-256 and offline
read-only fsck completed successfully. PENDING first eMMC boot via SOS
under separate approval. Normal LNX remains the USB boot fallback.

## First physical eMMC boot passed through SOS

The user approved and flashed the verified eMMC payload to SOS, then
booted with the USB disconnected. Debian reported ext4 root
`/dev/mmcblk0p33` (`UDA`, `259:1`) read-write, kernel
`7.3.3-shield-vic-test`, zero failed units and 9.6 GiB available.
PENDING service-readiness checks, restoring and retesting USB rescue
in SOS, normal eMMC startup through LNX, and durability checks.

## First eMMC service checks passed

The user confirmed wired IPv4, active SSH and Jellyfin, the Jellyfin
12.4.0 public API with the first-start wizard pending, and dashboard
HTTP 200. PENDING approval to restore and test USB rescue in SOS before
any change to normal boot.

## USB rescue restored after the eMMC trial

PASS user-reported Step 6 USB root and zero failed units. Read-only SSH
confirmed that the installed SOS image matches the verified USB rescue
payload. LNX still matches the USB payload. PENDING explicit approval
to switch LNX to the verified eMMC payload.

## USB-free normal startup passed

After the approved LNX promotion, the user reported normal startup
with root `/dev/mmcblk0p33` (UDA, device `259:1`) mounted ext4 read-write,
kernel `7.3.3-shield-vic-test`, no failed units, and active SSH and
Jellyfin. Jellyfin 12.4.0 answered its API with the wizard incomplete.
The tested USB rescue remains in SOS. PENDING reboot/cold-start
durability, fresh configuration and soak.

## Controlled reboot from eMMC passed

PASS one ordinary `systemctl reboot` with USB disconnected. The boot ID
changed, ext4 UDA remained read-write, there were zero failed units, and
SSH/Jellyfin were active. The boot kernel log query found no ext4
recovery or matching MMC/I/O errors. PENDING attended cold-start and
write-durability checks.

## eMMC persistence check after another startup

The user reported a matching 1 MiB synced canary checksum, a new boot
ID, writable eMMC root, and no entries in the filtered ext4/MMC/I/O
kernel query. Physical LED-off and manual restart have not been
reported for this cycle. Cold-poweroff acceptance remains pending
until those observations are confirmed.

## First cold poweroff on eMMC passed

The user confirmed autonomous green LED-off followed by manual restart.
With the USB disconnected, the new boot had writable UDA root, the
synced 1 MiB canary matched, and the kernel log found no ext4 replay
or MMC/I/O errors. PENDING repeat cold-start and journal durability.

## Repeat eMMC cold cycle initiated

At the user's request, the authenticated web terminal confirmed the
eMMC root and existing canary hash, then queued one clean poweroff.
The dashboard no longer answered the subsequent probe. PENDING
physical LED-off observation, manual startup and persistence checks.

## Repeat post-poweroff verification passed

The Shield restarted after the approved web-console poweroff. A new boot
ID, writable UDA, no USB disk, 9.5 GiB available, zero failed units, active
SSH/dashboard/Jellyfin and Jellyfin HTTP 200 were verified via the console.
The 1 MiB canary matched. No ext4 recover/replay, MMC/I/O, or journald
corruption entries appeared in the targeted current-boot queries.
All three present journal files passed verification. The user has
reported startup and has not yet described the LED during this shutdown.

## Second physical cold cycle confirmed

The user confirmed the green LED went out after the web-console
shutdown. The two attended eMMC poweroff/cold-start cycles and ordinary
reboot now pass. USB rescue remains available in SOS. Fresh Jellyfin
configuration and longer unattended soak remain pending.

## 24-hour eMMC service soak started

A live console check confirmed ext4 root on UDA and Jellyfin 12.4.0
HTTP readiness. Its setup wizard was still open. A pinned, read-only
SSH monitor passed two smoke samples and began a detached 24-hour
run at 2026-11-24 12:32 UTC, expected to end 2026-11-25 12:32 UTC.
First full-run sample returned Jellyfin HTTP 200, about 9.45 GiB free,
peak measured sensor 46.5 C and no alerts. Private evidence:
`build/emmc-soak-20261124T123104Z/24h/`. Full-duration result pending.

## NVENC first-IDR gather

PASS offline replay of the 44-word Host1x gather with three vendor
syncpoint-prefix cases. The host model enforces proposed directional
DMA windows, page guards and the Tegra210 aperture. PENDING actual
completion selector and increments, driver-owned mapping/submit/reset,
and physical first IDR output. The eMMC appliance was left running.

## NVENC Falcon reset test staged

PASS host compile/link, complete ARM64 kernel build, bundle verification
and QEMU init negative check. A reset variant is available privately
under `build/releases/shield-nvenc-reset/` with eMMC disabled and no
encode job. PENDING physical reset/restart and in-flight DMA teardown.
Host replay traced the syncpoint selector to the caller's H.264 init
field. The actual value and observed completion remain open.

## NVENC reset hardware preflight

The complete reset bundle was copied to Windows Downloads and its
manifest verified there. Read-only SSH confirmed normal LNX still
contains the eMMC boot image, SOS contains the known USB rescue
payload, and the current root is UDA. At preflight the 24-hour soak
had 200 samples with no alerts and was still active. The physical
reset test is pending a dedicated attended SOS flash approval.

## Storage-specific soak checks prepared

The extended monitor records the actual root block device and writable
state, and flags ext4 recovery, MMC timeouts and other block I/O errors.
Two read-only smoke samples on UDA passed with zero storage messages or
alerts. The 24-hour baseline continues with its original criteria and
had 204 alert-free samples at the smoke check. Use the extended checks
for the configured-server operational soak.

## NVENC fixed test frame staged

The 256×256 tiled input, replay-validated QP 28 picture setup, and
raw allocation/completion output checks are ready. An independent
software H.264 decode verifies the positive control and rejects invalid
ranges and swapped chroma. No NVENC frame submitted. PENDING physical
reset and driver-owned Host1x job. eMMC soak continues independently.

## NVENC first-frame IOMMU preflight staged

The combined reset and DMA preflight is built under
`build/releases/shield-nvenc-dma/`. The isolated kernel maps all eight
fixed first-frame windows with guards and checks cleanup. The variant
boots from RAM and requires the explicit Tegra IOMMU domain. The vendor
trace found the default and opt-in selector values. Shield validation,
real device writes, completion ordering and the encoded IDR remain pending.
The eMMC soak continued on the same boot, with 224 samples and no alerts
at the checkpoint.

## First NVENC command buffer prepared in the driver

The driver builds the fixed 44-word gather from its guarded IOVAs and
allocated syncpoint, and copies both pinned inputs into mapped memory.
Local image `build/releases/shield-nvenc-idr-prepare/` contains this
preparation. The ongoing eMMC soak remained on one boot with 229
alert-free samples at the check. Physical preflight and first native
H.264 output remain pending. Carry this code into the first submission
build without a separate preparation-only hardware run.

The combined reset, guarded DMA and fixed-IDR preparation bundle is
staged in Windows Downloads under `shield-nvenc-idr-prepare`. Its
PowerShell verifier passed. A read-only SSH check confirmed eMMC root,
active Host1x and the deployed DT's disabled NVENC node. The 24-hour
baseline continues; defer the attended SOS test until it finishes.

## Jellyfin surround playback

The deployed Jellyfin FFmpeg already offers AC-3, E-AC-3, DTS and TrueHD
decoding, and Direct Play can serve the original audio to a capable
client. The dev5 candidate preserves 5.1/7.1 AAC-LC output on supported
SDR HEVC hardware video routes. DTS/TrueHD decode jobs fall back to
full Jellyfin FFmpeg when needed. Package candidate is staged locally
under `build/surround-audio-check/packages/`; the deployed system
was inspected read-only. Android TV and receiver playback remain pending.

The canonical full image profile now stages the surround-enabled dev5
packages. The checked bootstrap kit is
`build/surround-next-image/bootstrap-input/`. It includes the updated
Jellyfin adapter built from source and the locked native runtime.
The existing hosted CI input source inventory still needs review for
separate NVENC and HDR changes before hosted image builds resume.

## Dashboard media uploads staged

The canonical dev6 image profile includes the dashboard upload queue
and the prior surround support. The verified bootstrap kit is
`build/dashboard-upload/bootstrap-input/`. Uploads use the registered
ext4 media drive, one file at a time, under the existing console session.
The live Shield is unchanged.

## HDR10 Jellyfin candidate staged

Compatible clients can Direct Play HDR. The optional dev7 HDR profile
adds a constrained 4K HDR10 Hable transcode route using NVDEC, 10-bit VIC
scaling, CPU tone mapping and CPU H.264 encode. It uses the tested native
runtime and the current dashboard and surround changes. The standard
image profile retains its existing media runtime. The HDR kit is at
`build/hdr-appliance/ready/bootstrap-input/`. Live client acceptance is
pending.

## Nested media folders staged

The dashboard can browse and create subfolders and upload into the
displayed destination. Verified image inputs are staged under
`build/nested-media/standard/bootstrap-input/` (dev8) and
`build/nested-media/hdr/bootstrap-input/` (experimental HDR dev9).
The live Shield is unchanged.

## Atomic update selector prototype

RAUC 1.13 installed a signed update into an inactive loop slot in ARM64
QEMU. The persistent selector used simulated boot identities to return to
A after an unconfirmed B attempt and to retain B after confirmation.
Wrong-key, wrong-board and corrupt bundles left both slot images intact.
Real root boot, watchdog behavior and rollback-safe application state
remain open. The live Shield is unchanged.

## Real A/B root boot rehearsal

Five ARM64 QEMU runs switched into two actual read-only fixture roots.
An interrupted B migration returned to A and its byte-identical SQLite
database. A fresh B state directory then migrated and confirmed; the
next boot kept B. The signed installer and appliance health gates remain
separate. The live Shield is unchanged.

## HDMI boot console

PASS local boot-payload validation and generic ARM64 serial boot. The eMMC and
USB variants keep real timestamped kernel warnings and errors and show colored
systemd status with unit descriptions. Debian factory defaults select Terminus
12×24 after the early built-in font. The running Shield reports a 1920×1080
firmware framebuffer. The new payload, font appearance and retained tty1 output
remain pending attended Shield verification.

## Signed update and Jellyfin health rehearsal

PASS one isolated ARM64 QEMU instance booted full Debian appliance dev4 and
dev10 roots in the sequence A, B, A, B, B. RAUC 1.13 installed the signed dev10
root. The first B boot deliberately failed Jellyfin health, and the following
A boot verified the original database hashes before starting Jellyfin. The
second B boot passed HTTP and SQLite checks before RAUC marked it good. B
stayed committed after another reboot, with the same Jellyfin server ID.
Actual Jellyfin version migration, watchdog-triggered rollback and Shield
deployment remain pending.

## Dashboard summary cards

PASS local Chromium and ARM64 package assembly. The seven summary cards share
one row with equal widths above 750 px and use two columns on narrower screens.
The change is ready for the next appliance build.

## Dashboard green theme

PASS local Chromium and ARM64 package assembly. The dashboard, sign-in form
and Ghostty terminal share a graphite palette with bright green accents.
Deployment is pending the next appliance build.

## HEVC and NVENC host fixtures

PASS refreshed the default local HEVC and NVENC fixtures from current sources.
The HEVC package hash check and QEMU-user Main8/Main10 software decode passed.
The compiled NVENC fixture passed all five bootstrap checks. Hardware encoding
acceptance remains separate.

## Codec build refactor

PASS refactored local HEVC full, runtime-only and HDR builds, HEVC packaging
and NVENC bootstrap generation. Generated codec sources and the NVENC patch
matched the earlier fixtures. The HEVC archive rebuilt byte for byte even
under a restrictive umask. The full suite passed.

## Refactored HEVC on the Shield

PASS hardware Main8 and Main10 4K NVDEC and 1080p VIC from the refactored
binaries staged in RAM on the running eMMC appliance. Both full-size
decoded frames matched standalone software references. The HDR build
converted 120 frames from 4K HDR10 to limited-range 1080p BT.709 H.264 with
AAC at 24.86 fps on the test clip. Jellyfin remained healthy on the same
boot, and LNX/SOS matched their reviewed image prefixes. NVENC remains
pending an attended recovery diagnostic. The active DT reports it disabled.

## NVENC preflight and normal eMMC recovery

PASS operator-reported fixed IDR preparation on hardware. SSH verified
the normal eMMC boot, reviewed LNX and restored SOS prefixes, zero failed
units and Jellyfin HTTP 200 after startup. First encoded frame remains
pending. The earlier eMMC service soak completed 24 hours on one boot
with 1,440 samples and zero alerts.
