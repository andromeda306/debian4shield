> Historical snapshot through18 November2026. Current facts live in
> [STATUS](../STATUS.md) and [acceptance](../LATEST_BUILD_ACCEPTANCE.md).
> Pending labels below may have been superseded.

# Current status — 2026-11-18

## HDMI preservation hardware PASS — 2026-11-18

User-deployed bootfb candidate resolved HDMI loss. SSH confirms both SORs
disabled; same VIC kernel, zero failed units, server/guards active. Main10
NVDEC/VIC288frames26.136fps/43.5C PASS; temporary staging removed.
Canary and all5 closed-journal hashes persisted unchanged. BUT two journals
active at shutdown have new damage; root ext4 replayed again. Shutdown
write durability remains FAIL/OPEN; evidence preserved, no deletion.
Private receipts:build/live-dev3-20261118/bootfb-*. User reports display success;
no native HDMI hotplug guarantee or multi-cycle durability claim.

## Durability/HDMI follow-up — 2026-11-18

Root replayed ext4 journal before fsck clean: successful recovery, NOT proof of
clean previous unmount. Three archived journals fail host+Shield verification;
new rotated journals verify. Three8MiB fsynced/O_DIRECT file trials PASS; no
online mismatch, power durability still OPEN. Small canary+closed-journal hash
baseline saved privately for next separately approved cycle.
Separate bootfb candidate built locally: only unused SOR1 status changes from
reviewed server; same kernel/firmware/U-Boot/modules. SOR probe clock reparent
is an HDMI lead; physical preservation remains UNTESTED. No driver/clock live
changes or second poweroff. Full framework PASS243tests122.021s.
Details:debian/HDMI_DURABILITY_FOLLOWUP.md and LATEST_BUILD_ACCEPTANCE.md.

## Attended restart follow-up — 2026-11-18

Restart PASS: clean ext4/fsck, zero failed units, services active,14.176s
kernel/userspace. HDMI loss is separate: simpledrm blank4, native display
controllers disabled; unblank0 accepted, user confirms no signal after unblank.
Journal corruption recurred; archives preserved privately, current files verify.
Shutdown capture/late hook execute bits were missing; fixed source+live0755,
manual bounded/fsynced capture PASS,4 real package tests PASS. User confirms green LED went out without pulling power; physical poweroff
PASS (duration unknown), but journal durability remains open. No second poweroff
authorized. See latest
LATEST_BUILD_ACCEPTANCE.md entry for caveats and evidence.

## Latest-build physical QA — 2026-11-18

Current acceptance matrix: LATEST_BUILD_ACCEPTANCE.md. PASS full Main10 SDR
NVDEC/VIC1080p+CPUx2642878frames34.246fps/55C;24 seek hashes match accepted
checkpoint. Live Main8/Main10 HLS/AAC/SRT/poster/seeks/cleanup PASS; peak1.067GB,
zero throttle/OOM/HTTP failures. Mixed GPU transcode+2LAN clients314MB exact,
max API77ms/web27ms/SSH800ms. Dashboard Chromium/PTY/logs/mobile PASS.
Root USB GPT metadata verified read-only on Shield; Ethernet1000full/noerrors;
actual tmpfs/log caps verified; no missing-media root write/share possible.
Known follow-ups: generic Wi-Fi MAC (scan works, association untested), requested
optional Realtek firmware absent (future seed fixed, no live install), older8MiB
corrupt journal preserved privately while active journals verify. No reboot.
Android TV test library prepared; actual client, power/SSD/Wi-Fi/soak pending.
Private receipts:build/live-dev3-20261118/. All custom packages remain dev3.

## New packaged image running on Shield — 2026-11-18

HARDWARE first boot/strict SSH login PASS. Actual kernel7.3.3-shield-vic-test and
all four packages0.2.0~dev3, root/dev/sda1 ext4 rw; wired network working,
SSH/Jellyfin/web console/thermal guard active, zero failed units,2.8G root free.
Observed idle42.5C CPU/42C GPU. Changed host key cross-checked via authenticated
web console and stored in separate ignored trust file; temporary password used.
No live keys/settings modified. Private receipts build/live-dev3-20261118.
New-path physical GPU playback, real SSD/Samba, Wi-Fi, repeated power/storage
recovery and soak remain separate acceptance gates. No agent reboot/flash.

## Independent rewritten USB GPT verified — 2026-11-18

After full-write GPT-check error, independent read-only captures show ALL3 planned
metadata regions exactly correct: primary prefix, physical-backup entries/header.
Primary entries match image; darcy-root present; CRCs valid. Full data readback
had already passed. No more rewrite indicated. Safely eject/reconnect and inspect
once before Shield boot; physical cold persistence/hardware boot still pending.
Earlier generic readback error cause unconfirmed; local writer switches final
metadata verification to independent read-only512-byte-buffer handle.

## USB replacement authorized/prepared — 2026-11-18

GPT-only dry-run refused actual root hash mismatch; no USB writes. User explicitly
authorized complete external USB overwrite instead of preserving contents.
Prepared tested full writer Write-UsbImage.ps1 + build/usb-rewrite-dev3 plan:
complete image copy, normalized physical-end GPT, full readback verification.
Linux PowerShell regular-file test PASS including full root SHA and independent
GPT checks. User Windows execution pending; no device/Fastboot commands by agent.
Do not bypass old repair hash guard; use full rewrite and inspect after reconnect
BEFORE Shield boot. Kernel/recovery payload unchanged; no more flashing indicated.

## Current hardware blocker — 2026-11-18

User dev3 USB boot sees sda without sda1. Captured primary and physical-backup
GPT arrays are empty despite valid header/array CRCs. Root first64KiB matches
dev3 image; whole physical root integrity not yet checked. User reports Etcher
completed; cause remains unknown. No further kernel flash indicated.
Prepared/tested GPT-only restoration under build/usb-gpt-restore-dev3-reviewed;
Restore-UsbGpt.ps1 defaults to full-root-hash read-only dry-run and backups.
Four-range write totals33792 bytes, excludes MBR/root, requires explicit user
approval/-Apply. Independent GPT and actual Linux PowerShell regular-file tests
PASS; Windows/physical dry-run and repair pending. No physical writes by agent.

## Corrected dev3 test candidate ready — 2026-11-18

Latest private candidate: build/releases/shield-appliance-20261117T225250Z.
All four packages0.2.0~dev3; missing mutable Samba drop-in directory fixed.
PASS240 local tests/134.368s; native signed APT refresh with zero outstanding
upgrades,284 factory package checks, ext4/GPT/full partition hash, exact-image
ARM64 VM first boot and real loopback SMB upload/download/auth/absence tests.
SMB1MiB Unicode transfer hashes match; wrong password refused; account deferred
until media registration, mount-first ordering and no root fallback PASS.
Console/Jellyfin200, SSH active, unique first-boot identity, zero failed units,
2918436864 root bytes free, one paired VIC module tree and clean VM shutdown.
Receipts:build/appliance-20261117/{bootstrap-dev3-reviewed,image-dev3,vm-dev3-media}.
Final image SHA256:b3a1bc2a70eafb77cdb2661153aa18833b5b171d40b8bd1bf44ec51b797354bb.
Bundle20 artifacts readback checked; four archived package hashes match; Windows
filename compatibility checked locally (PowerShell execution pending).
Kernel/recovery payload unchanged. No physical USB/Shield writes or reboot.
Factory image resets application setup; automatic state restoration/atomic OS
updates are NOT implemented. Prefer spare USB and retain working deployment.
C1/C2 clean packaged prototype achieved; source closure/hardware acceptance remain.
Earlier pending/failure entries below are historical and resolved by this result.

## Latest integration correction — 2026-11-17

Dev2 fresh root boots, but fresh Samba registration found a missing mutable
systemd drop-in directory. Source fixed and targeted real-script fixture PASS;
all four packages advanced to0.2.0~dev3. Native verified-factory refresh and
corrected-image Samba VM are pending. Do not promote the dev2 image as the final
server candidate. No Shield or physical USB change.

## Clean package-owned image checkpoint — 2026-11-17

PASS clean native bootstrap260 packages; no factory root clone. New root archive
284 package file checks, ext4/GPT/full partition hash and fresh generic ARM64 VM
first boot PASS. Kernel7.3.3-shield-vic-test, one paired module tree, unique host
keys/machine identity, SSH active, console/Jellyfin200, zero failed units,
2882191360 root bytes free and clean VM poweroff. Full239 tests PASS/127.343s.
Artifacts:build/appliance-20261117/{bootstrap-reviewed,image,vm-clean-firstboot}.
Samba fresh-image VM/bound-receipt packaging in progress. No physical Shield boot,
full source-input reproducibility, state activation or atomic updater acceptance.

## Full package and state checkpoint — 2026-11-17

PASS four ARM64 components0.2.0~dev2: platform, console, accepted media runtime,
appliance profile. Locked addon/license inputs, vendor paths and missing-only
atomic first-boot defaults implemented. Actual dependency-enforced ARM64 VM
install/reinstall,17 hash-matched legacy overrides, unchanged credentials and
identity, console/Jellyfin HTTP200, zero failed units and clean VM shutdown PASS.
Receipt:build/appliance-20261117/vm-full-setup/VM-CHECK.json. Latest bootstrap
package variant additionally contains the reviewed manual GPU blacklist.
226-test suite PASS before state additions;5 offline state tests PASS separately.
C3 private capped snapshot/restore staging handles committed SQLite WAL, hashes,
exact app versions, selected admin/public-key capture and conservative three-way
configuration selection without modifying a target. Password/group/ownership
application, concurrent config conflict resolution, persistent layout and restore
activation remain open. Ten focused state tests PASS.
RAUC inactive-loop-slot ARM64 VM PASS (vm-rauc-service/VM-CHECK.json):
wrong signer/corruption/board rejected, active slot/state unchanged, valid inactive
content checked and next-primaryB selected. Simulated activeA is explicit; no
actual slot boot/rollback or application migration proof. Clean signed-repository
ARM64 bootstrap subsequently passed (see checkpoint above);
initial integration failures are retained in build/appliance-20261117. No new
complete image/physical acceptance or atomic Shield updater is claimed.
See debian/APPLIANCE_BUILD.md. Running Shield and previous release unchanged.

## Package-owned platform foundation — 2026-11-17

Actual ARM64 shield-platform and shield-appliance0.1.0~dev1 packages built from
explicit debian/appliance/release.json. Platform/static unit/helper relocation
and conffile ownership implemented; no host/Shield package install. Deterministic
packages across repeated builds/umasks; changed-conffile upgrades/reinstall/remove
preserve operator config and unowned state in disposable dpkg roots.
Real ARM64 VM dependency-enforced install/reinstall PASS,16 unchanged legacy
unit overrides adopted only in snapshot, vendor unit path/storage guard execution,
Jellyfin restart HTTP200 and identity/host-key/test-state preservation PASS.
New dashboard package-declared profile/kernel-match display locally Chromium
verified; missing metadata remains explicit, atomic updates unavailable.
Receipts:build/appliance-20261117/. Remaining C1/C2: console/media packaging,
complete upstream package inputs, first boot and safe legacy/image integration.
Final219 local tests PASS/112.903s; browser regression PASS.
No complete packaged image or atomic updater is claimed.

## Completion/lifecycle design — 2026-11-17

User requests final OS integration with persistent state and atomic changes.
Recorded debian/APPLIANCE_LIFECYCLE.md: current overlay/addon/cache dependencies,
C1–C8 package/build/state/update/recovery/acceptance/maintenance gates, and separate
HDR/NVENC delivery gates. APPLIANCE_TASKS/NEXT now prioritize C1/C2 packaging and
manifest, then state/migration and VM-tested boot/update transactions.
Current fixed PARTLABEL=darcy-root and single recovery kernel are blockers to
claiming full A/B kernel+OS atomicity. RAUC is an evaluation candidate, not installed
or selected as a proven Shield integration. dpkg/symlink activation is not full
power-cut-safe OS/application rollback. No runtime/image/hardware changes made.

## Reliability and next media tasks — 2026-11-17

Active queue: APPLIANCE_TASKS.md (HDR tone mapping and NVENC explicitly TODO).
Upstream thumbnail performance tradeoff now applied live and defaulted in source.
Poster generation+Main10 HLS/seeks/AAC/SRT+2LANclients PASS: sampled peak965304320
bytes, zero new memory.high/OOM kills, max LAN API0.251s (prior9.546s).
CPU-only HDR neutral reference: zscale/Hable PASS, tonemapx FAIL at brightest
patch; no GPU HDR or global tone-map enablement. See HDR_TONEMAPPING.md.
Fresh logging-policy image offline/read-only inspection/normal ARM64 VM PASS.
No reboot, kernel/firmware/physical storage change. Refreshed candidate:
build/releases/shield-reliability-20261117T183327Z
Final213-test regression PASS; physical fresh-image boot remains pending.


Latest candidate: build/releases/shield-main10-vic-20261117T171417Z.
Main10 GPU scaling/HLS and mixed2-client LAN smoke PASS. API worst9.546s remains
a responsiveness follow-up; web/SSH under0.031s/0.437s. New image normal/media
VM PASS; attended Shield deployment and Android TV/soak remain pending.


## Main10 GPU scaling milestone — 2026-11-17

PASS complete2878-frame SDR Main10 NVDEC/VIC1080p:28.066fps,35C,
372449280 peak cgroup bytes, clean kernel. First actual frame53.340dB Y/
58.462dB UV against independent CPU policy. Documented packed byte-plane
views avoid native P010 assumptions; full10-bit reference pictures unchanged.
Explicit opt-in8-bit SDR output truncates low2bits before2-tap scaling.
No HDR tone mapping, hardware encoder, kernel or clock change.
Receipts: build/main10-performance-20261117/{main10-vic-frame,scaled-full}.
PASS: whole-stream CPUx26435.712fps;8 moving frames minimum52.956dB Y/
57.483dB UV;24-frame scaled seek exact; live Jellyfin Main10 HLS/AAC/SRT/
forward-backward-restart PASS,21ms initial A/V offset, zero remaining workers.
Current installed package7b4b6ab74762; priorbcc5ad482862 retained for rollback.
209 local tests and exact new-image normal/media ARM64 VM PASS. CPU image
extraction concurrent with playback can cross MemoryHigh; test library now
disables fetchers. See RESOURCE_POLICY.md; preserve memory caps.
Earlier unsupported-format/9.349fps statements below describe prior checkpoints.


## Main10 readback optimization — 2026-11-17

PASS complete2878-frame Main10 stream with SIMD unpack and one persistent CPU
worker (two download partitions):147.790s/19.474fps,~373MiB peak,41C, clean kernel.
Previous full-stream9.349fps ->2.08x. First24 hardware frames CPU-exact; Main8
VIC single-frame hash unchanged. Still below real-time; no Main10 GPU scaling
claim. Profiling96 outputs/100 decoded frames: baseline NVDEC15.92ms, download
47.28ms,planar38.79ms; SIMD reduces planar to9.26ms, two workers reduce download
to25.43ms. Current accepted package defaults to2 workers; one-worker override
remains available. No new kernel, clock, firmware, reboot or disk write.
Regression206 PASS/110.579s plus12 packaging/adapter tests PASS after defaults.
Build reuse checks unchanged ABI/parser/executable; only private runtime code
is rebuilt. A current-product symlink keeps tests on the actual accepted build.
Receipts: build/main10-performance-20261117/. New VIC plane-format probe is
separate, synthetic operator validation only, not installed in Jellyfin.


Latest completed sequential checkpoint: full Main8/Main10 streams, audio/text
and LAN concurrency PASS; exact image/VM/SMB/missing-media checks PASS;203 local
tests PASS. Actual Android TV and attended hardware/24–72h gates remain open.
Next GPU task is Main10 scaling: TRM does not document P010 VIC input. See
MAIN10_SCALING.md/VALIDATION_QUEUE.md; no direct-format assumption or GPU job
was added for this research. Live packagef6cc0aebc8f8 is active.

## Active sequential validation — 2026-11-17

Current queue: VALIDATION_QUEUE.md (user requested the seven priorities in order).
PASS complete unlooped120.036583s Main8:2878 frames NVDEC/VIC/CPUx264,
99.420s elapsed/28.948fps,~281MiB peak cgroup memory,45C monitor peak and clean
kernel. The new stream explicitly enables SAO as well as B2/ref2/open-GOP/WPP.
Main10 initially refused four retained references after3 CPU-exact frames.
Corrected this policy within unchanged budgets: five4K P010 surfaces124723200B
<128MiB; global GEM256MiB and768MiB benchmark cgroup unchanged. First24 Main10
frames CPU-exact (low bits exercised); full two-minute decode PASS:2878frames,
9.349fps,373.4MiB peak/43.5C, stable memory and clean kernel. Mid/end seeks for
both depths also equal CPU pixels. Main10 GPU scaling/real-time remains open.
Live optional packagef6cc0aebc8f8 adds the observed stereo native-AAC mapping;
previous versions preserved. Final image and ARM64 VM/media checks PASS; release
repackaging below supersedes the previous candidate.
No new boot, flash or physical USB write. Receipts: build/hevc-long-20261117/.


Latest deployable candidate: `build/releases/shield-hevc-validated-20261117T160414Z`.

## Delivery and performance checkpoint — 2026-11-17

PASS bounded real-footage HEVC Main8:288 frames of moving4K content decoded
and VIC-scaled;24 full4K frames CPU-exact. CRA seeking initially failed on absent
ST_FOLL placeholders. Fixed only unavailable following-reference retention;
missing current references still fail.48 frames sought at4.004s match continuous
frames96–143 exactly. Admission now probes the requested input seek position.

Cached UV plane download avoids byte-wise WC/GEM reads. All288 optimized output
hashes unchanged:15.387s ->11.671s (24.678fps with hashing,~32% improvement).
NVDEC/VIC plus CPUx264 ultrafast/4threads:288 frames in10.354s,27.815fps to null,
277557248 peak cgroup bytes,40C. Source is a12-second locally HEVC-encoded section
of the user's H2644K footage: B2/ref2/open-GOP/WPP; ultrafast disables SAO.
This is not arbitrary-codec, long-session,4K30/60, HDR or hardware-encoding proof.

PASS actual Jellyfin API: byte-identical Direct Play,96-frame HLS segment,
8s-forward/4s-backward/restart; received seek segments independently decoded,
zero workers after stop, clean kernel and temporary-library cleanup. Unsupported
scaling lists select CPU before output; next supported GPU job succeeds.
Current package /opt/shield-hevc-5d431b001b97, archive
build/hevc-delivery-20261117/addon-cached-uv/shield-hevc-runtime.tar.gz,
SHA256 5d431b001b971c00969eb6ffac9ad13ca91042d1a55857a249ff4e6400849417.

Next-image parity implemented: safe encoding defaults, THP policy, DRM autoload
and opt-in supported-vic-server boot profile. Exact inherited modprobe guard is
removed only on selection; unknown custom guards refuse. Host payload check
proves only bootargs differ, kernel/firmware/hardware tree unchanged. Final
factory image image-deploy/ passed fsck,1157 payload owner/hash checks and no
machine/SSH/live-Jellyfin identities. Disposable ARM64 VM PASS: zero failed units, Jellyfin/web HTTP200, unique
identities generated in the snapshot, clean shutdown. QEMU does not emulate
Tegra engines/cboot/PMIC and this is not a Shield boot acceptance. No flash,
USB write or Shield reboot. Running service still uses volatile diagnostic-mask
bypass until an attended deployment changes that boot profile.

Resource audit: root2.5GiB free, journal24.3MiB/128MiB cap, transcodes256MiB tmpfs
(empty after cancellation), file logs32MiB tmpfs. Added web console256MiB pressure/
512MiB hard cap/no swap/128 tasks locally and live without restart. Private online
single-SQLite/config backup (~1.5MiB) passed disposable restore/integrity check;
never use this unique account/device state in reusable images. No failed units.
Full local regression198 PASS (166.509s);11 targeted tests after autoload guard/backup
correction PASS. Current queue: HEVC_TASKS.md. Receipt root:
build/hevc-delivery-20261117/. Longer media/Main10, browser/concurrency, SSD/Wi-Fi,
attended storage/power and24/72h soak remain distinct acceptance tasks.


## Live Jellyfin hardware integration — 2026-11-17

PASS: user-authorized fresh Jellyfin setup and actual authenticated HTTP API
playback through the running service. Temporary bring-up admin configured as
approved; no credentials or API tokens are included in reusable images.
Original configuration/database backed up privately before activation.

Direct Play returned the original HEVC MP4 byte-for-byte. Forced Main8 4K to
1080p HLS used NVDEC decoding plus VIC scaling and CPU libx264 encoding. Received
segment independently probed as H2641920x1080 (590508 bytes, one frame). This is
short integration evidence, not sustained real-time or broad codec conformance.
Receipt: build/live-jellyfin-20261117/LIVE_VIC_RESULT.json (private).

The first live run decoded on hardware but scaled on CPU: Jellyfin generated an
escaped aspect-preserving scale expression rather than literal dimensions.
Adapter now recognizes that exact expression only for Main8 3840x2160, preserves
other filters, and selects VIC. Targeted regression covers that distinction.
Installed package /opt/shield-hevc-a18e4a852e4d; archive
build/live-jellyfin-20261117/addon-live/shield-hevc-runtime.tar.gz,
SHA256 a18e4a852e4dcd5854d9b8a304bb8601b642dbfd765a8b6a4a29073c9f40425d.
Binary/library unchanged from the prior product acceptance.

Live Jellyfin is active with the adapter selected, HWA type none, CPU x264
ultrafast/4 threads and HDR processing disabled. No global VAAPI claim. Added
15-small-pages.conf locally and live to preserve the successful THP-disabled
startup policy. Existing memory/tmpfs/storage limits remain. Root free2.5GiB.
Integration library/media removed, test session logged out and volatile token
removed; service remains usable. Initial setup required GET /Startup/User before
POST /Startup/User (initial POST alone returned404); first migrations took71.7s.

IMPORTANT: diagnostic kernel cmdline still masks jellyfin.service. Activation
uses a reviewed runtime /run/systemd/system.control unit override, which vanishes
on reboot. No boot configuration, driver, firmware or physical disk was changed.
Persistent server boot profile selection remains an attended deployment task.
Next: sustained real-media throughput and seeking, resource/fault recovery, then
production acceptance. Hardware encoding, HDR and unsupported HEVC remain separate.


## Implemented and installed optional HEVC runtime — 2026-11-17

The active code is now a reusable FFmpeg/DRM implementation, not the embedded
fixture executables. FFmpeg options -shield_nvdec1 and -shield_scale1080 1
consume real SPS/PPS/slices and RPS/POCs. The runtime retains ST_FOLL pictures
as well as current references, manages bounded GPU pools and handles I/P/B,
SAO/WPP/deblocking and Main8/Main10. Main8 VIC output returns1080p FFmpeg frames
without full4K readback; Main10 returns full-precision planar10-bit frames.

PASS actual MP4 hardware integration with product build:
- Main10 eight reference frames:884736 planar bytes CPU-exact (6eeb9da6...).
- Main8 B/WPP/SAO/deblocking input:442368 bytes CPU-exact in display order
  (928c4c87...). No synthetic packet/config arrays are linked into this path.
- Main8 real4K MP4 ->VIC1080p:3110400 output bytes, CPU-area PSNR54.4608dB Y /
  40.2166dB UV. Correct dimensions pass through the real FFmpeg output pipeline.
All runs: no new kernel messages, clean staging/units, installed old H264 driver
unchanged. Short inputs validate integration, not sustained production behavior.
Product binary459218b723853c35e1a85d64b9fabb8c588f107a26a8c340690ae97cade2b613;
libshield-hevc a5cab3245ae13360f01e81dda5fb72d324aa645545c9ede19a7528164295df97.
Private receipts: build/hevc-runtime-20261117/{main10-stream,normal-feature-stream,
vic-stream}/RESULT.json.

DELIVERED optional package and live versioned install:
/opt/shield-hevc -> /opt/shield-hevc-e402f02b1a27.
Archive build/hevc-runtime-20261117/addon-final/shield-hevc-runtime.tar.gz,
SHA256e402f02b1a2798edf368dafbc4ed9bb7efee2e0821918b9bc554fd348f243ed0.
/opt/shield-hevc/bin/ffmpeg-direct is the manual CLI;
/opt/shield-hevc/bin/ffmpeg is the optional Jellyfin adapter. It preserves
Direct Play/other jobs, admits supported HEVC at startup, selects CPU on startup
refusal, and fails fast on midstream errors. Existing system FFmpeg, Jellyfin
settings, drivers, kernel, firmware and boot configuration were not changed.
An initial version is preserved; update switched only the hash-identified
managed symlink atomically, adding explicit fail-fast -xerror to entrypoints.

PASS installed adapter run as user jellyfin: actual HEVC4K ->NVDEC ->VIC1080p
->CPUx264 ->HLS. Independent probe: H2641920x1080,one frame;590623bytes temporary
output, removed afterward; no new kernel messages. Receipt adapter-hls/RESULT.json.
This is a real Jellyfin-style command, not production server/client acceptance.
The diagnostic boot still masks Jellyfin; no service activation was attempted.

Next-image implementation: optional DEBIAN_HEVC_RUNTIME_ADDON archive plus
DEBIAN_HEVC_USE_FOR_JELLYFIN=yes stages the package and selects the adapter in
staged /etc/default/jellyfin. Fresh build-tree-only staging refuses redirects
and existing custom FFmpeg settings. No automatic driver loading or physical
writes. See debian/HEVC_RUNTIME.md. Source/config/package tests195PASS107.674s,
no skips; local-tests-final.log. No private login or host keys are packaged.


## HEVC 4K decode and VIC1080p proof — 2026-11-17

PASS hardware, separate fixed one-IDR executable:3840x2160 Main8 decoded to
12441600 visible NV12 bytes, every byte CPU-exact. SHA256
973424bb0952322a5264ee57ba046bffc880397d6cde784a53e534abecac159b.
Binary6520de20fa21da54ab53b0e90cedaee44e84bacf3415e936ed7cf9655b0e7679.
Receipt: build/hevc-priority-20261117/hardware-4k-main8/RESULT.json.
Native/ARM64 picture agreement and actual command mocks passed for larger
bitstream,18,411,520-byte scratch and12,472,320-byte padded tiled surface.
The 4MiB host NAL envelope/4MiB executable transfer bounds apply only to the
larger reviewed one-frame fixture path; earlier installed driver is unchanged.

PASS hardware pipeline: same HEVC frame -> unchanged reviewed VIC two-tap
3840x2160 to1920x1080 ->3110400-byte NV12 readback. Independent pinned CPU-area
reference comparison PSNR:54.4608dB Y,40.2166dB UV (predeclared minimum40dB per
plane). Output SHA2565f7047a47e0461d430ab2b37f561c05a43f280b418b7505e928411cbedd379d2.
Binaryb887dbd2ae1efdc5017b08d2f0b8a90aebc65c76411aae3eabf492fbd3d8c147.
Receipt: build/hevc-priority-20261117/hardware-4k-vic/RESULT.json.
VIC source is unchanged from the previously reviewed H264 scaler; no software
scaling or CPU decoding code is linked into this executable. CPU reference is
used by the controller for comparison only. Chroma quality on varied content
and siting still need review; this is not byte-exact scaling or full conformance.

Both tests: no new kernel messages, zero error fields, waited fences, RAM
staging removed, installed H264 driver unchanged; sampled temperature32.5C.
Pipeline unit peak35.7MiB, no swap;236ms includes setup and one frame and is
NOT a sustained-frame-rate benchmark. No installation, firmware/kernel changes
or physical writes. Next: varied/reference4K streams, sustained performance,
generic runtime parameter translation and optional FFmpeg/Jellyfin integration.


## HEVC Main10 precision proof — 2026-11-17

PASS hardware: separate 192x192 Main10 IDR executable produced 110592 P010
bytes exactly equal to the CPU 10-bit reference after layout conversion.
Output SHA256 e532f1ceb8aaba84636ee2d51ba3cefa02f80e01230a4861abd9b830a394af5e.
The CPU reference contains nonzero low two bits; exact equality therefore
checks actual10-bit precision, not merely an8-bit preview. Firmware stride256
pixels corresponds to512-byte rows; init_qp includes the10-bit +12 offset.
Native/ARM64 packet generation and actual command-buffer mocks passed before
hardware. Explicit separate opt-in flag; one embedded input and one job only.

Binary SHA25629543ce8c4c8f6fb5c0505e7973416a89421745ad51da4d5a9fd3dd5ae38fbd3.
Private receipt: build/hevc-priority-20261117/hardware-main10/RESULT.json.
Sampled peak32.5 C, completed fence/nonzero cycles/zero error fields,
no new kernel messages, RAM staging removed, installed H264 driver unchanged.
No production install, firmware/kernel change or physical writes.59ms unit
runtime includes startup and tiny frame; not a throughput result.

Main10 reference frames, HDR/tone mapping, arbitrary content,4K processing and
Jellyfin integration remain pending. Main8 already has eight CPU-exact I/P
frames with two retained RPS pictures; do not conflate the two scope gates.


## HEVC Main8 first hardware frame — 2026-11-17

PASS: separate embedded-input executable decoded one 192x192 Main8 IDR on the
Shield. All 55,296 visible NV12 bytes match the CPU reference exactly (SHA256
42c3721def39acdd0fb18c75eaebf0ed637e43669e0d07f8ba8f384c25ce15d3).
Binary SHA256 d8e6a379bc141278e33737934fb1f2e6bb6d71ca72bad5f66c062dc2d82de60f.
Receipt: build/hevc-priority-20261117/hardware-hevc-status/RESULT.json.
61 ms service runtime is startup plus one tiny frame, NOT a throughput benchmark.
Peak sampled temperature 32.5 C, no new kernel messages, staging removed,
installed H264 driver unchanged. No global installation or firmware/kernel change.

Host gates: actual FFmpeg header trace supplies first-IDR syntax; native/ARM64
picture packets byte-identical; 17 refusal cases leave the output unchanged.
Actual command builder with mock memory: 41 bounded relocations, 137 words,
all 17 surface slots valid. Native/ARM64 mocks check zero counters plus nonzero
cycles, all error fields and zero-cycle failures, and repeat-job refusal.
No mock was transferred to the Shield.

Failures and correction: initial 64x64 job failed the status gate; the common
nvtegra reference enforces HEVC min144 aligned64. The hardware fixture is now
192x192; 64x64 fixtures remain CPU/parser evidence only. A 192x192 attempt also
failed the borrowed H264 block-counter requirement. The public common decoder
checks HEVC error fields without requiring that counter. Updated HEVC-only
policy requires completed fence, nonzero cycles, zero block/error/slice errors,
and mandatory whole-frame CPU pixel comparison in the harness. H264 policy
is unchanged. Status raw words show zero block counters and nonzero cycles.
The first revised build failed compilation because the legacy header names
byte8 reserved; the pinned public header identifies byte8 as cycle_count.
Fixed that alias explicitly; native/ARM64 command checks then passed.

Current task list: AGENT/HEVC_TASKS.md. Next is P/reference-frame translation,
then varied content and 4K->1080p; Main10 has its own precision/surface gate.
This one embedded synthetic frame does not establish generic HEVC support.


## Resumed checklist — 2026-11-17

Active again after the user-requested cleanup. All 181 local tests PASS,
including real retained image layout checks; no skips.

PASS: isolated optional GPU add-on acceptance produced 96 independently decoded
H264 1920x1080 frames. A 1 GiB transcode mount was refused before driver load;
256 MiB transcodes and 32 MiB logs passed. Peak sampled temperature 36.5 C,
no new kernel messages, temporary state removed, no global installation.

PASS: quiet driver regression matched all 96 decoded frame hashes with tracing
on/off. Successful per-frame output fell from 20,771 to 80 bytes; error/status
checks remain active. The installed driver is unchanged.

PASS (tiny fixtures): HEVC Main and Main10 CPU decode matched host references;
Jellyfin static whole-file and range delivery matched bytes with no encoder.
The initial metadata-readiness failure was fixed and the retry passed. This
is not HEVC GPU, 4K throughput, or real-client playback evidence.

Optional add-on remains experimental, finite and uninstalled. HEVC GPU work
remains host-only until T210 packet/workspace compatibility is established.
Private receipts: build/quiet-vpp-20261117/ and
build/hevc-20261116/live-cpu-delivery-ready/RESULT.json.

## Build storage cleanup and paused handoff — 2026-11-17

PASS user-authorized build-only cleanup:69obsolete targets removed,55.46GiB
reclaimed. CurrentVIC/rollbackrelease checksums,factoryarchives andbothGPUbuild
manifests PASS afterward. Recoverymaterial,USBbackups,activekernel/source/module
andVIC/HEVC work preserved. Detailed plan/receipts underbuild/cleanup-20261117/;
see BUILD_STORAGE.md. No Shield/physicaldisk/Windowscompaction actions.
GPU work remains paused. Preexisting uncommitted profile/addon/HEVC CPU/delivery
harness edits are preserved. Last local suite before pause:175PASS37.836s,
build/hevc-20261116/local-tests-baseline.log;new HEVC live baseline was NOT run.
Earlier full-H264 and Jellyfin segment seek/cancel/restart receipts remain under
build/full-h264-20261116/. Do not treat newer pending code as hardware verified.

## Finite longer-session and seek acceptance — 2026-11-16

PASS6912frames (288.288s repeatedinput) at31.583fps/218.855s elapsed. All6918
NVDEC submissions correct/zero-error;6913CPU-image markers;peak54.5C.106memory
samples:after60s RSS148336–152016KiB,minMemAvailable2284284KiB. Previous2880
frame run and one5sseek alsoPASS;seek2fullsizeframesCPU/GPUexact plus96encoded
1080pframes independently decoded. CPUx264,null-muxer longer runs,notnetwork
or fullmovie playback.172localtestsPASS37.456s;bothdefault/longbuildmanifests
andcurrentremotesourcehashPASS. Postcheck40C,zero failedunits,guardsactive,
2.5GiBrootfree,VICgated,8a installeddriverunchanged,no workers/stagingremain.
Defaultlimits2304/2400 preserved;separatecompile+runtimeopt-in7168/7200limits
remainfinite. No kernel/firmware/productionJellyfin/image/device writes.
See debian/VIC_SESSION_TESTS.md;private session-20261116/SUMMARY.json.

## Latest: finite longer-session and seek checkpoint — 2026-11-16

PASS separate opt-in long driver9c5098a253f54c05...;default2304/2400limits
preserved,diagnostic7168VPP/7200NVDEC limits remain finite. Both fresh builds
and native/ARM64 boundary tests PASS;172localtests PASS37.456s.
Hardware2880repeatedframes PASS31.352fps,55Cpeak;RSSplateaus~148MiB afterwarmup.
One5sseek PASS:two full-resolution CPU/GPU frames byteexact,96scaledH264frames
independently decoded. Near-five-minute repeated-input run still PENDING.
No kernel/globaldriver/Jellyfin change. No movie-length or client-seek claim.
See debian/VIC_SESSION_TESTS.md;private session-20261116 receipts.

## Latest: isolated Jellyfin HLS PASS — 2026-11-16

PASS Jellyfin-generated 4K H264 ->1080p HLS on the running VIC kernel, using
installed FFmpeg, separate guarded VPP candidate cfa801e8319a94db... and a private
fast/read-only FFmpeg adapter. Two received segments independently decoded as
H2641920x1080,96frames each. Captured trace tail:111CPU-image download markers,
105correct/zero-error NVDEC statuses;not full-stream accounting. Encoding is CPU
x264. No kernel/global driver or production Jellyfin configuration change.
Late isolated rescan resolved folder-only discovery.6Mbps request selected720p;
20Mbps request selected1080p,actual maxrate capped to source10,625,332bps.
No new kernel messages;zero failedunits;guardsactive;CPU45C;root2.5GiBfree;
VIC03 enable_count0;original8a installeddriverunchanged;labfiles/unitsremoved.
170localtests PASS37.996s after final receipt-validator tightening. Source
controller/client/launcher hashes match the passing hardware receipt. See
`debian/JELLYFIN_VPP.md`,private build/jellyfin-vpp-20261116/SUMMARY.json.
This is bounded video-only private-network integration,not production
acceleration. Movie-length guards,negotiation,quality,networkclients,seeking,
concurrency/fault recovery,HEVC and hardwareencoding retain separate gates.

## Latest: standard VAAPI VPP — 2026-11-16

PASS installed/unmodified FFmpeg scale_vaapi with separate opt-in backend.
Final CPU-backed-image path:33.293fps decode/scale/download,31.234fps with CPU
x264 vs21.045fps configuredCPU control (480frames,one nonrepeated section).
Eight output frames exact to prior baseline;96-frame encoded file independently
decoded. First shadow-only readback attempt gave no gain and is negative evidence.
168 local tests PASS;postcheck43.5C,zero failedunits,guardsactive,/tmpempty,
VICidle gated,installed8a driverunchanged. No kernel/global/Jellyfin changes.
Standard API subset is limited to4K->1080p NV12;job caps remain. Next is an
isolated Jellyfin command test after remaining capability/lifecycle review.
Hardware encode,broader conformance and production readiness remain unproven.
See debian/VAAPI_VPP.md and private vpp-20261116/SUMMARY.json.

## Earlier custom FFmpeg bridge checkpoint — 2026-11-16

PASS real FFmpeg scale_shield filter on existing kernel:8frames byteexact to
prior VIC baseline;96-frame1920x1080 H264 file independently decoded completely.
Encoder is software x264,not NVENC. Matched480-frame configured controls:
GPU decode/VIC/download37.889fps;hybrid x26437.121fps;CPU-only20.852fps.
Peak56C;postcheck44C,guardsactive,zero failedunits,/tmpempty,installed driver
unchanged andVICidle gated.167 local tests PASS. No workload remains.
Minimal diagnostic binary is not a drop-in Jellyfin FFmpeg replacement;stock
scale_vaapi does not use the new filter. Standard VPP/shared-surface integration,
full Jellyfin build and hardware NVENC remain separate gates. No install,kernel,
firmware,boot-slot or Jellyfin config change. See debian/FFMPEG_VIC.md and private
ffmpeg-20261116/SUMMARY.json.

## Current download and varied-content milestone — 2026-11-16

PASS two-worker CPU download:32.321fps over2304 repeated frames; paired same-
footage480-frame control26.675->34.393fps (+28.9%). Three nonrepeated sections
33.002/34.514/33.806fps,480 frames each. A narrow opt-in userspace candidate
corrects the I-slice==IDR assumption for the observed reference non-IDR-I case.
First48 full-size frames from every section are CPU/NVDEC byte-exact. No new
kernel faults;164 local tests PASS. Postcheck43C,guardsactive,zero failedunits,
/tmpempty,VICidle gated,installed driverunchanged. No workload remains.
No kernel change,global install,encoding or production Jellyfin claim.
See debian/VIC_DOWNLOAD_PROFILE.md and private profile-20261116/SUMMARY.json.


## Running hardware

PASS: user deployed the fresh VIC image and recovery payload. Actual kernel is
`7.3.3-shield-vic-test`; zero failed units. First boot mounted USB ext4 cleanly,
without journal replay or corrupted-journal rotation. Dashboard HTML/JS hashes
match the release; browser refresh resolved the stale UI.

Manual `modprobe --ignore-install tegra_drm` succeeded. VIC switched from the
19.2 MHz oscillator to PLL_P at 408 MHz. Workload sampling confirms that rate;
its clock is gated when idle. Jellyfin remains intentionally masked/inactive in
this diagnostic profile. No persistent driver or Jellyfin acceleration setting
was changed. The agent did not launch Windows device tools or perform a reboot.

## New scaling and boot-time checkpoint

PASS isolated 4K-to-1080p nearest-neighbour scaling. Three short 48-frame runs:
20.47 fps end to end, 24.81 fps processing-only, 1.115 CPU seconds vs software
25.68 fps/5.014 CPU seconds. Eight frames: luma exact to nearest CPU reference,
chroma very close (50–56 dB PSNR); not all-plane byte exact or filtered quality.
No encoding, sustained real-time or production VPP claim. Tested libraries were
RAM-only; installed driver unchanged. No remaining workload, guards active,
postcheck CPU 42 C, root 2.6 GiB free, zero failed units and no new faults.
See debian/VIC_SCALING.md and ignored scale-20261116 receipts.

Boot first-boot critical path includes 33.664 s Samba account setup. Local fixes
make Samba media-triggered and flush evidence files/directories instead of all
root writers. 159 tests and fresh offline image/ARM64 VM PASS; actual optimized
Shield first boot PASS31.484s vs42.372s earlier (not repeated controlled timing). Final-image registered-media VM checks PASS: authenticated transfers, wrong-password
rejection, missing-media refusal and mount-first account initialization. Running
Shield now has the boot optimizations;three key file hashes match. See debian/BOOT_TIME.md.

## GPU hardware result

PASS: first eight decoded H.264 frames match CPU output exactly for both sample
clips. Three short 48-frame runs produced median VIC download rates of 42.84 fps
at 1080p and 12.10 fps at 4K. Direct detile with two CPU workers: 38.24/12.51 fps;
CPU-only decoding: 91.91/26.25 fps. Historical VIC download was 23.9/7.3 fps,
but this is a comparison across checkpoints, not a clock-only controlled A/B.
No new engine faults, peak temperature 51 C, guards active, temporary files
removed. Postcheck: zero failed units, fan 2170 RPM, CPU 44 C, root 2.6 GiB free.

4K download is still below real time. No HEVC, encoding, sustained transcoding,
broad conformance, multi-stream or production acceleration claim. Default
library retains its MPEG2 contract guard; H264 stays explicitly opt-in under
`/opt/shield-decoder-experiments`. See CURRENT_GPU.md for precise limits.

## Storage integrity remains a separate gate

The earlier deployment suffered journal replay/corruption and inconsistent
inode aliases. Original Windows and workspace 4 GiB root backups are preserved:
SHA256 `a1e9e05078990c3f9f26c3a44c800e8a82902623978e47d543fceec67d646674`.
Only a disposable copy was repaired: fsck corrected link/count errors and
recovered an old shutdown capture; its recheck passed. That repaired copy was
NOT used for the fresh deployment. Underlying write-loss/durability remains
unresolved; a clean first boot does not prove a clean power cycle.
Evidence: `build/storage-review-20261116` and latest TESTS/DEBIAN_PORT entries.

## Current release and local validation

`build/releases/shield-vic-test-20261116T091728Z` plus ZIP; verified copy and
checksum also in Windows Downloads. Raw image SHA256:
`fcd70ef54f590188b6a393e3440655057dfe15208cabb194317116757af766fc`.
Built from the verified factory archive, with four matching module trees,
terminal above Network/Services and no recently observed neighbours section.
No reusable login keys, host keys, machine ID or personal Jellyfin DB.

PASS: full kernel build, 1127 staged module hashes/vermagic, exact DT delta
(three VIC assigned-clock properties plus PMIC controller marker), 155 tests,
1157 decoder payload files, ownership/identity/log policy, ext4 and GPT hashes.
Two exact-image ARM64 QEMU boots passed with Jellyfin/web HTTP 200, zero failed
units and clean shutdown. QEMU does not validate Tegra engines, clocks or PMIC.
All 14 release files, ZIP CRC and Windows copy SHA passed. Packages retain the
November 14 signed consolidated snapshot. Normal server rollback is unchanged.

## Other actual evidence and pending work

Earlier five-minute four-core CPU test passed: peak 67.5 C, fan 2404–4017 RPM,
automatic cooling steps, real tach interrupts and guard active. Earlier zero
RPM was not reproduced. One physical poweroff took about 15 seconds, followed
by about 30 seconds to startup, but filesystem recovery prevented clean-cycle
acceptance. Wi-Fi association, media SSD/Samba and a long soak remain pending.

Board a04; external root `PARTLABEL=darcy-root`. Matching Android 9.2.4 stock
boot/recovery authenticated and historical LNX read-back preserved. No downgrade,
full OTA, flash-all, fastboot boot, relock or DTB/bootloader/BCT/TOS/EKS/partition
or userdata writes. Automatic normal-slot startup remains hardware-unverified;
current panic/watchdog behavior stops in Fastboot. See RECOVERY.md/AUTOBOOT.md.

## Boot-optimized physical deployment — 2026-11-16

PASS running 7.3.3-shield-vic-test, USB /dev/sda1 ext4 rw,noatime;
three updated evidence/Samba unit file hashes match local source. Zero failed
units,2.6GiB root free,/tmp empty,thermal/storage guards active,40–43C.
Current boot ext4 mounted cleanly; no observed replay,I/O errors or corrupted
journal rotation. Persistent journal8MiB with128MiB cap.
Physical startup4.377s kernel+27.107s userspace=31.484s vs prior42.372s;
10.888s lower observed startup,not controlled repeated benchmark. Multiuser
24.348s; shield-capture-boot17.080s now critical. User-provided chain confirms.
Read-only web-console collection in ignored build/boot-acceptance-20261116.
Samba account unit static,but smbd reports enabled on live system; inspect
media registration before claiming all Samba startup work is deferred.
Physical repeated boot/storage durability and GPU workloads on this deployment
remain pending. No settings changed or reboot performed by agent.

## Live SSH authorization — 2026-11-16

PASS user-requested audit public-key authorization on running shield account.
Installed existing public key idempotently via authenticated web console,
700/600 permissions and shield ownership. Host public key obtained through
that console, then BatchMode SSH with StrictHostKeyChecking=yes and separate
ignored known_hosts succeeded; sudo-n works,kernelVIC-test,zero failed units.
No private keys copied, no reusable-image key or identity changes. Private
connection receipts remain under ignored build/ssh-auth-20261116.

## Bilinear and sustained hardware milestone — 2026-11-16

PASS built-in two-tap VIC filtering, reviewed against user-provided X1 TRM
v1.3p sec15.3.13/table65/SlotConfig. Eight-frame CPU area-reference PSNR54.111dB
vs earlier nearest39.004dB; CPU bilinear-reference45.366dB. No byte-exact or
subjective/general-conformance claim. Separate opt-in DSO,never installed.
PASS one-session2,304-frame repeated48-frame H264 clip:nearest25.133fps;
bilinear25.327fps and independent repeat25.175fps end-to-end (~91s each).
Bilinear240-frame windows24.955–27.466 and25.183–25.453fps. Decode submissions
2306/run all status-correct; no new kernel faults. ActiveVIC408MHz;peak48C
across tests,postcheck44C;idleVICgated,/tmpempty,guardsactive,zero failedunits,
installed driver8a705db0... unchanged. No outstanding workload.
This establishes24fps for repeated sample,not arbitrary content,30fps,encoding
headroom,productionVPP/Jellyfin or long-term stability. Source/harness/docs in
debian;private receipts build/vic-research/sustained-20261116.
PASS161 local tests35.244s;actualARM64 allocation-only API guards PASS.
Initial restricted full suite FAIL(socket/ptrace permissions);same suite with
required local permissions PASS. Initial hardware attempt stopped before any
decode because render node appeared asynchronously;bounded wait fixed harness,
retry PASS. No new boot image/flash/firmware/global settings changes.

## VPP configuration-query review — 2026-11-16

PASS: added the missing opt-in VideoProc QueryConfigAttributes response
(VAProfileNone, VideoProc, YUV420). Null outputs and disabled flags fail closed;
decoder configuration behavior is unchanged. ARM64 mocked API checks include
an untouched output sentinel. Fresh candidate SHA256
cfa801e8319a94db24402c66789f928c0337d7a3b2b9ad1d62508f9809b15d6c.
PASS 168 local tests (39.137s). PASS real installed-FFmpeg 96-frame GPU
scale/download plus CPU x264, independently decoded output; this short run is
regression evidence, not a new performance comparison. No global install.
Isolated Jellyfin initial probe: public info HTTP200 while startup API HTTP503.
That is NOT application readiness; lab was removed. Setup-API readiness and
actual Jellyfin-generated transcode acceptance remain in progress.
Private receipts: build/jellyfin-vpp-20261116/.

## Isolated Jellyfin integration harness — 2026-11-16

PASS local suite170 tests37.241s;new explicit opt-in barrier and narrow filter
adapter tests. Added private-network transient Jellyfin HLS harness, separate
configuration/database, resource/temperature/root-space guards and cleanup.
Production service remains inactive and unchanged. Startup API readiness is
required:public-info HTTP200 occurred before setup API stopped returning503.
FAIL early lab prototypes:token-free Authorization shadowed X-Emby-Token;
service-wide64MiB file limit accompanied .NET migration OutOfMemory at~124MiB
RSS;removing GPU environment from .NET did not fix it. Moving that limit to
FFmpeg allowed startup/migrations. No kernel OOM/GPU fault evidence.
First forced HLS attempt reached NVDEC as jellyfin,then correctly rejected an
unreviewed720p output (only1080p supported). API item existed before full stream
metadata. Updated client requests PlaybackInfo and validates H2643840x2160
before explicit1080p request. Private launcher adapts only the exact reviewed
filter chain to fast scaling/read-only hwmap;no global install or capability
widening. HLS/independent segment acceptance remains PENDING until receipts pass.
Intermediate failed tests are retained under build/jellyfin-vpp-20261116/;
cleanup completed. See debian/JELLYFIN_VPP.md.

## 2026-11-17 — fault rejection and fan/regulator follow-up

PASS: private optional-profile fault sequence rejected an oversized transcode
mount, malformed MP4, output path escape, and unsupported 720p filter before
loading the GPU driver. The subsequent valid HLS job independently decoded all
96 H264 1080p frames. Peak sampled temperature 38.5 C; dmesg unchanged;
temporary state removed. No global installation or production configuration
change. Receipt: build/quiet-vpp-20261117/profile-faults/RESULT.json.

READ-ONLY hardware observation: pwmfan reports fan1_input=3489 RPM, pwm1=145,
pwm1_enable=1; pwm-fan cooling state 2/6. This confirms tachometer feedback at
this instant, not the whole fan curve or acoustic/physical condition.

VERIFIED source explanation: running bootargs include regulator_ignore_unused.
The matching candidate source drivers/regulator/core.c:6850-6866 parses that
flag, emits "regulator: Not disabling unused regulators", then returns before
unused-regulator cleanup. Upstream and Debian DTS profiles retain that flag.
This message alone is not evidence of a failed regulator or shutdown cause.
Changing the policy still needs a separate attended boot/power validation;
no regulator/clock/fan writes were performed.

## 2026-11-17 — GPU admission follow-up

FIXED locally: duplicate/scoped -hwaccel arguments and implicit VAAPI filters
could evade the initial input/storage admission branch. Reject them explicitly;
ordinary CPU/remux/query commands retain their original behavior.
PASS: six negative cases in private namespaces (oversized storage, duplicate
acceleration, implicit GPU filter, malformed input, output escape, unsupported
geometry), each refused before GPU driver load. A subsequent valid job decoded
96 H264 1080p frames; no new kernel messages; cleanup passed. Sampled peak
36.0 C. No global installation.
Use the newly guarded experimental archive only:
build/quiet-vpp-20261117/addon-admission-final/shield-vpp-experiment.tar.gz
SHA256 347d962fa6fa63651f08f376f71953434d09aff289c3651526df50d11507d88b.
It supersedes earlier addon-guarded packages; still finite, optional and not
installed. Receipt: profile-admission-final/RESULT.json under the same directory.
Six local profile tests PASS; full regression PASS: 182 tests in 42.370 s,
no skips (local-tests-admission-final.log).

## 2026-11-17 — hardware decoding reprioritized

User explicitly prioritizes hardware decoding; G6 is the active task. Inspected
public FFmpeg nvtegra HEVC patch 13/16, saved source/provenance under
build/hevc-priority-20261117/source. Mainline DRM adaptation is still required.
Added host-only HEVC scratch/Annex-B planner and SHA-pinned Main8 first-frame
CLI. PASS: 43 dimension cases differential-tested against the actual public
reference C calculations; malformed packets/dimensions rejected. Main8 plan
extracts one 554-byte IDR, scratch 286720 bytes. This is not a submission or
full bitstream parser. No HEVC GPU jobs, hardware changes or global installs.
Next: actual picture/slice translation and skip-length/method/relocation review,
then bounded Main8 submission and CPU-reference comparison; Main10 separate.

## HEVC Main8 reference sequence — 2026-11-17

PASS hardware: IDR+first P (two frames), then all eight I/P frames of the
192x192 synthetic sample. Full eight-frame NV12 output 442368 bytes, SHA256
59c7a7f1345a6c527c5f1106cdae4e54933ec6fdb9fc5e6044bd987c2c450641,
exactly equals CPU output. Binary ac5437704ddc8b0898fa06866ca49bc08bb70cf84f5919f5ad8281c5ab952abc.
Receipt: build/hevc-priority-20261117/hardware-reference-sequence/RESULT.json.
Sampled peak 33 C; all eight fences/error checks passed; no new kernel messages;
RAM staging removed, installed H264 driver unchanged. Postcheck zero failed
units, thermal/storage guards active, 2.5 GiB root free, 32.5 C.

First-P skip length is15 bits; later P frames17. The actual reference-picture
set retains two pictures after frame two despite encoder ref=1. Three output
slots rotate; picture-order differences, initial lists and fallback surfaces
follow the observed RPS. Colocated MV scratch persists across jobs. Eight-frame
native/ARM64 packet generation agrees. Actual command mocks validate reference
bindings, scratch persistence, error/zero-cycle refusal and job-cap refusal.
A temporary mock compile error (#endif followed by brace on the same line)
was fixed before hardware access; passing command receipts are retained.

The finite embedded-input executable is not a generic decoder or Jellyfin
backend. B pictures, arbitrary streams/seek, larger geometry, 4K throughput,
Main10 and production integration remain separate tasks. No new install,
firmware/kernel changes or physical writes.

## Stream-driven HEVC implementation — 2026-11-17

User redirected effort from fixture testing to implementation. Added reusable
Tegra DRM runtime and an opt-in FFmpeg HEVC parser integration (-shield_nvdec1).
No embedded pictures or media in this implementation: actual SPS/PPS/slices,
POCs and before/after RPS drive packets, GPU allocations and reference surfaces.
Default CPU decoding remains unchanged; QEMU CPU output matched the existing
reference. Real MP4 hardware acceptance on Shield passed all eight Main8 I/P
frames,442368 planar bytes exactly equal to CPU (94d51a1f...). No new kernel
messages; staging removed; installed driver unchanged. Receipt:
build/hevc-runtime-20261117/main8-stream/RESULT.json.
Runtime library ce171323aa59bcd727637934a21044a3209349df72cf052225e98b34176f3efb;
FFmpeg7ea88032947d5a7229b43709ddd31c93bc746539631f65af2c4785f3d1c1415c.
Main10/B/SAO/WPP mappings are implemented but not yet runtime-acceptance claims.
Initial build failed configure linking -ldrm without its cross-library path;
fixed that path. No device operation occurred on the failed build.
Next: integrate VIC into this runtime and prepare an optional usable package,
not more embedded-input executables. Production settings remain unchanged.

## 2026-11-18 — approved shutdown before optional HDMI deployment

User explicitly approved one shutdown. Saved current logs and canary checksum
to private build/live-dev3-20261118/bootfb-before-poweroff.log. Explicit bounded
shutdown capture and journal sync passed; `sudo -n systemctl poweroff` returned0.
Command receipt:bootfb-poweroff-command.json. Physical LED-off and next boot
checks pending. No Fastboot, flash, USB write or second shutdown executed.

## 2026-11-18 — next-release HDMI selection corrected

User asked whether HDMI fix was staged for the next image. Audit found only
the optional profile was committed: prepare-appliance-release.py still selected
the old server payload. Corrected stager to require the accepted bootfb image
and freshly regenerate its structure check via --bootfb. Bundle filename stays
boot-hevc-server.img. Added --bootfb mode to existing checker (no extra checker
script): exact SOR-only DT delta plus bootargs, same kernel/firmware/U-Boot,
matching modules and wrapper checked. PASS actual bootfb receipt matches deployed
SHA97411737c5ed0509401eeaf47e8a3a3103952646a1732d52cacc52231a710145.
Legacy checker remains unchanged by default; syntax checks passed. No new full
root image/release assembled and no existing immutable bundle modified.
