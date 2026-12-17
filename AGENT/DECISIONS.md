# Decisions

## Current correction: terminal diagnostic (2026-11-06)

This section supersedes earlier diagnostic state/approval statements. The first
debug boot apparently reached PHY attachment but still lost HDMI; its actual
flash command output was not supplied. No sustained console/server success.

Configuration review found our forced TMP451 extended-range initialization was
unsafe: lm90 changes encoding without translating every inherited alarm limit.
Actual register values/THERM wiring and causal shutdown remain unverified. All
new a04 payloads leave this optional chip disabled and remove the range flag.
Do not reuse the earlier normal/debug bundles for new tests. SoC thermal/fan/
watchdog protection remains; terminal also isolates GPIO KEY_POWER because
stock disables these keys during recovery and logind otherwise powers off.

New terminal candidate adds tty9 passwordless physical root shell, runtime
Jellyfin mask and early persistent journal flush/sync every second. No USB-root
rewrite. Ctrl+Alt+F9 requires working HDMI/HID; it is not hardware-validated.
Twenty-one tests pass; actual target-kernel/rootfs ARM64 VM validates debug shell,
logging readback, runtime mask and active thermal guard/SSH/networkd. VM cleanly
powered off. This does not validate Shield sensors, fan, display or power.

Bundle: build/hardware-sessions/shield-terminal-a04-924-20261106T225406Z.zip.
Terminal image SHA256 bcad9c82f4cb77c6462a3ce2ded7cdf641afb67ec473b7d81c026776198e2fdc.
This distinct candidate has not been approved for a hardware write or tested.
Existing stock recovery rollback approval persists. See SHUTDOWN_REVIEW.md and
TERMINAL_BOOT.md under debian/. No device commands were executed by the agent.


All decisions below were made on 2026-11-06 unless noted otherwise.

| Decision | Rationale / consequence |
|---|---|
| Reuse hardware support; isolate Debian userland | U-Boot, kernel patches, DTB and firmware handling contain the valuable board work. Debian supplies the userspace. |
| External USB root only | Protect Android system/vendor/userdata from Linux installation. Unlock reset is a separate unavoidable loss on the documented route. |
| Windows Fastboot, Debian WSL builds | Windows detection is confirmed; WSL passthrough failed in the user's environment. |
| Wi-Fi included in the initial image | User identified wired-only bring-up as a risk. Include iwd/iw and inspected Darcy firmware triplet. Radio/MAC still need hardware tests. |
| Easy-access bring-up; separate production key-only mode | User clarified initial image need not be locked down. Temporary shield/shield console/SSH access; never bake private/login SSH keys or host keys. |
| Keep firmware-only initramfs | Built-in drivers need early USB firmware; kernel mounts plain ext4 root itself. Check all root-critical built-ins. |
| No hardware transcoding assumption | Community kernel lacks hardware video decoding. Validate Direct Play later with actual clients. |
| Native ARM64 VM fallback | Codex host session cannot supply sudo password, ARM64 binfmt, or subordinate UID mappings. A VM can bootstrap signed packages with correct ownership. |
| Host fakeroot for final ext4 population | Ownership/permissions tested. Avoids slow shared-filesystem population inside the VM. No physical disk access. |
| At least 4 GiB image plus free-space calculation | Live test exposed Jellyfin's 2 GiB free-space startup requirement. Initial 1.5 GiB image failed. |
| Keep crash-stop behavior during bring-up | Existing U-Boot can enter Fastboot after panic/watchdog. Production retry/fallback policy needs separate design and hardware tests. |
| No flash helper yet | Matching Android restoration evidence and hardware parameters remain unresolved. Preparation does not authorize device changes. |

The actual target kernel later booted the image on QEMU virt. This validates
that kernel/userland pairing, not the Tegra board DTB or 9.2.4 cboot compatibility.

Actual native Windows Fastboot reported a04, while the inherited tree targets
a08. The supplied 9.2.1 reference confirms differing external thermal-sensor
enablement/cooling maps; selected regulator voltage/boot-state values match.
This does not prove complete compatibility. Assess before any device test.

Further decisions: keep the server CLI-only and GPU experiments separate from
the working server image. All current commands stay within Linux. Do not install
legacy L4T packages globally or treat source/patch applicability as hardware
acceleration. Preserve an experimental release bundle without a flash helper.

## Explicit unlock approval (2026-11-06)

After all 13 bundle files verified on Windows, user explicitly answered "yes its
fine" to the request to unlock the bootloader accepting Android's factory reset.
Approval scope: bootloader unlocking and associated Android data reset only.
No diagnostic/system recovery flash, stock restore write, boot/DTB/firmware or
partition-table write is included. Agent remains Linux-host only; user runs
native Windows commands. Actual unlock completion and write capability remain
unverified until user reports device results.

## Diagnostic recovery write and rollback approved (2026-11-06)

User explicitly approved writing probe-a04.img to recovery only and restoring
stock-9.2.4-recovery.img to recovery if the diagnostic test fails. Approval does
not include Linux payload, Android boot, DTB, low-level firmware, userdata or
partition-table writes. Unlock is already confirmed Yes. Agent rechecked local
probe/stock recovery hashes and size limits before providing the native Windows
command. User performs the operation; no Windows/device tool runs from Linux.
Actual recovery write success and probe behavior remain pending user evidence.
Expected probe ramdisk CRC32 6b05be7e; USB root drive remains disconnected.

## Linux recovery-slot test approved (2026-11-06)

After diagnostic handoff/CRC passed and exact banks resolved the RAM concern,
user explicitly approved writing debian-a04.img to recovery for first Linux
boot, retaining the approved matching stock recovery rollback on failure.
Approval is recovery-only; Android boot, DTB, low-level firmware, userdata and
partition-table writes remain excluded. No hardware acceleration/overclock
experiment is included. Existing prepared USB image is unchanged and suitable
for this test; actual USB boot/link/PHY/thermals remain unverified.

Agent reverified local system-image hash and size before providing Windows
steps: 12,609,536 bytes, SHA256
ee4052ee732da9cb6453aae36ed43cd55828e262d96e206eab8e4866e2e5efd3.
Next user action: return to Fastboot with keyboard connected from power-on,
verify unlocked Yes, flash only recovery/debian-a04.img, require send/write OKAY,
then attach prepared USB at port nearest HDMI and choose Boot recovery kernel.
Keyboard can be replaced by USB root once menu selection/boot can be completed;
a hub for keyboard+root may be needed. Do not assume hotplug is scanned by the
bootloader; Linux mounts USB itself and has a 30-second root wait.
No device command was run from Linux; actual Linux flash/boot results pending.

## Console-first diagnostic recovery write approved (2026-11-06)

After all 16 files in the correct Windows diagnostic bundle verified, user
explicitly approved writing debian-a04-debug.img to recovery only for one
observed diagnostic boot. Existing matching stock recovery rollback remains
approved. No Android boot, DTB, firmware, partition-table, userdata or USB-root
rewrite is included. Agent remains Linux-host only; user runs native Windows.
The expected image SHA256 is c38f4326bd30ef52c50de1cff68b44533ebe002ba9131c8fc6a6813e5030139a,
size 12,609,536 bytes. Actual diagnostic flash/boot outcome remains pending.
Next: confirmed Fastboot/unlocked state, write exact debug filename, require
send/write OKAY, then one recorded recovery boot with hub/root/keyboard.

## Ghostty web console — 2026-11-07

User requested a libghostty-based system-info page and terminal. Implemented
ghostty-web 0.4.0 browser WASM + small aiohttp/PTY backend (PTY, not root daemon),
systemd User=shield, journal-reader group, salted-password/session/origin checks.
Bring-up build defaults enabled with shield/shield; key-only defaults disabled
unless explicitly enabled with separate web password. No baked SSH keys.
See debian/WEB_CONSOLE.md. Runtime URL http://<Shield-IP>:8080 requires networking.
28 local tests PASS; Chromium real Ghostty/PTY/mobile/reconnect/logout/log download
PASS on ARM64 VM running actual target kernel and Debian aiohttp3.11.16.
Offline dependency layer and new rootfs-web-console.tar prepared; existing USB
image and recovery candidate unchanged. No physical hardware deployment.
Preserve current USB boot-failure evidence before applying updates/reimaging.

## Final review evidence — 2026-11-07

Supersedes earlier in-progress/stale-image notes. New reviewed image boots on
a fresh ARM64 VM with7.3.3 and both module sets present.30 full local tests and
9 native console tests pass; Chromium real Ghostty/mobile/PTY/reconnect/logout/
journal-download passes. Actual image has no baked SSH/machine identity, correct
root-only web hash and updated certificate store; Jellyfin HTTP200/12.4.0 plus
synthetic CPU encode pass. See build/update-review/VERIFICATION.json and logs.
Hardware behavior remains unverified. Current physical USB/device untouched.

Debian security/updates channels fixed;13 package updates applied, no pending
upgrades in VM. Private current aiohttp3.14.5+9 hash-locked wheels,5MiB after
stripping native debug symbols (7.73MiB saved), no target resolver. Strict file/
ABI checks, safe PTY helper, typed app state, poll coalescing, batched queries,
private atomic password writes and clean code-tree upgrade/rollback implemented.
Supported-kernel version pin is centralized in debian/config.sh. Baseline7.2 EOL
is explicitly rejected by the production version gate. New7.3.3 wrapped payload
is separate and within recovery size, but no physical write is authorized here.

Caveats retained: initial VM source extraction reused root-owned files and left
a stale copy; fresh extraction + manifest preflight caught/corrected it. Old VM
had one SEGV during stop before final exact-image checks; later repeated clean
restarts/poweroffs did not reproduce it. No definite causal claim. Layer exporter
initially lacked its /tmp baseline after reboot, now explicit error; original
manifest restored from verified base archive. Generated cert/loader caches and
obsolete files are included/removed deliberately; arbitrary package postinst
state is not claimed universally portable.

## Separate media filesystem and log evidence (2026-11-07)

Enable minimal standalone Samba on TCP445, authenticated shield account in the
bring-up image; no NetBIOS, printing or AD daemon. Media is a UUID-registered
separate ext4 filesystem at /srv/media, with library subdirectory shared by
admin/Jellyfin media group. Root filesystem/bind fallback is refused. Protect
root underlay mode00000 before any mount; bind Samba service to registered mount,
check before startup and every new tree connection. Do not format or recursively
chown existing media. Generate SID/passdb uniquely at first boot and delete the
root-only initial password seed. Production Samba credential is explicit.

Bound persistent journals128MiB/14days,16MiBfiles,512MiBkeep-free,5snormal sync;
retain diagnostic1sflush. Dashboard physical-drive details and authenticated
previous-boot download complement CLI evidence. Abrupt logs require serial next
if verified UART is available; actual pads/voltage/access remain unverified.

## Journald write policy — 2026-11-08

Retain 5-second syncing and disk/free-space caps; disable age deletion while
RTC/NTP can jump from 1970/build epoch. Preserve a bounded early dmesg snapshot.
Measured idle writes showed file-backed THP amplification: about 24 MiB/min
before, 432/440 KiB/min after journald-only PR_SET_THP_DISABLE and journal
rotation. Keep global THP for other workloads. The tiny exec launcher preserves
PID/socket activation/environment and fails open if the optimization is not
supported; tests cover these properties. Its binary must be staged/verified
whenever an overlay installs the journald drop-in. No global THP tuning or
longer sync interval was needed. New image/cold-boot validation remains a gate.

## Completed refactor and resource policy — 2026-11-08

Default to supported-headless; keep diagnostic/GPU boot variants explicit and
keep current working recovery bytes until approved deployment. Shared host
integrity/repository/FDT helpers replace importing command scripts. One staging
path owns runtime policy. Verification remains active under python -O.

Jellyfin checks CachePath for 2 GiB free. Reject the initial 256 MiB parent-cache
mount (actual VM startup failure). Keep its parent persistent, monitor its
256 MiB budget, and cap only the explicit transcodes child in tmpfs. Journal
and disposable file-log bounds protect root; periodic root/cache guards are not
hard filesystem quotas. No automatic data/metadata deletion or restart after
low-space stops. Keep memory limits, core suppression, bounded temporary paths
and normal CPU/IO weights. Actual final factory image API/browser tests passed.

Media tests are CPU-only and bounded. Direct Play is the intended path; short
1080p encoding is marginal and 4K→1080p encoding is below realtime. Neither
source/QEMU GPU builds nor compiled FFmpeg hwaccel flags prove hardware decode.


## Local default carries successful shutdown fix — 2026-11-13
User requested local implementation after first physical poweroff pass. Default
DEBIAN_BOOT_PROFILE now supported-poweroff-test, preserving existing profile and
artifact names and coupled matching modules. Original supported-headless remains
explicit fallback. Next prepared-image metadata records defaultprofile and one
attended hardware pass, with repeated-cycle/filesystem evidence caveat. Next
server release includes boot-server.img alias for tested poweroff payload and
SHUTDOWN_TEST.md; retains original fallback and separate decoder experiment.
Immutable releases unchanged; no new image/ZIP built or live change performed.
Decoder profile deliberately still lacks PMIC patch; combined implementation and
hardware validation deferred rather than conflated with this headless success.


## Host workflow consolidation refactor — 2026-11-13
User asked refactor after accumulated bringup. Consolidated profile kernel
family selection inconfig.sh: onefamily derives builder/source/output/modules;
rootfs/payload staycoupled. build-boot.sh usesselectedbuilder ratherthanrepeating
profileifs,helpincludespoweroff. No renamedpublicprofiles/artifacts.
prepare-server-release.py reusessharedstreamingdigest; consumescurrentbuildtests
and nowrequiresfresh offlinechecker runbeforepackaging. build-prepared-image
storesdecoder-payload-manifest.json and runsits offlinegate automatically.
check-prepared-image removesallPythonasserts in favorunconditionalrequire/checked,
removesdateddecoderreleasepath; defaultusesbuildmanifest with explicitoverride
forolderdirectories. OptimizedcheckoncurrentrealimagePASS,1154payloadfilesand
ext4clean. Newpython-O testrejectsfactoryidentityPASS. verify.sh --payloads
coversdecoder/poweroff alongsideheadless/GPU. Documentationcorrecteddefault,
canonicalworkflow andretainedlegacyresearchscope. No runtimepolicychange,
newkernelbuild,image/release rewrite,physicalwrite or backupdeletion. Inert
experiments retained deliberately; no evidence supportsremovinghardwarefirmware
or safetyguards. Existingreadyrelease remainsdeployable withoutthishostrefactor.

2026-11-14: User explicitly requests committing and pushing completed milestones periodically. Use focused source/test/handoff commits; keep all private device data and generated artifacts excluded.


## Retained picture storage and serialized VA calls — 2026-11-14

Use shared ownership of GEM allocations in a fixed17-slot context array rather
than retaining deleted public handles or leaving borrowed pointers unprotected.
Retire handles immediately; retain only output/reference storage through the
next picture or context teardown. Construct shared controls before publication.
Serialize whole VA calls with a process-local recursive mutex, including teardown,
to cover lookup/use races and shared engine state. This trades intra-process
parallelism for a simple lifetime contract on the current synchronous backend.
Callers still coordinate complete same-context picture sequences and external
mapping/display lifetimes. Faulted hardware DMA and aggregate GPU memory quotas
remain separate gates; this does not justify additional codec activation.
Evidence and constraints: debian/DECODER_OWNERSHIP.md.


## Contain uncertain GPU jobs; do not assume recovery — 2026-11-14

Latch the first failed submission/wait or invalid firmware completion report
and block further GPU work in the loaded backend. Allocation errors before
submission remain recoverable resource refusals. Cleanup is allowed because
the reviewed new-submit kernel retains job mapping/BO references; this does
not establish hardware cancellation or safe command-buffer reuse. No reset or
retry API is provided. One diagnostic preserves errno and avoids repeated log
spam. A new process can bypass the latch, so production needs a separate
cross-process/restart policy and validated kernel cancellation/recovery.
Mock fault tests prove the userspace policy, not actual hardware fault handling.
Details: debian/DECODER_FAULTS.md and DECODER_RESOURCES.md.


## H264 hardware milestone — 2026-11-14

PASS: actual user1080p/4K H264 High samples decoded on NVDEC; first8frames
pixel-exact to CPU. Separate48-frame benchmark: CPU92.0/26.4fps,
NVDEC81.1/27.4fps, NVDEC+download23.9/7.3fps. No new kernel faults; peak50C.
PASS152 local tests39.373s, no skips. Patch0018 picture/slice gate,0019 H264
reference/parameter repairs,0020 opt-in bounded hardware proof and correctly
sized coloc workspace. No production GPU acceleration, HEVC or encoding claim.
Installed driver/images unchanged; temporary files removed. See
[H264_STATUS.md](../debian/H264_STATUS.md) and CURRENT_GPU.md, which supersede
older H264-disabled/host-only summaries. User requested practical results over
further open-ended testing; prioritize working Jellyfin and useful surface handoff.


2026-11-14: retain64-byte NEON reads;128-byte variant offers no useful gain.
Keep parallel detile explicitly selected and default1 worker. Two workers are
the preferred resource tradeoff, four only~5% faster. Prepare the missing VIC
parent-clock initialization as a separate experimental kernel patch outside
automatic build globs, with hardware/operating-point review still pending.
# Automatic USB-root startup investigation — 2026-11-14

Prefer a narrowly scoped LNX/boot experiment using unchanged consolidated
server payload after its recovery-slot acceptance; do not modify firmware,
partition tables, root layout or clocks. Upstream documents the boot-slot route.
Separate kit must include matching stock boot, not just recovery. Normal-slot
handoff remains hardware-unverified. No new boot-write approval inferred from
the user's investigation request. Details and staged gates: debian/AUTOBOOT.md.

## VIC experiment scope and storage gate — 2026-11-16

Use board-specific assigned clock defaults in the separate a04 VIC profile,
not the earlier global Tegra210 CAR init-table proposal. Platform core sets
clock defaults before probe; existing VIC maximum request remains unchanged.
Combine preserved PMIC+decoder patches in unique-release matching kernel/modules;
retain normalserver rollback,manualDRM,maskedJellyfin and disabled3D/encode.
Fresh image uses verified cleanfactory archive,never repaired personal root.
User requested hardware deployment in principle; USB was backed up after
explicitly authorized shutdown. No agent physical writes,clock pokes or flash.
Only copies repaired offline. Durability/rootcause unresolved; preserve backup
and fullwrite-validation on chosen target; stop if corruption recurs.

## Boot optimization boundaries — 2026-11-16

Defer Samba account creation until registered media is mounted; order account
setup after srv-media.mount and before smbd. Keep absent-media write protection.
Diagnostic evidence uses bounded regular-file fsync plus directory fsync rather
than root-wide syncfs. Keep normal systemd shutdown sync, root fsck, unique
identity and thermal/storage guards. Measure physical first and recurring boots
separately; generic VM timing is not a Shield performance prediction.

## Bilinear and longer-run scope — 2026-11-16

Use documented built-in two-tap filtering before custom five/ten-tap tables.
Keep exact4K->1080p geometry and explicit flag. Longer measurements use a
separate2400-job-capped DSO/probe and explicit SSH harness with independent
host-key trust,thermal/fault/resource/time gates. No global driver install,
production Jellyfin enablement or codec expansion. Repeated48-frame material
is a throughput/temperature checkpoint,not varied-content conformance.

## Measured download optimization and narrow I-picture extension — 2026-11-16

Optimize the diagnostic client with two disjoint CPU-copy workers after bounds
checks;hold its mapping until both join. Keep serial mode and explicit no-
download profiling control,with mode/worker attestation in receipts. No kernel
or global FFmpeg/Jellyfin setting change. Do not remove synchronization fences
that profile as negligible. Non-IDR-I support is a separate userspace build/
environment opt-in for the observed reference/frame-number case;retain all
other contracts and verify software pixels before throughput testing.

## FFmpeg bridge boundaries — 2026-11-16

Use unique explicit scale_shield filter in a separate pinned minimal binary;
do not misadvertise standard VideoProc or overwrite scale_vaapi. Accept only
reviewed progressive4K NV12 to1080p,retain frame/job/time/resource caps and
require experiment flags. Reuse at most2FFmpeg worker threads rather than
per-frame thread creation. Validate real codec output independently. CPU x264
provides a functional hybrid checkpoint;it is not NVENC or production Jellyfin
integration. Keep missing encoder kernel/interface work separate.

## Standard VPP subset and CPU images — 2026-11-16

Use a separate explicit VPP backend to expose standard VideoProc only for the
reviewed4K->1080p NV12 operation. Hold/check GEM references and snapshot caller
parameters before submission;do not claim colour conversion/transforms/HDR.
Keep layout state so decoder cannot write tiled data into linear VPP output.
Prefer CPU-backed bounded VAImages for optional fast standard readback,avoiding
per-frame GPU allocation;the earlier shadow-only attempt did not improve speed.
Keep all modes opt-in and job-capped;Jellyfin/global installation stays unchanged.

## Jellyfin integration remains isolated — 2026-11-16

Keep test libraries/configuration/database and networking private. Restrict
experimental VAAPI library environment and file-size limits to FFmpeg,not the
.NET server. A service-wide64MiB file cap accompanied migration allocation
failures;moving it to FFmpeg allowed migrations. Require setup API readiness,
independent fixture probing and actual decoded HLS segments,not just HTTP200.
Use a fail-closed private adapter for the exact reviewed1080p chain,explicit
fast scaling and read-only hwmap. Do not reinterpret720p requests as1080p or
broaden advertised capabilities. Actual Jellyfin bitrate negotiation can lower
resolution despite dimension parameters;20Mbps request yielded1080p but the
actual encoder maxrate was source-capped. Short HLS success does not authorize
removing driver job caps or enabling global hardware acceleration.

## Keep finite longer-session diagnostics — 2026-11-16

Retain original frame/job ceilings in default builds. Longer tests require both
--long-test at build time and exact runtime flags;their ceilings remain7168VPP/
7200decoder jobs. Do not infer movie-length reliability from repeated footage.
Keep memory/thermal/time bounds and independent software pixels for seek tests.
Debian remains the target after the user revisited Arch:current constraints are
in the custom kernel/backend,not demonstrated Debian limitations. No migration.

## 2026-11-17 — keep HEVC proof artifacts separate

Hardware decoding is the active priority. First prove the engine using finite,
embedded-input executables rather than adding unverified capability claims to
the installed VAAPI driver. Main8 and Main10 keep separate surface/precision
acceptance. Current firmware's HEVC block counters remain zero: completion uses
a waited fence, nonzero cycles, error checks and complete CPU pixel equality;
H264's existing block-count acceptance stays unchanged. A generic stream path
must replace fixture-derived syntax before production FFmpeg/Jellyfin use.

## 2026-11-17 — reusable implementation and resource bounds

User explicitly requested implementation instead of more fixture-only testing.
The active HEVC path now integrates FFmpeg parsing with a stream-driven DRM
runtime. Old experiment/driver caps remain untouched. The new runtime has no
fixed sample-length limit by default: it bounds retained GPU surfaces, bitstream
and scratch allocations, waits each fence with2s timeout and latches faults;
-shield_max_frames remains an optional diagnostic limit. This enables real
files without unbounded resource growth by design, while long-session acceptance
still remains separate. Success logging is per-session rather than per-frame.

Jellyfin integration is an optional wrapper with startup CPU fallback and
fail-fast midstream behavior. It does not claim standard VAAPI support or NVENC.
The package is installed as versioned /opt assets; neither the live server's
settings nor its diagnostic boot mask were changed. Next-image selection is
explicit via staging options; no key or machine identity enters the package.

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

## 2026-11-17 — opt-in server deployment and cached chroma

Keep current CPU/default boot profile; add supported-vic-server using the exact
VIC kernel/modules/tree, changing only diagnostic mask/blacklist bootargs.
Selected HEVC staging deliberately removes only the known legacy DRM install
false guard and writes autoload plus CPUx264/no-HDR settings. Unknown guards
refuse. This avoids a fresh-image failure despite successful live manual tests.
Cache only the UV plane before splitting it; measured output remains identical
and throughput improves. Do not infer long-session/HEVC feature coverage from
this short real-footage clip. Online backups preserve private identities only
in build/; image generation always starts from sanitized factory state.

## 2026-11-17 — Main10 reference pool, audio bridge and attended gates

Allow four retained pictures at both depths, explicitly checking the five-surface
pool against128MiB;4K P010 fits124723200 bytes. Preserve256MiB GEM and fence/fault
budgets. Main10 whole-stream and CPU-reference seeks now pass, but9.349fps full4K
readback is not real-time. Prioritize stage timings and an evidenced conversion/
scaling route; TRM does not list P010 VIC input, so do not guess a format ID.
Map only observed stereo/mono bitrate-only AAC-LC FDK requests to built native AAC
so video stays NVDEC/VIC; private/VBR/HE/ELD or multichannel cases keep fallback.
Prepare read-only host-side soak sampling with20MiB cap; smoke is not soak.
Android TV is the user-selected real client;32MiB temporary validation media is
left available only on the live system. Actual deployment, physical power/media/
Wi-Fi and24/72h acceptance stay separate; cboot/default-boot selection is unchanged.

## Main10 SDR scaling — 2026-11-17

Use explicit opt-in documented packed byte views for P010 high-byte selection,
then separate VIC luma/chroma scaling. Do not claim native VIC P010 support.
Low2bits are deliberately discarded before filtering for8-bit SDR output;
full10-bit NVDEC reference pictures and ordinary full-depth output stay intact.
Admit in Jellyfin only with build manifest capability and explicit8-bit output,
exact4K->1080p geometry and existing SDR guards. Actual startup preflight must
include the selected scaler. Keep unsupported/HDR jobs on ordinary FFmpeg.
No3D/shader/kernel/clock/firmware change was needed for this path.

## Thumbnail memory pressure and HDR reference — 2026-11-17

Use Jellyfin's official FFmpeg:imgExtractPerfTradeoff setting before writing a
custom thumbnail/filter scheduler. It bypasses24-frame selection and uses
keyframe decoding where supported; default true, preserve explicit operator
settings/case-insensitive .NET keys. logging.json is an application configuration
source with reload support, verified upstream and by live poster/HLS regression.
No user artwork/provider settings or memory limits changed globally.
Promote HDR tone mapping and hardware encoding from deferred ideas to explicit
TODO projects; keep current SDR high-byte scaler ineligible for HDR. Establish
CPU references first. The tonemapx neutral-patch anomaly is not yet a proven
upstream bug; retain FAIL, do not enable it globally or guess a GPU workaround.

## Proposed appliance lifecycle — 2026-11-17

Promote package ownership, declared release inputs, persistent state and tested
update/rollback semantics ahead of more ad hoc deployment scripts. Host build/
research scripts remain useful; installed services/packages own normal operation.
Debian retained. Preferred candidate to evaluate is RAUC/external A/B+state, gated
on actual root/kernel/boot-attempt fallback feasibility. No new partition layout,
read-only root, updater or RAUC boot integration has been implemented/approved.
Require database migration rollback together with OS rollback; keep identity,
network and media state across updates, with independent backups. Current
single recovery payload prevents claiming atomic kernel rollback. State the
core appliance and HDR/NVENC scopes separately; no silent removal of user goals.

## First package boundaries — 2026-11-17

Package static platform policy/helpers under standard /usr paths; vendor units
in /usr/lib/systemd/system, mutable generated media mounts still in /etc.
Keep /etc config as conffiles. Exclude Debian-owned apt/dpkg logrotate/default
sources files; their existing merge transformations need later image integration.
No package maintainer scripts start services, provision credentials or mutate
application databases at this prototype stage. Known legacy unit adoption is
VM-only, not offered as a live migration. No old-image workflow is silently
replaced. Report prototype component inventory and remaining integration blockers
in BUILD.json rather than implying a complete source-only OS build exists.

## 2026-11-17 — updater integration remains a gated candidate

RAUC1.13 successfully authenticated and wrote an inactive loop slot inside QEMU.
Use an explicit VM boot-slot override only in the laboratory. Do not infer that
its in-memory backend identifies cboot slots or implements trial accounting.
Current Shield kernel has loop/SquashFS but no DM_VERITY enabled; laboratory uses
plain signed bundles. Production verity/boot trust, slot selection, state/database
rollback and power-failure gates must be resolved before enabling an updater.

## Internal storage deployment target

The user accepts Debian as the permanent OS and does not need Android
apps, settings or dual boot. Preserve Fastboot, stock boot and recovery
images, a USB Debian rescue path, and an export of Debian application
state. Any LNX, SOS or UDA write remains a separately approved operation.
See [the staged migration](../debian/INTERNAL_STORAGE.md).

## eMMC first install and update policy

Start the initial eMMC deployment fresh. The user does not need to
preserve the current Debian or Jellyfin state. Preserve state created
after installation across future upgrades. Use ordinary Debian/package
maintenance in place, keep boot-payload changes attended and paired
with modules, and reserve the USB rescue path for recovery or whole-image
replacement. A signed, state-preserving eMMC image updater remains a
separate development and physical acceptance item.
