> Historical snapshot through18 November2026. Current facts live in
> [STATUS](../STATUS.md) and [acceptance](../LATEST_BUILD_ACCEPTANCE.md).
> Pending labels below may have been superseded.

# Latest deployed build acceptance — 2026-11-18

Deployed candidate: `shield-appliance-20261117T225250Z`, four custom packages
`0.2.0~dev3`, kernel `7.3.3-shield-vic-test`. These are physical Shield results;
VM-only and human checks remain distinguished below. Private evidence is under
`build/live-dev3-20261118/`. No kernel change, reboot or new physical write was
performed by the agent during this validation.

| Check | Result | Evidence / limit |
|---|---|---|
| USB root and GPT | PASS | `/dev/sda1`; primary and physical backup GPT hashes/CRCs match the Windows rewrite plan on the Shield. One deployment, not repeated power-loss proof. |
| Package integrity | PASS | dpkg audit clean; custom package checks only flag the intentional bring-up SSH conffile. One paired module tree. |
| Startup | PASS measured | Kernel12.793s + userspace6.462s =19.256s; multi-user6.456s. Not a controlled boot benchmark or cboot timing. |
| Ethernet | PASS bounded |1000Mbit/s full duplex; no RX/TX errors/drops observed during checks. |
| Services | PASS | SSH, Jellyfin, console, thermal/storage guards active; zero failed units; no Jellyfin restart. |
| Dashboard | PASS Chromium | Ghostty WASM/real PTY, package identity, client panel, mobile layout, current/previous/kernel log downloads, reconnect/logout; no JS errors. |
| Main8 hardware smoke | PASS |288frames, NVDEC/VIC1080p28.616fps, peak44C,218677248 cgroup bytes. |
| Main10 hardware smoke | PASS SDR |288frames26.257fps, peak44C,372506624 cgroup bytes. |
| Main10 full stream | PASS SDR |2878 unlooped frames, NVDEC/VIC1080p + CPUx26434.246fps,84.039s; peak55C/448421888 cgroup bytes; no kernel change. |
| Seek correctness | PASS sampled |24 scaled Main10 seek frames byte-identical to prior accepted hardware hashes. |
| Live Jellyfin Main8/Main10 | PASS API | Byte-exact Direct Play; GPU HLS1080p, AAC, external SRT, poster extraction,24/8/0s seeks, independent segment decode and worker cleanup. |
| Playback resources | PASS bounded | Main10 peak1066590208 cgroup bytes; zero memory.high/OOM/HTTP failures; max loopback public API58ms. Main8 peak909029376 bytes. |
| Mixed LAN load | PASS bounded | One Main10 GPU HLS transcode +2 exact Direct Play clients:313973332 bytes/85 requests; worst API77ms/web27ms/SSH800ms; no remaining workers/kernel change. |
| Safe fallback | PASS bounded | Two-frame CPU fallback for H264, non-admitted small HEVC and unsupported hflip filter; no GPU routing. Not broad decoder conformance. |
| Root/log limits | PASS configured/observed | Actual service tmpfs256MiB transcodes/32MiB logs; logging8MiB x3; journal cap128MiB, keep-free512MiB; root reserve guard; logrotate debug parses cleanly. No disk-filling test. |
| Absent media | PASS physical guard | Share port closed; both shield/Jellyfin cannot write underlying `/srv/media`; no mounted media. Real SSD transfer/removal still pending. |
| Journal integrity | PARTIAL | Active/non-corrupt archived journals verify; one older8MiB `.journal~` fails. Host copy hash-verified and remote evidence preserved. Cause/repeated power tests pending. |
| Wi-Fi | PARTIAL | Adapter initializes and scan sees2 networks. Association/fallback untested; generic NVRAM MAC must be corrected before production. |
| Realtek firmware | FOLLOW-UP | Driver operates without requested optional microcode. Added `firmware-realtek` to future bootstrap seed; simulation only, not installed live, not in current immutable image. |
| Monitoring | SMOKE ONLY | Two health samples pass; no24/72-hour soak claim. |
| Android TV visual/lip-sync | USER PENDING | `Shield Validation` library prepared:2 SDR/AAC/SRT clips,31981872 bytes; image fetching disabled.21ms measured A/V timestamp offset is not perceptual acceptance. |
| Clean poweroff/re-entry | ATTENDED PENDING | Post-test boot/kernel logs preserved; no shutdown/reboot executed. Automatic Debian re-entry still not established. |
| HDR / hardware encoding | UNSUPPORTED | No tone mapping/NVENC claim; SDR VIC output deliberately8-bit. |

Jellyfin fresh setup was completed under the existing explicit approval for the
bring-up account `shield` / `shield`; no existing user reset. Current Jellyfin
requires GET `/Startup/FirstUser` to initialize the first account before POST
`/Startup/User`; the first POST-only attempt returned404 and is retained as
negative evidence. See upstream StartupController source. No live database or
credentials were embedded back into the reusable image. Test API token is
root-private under `/run`; no private authentication material is committed.

Remaining work: attended client/power/media/Wi-Fi checks, resolve generic Wi-Fi
identity and investigate whether journal corruption recurs, then real24/72-hour
soak. Full state restore activation, atomic updates/boot rollback, source closure,
HDR and NVENC remain the separate appliance roadmap, not completed by this QA.

## 2026-11-18 — attended dev3 power-cycle started

User explicitly approved one poweroff and will restart manually. Saved baseline
to private build/live-dev3-20261118/powercycle-before.log; external root mounted,
zero failed units, shutdown capture/thermal guard active, PMIC handler registered.
Issued `sudo -n systemctl poweroff` over verified SSH; command returned0.
Physical poweroff, restart and next-boot filesystem/journal checks PENDING user
observation/restart. No second poweroff, reboot or disk write authorized here.

## 2026-11-18 — attended restart, HDMI and capture correction

PASS physical restart: new boot identity, root/dev/sda1 ext4 clean according to
fsck, zero failed units; Jellyfin/web/thermal/shutdown units active. Systemd
time14.176s(kernel5.959+userspace8.216), not full cboot-to-client timing.
PARTIAL shutdown: one approved poweroff command returned0; user restarted.
Physical LED-off/time/power-removal detail remains pending. Previous journal
ends near command acceptance, with no captured teardown; do not certify clean
shutdown from network return or filesystem clean alone.
FAIL journal durability: boot rotated corrupt system journal; user journal also
rotated on read/access. Three archived files fail verification; current system
and user journals verify. Four closed8MiB journals preserved privately in
build/live-dev3-20261118/restart-closed-journals.tar; nothing deleted/vacuumed.
Cause is unproven; investigate USB/write durability with attended capture.
FIXED execute permissions: packaged paths were correctly relocated, contrary to
initial commentary suspicion. Both shutdown capture and late hook were0644,
so active RemainAfterExit status did not prove ExecStop could run. Source modes
now0755; same two installed modes corrected. Explicit capture invocation PASS,
created mode0600 bounded26874-byte latest.log and fsynced it. This manual
invocation is not a completed shutdown capture. Real package extraction test
now asserts both0755 modes; all4 package tests PASS. Current immutable release
is unchanged; next build must incorporate mode fix. No service stop/reboot.
HDMI: inherited simpledrm framebuffer only, fb0 blank4(powerdown), no native
HDMI connector. Reviewed VIC profile disables both display controllers and
keeps Nouveau blacklisted; kernel says SOR missing output definition for heads.
This explains no supported native hotplug path, not the exact cause of signal
loss. Reversible write0 to fb0/blank accepted/read back0; user picture result
pending. No display-driver load, rail/clock/kernel change or further poweroff.
Private receipts:restart-*.log and restart-followup.py in current QA directory.

## 2026-11-18 — user observations close attended feedback

PASS user-observed autonomous physical poweroff: green LED went out by itself;
no cable pull needed. Elapsed time not provided. Subsequent manual startup and
network/services/root fsck already passed. This does not close journal durability
or unattended Linux re-entry; additional archived journal corruption remains open.
FAIL HDMI recovery: user confirms still no HDMI signal after fb0 unblank0.
Do not equate framebuffer state with a working connector or promise cable
replug recovery. Stable local HDMI console remains a separate display task;
SSH/web terminal remain available. No further poweroff/reboot authorized.

## 2026-11-18 — journal durability and boot-framebuffer investigation

PASS small online external-root file test: three8MiB patterns, each fsynced then
O_DIRECT readback SHA match;28.246s total; temporary files removed. New rotated
system/user journals verify. Old three damaged archives fail independent host
verification too; no deletion. First restricted host check could not create
scratch files(offset0/EROFS); correctly rerun with temporary-file access.
IMPORTANT correction: post-restart kernel shows ext4 journal recovery before
fsck clean. Root recovery succeeded, but clean previous unmount is NOT proven.
Affected final objects have zero-filled tails; incomplete persistence remains a
hypothesis. No new USB I/O error observed. Current profile disables THP for
journald as intended. Root cause/repeated shutdown durability remain OPEN.
Prepared1MiB fsynced0600 canary on external root plus host-side closed-journal
hashes:build/live-dev3-20261118/next-powercycle-baseline.json. Retained for next
separately approved powercycle; no automatic reboot.
SOURCE lead: matching sor.c tegra_sor_probe reparents output clock to safe clock
and resumes/suspends SOR while DCs are disabled. Live DRM has no active native
HDMI CRTC; unblank0 failed physically. Added isolated supported-vic-bootfb-test
profile disabling unused SOR nodes; only SOR1 status differs in compiled DT.
PASS local payload build/structure: kernel, firmware, U-Boot identical to server;
root/PMIC/NVDEC/VIC unchanged. Image12732416bytes,SHA256
97411737c5ed0509401eeaf47e8a3a3103952646a1732d52cacc52231a710145.
Artifact:build/boot-uboot-darcy-supported-vic-bootfb-test.img.
First build lacked mkimage on PATH; rerun with existing build/host-tools tools
PASS(no download). Direct unittest invocation lacked framework PYTHONPATH;
full configured `bash debian/test.sh` PASS243tests122.021s, no skips.
Compiled DT test verifies exact isolation against reviewed server.
No hardware flash/kernel swap/driver unbind/clock write/poweroff was performed.
Hardware HDMI preservation and next shutdown are PENDING explicit approval.
See debian/HDMI_DURABILITY_FOLLOWUP.md for acceptance/rollback and limitations.
Private receipts and logs:build/live-dev3-20261118/.

## 2026-11-18 — bootfb hardware result

PASS user-observed HDMI: new recovery-only bootfb payload resolved signal loss.
SSH confirms BOTH SOR DT nodes disabled, same7.3.3-shield-vic-test kernel,
external root/dev/sda1, zero failed units, all server/guard services active.
Main10 NVDEC/VIC288/288frames PASS26.136fps,peak43.5C,381263872bytes; no health
errors/kernel changes; scratch removed. This bounded decode/scale test does not
include x264 encoding or supersede prior full-stream performance receipts.
PASS persistence comparison:1MiB fsynced canary and ALL5 closed-journal baseline
SHA256 values unchanged across shutdown/manual startup.
FAIL shutdown durability: ext4 journal replay again; two additional journals
which were active at shutdown now fail verification. Current journals verify;
old closed copies retain identical hashes. Preserve new archives in ignored
bootfb-new-damaged-journals.tar; no deletion or repair. This narrows observed
damage to active journal tails in this sample, not proof of a single root cause.
Shutdown capture file is readable from previous boot; it ends around manual
pre-shutdown invocation, so do not claim complete teardown evidence from it.
Reported startup27.086s(kernel12.485+userspace14.600), uncontrolled comparison.
No new kernel flash/poweroff by agent. Current user-deployed bootfb image is
12732416bytes,SHA97411737c5ed0509401eeaf47e8a3a3103952646a1732d52cacc52231a710145.
Private evidence:bootfb-live-diagnostics.log,bootfb-storage-comparison.json,
bootfb-journal-verify.log,bootfb-gpu-main10.json,bootfb-post-gpu.log under
build/live-dev3-20261118. Keep hardware cold/hotplug/multiple-cycle gates separate.
