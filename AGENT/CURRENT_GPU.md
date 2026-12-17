# Current GPU/media checkpoint — 18 November 2026

Installed dev3 runtime:`/usr/lib/shield-hevc`; kernel7.3.3-shield-vic-test.
Main8/Main10 SDR NVDEC/VIC4K→1080p, live Jellyfin HLS/AAC/SRT/seeks and mixed
LAN workloads pass. Full Main10 sample:2878frames34.246fps including CPUx264,
55°C peak. These are finite accepted workloads, not general codec conformance.

The user-deployed bootfb payload now preserves local HDMI while retaining the
same decoder kernel/modules. Both SORs are disabled; post-change Main10288frame
hardware decode/scale regression passed26.136fps/43.5°C. No encoding in that
short run. No native KMS/hotplug, GPU HDR tone mapping or hardware encoding claim.

Current matrix: [LATEST_BUILD_ACCEPTANCE.md](LATEST_BUILD_ACCEPTANCE.md).
Immediate priority is shutdown write durability, not more GPU benchmarks: active
journal tails are damaged across poweroff while closed files/canary persist.
Actual Android TV perceptual checks, wider streams and soak remain pending.
Dev4 bundle shield-appliance-20261118T131301Z now includes the accepted HDMI
payload; local/offline/exact-image VM checks pass, physical deployment pending.

The checkpoints below are historical; old paths, performance and pending labels
do not override the current acceptance matrix.

# Current GPU checkpoint — 2026-11-16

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

## Bilinear and sustained hardware milestone — 2026-11-16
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


Earlier short nearest-only baseline: 4K H264 -> VIC 1080p -> CPU works at median
20.47 fps including setup (processing-only24.81), using1.115CPU seconds per
48frames vs5.014 for software. CPU-only still25.68fps. Eight outputframes have
exact luma to nearest-neighbour and aggregatePSNR57.16dB; chroma not exact.
Nearest-neighbour only, no encoding/general VPP or sustained24fps proof.
Prototype remains RAM-only, installed library unchanged. See VIC_SCALING.md
and build/vic-research/scale-20261116/SUMMARY.json. Full-size results below
remain a distinct workload; do not compare scaled and full-size fps directly.


## VIC hardware result

Actual7.3.3-shield-vic-test booted from clean factory-based USB image. Manual
tegra_drm activation selected PLL_P408MHz for VIC instead of clk_m19.2MHz.
89 active samples confirm408MHz;idle enable_count0. No raw clock writes.
First8frames of each H264 High8-bit1080p/4K clip byteexact CPU vs VICdownload.
Three48-frame wall-time trials (includes startup),medianfps:

|Path|1080p|4K|
|---|---:|---:|
|CPU4threads|91.91|26.25|
|VICdownload,newparent|42.84|12.10|
|Directdetile2workers|38.24|12.51|
|HistoricalVICdownload|23.9|7.3|

Historical comparison spans checkpoints;not a clock-only samebinary A/B.
VIC is now fastest tested1080pdownload path.4K download is still not real time and
CPUdecode faster than hardware+download. Decode-only historical81.1/27.4fps
remains a separate device-resident measurement. No encoding/transcoding claim.

AllNVDECstatus checks complete,no newkernel faults;peak51C. Tmpfiles/monitors
removed,zero failed units,guard active,fan tach2170RPM at postcheck. Freshboot
rootfs/journal clean;durability across powercycle still unproven. Jellyfin remains
masked/inactive in this diagnostic profile. No production acceleration enabled.

Driver remains explicit8a705db0... path under
/opt/shield-decoder-experiments/h264-download. Default diagnosticlibrary2b210...
retainsMPEG2contract guard/H264refusal. No global VAAPI installation.
HEVC,encode,shared-buffer encode,VPP integration,multi-stream/fault recovery and
broadconformance remain unproven. HistoricalMPEG2nonexact findings persist.

## Sources and next useful work

Board/profile-scoped assigned clocks replaced globalCAR proposal. Matching
platform.c applies defaults beforePM/probe;existingvic_probe maxraterequest
unchanged. PMIC+decoderPMC/NVJPG fixes are paired with matching1127modules.
Payload SHA2565f57dae58fb0f3bfe717ad6598d60a112c5b41655fbc6651f17bed658c21f8c9.
Release shield-vic-test-20261116T091728Z;hardware receipts ignored under
build/vic-research/hardware-20261116/SUMMARY.json. See TESTS/DEBIAN_PORT.

Next performance issue is fullframeCPUdownload/mapping,not assumedNVDEC ceiling.
A reviewed on-device downscale/shared-buffer path could reduce bytes downloaded,
but integration and pixels must be validated. Do not enable HEVC/encoding just
because FFmpeg lists compiled codecs. Keep normal server rollback and storage
backup;no automatic boot-slot work until clean-cycle durability is established.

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
