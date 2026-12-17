# Test evidence — current prototype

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


Updated 2026-11-06. No Shield hardware test or Android restoration has passed.

## Local suite: PASS

`bash debian/test.sh`: **19 tests passed**, ShellCheck and Bash syntax checks
passed. Final log: `build/debian-tests/results-a04.log`.

Coverage: external-root configuration and invalid input rejection; root-critical
built-in drivers; real ext4 ownership/modes/symlinks/integrity and overwrite
refusal; artifact corruption/path checks; explicit ARM64 QEMU-user; real sshd
policy parsing; PRoot provisioning negative/positive cases; actual U-Boot/FIT
wrapper contents and sizes; external-root DTB; early XUSB plus all three Wi-Fi
firmware hashes; full archive identity/credential absence, bring-up mode,
service links, Wi-Fi package/firmware layout and matching module release.

The first sandboxed rerun failed because fakeroot/PRoot could not operate;
rerunning outside the restrictive sandbox passed. This was a host execution
restriction, not a rootfs failure. No test accesses physical disks or the Shield.

## Filesystem/artifacts: PASS

- `e2fsck -fn build/debian/rootfs.img`: all five passes clean; 18,653 files,
  238,649/1,048,576 blocks; image 4,294,967,296 bytes.
- Probe image 25,352,192 bytes; system image 12,609,536 bytes. Both fit the
  previously confirmed 0x1980000 partition ceiling and 32 MiB download limit.
- Artifact report regenerated and `--verify` passed for probe, system image,
  rootfs archive and image. Report hashes are authoritative for this build.
- Rootfs image SHA256:
  `f672689a27c11afcd3011c5930db8504c073264c578c238f388cf0f101d11905`.
- Rootfs tar SHA256:
  `4030240e11dbd04761fcee1f8db6a9c4c390d6354097f5bcb62a09669eb98896`.

## Actual target-kernel VM: PASS within virtual-board scope

`debian/smoke-vm.sh --run` now defaults to the compiled target Image and the
system firmware-only initramfs. It boots the actual filesystem through a GPT
root partition and disposable qcow overlay, using QEMU's virtual board/DTB.
The delivered base image is never personalized.

- Kernel: 7.2.11-ga2de78ee6ed8-dirty.
- Password SSH/sudo without provisioning media; DHCP, DNS/time services.
- Seven services active: ssh, jellyfin, iwd, networkd, resolved, timesyncd,
  thermal guard. No failed units at the captured checks.
- Jellyfin HTTP 200, version 12.4.0, startup wizard incomplete.
- Normal guest reboot: changed boot ID; same machine ID, SSH host key and
  Jellyfin ID; all seven services returned and API readiness passed again.
- Persistent boot journal listings; zero Jellyfin restarts; dpkg audit and
  firmware/iwd/libell verification clean; root 2.9 GiB free.
- QEMU uses -no-reboot: guest reboot exited it, then the same disk overlay was
  restarted. This tests guest shutdown/persistence/startup, not automatic QEMU
  restart or Shield reboot routing. Final guest poweroff completed cleanly.

Evidence: `build/debian-smoke/{target-kernel-check.txt,reboot-before.txt,
reboot-after.txt,reboot-summary.json,jellyfin-after-reboot.json,
completion-final.txt,console-reboot.log}`. These are private ignored outputs.

## GPU/source audit: PASS for stated source checks only

- Upstream main matches a24df60536d11524baeb85720f6cdd6fc6a1c2a2.
- Checksum-pinned Mesa 26.2.5: all seven Tegra patches apply with zero fuzz;
  `build/mesa-audit/patch-results.json` records outputs and patch hashes.
- NVIDIA T210 archives traversed/hashed; selected Debian package control,
  contents and maintainer scripts inspected as data; never executed/installed.
- `gpu-inspect.sh` ran on the WSL host and handled absent optional probes.
  WSL's virtual GPU devices are not Shield GPU evidence.
- New release packager syntax checked and exercised on actual verified artifacts.

## Historical failures and limits

The first 1.5 GiB image failed Jellyfin's startup free-space requirement; fixed
at 4 GiB. Generic 6.12 comparison could not start iwd with target-only modules;
the actual target kernel starts it. Optional MD4/EAP-MSCHAPv2 is unavailable;
this does not prevent personal WPA support. Actual radio association is untested.
The builder's planned nested nspawn test never completed; it is not a pass.

Unverified: Shield cboot/U-Boot/DTB execution, a04 thermals/fan, real USB/Ethernet/
Wi-Fi/MAC, hardware watchdog/ramoops, cold/power-loss recovery, actual clients,
throughput, long soak and all GPU/video acceleration. Source patch applicability
is not compilation, conformance or GPU functional validation.

## Whole-disk USB wrapper: PASS

New fifteenth test verifies GPT, one darcy-root partition at sector 2048, exact
size and complete partition SHA-256 against rootfs.img. Builder checks passed;
.xz integrity check passed. Raw image SHA256:
`10aa59e0dbd43ed5f004ca633de23ecacaf549045945683930974ec0e883ce4e`.
Compressed image SHA256:
`0243240dc548e537030c3ce57452de426531b368a448656a056bd34a11908776`.
No physical USB write or read-back test has occurred.

## Exact stock reconstruction: PASS for offline consistency

Whole-file 9.2.4 OTA CMS signature passes, size/MD5 match NVIDIA metadata, target
fingerprint matches installed device. Stock boot and reconstructed recovery
match the recovery recipe SHA1; repeat reconstruction gives identical SHA256.
Bounded/truncated patch tests pass. Installed trust anchor now matches exactly;
whole-file verification repeated using that installed certificate passes. Actual
restoration remains untested; details in debian/STOCK_RECOVERY.md.

## a04/header candidate: PASS within host scope

New tests check correct a04 compatible, TMP451 at 0x4c, labelled hwmon channels,
retained CPU fan mapping and matching LM90 module. modinfo confirms ti,tmp451
aliases. Probe/system headers match authenticated 9.2.4 stock recovery fields.
U-Boot safety invariants pass after the Debian-only compatible-label patch.
Source-aware board review: see debian/BOARD_A04.md. No physical sensor/fan,
Fastboot write, bootloader unlock, cboot handoff or restoration test occurred.

Hardware-session packager exercised on real files. Local manifest hashes and
ZIP CRC verified. PowerShell verifier reviewed only; not executed on Windows.
Rootfs tar/image hashes match the prior VM-tested image; USB rewrite unnecessary.

## Windows bundle-verifier failure (2026-11-06)

User ran the downloaded Verify-Session.ps1 without -Directory and received
Cannot bind argument to parameter LiteralPath because it is an empty string.
No Verified lines appeared. Treat this as a path-resolution failure, not an
image hash failure or successful verification. Proposed existing-bundle
workaround: powershell -NoProfile -ExecutionPolicy Bypass -File
.\Verify-Session.ps1 -Directory . (from its extracted manifest directory).
Do not edit the downloaded verifier: its original hash is in the manifest.

Source helper now resolves its default directory in the script body, falls
back to MyInvocation.MyCommand.Path and gives an explicit error if unresolved.
Existing distributed ZIP is unchanged, preserving its hashes. Windows execution
of this source fix and the explicit-directory workaround remain pending. No
new images, device operations or unlock/flash approval resulted from this issue.

## Windows hardware-session bundle verified (2026-11-06)

User reran the original distributed Verify-Session.ps1 with explicit -Directory .
on native Windows. All 13 manifest entries reported Verified: probe/system,
matching stock recovery/boot, original verifier, guides, trust/signature/
reconstruction receipts and test log. Final file-integrity success reported.
This confirms the copied Windows bundle's manifest hashes match. It does not
validate physical boot/write capability or authorize unlocking/flashing.
The original helper default-path issue is bypassed by the verified invocation;
source fallback changes remain separately untested on Windows. No redownload
or USB rewrite is needed. Next gate is explicit unlock/factory-reset approval
and Android user-data backup/export confirmation before any destructive action.

## Unlock confirmation keyboard correction (2026-11-06)

User reports arrow keys/Enter do not work at the bootloader unlock confirmation
prompt. Unlock completion remains unconfirmed. NVIDIA official Fastboot menu
instructions specify keyboard X/Y for navigation and A for selection:
https://nvidia.custhelp.com/app/answers/detail/a_id/4359/
Upstream scripts/08 also documents X/Y/A for the controller, while install.md
reports arrows/Enter for ordinary menu navigation. Do not assume those controls
work identically on the confirmation screen. Next: try physical keyboard X/Y/A,
with keyboard directly in port nearest HDMI. No reissued unlock, flash or reset
was executed by agent. Existing unlock/reset approval persists; flash unapproved.

## Unlock command reports already unlocked (2026-11-06)

User reports fastboot oem unlock returned "Bootloader is already unlocked."
with OKAY and successful completion. This is direct bootloader evidence of
unlocked state; getvar unlocked confirmation and Android reset/setup completion
remain pending. User previously saw Confirmed. Unlocking the bootloader screen.
Do not interpret a static confirmation screen as ongoing flash activity when the
command has completed, or infer data reset finished without observing Android.
Next: read getvar unlocked, then normal reboot once Yes is confirmed. Upstream
notes fastboot reboot may report FAILED while actually resetting; observe TV.
No recovery/boot/DTB/firmware write is authorized. Earlier initial getvar was No;
unlock occurred during the user-authorized confirmation sequence.

Keyboard finding: user reports navigation works after power cycle with keyboard
connected before Fastboot. Keep that configuration for future menu/confirmation.

## Unlock independently confirmed (2026-11-06)

User confirmed authorized ADB on running darcy, rebooted to bootloader, then
native Windows fastboot getvar unlocked returned "unlocked: Yes" successfully.
Unlock/reset approval has been exercised; do not ask to unlock again. Shield is
currently in Fastboot. No partition write has been reported or approved.
Next proposed operation: diagnostic probe-a04.img to recovery only, followed by
manual Boot recovery kernel and HDMI/CRC/board/RAM review. Request explicit
approval for that diagnostic recovery write and exact stock-9.2.4-recovery.img
rollback on test failure. Linux system payload is excluded from this approval.
Android boot/DTB/low-level firmware and internal userdata remain out of scope.
Existing native Windows bundle's 13 hashes were verified by user. Probe expected
CRC is 6b05be7e; Debian USB stays disconnected during this diagnostic stage.

## First recovery write succeeded (2026-11-06)

User ran native Windows fastboot flash recovery probe-a04.img under the explicit
diagnostic-write approval. Sending recovery 24,758 KB: OKAY in 0.610s. Writing
recovery: OKAY in 1.047s. Total 1.739s. This demonstrates actual recovery write
capability on this unlocked unit, beyond prior communication-only evidence.
The immediately preceding filename typo (.im) failed locally before sending;
no write occurred for that typo. Correct .img write is now confirmed successful.

Device recovery now contains diagnostic U-Boot probe, not stock recovery. Android
boot and other partitions were not part of this command. Next: select Boot
recovery kernel directly, without normal Android boot, photograph report, verify
a04 board/memory and ramdisk CRC32 6b05be7e. Keep Debian USB disconnected.
Probe boot/CRC/board behavior and actual stock recovery restoration remain
unverified. Linux payload flashing remains unapproved. Matching recovery-only
stock rollback is already approved if the diagnostic test fails.

## Probe memory transcription resolves initial RAM concern (2026-11-06)

User supplied exact cboot bank values: 0x80000000+0x1f000000 (496 MiB),
0xa0000000+0x5ec00000 (1516 MiB), 0x100000000+0x40000000 (1024 MiB).
Sum is **3036 MiB**, not 6108 MiB: consistent with 3 GiB physical minus 36 MiB
carveouts. Banks do not overlap; the 24 MiB probe at 0x84100000 ends at
0x85900000 inside bank 1. Initial reported 6108 MiB is superseded by these raw
values; report_memory prints individual banks and does not calculate that sum.
Do not treat it as a firmware memory bug. Prior upstream example differs by
4 MiB of usable carveouts, not a different physical memory capacity.

User confirmed probe CRC32 6b05be7e and 25165824 bytes, and visible Nothing to
boot console. cboot/U-Boot diagnostic handoff and large ramdisk integrity pass
on this unit. Board filename scrolled out of view; no claim of direct observation
of that line. Prior native Fastboot established a04. fb0_carveout none is also
in upstream successful probe: U-Boot reads the live display-controller framebuffer
as its primary path. Visible console is consistent with that working path.

Evidence recorded privately in device-info/probe-a04-result.json. Linux has not
been flashed or booted; separate Linux recovery-slot write approval is required.
Diagnostic stock recovery rollback remains already approved on test failure.

## First Linux recovery image write succeeded (2026-11-06)

User ran the approved native Windows fastboot flash recovery debian-a04.img.
Sending recovery 12,314 KB: OKAY (0.313s). Writing recovery: OKAY (0.592s).
Total 0.957s. Recovery now holds the a04 Linux FIT/U-Boot wrapper. Android boot
and low-level firmware were not targeted. Linux execution, USB-root discovery,
networking and thermals remain pending actual boot evidence. Stock recovery
rollback remains approved on failure; do not assume Android or Fastboot behavior
from transfer/write success alone.

Next user action: select Boot recovery kernel directly with keyboard; if using
the single host port without a hub, immediately swap keyboard for prepared USB
in port nearest HDMI during rootwait. Keep root USB attached once mounted.
Ethernet recommended; record full HDMI boot/error output before interventions.

## First Linux boot becomes black; status unknown (2026-11-06)

After the approved Linux recovery write, user selected the image and observed a
Linux kernel loading screen, then black HDMI and green housing LED off after USB
insertion. This is not proof of shutdown or successful boot. Root mount, systemd,
Ethernet and thermals are unconfirmed. Do not declare Linux running from U-Boot's
kernel loading line. The project's PWM is shared with the lightbar; LED state is
not reliable evidence of uptime. HDMI transition/driver failure is plausible but
not established. Hardware watchdog was configured for 150 seconds, with runtime
systemd takeover if userspace starts; behavior on this a04 board is unverified.

Next non-destructive evidence: elapsed time, Ethernet/router port/link and DHCP
leases; Windows fastboot devices and adb devices -l to detect return to firmware
or Android; SSH port test only against a known Shield lease. Do not disconnect
root USB or power-cycle immediately, as root might be mounted and logs/RAM panic
evidence could be lost. Preserve visible logs if watchdog brings the screen back.
No new flash or firmware action is needed to collect this evidence.

## Live network probe and MAC-history search (2026-11-06)

User requested SSH to candidate <candidate-ip>. Local SSH first hit an unrelated
host ssh_config permission issue; using -F /dev/null bypassed that host config.
Authorized outside-sandbox SSH then failed No route to host. Two ICMP probes
received no replies; Jellyfin port 8096 connection also failed. This establishes
unreachability from this Linux execution environment, not proof Shield is off.
No authenticated live connection was established and host identity is unknown.

User asked for MAC in history. Searched saved device-info text/JSON/logs and
tracked handoff/chronology: no observed physical Ethernet/Wi-Fi MAC recorded.
Only 00:90:4c:16:70:01 appears, explicitly the generic Darcy NVRAM placeholder;
do not treat it as the Shield's verified address. Router DHCP/ARP history or
Windows Get-NetNeighbor for the candidate IP may provide an observed address;
a stale neighbor entry is not proof of current reachability or Linux identity.

## Transient router lease and Windows same-subnet failure (2026-11-06)

User observed a MAC associated with the temporary router lease, now gone. Actual
address is stored only in ignored device-info/live-network-observations.json,
not tracked handoff. This is the first observed network MAC; interface/device
identity is not yet authenticated. User's native Windows Ethernet interface is
on the same /24 as candidate <shield-ip>. Test-NetConnection port22 failed and
ping returned DestinationHostUnreachable. This is not only WSL connectivity.
It is stronger evidence of target/link loss, not proof of a specific kernel crash,
watchdog, thermal shutdown or power failure. Transient DHCP/startup IP suggests
some network initialization, but successful Linux userspace boot is unconfirmed.

Next priority is evidence: persistent USB journals/rootfs readback before any
rewrite/repair, or a keyboard+root USB hub for local diagnostics. Asked whether
hub is available. Do not disable watchdog/thermal protection or change clocks
based only on these symptoms. Avoid repeating blind boots/flashes. Existing
stock recovery rollback remains approved if needed.

## User-supplied detailed boot captures (2026-11-06)

Probe capture: board filename remains outside visible frame (unverified in this
capture); CRC32 6b05be7e for 24 MiB at 0x84100000 matches. Not a FIT/Nothing to
boot correctly identifies the diagnostic random-ramdisk probe, not a failed Linux
FIT. Three non-overlapping banks total 3036 MiB with 36 MiB gaps out of 3 GiB.
fb0_carveout none is not itself an error given the separate display-controller
framebuffer path. Do not conflate this probe with the separate Linux attempt.

Linux capture now proves actual hardware progress: USB 3.0 flash detected as
sda, darcy-root/sda1 ext4 mounted read-write; /sbin/init launched and Debian13
trixie arm64 systemd/services started, hostname shield. No login prompt captured;
SSH/Jellyfin readiness, sustained operation and shutdown cause remain unverified.
Network log identifies RTL8168g/8111g with r8169; actual MAC is recorded only in
ignored device-info/boot-capture-analysis.json. Link-up, IP/DHCP and default route
are absent from this capture. resolved/timesyncd starting is not link/DNS/NTP
reachability evidence. Earlier transient lease is separate user-router evidence,
not proof of stable Ethernet or a specific captured boot's DHCP success.

GPT backup at LBA8421375 equals the end of our 4 GiB+16 MiB image; actual drive
ends at LBA60620799. Thus the warning is expected when writing this fixed-size
GPT image to a larger drive, not a USB/root-mount failure: root mounted afterward.
Backup-header relocation and partition/filesystem growth should wait until logs
are preserved and the external drive is positively identified/approved. No internal
Shield partition-table repair, rootfs rewrite or automatic resize is authorized.

Loss of network plus black screen/LED makes reset/shutdown plausible, but these
captures contain no panic, shutdown or thermal diagnosis. Next: local console
via available hub, previous persistent journal and serial/HDMI ending if possible.
Console-first diagnostic image is prepared separately; never disable protection
or claim a GPU/thermal cause from symptoms alone.

## Correct console-diagnostic Windows bundle verified (2026-11-06)

User first verified an older a04 bundle, then switched to the correct extracted
shield-debug-a04-924-20261106T222249Z directory. Native Windows verifier with
-Directory . reported all 16 entries Verified, including debian-a04-debug.img,
DEBUG_BOOT.md and diagnostic-tests.log. File integrity now confirmed on Windows
for the diagnostic bundle. No explicit approval to write this distinct diagnostic
image has yet been supplied; verification itself is not approval. Existing stock
recovery rollback approval persists. Next gate: diagnostic recovery-only write
approval, then one recorded boot with hub/keyboard/root and journal collection.

## Additional diagnostic Linux capture at ~11.5-11.8 seconds (2026-11-06)

User transcribed: r8169 attaches Generic FE-GE Realtek PHY, tegra_drm blacklist
reported twice, HDMI/DP HDA device registered, Tegra missing thermtrips fallback
messages. No readable login/completed boot or link/IP is captured. Blacklist
matches the console-first diagnostic's intended boot arguments, suggesting the
new diagnostic was selected; a separate diagnostic flash success output has not
been supplied, so do not fabricate transfer/write timing evidence.

Source verification: drivers/thermal/tegra/soctherm.c explicitly logs missing
nvidia,thermtrips and falls back to thermal-zone critical trip temperatures;
this path programs shutdown protection. A "will shut down when ... reaches"
message reports a configured future threshold, not current temperature or proof
that shutdown occurred. Need actual thermal/critical event or measured readings.
PHY attachment is progress beyond PCI recognition, not carrier/DHCP proof.
HDA registration does not establish HDMI audio output. Dim/red console cause
unestablished; do not use color to classify failure or diagnose framebuffer.
Next local-console check: press Enter/Ctrl+Alt+F2 with keyboard on hub; if login
appears collect previous/current journal, network status and actual temperatures
before changing protections or clock settings. Preserve phone recording ending.

## Second-pass reevaluation — 2026-11-07

See debian/BOOT_REEVALUATION.md. Prioritize read-only recovery of existing USB
journal plus /var/lib/systemd/pstore before another cold reset/flash. Upstream
had a black HDMI screen with a fully booted system and diagnosed it offline.
Shutdown remains unproven. New leads: HDA still active in the display domain,
PSCI deep idle and DFLL transitions unisolated, thermal guard active-with-no-
sensors blind spot. Stock a04 intended extended-range sensor configuration
weakens the prior reset-limit causal hypothesis; actual registers unknown.
Confirmed compiled SOR deletion, matching Realtek firmware and broad wired-name
match. No image/config/code/device changes; existing terminal ZIP unchanged.
Review recommends one-variable experiments only after preserving evidence.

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

Final artifact evidence:30 tests in15.821s (latest suite log),9 exact-image native
ARM64 tests in36.160s, browser/HTTP/software encode pass. All68 requested built-ins
retained in7.3.3; terminal command line fits2048 including U-Boot tag. Exact-image
VM powered off cleanly. Compressed image CRC/integrity and portable sidecar pass;
original artifact-report --verify passes. Release manifest/ZIP CRC verified.
Current package: <repo>/build/releases/shield-reviewed-20261107T123224Z.zip

Important observed/corrected review failures: non-root re-extraction into root-
owned /tmp tree left stale code; switched to fresh stage and exact installed-file
manifest. Exporter lost /tmp baseline on VM reboot, restored original verified
manifest and improved diagnostic; SSH pipelines now propagate errors. Strict
identity filter correctly rejected log data but initially also rejected empty
package-owned /var/log/apt directory; now permits directories only, never logs.
Generated certificate/loader state added; revoked/removed certificate paths
confirmed absent and aggregate hash equals actual fresh VM. A failed SSH fd3
transfer was retried via stdout; final layer archive/metadata hashes verify.
No device writes or hardware conclusion from these host corrections.

## Samba/logging extension (2026-11-07)

PASS39local tests including missing/wrong/read-only/root-bind media refusal,
partition-parent fixture and explicit lsblk --tree regression. PASS18native
ARM64 tests on exact rootfs-samba-final.img under7.3.3. GPT-partitioned virtual
media reports /dev/vdb1 and physical parent /dev/vdb. Distinct first-boot SIDs,
deleted password seed and mode0 underlay checked. Archive contains no runtime
SID/passdb, registered test UUID, media data, host keys or machine identity;
210deployed console files match integrity manifest. Uploaded1MiB Unicode filename
roundtrips sameSHA; bad password refused; Jellyfin account reads exactsameSHA.
Chromium actualPTY/mobile/auth/logout/media-parent panel/downloads pass.

Previous-boot marker survived actual clean VM reboot and was downloaded through
browser. Registered drive absent:10smounttimeout, OS/SSH/web/Jellyfin active,
share unavailable. Unmount stops Samba; attempted write cannot reach OSroot.
This does not simulate unexpected physical USB power loss or hardware resets.
Evidence: build/samba-test/. Final corrected-image missing-drive reboot/release
check is recorded there when completed. No Shield hardware claim.

Final corrected-image repeat PASS: registered media absent on reboot produces
10smount job timeout and no SMB write access, while SSH/web/Jellyfin services
start; actual previous-boot marker downloaded through authenticated Chromium.
Runtime SID unchanged across reboot. Root underlay remainsmode0 and contains no
library fallback. First-boot Jellyfin migrations/FFmpeg checks complete in~3min
under emulation, no restarts; final HTTP200/12.4.0. Build/samba-test/VERIFICATION.json
binds results to exact compressed image, rootfs and unchanged boot payload hashes.
The cold first-boot503/reset and early-browser-listener timing were observed,
waited for actual readiness and rechecked; no hidden service failure was ignored.

READ-ONLY physical-USB log export review: fourfiles, README1041bytes and three
empty accounting files. All exported log/journal/pstore/application directories
empty. No hardware diagnosis possible; this is an exported-file inspection,
not block-device readback or evidence of actual poweroff.

2026-11-08read-only artifactcheck PASS: finalUSBimage protectiveMBRsignature,
primaryGPTCRC,partitionarrayCRC,backupheaderCRC,darcy-root2048..8390655,ext4magic.
Releasedbootimg ramdisk12544508bytes CRC32b067ad14 matchesactualcapture. Hardware
FAILrootpartitiondiscovery: USBsdaexists,nosda1,rootwait90expiry,VFS(0,0). This is
not a sourceimageGPTfailure; physicalwrite/layout/readbackstillunverified.

HARDWAREPASS2026-11-08 afterexternalUSBsingle-sectorGPTrepair: confirmedliveweb
login/terminal, kernel7.3.3-shield-candidate, ext4root/dev/sda1rw,noatime, actual
wiredinterfaceenp1s0UPwithaddresses. FAILnetworkd-wait-onlineonlylistedfailedunit;
causenotyetknown. WiFiDOWN, nostability/hwacceleration/Jellyfinruntimeproofyet.

## Real Shield live inspection/fixes — 2026-11-08

PASSrunningconfigequalscompiledcandidate,18expectedFDTbootloaderfixups only;
rootmount3.99s,Ethernet1Gbpsfull/noNICerrors,AERzero,PID1watchdog60s+fdownership.
PASSdpkgaudit/filechecks andext4errorcounters; primaryGPTvalidinrunningLinux.
PASSnatural fan/tachrestartinterrupts/~2250RPM+40..47Cidle (notloadqualification).
PASSwait-onlineany-linkwithWiFidisconnected; zero failedunitsafterliveupdate.
PASSearlykernelcaptureunit actualexecution+fixedauthenticateddownload; real
hardwareChromiumGhosttyPTY/mobile/reconnect/logout/current/previous/earlylogs.
40localteststhen44withsnapshotrotation/sizeboundsandthermal-missingsensorcases;
latestbuilderprofile/canonicalGPTregressionsinprogress, see build/live-fixes/.
Source thermalguardwarningnotinstalledlive. Coldbootstrap/nextimage/reboots/
WiFiassociation/serverload/resetrecoveryuntested. RawprivateevidenceexcludedGit.

Final47localtestsPASS(15.112s),ShellCheck/b ashsyntax/gitdiffwhitespacePASS.
Candidate1141filestaged,receiptconfig+Image.gz+releasematchesactualbuild; stale
same-releasedifferentconfig/imagefailurefixturesPASS. WATCHDOG_SYSFSKconfig
acceptancecheckedisolated(no kernelimagecompile). LatestC#PowerShellCRCfields
notWindowsexecuted. NativefreshbootstrapandnewimageWindowsroundtripstillpending.
ActualreadonlyAndroidLNXprefix/D TBcatalog/SOSprefixmatchesPASS; nointernalwrite.
Monitoringinitial53validsamples40..48.5C,sameboot,noalerts; stillactiveuntilreturn.


## GPU preparation and resource audit — 2026-11-08

Read-only actual Shield preflight: GPU disabled in DTB, Nouveau kernel-blacklisted,
no render node, all 15 required GM20B firmware files absent. Existing matching
7.3.3 source already contains upstream-project fuse-clock/cache fixes.
Authenticated Debian InRelease, ARM64 package index and firmware package hashes;
staged firmware-nvidia-graphics 20250410-2 on HOST only. Exported GM20B-only
firmware/license addon (121117 bytes); no device installation.

Added shared-purpose GPU preparation/preflight scripts, isolated Meson build
recipe, ARM64 sysroot preparation and a headless known-answer pixel harness.
All seven Mesa patches applied. Native x86_64 and AArch64 cross builds PASS.
Native softpipe, ARM64 softpipe under QEMU and packaged ARM64 softpipe PASS.
These prove software build/harness functionality, NOT GPU execution. Optional
private /opt/shield-gpu-test addon is 6.5 MiB, no global library changes; host
retains debug symbols. All packaged hashes verified. 52 local tests PASS.

Built supported-headless candidate earlier (same hardware as working terminal,
removes debug shell/Jellyfin mask/1s sync flags), and separate supported-gpu-test
candidate. GPU host checker proves same U-Boot/kernel/initramfs and only GPU
status/bootargs DTB delta; kmod alias blacklist retained, KMS/lm90 remain kernel
blacklisted, Jellyfin masked for GPU isolation. No recovery flash, reboot,
GPU driver load, firmware install or power/clock/voltage change performed.
GPU candidate SHA256 267ce781b1c8e182168e1a5ac1acb741b87a8d881d3ecef7ab8d713d29eb6547.
Firmware addon SHA256 074af8d5421c75ff6b0fc4f4a72e400e2b66734e60b15e032a322719d4ccce24.
ARM64 test addon SHA256 28c992b3f2f519d11f53e22775865345ffddf3ff656c5ad37542b05371b99cd4.
See build/gpu-investigation logs and metadata. Hardware activation requires
attended review and explicit recovery-write approval.

Failures: sandbox blocked loopback/PRoot tests; authorized host rerun passed.
Native link initially picked non-PIC static expat due missing shared runtime;
private Debian runtime extraction + explicit-path reconfigure fixed it. Test
link needed private dependency rpath-link. Firmware exporter initially rejected
Debian's legitimate sibling gm200 symlinks; bounded checksum-verified package
symlink resolution fixed it and corruption rejection is tested.

Resource audit only (not yet a completed resource-policy refactor): live root
3.9 GiB, 948 MiB used, 2.8 GiB free; available RAM ~2.5 GiB, no swap; journal
19 MiB, zero failed units. /tmp already tmpfs; Samba uses journal and registered
separate-media guard. Jellyfin runtime-masked, installed data/cache/log dirs
empty; configured file log cap ~100 MiB aggregate, vendor defaults can differ.
No coredump daemon/logrotate executable currently installed; core_pattern=core.
Remaining safeguards: bounded Jellyfin cache/transcodes, metadata/free-space
policy, core limits, package/text-log housekeeping. Do not claim these are
implemented yet. User then requested full refactor; planning/audit started,
no broad runtime/source refactor completed before summary request.


## Completed refactor, clean factory verification and actual media tests — 2026-11-08

Source: shared shield_build integrity/repository/FDT libraries; no command-module
imports for GPU tooling; bounded FDT parsing and validation that survives python
-O. One profile table, supported-headless default, kernel/module pairing kept.
Artifact inventory now uses that table, selected output directory, main guard,
streaming hashes and symlink/path refusal. stage-runtime unifies overlay/helper/
resource staging. build-rootfs/make-rootfs/make-usb support isolated output under
build/. prepare-vm has isolated directories and checksummed inputs, copies console
addon and explicit Darcy firmware allowlist; missing Wi-Fi inputs fail clearly.

Console split: server owns auth/PTY, system_info caching, network_info read-only
socket/route/neighbour inventory, console_process bounded2MiB/cancel/reap. Six
cards; authenticated console session/terminal counts, link speed/MAC/addresses,
TCP peer list, IPv4 routes and explicitly unconfirmed neighbours. Diagnostic
Jellyfin mask explained. No privileges/scans/new dependencies. Locked addon
rebuild/deployment kept credentials and prior code tree. First installer call
omitted --install and exited before changes; corrected invocation PASS. Physical
Chromium desktop/mobile/PTY/auth/current/previous/early downloads PASS. Exact final
factory-image browser PASS, zero JavaScript errors in both.

Resource policy: 128MiB journal budget,32MiB runtime,16MiBfiles,512MiBkeep-free;
root/cache guard every30s, 2GiB startup reserve,768MiB stop reserve and256MiB
persistent-cache monitored budget; never deletes media/DB or auto-restarts.
Private transcodes256MiB/logs32MiB/temp64MiB each; memoryHigh1400/Max1800MiB,
Tasks256, low CPU/IO weights, core suppression. APT/dpkg logrotate1MiB/four archives;
future general/tmp256MiB, no live remount. Root/cache polls are NOT hard quotas.
Static live policy and authenticated ARM64 logrotate/libpopt packages installed
with rollback config archive. No Jellyfin start/reboot/firmware write on hardware.

Validation failures fixed: VM lacked console addon; added explicit copy. nspawn
mask refused regular /etc units; replaced only in disposable extracted copy.
Fresh signed APT bootstrap449.7s PASS, factory e2fsck PASS. Actual candidate-kernel
VM caught small CachePath tmpfs failure: Jellyfin requires2GiB there. Corrected to
persistent parent and bounded transcodes child; configure encoding path/ownership.
Initial10s API check returned503 during migrations; waited for real readiness.
Final fresh clean archive/static correction built into4GiB ext4, GPT wrapper
partition fully SHA-matched. Exact corrected image booted under actual7.3.3 kernel,
Jellyfin12.4 API PASS, zero failedunits, storageguardactive, memorycapverified,
Chromiumdesktop/mobile/realPTY PASS. Source fixture tests64 PASS; gitdiffcheckclean.
Sandbox fakeroot extraction failed chown emulation; permitted rerun PASS and
failed staging preserved. The first cache-policy image is explicitly rejected;
do not deploy vm-complete/output/rootfs.img. No live identity was cloned.

Candidate: <repo>/build/releases/shield-refactored-20261108T215806Z
Whole USB SHA25635fd1578672dba2d1ff71d8920e64367fb2a2ac26eeca5b99360be56b44068be;
rootfs image53b12ca6160a02930b86c219d0163b5e5480cfcb19b6035d7831ffa06a6f2bef.
Supported-headless boot SHA4ec0db267cc0a3df0e4a7cf792bffc7e57fbfd022e794de1144f518186e238fd.
No new Windows verification or Shield image boot claimed; physical writes need
approval. Existing older reviewed-release pointer unchanged.

Actual media: samples47/140MiB, each120s H264High8bit23.976fps SDR/AACstereo.
Benchmark runner usesCPU only, fourthreads, 1.2GiB cgroup,60swall/75souter/75Ccutoff.
Decode720frames:1080p119.28fps/6.04s/54C;4K31.09fps/23.16s/56C.
x264veryfastCRF23to1080p240frames:1080p25.06fps/9.58s/56C;
4K13.51fps/17.76s/57C. Allcomplete, no errors/aborts/OOM/reboot. Noaudio/subtitles/
rendering orlongsoak. HTTP first attempt stopped prematurely and hashfailed;
discarded. Separate valid full-file transfers:93.15/92.69Mb/s, lengths/SHA match.
NIC1000/full/RXTXerrors0; localRAMHTTP4641Mb/s suggestsbottleneckelsewhere, notlocated.
No Pi4 execution or actual Jellyfin client playback. See MEDIA_PERFORMANCE.md.
Inputs wereRAM-backed, cleaned afterward; originals unchanged. Root946MiBused,
2.8GiBfree;~2.5GiBavailableRAM;0failedunits; guard/web/SSHactive.

Thermal monitor ran from16:05UTC until user return/test completion; verified
PID command thenSIGINT, controlJSONmarkedstopped. Minute samples peaked51C,
benchmark0.5ssampling57C; noalerts/reboots. Deviceguard/watchdog unchangedactive.
Both disposableVMs cleanlypoweredoff. Source/private supplemental snapshot next.


## First supported-headless hardware boot verified — 2026-11-09

Read-only SSH at the existing address succeeded after deployment. New host key
accepted into separate private known_hosts-headless (old key preserved). Board
reports a04, kernel7.3.3, ext4 /dev/sda1 rw/noatime. Command line matches headless:
no diagnostic shell, Jellyfin mask or forced-sync credential. Console server and
storage-guard hashes exactly match the clean factory staging files. Wired route
metric100 is present. Jellyfin/web console/storage timer/thermal guard all active;
zero failed units. Real Jellyfin12.4 API returns successfully; setup wizard still
uncompleted. Temperatures39.5–42.5C; root2.8GiBfree. First boot journal/dmesg and
resource state captured privately. This advances headless boot and Jellyfin API
to actual Shield evidence; client playback, repeated boots, shutdown and GPU
acceleration remain separate pending tests. No write/control command executed.


## New build independently confirmed and timed — 2026-11-09

Live /dev/sda1 filesystem UUID exactly matches the final factory image UUID.
Three more SHA256 checks (Jellyfin resource drop-in, wired profile and console
network module) exactly match factory staging; earlier console/guard hashes and
headless boot flags also matched. This confirms new root plus new boot profile.
An unprivileged hash attempt on encoding.xml was denied; not used as evidence.
Systemd reports4.118s kernel +14.178s userspace =18.297s to multi-user target,
excluding bootloader/menu time. Wait-online8.767s versus earlier120s timeout.
Jellyfin logs core startup complete at55.814s after kernel start (36.252s app
startup). Service activation is not the same as API readiness. No mutation made.


## Repeat benchmarks, temporary library and setup repair — 2026-11-09

Repeated the unchanged CPU runner on verified new headless build with Jellyfin
active:1080p decode119.29fps,4K31.77fps;software x264veryfast to1080p25.05/13.53fps.
All jobs complete, peak58C, no75Ccutoff. Separate full HTTP transfers93.13/93.33
Mb/s; lengths and SHA256 match originals. Detailed receipts build/performance/
20261109/. No GPU acceleration or client playback claimed.

User configured temporary library path /home/shield. It was0700 and Jellyfin
logged inaccessible/empty. Installed Debian acl2.3.2-2+b1 from authenticated
index/packageSHA099b5f8bfa3ffea30a10308a89a5467d3fa7d8d16b94df931f0299344c2a4291.
Added only named jellyfin:r-x ACL; basegroup/other permissions remain---. Copied
1080p.mp4/4K.mp4 to/home/shield, hashes match, sudo-u-jellyfin read testsPASS.
User explicitly approved retaining these temporary media files on USB root;
2.6GiB remains free. RAM originals removed after copy. No Samba root fallback.

Aborted user creation diagnosis:startup incomplete, one Users row and one
password-present flag (only counts/boolean selected, no credentials read).
Upstream StartupController refuses second password setup. Other browser did
not fix it. Completed existing wizard via normal POST/Startup/Complete204;
API nowreportsStartupWizardCompletedtrue. No account/password/library reset.
User advised normal sign-in with previously entered credentials. Private
evidence jellyfin-aborted-setup-diagnosis/account-state/setup-completion files.

Current active task: investigateGPU and improve upon upstream benchmarks.
Upstream glmark2/STK measuregraphics, publisheddocs say video not quantitatively
measured. CurrentGPUdisabled+kernelblacklisted; firmwaremissing15files, no render
node. GPU-test recovery flash is NOT authorized by previous headless approval.
Prepare/review isolatedtests first; no raw MMIO/powergate reads or clockwrites.


## Attended GPU preparation complete — 2026-11-09

User reports smooth Jellyfin playback of both supplied clips. Playback mode is
not yet captured; this does not establish GPU decoding. Both retained media
files were rechecked at /home/shield with original hashes and Jellyfin access.

Added gpu-video-filter.c: headless NV12 BT.709 conversion/nearest resize/full
RGBA readback, known-answer warmups, frame-time tails and separate stage/input
wall rates. No codec or zero-copy claim. Hardware mode rejects software/non-GM20B
renderers. Native and AArch64 builds pass with warnings as errors. Native
softpipe, ARM64 QEMU, short real-input ARM64 QEMU, and final packaged ARM64
software runs PASS. These are harness tests only, not GPU performance results.
Constant-color checks do not prove spatial resize or real-input pixel accuracy.

Added static-only stage-gpu-tools.py and prepare-gpu-session.py. Staging checks
all file hashes, allowed paths/modes and disabled a04 hardware state; refuses
destination symlinks, conflicting files and tampering. Writes manual Nouveau
guard first. No boot/initramfs/ldconfig/global library/service/clock changes.
New staging/filter failure-path tests PASS; full debian/test.sh:68 tests PASS.
GPU payload equivalence rechecked: only bootargs and GPU status differ; exact
same U-Boot/kernel/initramfs as working headless. GPU image SHA256
267ce781b1c8e182168e1a5ac1acb741b87a8d881d3ecef7ab8d713d29eb6547,
ramdisk CRC36b5644b. Existing working headless and stock9.2.4 rollback included.

Concrete kit: build/releases/shield-gpu-test-20261109T091500Z.
Top-level manifest10 artifacts checked; payload44 files28,474,197 bytes checked.
Windows verifier is supplied but not executed by Linux agent. The tools archive
is manifest-covered; individual extracted dependencies are installer-checked.

Authorized live static staging completed on actual Shield:44 files installed
under private /opt/shield-gpu-test and GM20B firmware paths. Manual guard:
/etc/modprobe.d/90-shield-gpu-manual.conf contains blacklist nouveau and
install nouveau /bin/false. GPU remains DT-disabled and kernel-blacklisted,
Nouveau unloaded. Installed hashes rechecked. Explicit software-only tiny shader
run on real ARM64 passes; not hardware acceleration. curl was absent during a
readiness check; repeated with Python urllib:HTTP200 Jellyfin12.4.0 setupcomplete.
Jellyfin/thermal guard active, zero failed units, sensors40.5..43C, root2.6GiBfree.
Private evidence:gpu-tools-staging-20261109.txt, gpu-tools-software-check-20261109.txt,
gpu-stage-jellyfin-readiness-20261109.json under live device-info. GPU driver was
NOT loaded and no recovery/USB write occurred. Existing boot approval does not
cover the new GPU recovery image. Specific attended recovery-only approval is
next. No USB rewrite needed. GPU_SESSION.md and GPU_BENCHMARKS.md describe scope,
rollback and upstream graphics/video benchmark differences. No clock writes,
raw powergate/MMIO probes, NVDEC/NVENC or Jellyfin acceleration claims.


## Actual attended GM20B result — 2026-11-09

User-approved native Windows recovery-only GPU image flash: Sending12432KB and
Writing bothOKAY,total1.027s. User booted existing USB; no USB rewrite. Live
command line matches GPU-test profile, GPU DT statusokay; Nouveau initially
unloaded, manual-load guard intact, thermal guardactive, Jellyfin runtime-masked
by design. USBroot/dev/sda1 ext4rw. Beforeload43C maximum. Host-side bounded
thermal JSONL and kernel journal capture started before manual activation.

sudo timeout25 /usr/sbin/modprobe --ignore-install nouveau returned0. Kernel
identified NVIDIA GM20B(12b000a1), IOMMU enabled, registered nouveau1.4.3 and
renderD128. No new GPU/IOMMU fault observed in captured session. First probe
mistakenly targeted absent renderD129:failedopen, no GPU work. Correct renderD128
was checked via sysfsdriver. Next failure was compiled-in GBM backend path still
pointing at hostprefix. Per-command GBM_BACKENDS_PATH=/opt/shield-gpu-test/lib/gbm
fixed it; LD_LIBRARY_PATH alone is insufficient. Updated source GPU_SESSION;
previous reviewed bundle kept immutable, use this documented path correction.
No global linker config or library replacement. No raw register/clock writes.

Actual Nouveau rendererNV12B:32clear/readback checksPASS; tiny shader8framesPASS.
120syntheticframes,three repeats each, all shaderknownanswersPASS:
1080p filterstage41.352/40.874/40.576fps,p95 26.182/26.580/26.213ms;
4K->1080p26.674/25.660/25.475fps,p9540.615/40.451/40.444ms.
ScopeCPUupload+BT709nearestshader+fullRGBAreadback, no compressedcodec/encode.
Peaksynthetic47.5C. Knownanswersconstantcolor, not spatialresize accuracy.

Real user samples: CPUFFmpeg(hwaccelnone,threads4,filter_threads1) producesNV12
through bounded pipe into GPU shader,120frames each. Bothprocesses exit0,
noFFmpegstderr, NV12Brenderer andwarmupanswersPASS. Overallpipeline11.353s1080p
(~10.57fps),9.320s4K(~12.88fps);includesprocess/context/IOstartup. Internalstage
39.919/19.772fps; wall includingstdin12.101/13.462fps. Peak49.5C. These are short
functional runs with differentcold/warmIO and no outputcodec, NOT a demonstrated
speedup. Fullreadback/CPUupload and producer conversion impose substantialcost;
no zero-copy, realframe CPUreference, NVDEC/NVENC, JellyfinGPU or soakproof.

Journal warning user-1000.journal corrupted,rotating captured beforedriverload.
Current8MiB userjournal read-only journalctl--verify PASS. Exactprior rotated
file not located/verified by initial filename query, no cause/resolutionclaim.
User had previouslyreported finalshutdownlines KVMexiting/rebootPowerdown,
thenenteredFastboot; hardwarepoweroffstillstalls. No broadfilesystemhealthproof.

Private raw receipts under device-info/live-shield-20261108/:gpu-boot-before-load,
gpu-manual-load,gpu-render-private-backend,gpu-filter-tiny,gpu-filter-hd-4k,
gpu-real-input,gpu-post-test-health and attendedkernel/thermal files(20261109).
No unload/reboot/extra flashperformed. GPU remainsmanuallyloaded on testboot;
Jellyfin remainsruntime-masked. Returning to headlessfallback removesbootmask
and disablesGPU after attended recovery transition; no productionGPUautoload.


## Equal-work benchmark and decoder preparation — 2026-11-09

User requested an equal-work benchmark plus background hardware-decoder work.
Added performance/filter_comparison.py: same repeated real-sample NV12 frame
through common RAM feeder, CPUFFmpeg1/4 filter threads versus GLES NV12->RGBA
nearest filter/fullreadback; warmups, alternateorder,3repeats,120frames,30s/75C
cutoffs, CPUtime and sampledRSS. Framesdecodedonceoutside timing; no codecencode.
Initial full-frame comparison caught2x sampling error in originalshader:
normalized coordinates at integer texture boundaries selected differingrows.
Fixed by explicit gl_FragCoord/source/output integerpixel centers and chroma
coordinates. Added exclusive firstRGBA dump and independent mathpixel oracle.
Native spatial luma/chroma regression testPASS, full73testsPASS plus revised
focused4testsPASS. Cnative/ARM builds use-Wall-Wextra-Werror. Oldkitimmutable;
new probes staged separatelyunder/home/shield/gpu-tools-20261109, not systemMesa.

Final3run pipeline medians:1080pCPU1filter92.979/CPU4filter90.634/GPU18.935fps;
4K->1080pCPU1filter14.837/CPU4filter27.880/GPU10.135fps. GPU actualNV12B. CPU1/4
are filterthread settings, notwholeCPUcorecaps. StrictCPU/GPU3value checkpasses
1080pmax1 but4Kmax6/69of8294400channelsfails; independently GPU/mathoraclemax1
passes2value bound andCPU/mathmax6passes6valuebound. CPUcoeff/roundingdifferences
reported, no bitexactclaim. Rejectdifferentgeometry/errors, retainearlierfailed
results. Peak57.5C, noabort/OOM/reset/newGPUfaultobserved. Rawtmpframescleaned,
root2.6GiBfree,tmpempty,thermalguardactive,zero failedunits. Jellyfin intentionally
masked byexistingtestboot. Noadditionalflash/reboot/clockwrite.

Stagediagnostics120syntheticframes:1080p upload4.182ms/drawfinish4.869ms/readback
11.060ms;4K14.174/10.272/11.350ms. Serializedwallintervals, notindependentGPUtimer.
GPU simple_ondemand reaches998400000Hz underload (idle76800000), nofixedlowclock
explanation. Transfers/serialization arethe currentpath's problem, notproofGPU
or dedicatedvideoenginescannothelp. CPUwinsthisRAMupload/readbackbenchmark.

Newdecoderlead:cyndis/vaapi-tegra-driver@49a56d392a21ef3ff9ed848b6b98293572d14eba,
T210MPEG2/veryexperimentalH264 mainlineHost1xbackend. Clonedread-onlyhostsource.
Prepared trackedheadlesspatch:missingarrayheader, explicitduplicatedlibvaDRMfd,
rejectnontegra/invaliddisplay, removeX11/DRI2presentationdependency, currentVAABI.
ARM64 sharedlibrarybuildwith-zdefsPASS, QEMUdlopeninvalid-displaytestsPASS,
selectedHost1xIOCTLnumbers/submissionstructsizesMATCHcheckedkernelheaders.
Unpatchedbuildinitiallyfailedmissing<array>;patchedbuildfixed. Initialdirectraw
kernelUAPIcompilefailed__userannotation;userspace-no-opdefinitionfixedcomparison.
No hardwareengineopened/decoderplugininstalled on Shield. Buildreceipt under
build/decoder-research/vaapi-headless, sourcebuilder build-tegra-vaapi.sh.

Officialpinnedlinux-firmware commitbdeb9f0f93f18d10b281217e66e81838527ce55a
providesT210NVDEC128000bytes,SHA2567b5ac5ad66dad47e77f2a056991e422dd2630fa17e0a57a5874af492efa0f909.
VIC/NVJPG/NVENCblobshoststagedonly, noencodingdriverclaim. SHA256andGitblobIDs
matchedpinnedofficialtree, licenseLICENSES/LICENCE.nvidiasaved. RootLICENCE.nvidia
andLICENSE.nvidiaURLguesses404;correctLICENSESpathresolved. No signedDebianclaim
for these blobs; notinstalledlive. Hostcreated8frame128x72MPEG2fixture+CPUNV12
framemd5reference underARM64QEMU; hardwaredecodingpending.

Criticalnewupstreamfixes:NVDEC requiresNVJPGpowerdomain. BothPMCtwo-passdomain
registration/removal andDTparentdependency areabsent inourcurrent7.3.3. Both
upstreampatchespreparedseparatelyunderdebian/patches/decoder-kernel, applyfuzz0;
patchedPMCexactexistingflagsobjectcompilePASS; a04DTBphandlematchPASS. Current
CONFIG_DRM_TEGRA_STAGINGdisabled, requiredHost1xIOCTLsgated, tegra_drmkernelblocked.
Do nottry decoder oncurrentboot orapplyDTdependencywithoutPMCfix. NoMMIO/power
writes. build-decoder-kernel.sh running isolatedcopy withbothfixes,Host1xy,
-shield-decoder distinctrelease. Fullbuildstillrunning atthisrecord; logfile
build/decoder-research/kernel-candidate-build.log, execsession63096. BUILD.json
onlyexists oncompletesuccess; no bootkit/moduleaddon yet. Preserveworkingbuilds.
Specificnewdecoderrecoveryflash notauthorized; priorapprovalwasoriginalGPUtest.
See debian/DECODER_BRINGUP.md and revisedGPU_BENCHMARKS.md for human-readable
procedure, primarysources, measuredlimits and nextacceptancegates.


## Decoder kernel and VM completion — 2026-11-09

Isolated full kernel/modules build completed successfully:7.3.3-shield-decoder.
Image.gz SHA256c2e3b152318217fbcaecb3a25dadc850f479b88c854605c2f24c1122ff69ae46;
tegra-drm.ko SHA256d429646fde4a8d0a22d3390660bc8e4c66ef32b706ea22ab0e1f6a4e1e985e35.
BUILD.json present. Configdelta exactlyLOCALVERSION(-shield-decoder) and
DRM_TEGRA_STAGING(n->y). Matchingtegra/Nouveaumodulevermagic, USB-root/systemd
configchecksPASS. Originalsource/build artifacts preserved; sourcefixesonlyin
isolatedcopy. No livekernel/module/firmwareinstall ornewrecoveryflash.

Fresh ARM64QEMUvirt VMbooted newkernel withQCOW2overlaybackedbyfactoryUSBimage.
FirstSSHchecksconfirmeduname,ext4root,zero failedunits,Jellyfinactive. Initial
hostHTTPpoll~60..100s timedoutduringfreshDB/appmigrations; laterguest-localHTTP200
waspreserved.240souterVMwrapperexpired beforemanualreadiness/poweroffcompletion,
sofirstVMexit124,notclean-shutdownproof. Repeatedwithautomatedboundedready+poweroff
harness(verify-run.py inprivatebuildVMfolder): HTTP200 actualversion12.4.0,
readiness174.778s, uname7.3.3-shield-decoder, zero failedunits, cleanpoweroffQEMUexit0.
Serialconfirmsfilesystemsdetached/sync/Powerdown. BothVMsstopped. NoShieldNVDEC
emulationorhardwaredecodeproof; noapplicationreadinessclaimbasedonlyonactive.

Additional hostintegration: test-only DRMshim + /dev/null FD exercises8rounds
VAinitialization/profilequeries/termination andcallerFDownership; PASSunderARM64
QEMU, noenginesubmissions. Builderreproducesinvaliddisplay,limitedUAPI andmockAPI
checks. Shimnotdeployedlive. Generatedfixture8MPEG2frames plusNV12CPUframemd5
reference retainedhostonly. Fullsuite74PASS; targetedspatialtestnowvariesboth
luma/chroma. Latesttestedprobespromotedtocanonicalbuild/gpu-probes pathsafter
preservingoldpre-comparisonfolders; immutableoriginalGPUreleaseunchanged.
Normaltest.shwithcanonicalprobes isbeingcheckedagain, no specialpathsrequired.

Consolidated AGENT/STATUS.md andNEXT.md intoactualcurrentstate, retaininghistory
inthisledger/TESTS; savedpreconsolidationcopies underignoreddecoder-research.
UpdatedrootAGENTS hardwareproofwording andREADME links. Benchmarkanddecoder
procedurelimitations recordedinGPU_BENCHMARKS.md andDECODER_BRINGUP.md. Future
hardwaregate is a separatelyreviewed decoderboot/matchingmodule/firmwarekit,
then explicitapprovalfornewrecoveryimage; currentGPUtestapprovaldoesnotcoverit.
LiveShieldremainsoriginalGPUtestboot,Nouveauloaded,Jellyfinintentionallymasked.

Final canonical-path verification: debian/test.sh PASS,74tests in18.347s.
Both decoder VM runs stopped; automated repeat HTTP200/zero failedunits/clean
poweroff exit0 confirmed. No live decoder activation or new recovery flash.


## Retained previous shutdown logs — 2026-11-09

User requested live read-only exploration because USB was unchanged. Also asked
whether Android could eventually be replaced on eMMC; answered possible in
principle, untested/separate migration requiring backup/recovery/new overwrite
approval. No internal-install approval inferred, no device modification performed.

Journals retain previous normalboot andcurrentGPUboot, usage32.9MiB/128MiB cap,
noagevacuum. Previousreadabletail10:22:41 monotonic5331.615769normalstorageguard
completion; no readable shutdownrequest/stopping/unmount/sync/KVM/Powerdown sequence.
Nextboot10:23:07 explicitlyEXT4-fs(sda1):recoverycomplete plus damagedsystemjournal
rotation; userjournalrotatedlater. Kernel ext4 sourceconditionalonorphans/needs
recovery, so cannotclaimcleanfinalfilesystemstate. No specificUSBIO-errorcause
established. Earlyprevious-kernel.log~38KiB endsatboot, notshutdown;pstoreand
systemdpstorearchivesempty. Ramoopsregistered2MiBRAM,butcoldpowercannotpreserveRAM.

Preservedall5journalsandbootsnapshotsprivatelyas shutdown-journals-20261109.tar
under device-info/live-shield-20261108 withSHA256andtwoidenticalsource-readreceipts.
Hoststablecopiesverify:current system/userPASS,earliestarchivedsystemPASS,later
archivedsystemFAILinvalidobject999424,archiveduserFAIL579136. Initialrestricted
hostverifyfailedscratchfile creation(EROFSoffset0allfiles), repeatedwithhosttemp
accessandgotrealresults. Initialonlinecurrentjournalverifyfailedwhilelivewrites;
stablecopyPASS, notproofofongoingcorruption. Nojournalrepair/deletion/vacuum.

Powerdownsourcekernel/reboot.c occursbeforemachine_power_off,afterkernelshutdown/
syscore. Rebootsyscalldoesnotsyncfilesystems itself. EarlieruserassurancePowerdown
aloneprovedsafephysicalremovalwastoostrong; explicitlycorrected. No retainedlast
filesystemsync/unmountproof. Existingobservedpoweroffhangstillunresolved.

Read-onlyliveDT:MAX77620pmic3c lacks system-power-controller; built-inMAX77620
handlerregistrationconditionalonthatflag. PSCIoverSMC configured;bootreports1.1.
Candidateforboard/firmware/handlerreview, notconfirmedcauseorsafefix. NoPMIC/I2C/
MMIO/powercontrolwrite, no reboot/shutdown/newflash. See newlywritten
SHUTDOWN_LOG_REVIEW.md forreadablefindingsandprivateevidencepaths.


## Prepared image and persistent boot request — 2026-11-13 (validation in progress)

User chose to continue building a fresh image and deploy it personally rather
than diagnose the existing USB further. Read-only Windows capture identifies
Disk3 (31,037,849,600 bytes, 512-byte sectors). Primary GPT header CRC is valid,
entry array is at LBA2, CRC2311364152 and SHA256
1b1d26dd29bf21f920db37f2145994832de70efc9d0e427bd68a0e4c29ee671a match.
Single darcy-root entry spans LBA2048..8390655 (4GiB). Physical-last-LBA backup
header is zero. Earlier pointer fault is not reproduced; no repair/write issued.

Poweroff kernel build finished, modules staged and recovery wrapper built.
check-poweroff-payload.py PASS: exact built kernel, same U-Boot/early firmware,
only PMIC system-power-controller DT opt-in. Payload SHA256
d52e73bcb3348804ab0a7ce0283ee0bc6312fa7cc4d0e553dad2b832bc7f08ba.
No physical PMIC/driver experiment or flash performed.

build/prepared-20261113 contains a fresh factory-based rootfs.tar/rootfs.img
and usb-disk-prepared.img. It stages current runtime policy, bounded shutdown
evidence, guarded decoder libraries/firmware and matching headless/decoder/
poweroff modules. Existing releases are preserved. Base archive hash and both
new module builds verified. ext4 e2fsck-fn PASS; whole partition SHA256 matches
filesystem and canonical GPT validation PASS. Disk SHA256
1cee892597933d21c3783efc8cd9482c957d6093f9a813f98cba849952f3893d.
Ownership initially failed EINVAL in this sandbox; explicit
FAKEROOTDONTTRYCHOWN=1 fixed offline extraction/image population. First stage
preserved as prepared-20261113-failed-ownership. Server restart interrupted the
second build after rootfs.tar; resumed image generation without rebuilding it.

Full debian/test.sh: 76tests, 8socket errors and 1PRoot failure under current
sandbox after ownership workaround. No clean full-suite PASS claimed.
Explicit available subset:67tests, OK(skipped1). Restricted and available logs
under build/shutdown-research; blocked tests are named in the subset log.
New verify-prepared-vm.py uses disposable QEMU snapshots, serial login and
inside-guest HTTP to avoid host sockets. First VM startup failed because QEMU
used read-only /var/tmp; fixed TMPDIR to local evidence directory. Headless
retry, decoder and poweroff validations currently running; do not claim PASS
until VM-CHECK.json says PASS with HTTP200 and QEMUexit0. First headless attempt
uses initial base64 command, subsequent profiles use serial heredoc.
prepare-server-release.py packages only after all three VM gates and payload
checks pass. No final release created yet at this entry.

User asks to avoid repeated `fastboot flash recovery ...boot-gpu-test.img`.
Explained recovery persists; choose Boot recovery kernel to reuse same image.
Stock Android may rewrite it; switching embedded kernels requires reflashing.
Inspected actual U-Boot: USB, ext4 and partition commands disabled; it boots
embedded FIT. No USB kernel loader or automatic cold-start change implemented.
Asked optional clarification (switch kernels, automatic Linux startup, or both),
no answer received yet. Normal Android boot slot remains untouched. Do not
interpret build/deploy intent as authorization for agent device writes.


## Prepared image VM gates complete — 2026-11-13

PASS exact build/prepared-20261113/usb-disk-prepared.img in disposable QEMU
snapshots with all three kernels: candidate, decoder and poweroff. Guest checks
confirm fresh machine/SSH identity, matching module trees present, video drivers
inert, active SSH/shutdown evidence, zero failed units, Jellyfin12.4.0HTTP200 and
web-consoleHTTP200. Guest startup headroom~2.66GiB available. Jellyfin readiness
from serial guest checks:170.48s candidate,154.51s decoder,154.00s poweroff; these
are emulation results, not hardware timings. All final runs exitQEMU0; serial
explicitly records ext4read-only, all filesystems unmounted, final sync and
Powerdown. VM uses virt DT and masks hardware thermal/capture/network-wait units;
it does not test Shield DT/cboot/NVDEC/PMIC or actual decoder boot mask.

Harness failures recorded: first result parser attempted partial JSON; fixed
line buffering. Full-line parser then missed ANSI/CR prefix after shell heredoc.
Final VM runs had complete passing guest results and clean exit0, but parser
marked FAIL(statechecks). Fixed serial_result() and used --recheck on those
existing completed logs with original exit0 receipts and final-unmount/Powerdown
requirements; PASS, serial_record_rechecked:true. No extra boot was invented or
hardware result inferred. Original failed attempts/logs remain preserved.
Parser checks against all three real logs, partial chunks and ANSI prefix PASS.

Offline rootfs archive inspection PASS: no machine ID/login/host SSH keys/live
Jellyfin DB; sudo root4755, shadow root:42mode640, user home1000:1000mode700.
All1154decoder files exact manifest hashes/modes and root ownership. Rootfs
builder now explicitly sets FAKEROOTDONTTRYCHOWN=1 for sandbox-compatible offline
ownership emulation. Its ownership regression passes without caller env tweaks.
67 available local tests OK(skipped1:hostsshd unavailable in subset PATH);
full76-test run still restricted by8socket tests and1PRoot test. Not full-suite
PASS. Poweroff callback mock test and optimized decoder/poweroff payload checks
PASS. New hardware acceleration and physical shutdown remain unverified.

User clarified goal is switching test kernels without reflashing, accepts current
limitation. Current release retains embedded FIT boot; no USB kernel loader,
normal boot-slot modification or automated cold-start change. Recovery persists
for repeated boots of the same kernel; Android can restore stock recovery.
Separate boot images are necessary for changing kernels in this release.
Release packaging underway at shield-prepared-20261113T134822Z; final ZIP/hash
receipt follows on completion. No new disk/device write or hardware engine test.


## Release packaging complete — 2026-11-13

PASS: build/releases/shield-prepared-20261113T134822Z and matching .zip ready.
ZIP bytes:476076670; SHA256:0ee9a644831670afaf9a7ad67aaebc5210c1de7695e59b17e1a2f929c3a68381.
ZIP CRC test passed in packager. All top-level artifacts have size/SHA256 in
manifest.json and SHA256SUMS; Windows Verify-Session.ps1 included. OFFLINE-CHECK,
VM-CHECKS, payload checks and both restricted/available test logs included.
RELEASE.txt under build/prepared-20261113 points to the completed release.
Normal entry is boot-working-headless.img with usb-disk-prepared.img; decoder
and poweroff boot images are separate attended experiments. Initial access
shield/shield; old USB accounts/settings/media not cloned. No physical write
performed. User will deploy; no additional permission prompt needed for local
build/package completion. Kernel switching without reflashing is deferred per
user clarification; existing embedded FIT loader remains unchanged.


## Restart handoff and SSH/log-policy request — 2026-11-13

User supplied successful Windows ZIP/hash and all-artifact verification for
shield-prepared-20261113T134822Z, then invited SSH login and requested remaining
diagnostics and long-term log space protection. Current SSH attempt to last-known
<shield-ip> failed before connection: socket:Operation not permitted. No live
state was inspected/changed; installed new-image status remains toverify.
Reviewed existing journald/Jellyfin/logrotate/Samba/boot/shutdown logging policy;
no new implementation yet. Logrotate cadence, login accounting, unlisted writers
and actual live application of existing bounds remain tocheck. Preserved exact
state, commands, checks and scope in AGENT/RESTART-20261113.md. User will restart
with networking; continue baseline SSH diagnostics and log-retention work then.


## Root-space audit follow-up — 2026-11-13

LIVE PENDING: SSH endpoint responds at the last address, but ED25519 host key
changed following reimage. Strict checking rejected the old trust entry. Asked
user to verify fingerprint through the web terminal; no login or live change
performed. Do not equate network response with verified Shield identity.
LOCAL PASS: resource policy now stages an hourly logrotate timer (up to five
minutes jitter), and adds maxsize 1M/rotate 2 to existing Debian wtmp/btmp
stanzas without duplicates. Four resource behavioral tests pass, including
idempotent accounting edits and real logrotate archive retention. Calendar
parsing of hourly PASS. Existing release/image remains unchanged; source fixes
are for the next build. Rotation size triggers are not hard quotas. Journal,
Jellyfin temporary storage and root-space guards still need live verification.
Full test suite launched; final result follows separately.

Validation update: full77-test suite PASS with FAKEROOTDONTTRYCHOWN=1
(`FAKEROOTDONTTRYCHOWN=1 bash debian/test.sh`); log at
/tmp/shield-resource-tests-final-20261113.log. Initial run had one fakeroot
ownership fixture error; repeat with the existing sandbox ownership workaround
passed all77. Live audit remains pending host fingerprint confirmation.


## Verified live storage audit and bounded benchmarks — 2026-11-13
PASS SSH identity confirmed via user web terminal fingerprint; separate trusted
host file and user-installed audit key, never part of factory image. Live
candidate kernel and prepared-build marker confirmed. Root2.7GiB free/27%used,
inodes10%,journals16.9MiB,zero failedunits. Jellyfin,tmpfs32MiB logs/256MiB
transcodes,storageguard and thermalguard active. No deleted-open disk log found;
.NET deleted memfd is not a leaked root file. Source fixes only, no live edits:
hourly logrotate, in-place package/main accounting and alternatives triggers,
wtmp.db8MiB/two archives, final journald no-syslog-forward override. Corrected
initial assumption accounting stanzas were only in main logrotate.conf.
Read-only bounded benchmarks: HTTP five samples each, dashboard median2.69ms,
Jellyfin5.05ms,all200; CPU SHA256 858MB/s for3seconds;32MBdirectread67.1MB/s,
buffered206MB/s (cache influenced). Hottest sensor43.5->46C; memoryavailable
~2285MiB,no failedunits. No sustainedstress/GPUloads/reboot/diskwrites. Initial
HTTP curl unavailable; used Pythonstdlib successfully. Initial read target
missing, reran on libicudata existing regularfile. Private evidence under
 device-info/live-shield-20261108/*audit*20261113.log and *benchmarks*20261113.log.
Jellyfin metadata/database and arbitrary admin writes still can grow; guard is
not a quota. Old release unchanged. Hardware thermtrip DT warning remains;
software thermalguard active does not prove emergency hardware cutoff.

PASS final source validation: FAKEROOTDONTTRYCHOWN=1 bash debian/test.sh; all78tests passed. Log /tmp/shield-resource-audit-final.log.


## Shutdown readiness verification — 2026-11-13
PASS live enabled/active capture unit, correct reverse shutdown ordering,
20s timeout and systemd-analyze verify. Manually ran capture only, no shutdown:
latest.log25694bytes/root:root0600, no temporary residue. Both installed scripts
and poweroff modules.dep exact host hashes. pstore empty; no previous persisted
shutdown capture before this diagnostic run. PASS all prepared-release SHA256SUMS,
rerun poweroff structure checker and mocked actual callback test. Prior VM
poweroff PASS is userspace/generic virt only. Current kernel remains candidate;
no live PMIC changes, shutdown/reboot or flash. Prepared reviewed Windows flash,
rollback and attended gates in debian/SHUTDOWN_TEST.md. Windows copy must still
be verified locally by user before device write; no new flash approval inferred.
Private evidence shutdown-readiness-20261113.log/shutdown-capture-check-20261113.log.


## Experimental poweroff kernel booted on Shield — 2026-11-13
LIVE PASS: SSH uname7.3.3-shield-poweroff; kernel reports experimental Darcy
PMIC poweroff handler registered; DT system-power-controller exists. Capture
and thermalguard active,zero failedunits,2.7GiBfree,CPU46.5C. Prior capture
preserved privately before next shutdown overwrite. EXT4 recovery complete
reported on this boot: preceding baseline shutdown not proven clean. New PMIC
handler has registered but has NOT executed a tested poweroff. Await attended
user shutdown and physical observations; no agent shutdown command issued.
Evidence device-info/live-shield-20261108/poweroff-kernel-live-check-20261113.log.


## First attended physical poweroff success — 2026-11-13
HARDWARE PASS (single user-observed test): after verified boot of
7.3.3-shield-poweroff and PMIC handler registration, user reports device did
turn off. No power cable pull reported for this test. User-supplied visible
console: shutdown/umount/final/poweroff targets reached; systemd-shutdown syncs
filesystems at140.734s, sendsSIGTERM154.745s,SIGKILL156.095s,unmounts156.125s,
starts root read-only remount156.153s. These are kernel uptime timestamps, not
elapsed shutdown duration. Last visible line is remount-in-progress: final
remount success,late marker and PMIC callback messages not captured. Journald
streamFD connection-refused/disconnected messages occur during manager teardown;
not by themselves disk corruption evidence. Around14s between sync andSIGTERM
is visible; precise cause unproven. Physical success is user observation, not
proof all unmounts succeeded. Next boot inspect prior journal, latest shutdown
capture,EXT4 recovery/errors and filesystem state; repeat attended test before
calling shutdown reliable. Do not automatically reboot or issue power commands.
Keep candidate fallback and experimental isolation; decoder branch lacks this
PMIC fix. Existing release manifest hardware_tested:false is immutable build-time
metadata; this handoff adds later single-test evidence,not a rebuilt release.

PASS default shutdown update validation: all78tests (FAKEROOTDONTTRYCHOWN=1 bash debian/test.sh); package script py_compile PASS; actual default resolved kernel/rootfs kernel same shutdown candidate build and modules-poweroff cache. Log /tmp/shield-poweroff-default-tests.log.


## CRITICAL storage anomaly after poweroff test — 2026-11-13
Current SSH kernel7.3.3-shield-poweroff,PMICregistered,zero failedunits,
2.7GiBfree,CPU40C. However currentboot EXT4 recovery complete and journald
reports system and user journal corruption/rotation. latest shutdown capture
is8MiB mode640 binaryjournalmagicLPKSHHRH,not expected bounded600text.
READ-ONLY stat: /var/lib/shield-shutdown/latest.log and current
/var/log/journal/<machine>/user-1000.journal BOTH inode131136,links1.
Distinct paths same inode with links1 is filesystem metadata inconsistency
candidate,not ordinary intentional hardlink. No live repair/delete/capture
rerun performed. Cause unproven: unsafe finalpowercut/flush,USBmedia or filesystem
corruption,otherkernel/storagefault remain possibilities. Successful physical
poweroff does NOT establish clean filesystem shutdown. Preserve USB backup and
perform offline e2fsck on an unmounted backed-up filesystem,not live root.
Do not infer oldGPTproblem: currentkernel detects sda1 and mountsroot.
Previous journal lacks final shutdown proof. Clockjumps overlap journal realtime;
usebootids/monotonicorder. Private fullreview includes accidentalbinarycapture;
separate summaryomitsbinary. Files poweroff-nextboot-review-20261113.log,
poweroff-nextboot-summary-20261113.log,shutdown-file-anomaly-20261113.log.
Next default reliability/promotion remains provisional pendingstorageinvestigation.


## Filesystem remediation containment — 2026-11-13
LIVE repeated stat confirms anomalous inodealias; ext4 errorcounter0 does not
clear it. Stopped Jellyfin and apt-daily/upgrade timers (sessiononly). Installed
RAM-only /run systemd capture override ExecStop=/bin/true,daemonreload verified;
prevents replacing suspect file during subsequent shutdown. No journald deletion,
filesystem repair,remount,reboot,shutdown or physicaldisk write. Configuration,
Jellyfinstate and journals streamed to private fs-remediation-backup-20261113.tar.gz,
842entries archive-readable,SHA256
3f0359e8b5d5387786578b5ef2d86ff6ee0d2f09728185887138acfe8b5d3f04.
This is file-level backup of suspect online storage,not block-level recoveryproof.
LOCAL implemented capture failclosed ifexistingcapture wrongmode,symlink,
linkcount or >2MiB; cap pipeline drainsproducer to avoidSIGPIPE/pipefail. New
regression preserves suspicious files. Full79tests PASS with sandboxfakeroot
workaround. Existing deployed script unchanged; RAMoverridecontains currentrisk.
Prepared debian/FILESYSTEM_RECOVERY.md for fresh Windowsread-only partitionbackup,
regular-file hostcopy e2fsck and offlinevalidation. Need user move USB to PC after
attendedshutdown; currentoldbackup predatesnewimage,not usable substitute.
No clean-shutdown reliability claim until offlinecheck and repeatcycles pass.


## USB backup UNC flush failure — 2026-11-13
User read-only Windows backup to WSLUNC failed Flush(true):operationcanceled.
File20261113T160922808-rootfs.img reached4GiB but NO completedreceipt: preserve
as unverified copy. HostSHA saved, e2fsck-fn READONLY shows inode131136 refcount1
should2 plusbitmap/freecount inconsistencies. No repair performed; journal may
be unreplayed,needverifiedcopy before interpretingallerrors. FreshinspectionGPT
validLBA2,entriesmatch,ext4magic. ChangedBackup-UsbRoot.ps1 to rejectUNCoutput
beforedevicereads and require nativeWindowsdestination; verifiesdestination
readbackSHA equalsstreamedsourceSHA before successfulreceipt. Need user rerun
using Downloads/shield-usb-backup. No physicalwrites. This is tool destination
failure,not proofUSBreadfailed. Evidence build/usb-remediation-20261113/.


## Verified backup analysis and remediated image build — 2026-11-13
Windowsnative readbackverified backup20261113T161206021-rootfs.img SHA256
569c2ec76bf8af2c0296340feaa1ec5ac05c8ff7380059fae8ff4f0ed733cdc8.
IndependentLinuxhash and workingcopyhashmatch. OriginalWindowsbackupuntouched.
Workingcopy e2fsck-f-p exit1: journalreplayed,one remaining inode131136refcount
1should2 corrected. Subsequentfull e2fsck-fn exit0. Mostinitialbitmapissues
resolvedwithjournalreplay. Aliascontentsstilljournal: structuralrepairdoesnot
restoreintendedcaptureoridentifyrootcause. Buildnewfactoryratherthancloneit.
Identifiedsourcegap: bootroot rw makes systemd-fsck-root.service condition
ConditionPathIsReadWrite=!/ false. NewpoweroffDT overrides ONLYrw->ro,PMICfix
unchanged. Check-poweroff permits exactlyPMICproperty+thatbootargschange.
NewpayloadSHA80d2bcefd9d6dd4d444dafaf25a3fcc4d5a34dd443fbbda95d47c039aec256ac;
newDTbootpolicyhardwareunverified,despitesamekernelpriorpoweroffpass.
Fresh build/remediated-20261113 rootfs+wholeUSB built; ext4fn,GPT,fullpartitionhash
PASS. check-prepared-image.py offlinegatePASS: identitiesabsent,liveDBabsent,
1154decoderfileshash/rootownership,loggingpolicy,fsckservice/fstab. VMharness
nowusesroandrequiresfsckconditionexecuted/success. ThreeVMtestsongoing.
Capture/logrotate/accounting/no-syslog fixesincluded; originalreleasesunchanged.
Packagerusescurrentbuildtestlog ratherthanoldtestreceipts. NoUSBwriteperformed.


## Remediated image validation complete — 2026-11-13
PASS all80tests; log build/remediated-20261113/local-tests.log. PASS exact new
wholeUSBimage QEMU snapshots headless/decoder/poweroff,rootrocommandline,
root-fsck condition true/resultsuccess,JellyfinHTTP200 v12.4.0,webHTTP200,
zero failedunits,~2.66GiBavailable,driverguardsinert,freshidentities. Readiness
149.85/152.48/155.59seconds underemulation. AllQEMUexit0;serialeachconfirms
allfilesystems unmounted and Powerdown. No Tegra/PMIC/USBhardware emulation.
NewserverbootDTro policystillrequireshardwareverification. HardwarePMICpass
belongspriorrwbootpayload; unchangedkernelcode alone not fullnewimageproof.
Packagingnewrelease shield-prepared-20261113T152216Z underway; includes
boot-server.img(newroPMICpayload),boot-working-headless.img(originalrwfallback),
separatedecoderimage,cleanUSBimage,offline/VM/testreceipts and recoveryguidance.
Originalbackupandoldreleasespreserved. NoUSBwrite/flash. Deploymentneedsboth
newUSBfilesystemandnewserverrecoverypayload to enable rootcheck; USBalonecan't
changeembeddedkernelDTcmdline. FSrepairworkingcopy remainsprivate evidence,
not deployed image. Storage-lossrootcause remainsunresolved.


## Remediated deployment release ready — 2026-11-13
PASS build/releases/shield-prepared-20261113T152216Z and matchingZIP completed;
ZIPCRCtest passed,allSHA256SUMS recheckedPASS. ZIP SHA256
 d010c30ebd20e84c603f6a69c09f4db3bc61f39285a441c7a3ad98381d1f1273.
WholeUSBimageSHA c20fa62422dd221aee05e23749331ad92c705eadad22da22658777c46afe165c.
boot-server.imgSHA80d2bcefd9d6dd4d444dafaf25a3fcc4d5a34dd443fbbda95d47c039aec256ac.
Releaseprivate(stockfirmwareincluded),freshfactoryidentities,olduserconfiguration
notbaked. No physicaldisk/devicewritesperformed. Reviewnextboot root-fsckran,
cleanfilesystem/journalstate and attendshutdowncycles. Newrootrobootunverified
onShield untildeployment; originalfallback retained.

PASS refactor validation: all81tests plus optimized headless/GPU/decoder/poweroff payload checks via FAKEROOTDONTTRYCHOWN=1 bash debian/verify.sh --payloads. Additional real-image optimized offline checker PASS with explicit frozen decoder manifest; package scripts py_compile and changed shell syntax PASS. Log /tmp/shield-refactor-final.log. Existing VM results remain for unchanged deployed artifacts; no new hardware behavior claimed.


## Remediated first hardware boot verified — 2026-11-13
Userconfirmedfreshhostfingerprint viawebterminal;separatetrustfile stored.
LIVE PASS kernel7.3.3-shield-poweroff,cmdlinerootro,newpreparedmarker;fsckroot
ConditionResultyes,Resultsuccess,ExecMainStatus0 and darcy-rootclean. Kernel
logs initialrootro thenremount rw; noEXT4recoverycomplete or journalcorruption
messages thisboot. PMICregistered. root2.7GiBfree,journals16.9MiB,CPU41.5C.
Jellyfin/dashboardHTTP200,thermal/shutdown/storageguardactive.
Initialshield-capture-bootfailed15stimeout;filesalreadyexisted. Directtracedretry
PASS9seconds including sync-f. Originalhanglocationunproven;wholefs USBsync
latencycredible. IncreasedlocalunitTimeoutStartSec60s andRAM-only/runoverride
same,daemonreload+servicestartPASS,zero failedunits. SnapshotregressionPASS.
Existingreleaseunchanged;RAMoverridegoneonreboot (mayneedrepeatuntilnextimage).
StillGPTbackup-locationwarning fromwriting4GiBdiskimageonto32GBstick;rootpartition
recognized andfsckclean,notpriormissingpartitionissue. NoGPTwritesperformed.
Needattendedshutdown,nextbootfsck/journal/capturevalidation andmultiplecycles.
Noagentpoweroff/reboot. Evidence remediated-firstboot-20261113.log,
remediated-capture-retry-20261113.log,remediated-capture-service-check-20261113.log.


## Decoder work resumed; shutdown-cycle tests paused — 2026-11-13
User explicitly paused shutdown tests,requestedGPUdecode/processingtesting and
approvedpromisingtests. LIVE readonlypreflight serverkernel7.3.3-shield-poweroff
DRM_TEGRA_STAGINGdisabled,VIDEO_TEGRA_VDEdisabled,noV4L2decode/rendernode,
card0simpleframebuffer,noNouveau/tegra_drmloaded. FFmpegcompiledVAAPI/Vulkan
not hardwareproof. Do not forceGPUdriversinthisincompatibleboot.
LIVE PASS CPUeightframeMPEG2fixturematchesallNV12framemd5referencehashes;
0.162s includesstartup,notthroughput. NativeARM64privateDSOloader rejection
PASS nohardwareopened. Selecteddriver/kernelIOCTL/layoutnativeABIcomparePASS,
nohardwareopened. Binariesstagedunder/tmp only;nomockdeployed. Postchecks
CPU44C,zero failedunits,2.7GiBfree. No stress,driverload,reboot,flash.
Implementeddecoder-smoke.py with CPU/explicitVAAPI hardwareframes+hwdownload,
8framehash/sizecomparison,20stimeout,75Cgate,reviewedkernel+rendernoderequired;
noautomaticdevice/driver/servicechanges orsoftwarefallback. Testparserregression.
ChangeddecoderDTrootrw->ro andpayloadcheckerrequiresro,rebuiltwrapper,hostgatePASS.
DecoderimageSHA2e4cf0e5f88b41e2705470044790dd913fbbb7fdc343c927c39364f6cf5370b4,
ramdiskCRC c85ffce6. Samekernel/modules/privateVAfirmware asstagednewUSB;
noUSBrewrite/addoninstallneeded. NewDTpayloadhardwareuntested,PMICpatchNOTincluded.
Concretekit build/releases/shield-decoder-test-20261113T190231Z includes
bootdecoder,reviewedremediatedboot-serverrollback,smokeharness andupdatedgates.
Kernel switch/manualtegra activation needsattendedspecificapproval/userWindows
Fastboot;notexecuted. Do not silentlyapplyoldrwdecoderfrompriorserverbundle.
Buildfoundconfigrefactorbug:upstreamscriptsourceconfigwithoutDEBIAN_DIR.
Correctedkernelbuilderpaths to ROOT/debian andaddedupstreamsourceinvocationtest.
Initialdecoderbuildfailed;correctedrebuildandpackagingPASS. Existingrelease
imagesremainimmutable;newkitdoesnotclaimphysicaldecodeorcombinedPMICsuccess.

PASS decoder-work validation: all83tests and optimizedfourpayloadchecks via verify.sh --payloads; newkitallSHA256SUMS PASS. Evidence /tmp/shield-decoder-final-tests.log and /tmp/shield-decoder-kit-check.log. No actualNVDECdecodedframes yet.


## GPU research context recovered — 2026-11-13

Latest user points back to GPU research. Read current NEXT/STATUS tails, which
supersede older RESTART handoff: remediated server deployed and decoder kit
shield-decoder-test-20261113T190231Z prepared; shutdown-cycle tests paused.
Networking now works. First read-only SSH used obsolete headless trustfile and
correctly rejected changed key; preserved it unchanged. Existing remediated
trustfile fingerprint matches returned key; audit-20261113 key login succeeds
with strict verification. Live kernel7.3.3-shield-poweroff, rootrocommandline then
rootmounted,2.7GiBfree,zero failedunits,/dev/dri/card0only(no rendernode).
Decoder kernel not yet running; no engine activation/reboot/flash performed.
Current next GPU gate remains attended switch to latest ro decoder image and
manual guarded tegra activation, then eight-frame MPEG2 explicitVAAPI correctness
check. Prior83test/nativeCPU/mockABI results remain separate from hardwaredecode.


## Decoder update go-ahead and preflight — 2026-11-13

User explicitly says lets go ahead with video decoding update. Proceed with
latest kit shield-decoder-test-20261113T190231Z, decoder recovery SHA256
2e4cf0e5f88b41e2705470044790dd913fbbb7fdc343c927c39364f6cf5370b4.
All kit SHA256SUMS rechecked PASS. Live strict-key SSH audit confirms all1154
staged payload files exact hashes, manual tegra guard intact, both tegra/Nouveau
unloaded,zero failedunits and40..42.5C. Current running kernel stillpoweroff;
no hardwaredecode or newdriverload. Evidence private decoder-update-preflight-20261113.log.
ExistingUSBneeds no rewrite/addon install. User-operated native Windows copy/
verification,reboot-to-bootloader and recovery-only flash instructions provided.
No agentWindowsFastboot operation, reboot or physicalwrite performed. Await
user flash/boot evidence, then inspect decoderkernel/rootfsck/firmware/thermals,
manual guardedtegra activation and bounded8frameMPEG2 correctness test within
attended update scope. Preserve remediated boot-server.img rollback, never old
rwdecoderimage. Shutdown-cycle tests remain paused, unrelated firmware/internal
partitions unchanged. Release manifests remain immutable historical metadata;
flash_authorized:false in build proofs describes build-time state.


## Jellyfin NVIDIA guide applicability review — 2026-11-13

User supplied https://jellyfin.org/docs/general/post-install/transcoding/hardware-acceleration/nvidia/ . Read current guide: proprietary NVIDIA driver plus
NVENC/NVDEC(CUVID)/CUDA APIs, libnvcuvid/libnvidia-encode and nvidia-smi; FFmpeg
package alone does not supply driver. Current Shield mainline experiment instead
uses tegra DRM/Host1x with experimental VA-API backend. The common NVDEC engine
name does not make the userspace interfaces interchangeable. Do not infer this
guide enables our Tegra setup by installing generic driver packages or selecting
Jellyfin NVENC. NVIDIA now documents SDK support for newer Jetson Thor, so avoid
a universal all-Tegra/all-Jetson unsupported claim based on older forum replies.
Our Tegra210 mainline stack still lacks the proprietary CUDA codec interface.
Useful acceptance principle: test actual FFmpeg transcode/decode execution and
codec support, not advertised flags. First next step remains bounded MPEG2
hardware decode+CPU hashes, then assess VA-API/Jellyfin integration separately;
no encode/HEVC/HDR acceleration claim. No change to current decoder kit needed
from this guide; no live driver/package/service change performed. Awaiting user
Windows recovery flash/decoder boot for approved update.


## First attended hardware decoder attempt — 2026-11-13

User confirmed decoder boot after approved recovery transition. Strict-key SSH
PASS:7.3.3-shield-decoder,rootrocmdline,Jellyfinbootmasked,matchingtegra module.
Initialfailedshield-capture-bootservice15stimeout (oldUSBunit) remediedwith
RAM-only60stimeoutoverride,restartPASS/zero failedunits. Sourcealready60s.
Bootlogs show EXT4 recoverycomplete BEFOREdriveractivation and damaged system+
userjournals rotated; rootfsck reports success,not proof priorcleanunmount.
Preserve this separate reboot/storage issue; norepair/vacuum/GPTwriteperformed.

Attended manual sudo modprobe --ignore-install tegra_drm PASS. Waitedforasync
registration:card1+renderD128,render sysfsowner /sys/module/tegra_drm. Nouveau
stillunloaded. Kernel initialized tegra1.0.0; SORmissingoutputdefinition noted
withdisplayheadsdisabled. No newIOMMUfault/reset/engine timeout inpostchecks.
CPU8framefixture smokePASS (1.56sincludingstartup,not throughput).
FirstVAAPIattemptfailedinitializationwithoutsoftwarefallback. Verboseprobe
foundJellyfinlibva2.24hardcodeddriverpaths ignoring LIBVA_DRIVERS_PATH;
Jellyfinupstreamdocker-build.sh explicitly patches this secure_getenv expression.
Local/private env LD_LIBRARY_PATH insufficient:ldd showedbundledJellyfinlibraries.
Per-testsubprocess LD_PRELOAD absoluteprivate libva/libva-drm/libdrm confirmed
lddusesprivatecopies; no global linker/package/library replacement.

Withprivateoverride,FFmpegVAAPI processEXIT0 and explicit hardwareframes+
hwdownload produced exactly8framemd5rows, but(size,hash)comparison FAIL against
CPUreference. STOPPEDfurthercodec/hardware submissionsatcorrectnessgate.
Noactualdecodedframehashesretainedbyoldgenericmismatch exception; donot invent
pixelcomparison/rootcause. Newsourceharnessprintsboundedactual/expected rows,
command+stderr onmismatch andhardware_verified:false forfuturedeliberatediagnosis.
Do notenableJellyfinacceleration/claimcorrectdecode/advanceH264/HEVC/benchmark.
No driverunload,reboot,clock/powerwriteornewflash. tegra_drm remainsloaded;
Jellyfinremainsintentionallybootmasked. Posttest44..44.5C,zero failedunits,
root2.7GiBfree. Host monitorsbounded;shortattemptlogs mayempty becauseSSH
monitor startupnotcompletedbeforerunended; postdmesg/temperaturechecks retained.
Evidenceprivate decoder-driver-activation,decoder-mpeg2-{cpu,vaapi,postcheck},
decoder-vaapi-init,decoder-private-vaapi-{smoke,postcheck}-20261113 logs.

Changed debian/decoder-smoke.py withperprocessprivateLD_PRELOAD andmismatch
receipts; newunitregressionverifiesno success on mismatch,retained hash/size
andstderr evidence,explicit hardwaredownload andunchangedparentenvironment.
Targeted2testsPASS. Initialfull83tests1error(bootcapturefakerootownership);
retrywithFAKEROOTDONTTRYCHOWN=1 running84tests, finalreceipt tofollow.
ImmutableWindowskitandreleasefiles unchanged; sourceharnessfix was executed
viaSSHstdin only. Needuserspace/outputdiagnosis next beforemorehardwaretests.


Decoderpostattemptfinalverification: FAKEROOTDONTTRYCHOWN=1 bashdebian/test.sh
PASS84tests16.480s. FinalreadonlySSHzero failedunits,thermal/storageguardactive,
tegra_drmloaded,Nouveaunotloaded,Jellyfinmasked-runtime,root2.7GiBfree,/tmpempty,
42.5..46C. No morehardwaredecode attemptsafterframereference mismatch.
Host/sourcefixesdo notalterimmutableWindowskit; upcomingdiagnosticrunmustuse
updatedsourceharnessifrequested/approvedatnextgate.


## MPEG2 mismatch diagnosis and isolated fixes — 2026-11-13

User approved further diagnosis; supplied NVIDIA NVDEC programming guide and
asked about NVENC. Current mainlineTegra stack still lacks proprietary CUDA codec
API; SDKguide explicitlysupportsnewerJetsonThor,so do notclaimallJetsonunsupported.
NoNVENCtest/enablement. See debian/DECODER_PIXEL_DIAGNOSTIC.md for readablefull
evidence,source references,commands/artifacts and nextgates.

Capturedsame8frame128x72NV12 CPUandVAAPI output:110592byteseach,explicit
VAAPIhardwareframes/hwdownload andTegra driverconfirmed,FFmpegexit0. Original
worstYerror45/UV242,notrounding-only. FoundVAzigzagmatrixcopiedintoNVD EC raster
fields; isolatedmatrixfix reducesYerror<=2. RemaininglargeUVerrorsonlybottom4rows.
Rejectedcoded-height72->80trial(no improvement). GEMmappingdiagnosticconfirmed
vaCreateImagealloc27648bytes whilepitch256/chromaoffset20480advertised;last
visibleUVrowsbeyondallocation. SeparatepaddedNV12layoutfixalloc30720withoverflow
checksremoveslargeartifacts. CombinedcandidateYmax2/UVmax3;only2UVsamplesof36864
differby3. CPUint/simple/simpleauto/faaniIDCTcomparisonsnotbitexact;rounding
plausibleunproven. OriginalstrictreferencehashgateSTILLFAIL; no tolerancepass
invented,noH264/HEVC/encode/stress/throughput/Jellyfinenablement.

Candidatebuild build/decoder-research/vaapi-mpeg2-fixed;SHA256
f80b3a51e77c400e7f7aac165c1748d962e704289e07b96383a0affcd8c8a6d4.
Newsourceheaders,experimentalpatches0002/0003andseparatebuilderpreserveoriginal.
Full86testsPASS17.064s withFAKEROOTDONTTRYCHOWN=1; nativeindependentmatrix/layout
oracles,AArch64loaderandmocklifecyclePASS. Initialallocationpatchmalformedhunk
failedbeforecompile;preservedfailedoutput,regeneratedpatchandbuildPASS.
Candidatesonlytemporary/tmpDSOs;allremoved,installeddriverSHA05dc2863...unchanged.
No kernelreflash/moduleunload/reload/globalLDconfig/packagechange. Currenttegra
loaded,Nouveaunotloaded,Jellyfinbootmasked;zero failedunits,thermal/storageguards
active,42..45C,root2.7GiBfree,/tmpempty;no newkernelfaults. Device logsprivate.
Oldreleasesimmutable. Nextrequiresindependentconformancecriteria/broaderbounded
fixtures beforepersistentpromotion orclient/Jellyfinintegration.


## Additional MPEG2 fixtures and NVENC implementation start — 2026-11-13

User requestedcontinuedwork,thenaskedaboutNVENCandwhetherwecancreate missing
drivers/integration. See debian/NVENC_RESEARCH.md and updated
debian/DECODER_PIXEL_DIAGNOSTIC.md for reviewable detail.

Fournew8frameMPEG2fixturetests withtemporarycombinedDSO:flatgray128x72exact
CPUmatch;allI128x80maxerror1;custommatrix130x74allImax1;I/B/B/P/B/B/P/P176x96
max2. Expectedframe/bytecounts,no newkernelfaults,temps<45C;tmpfscapturesremoved.
Fullcommands/fixtures/rawoutputs under build/decoder-research/mpeg2-fixture-matrix-20261113.
H262AnnexAaccuracyrules applyspecificIDCTcoefficientconditions,notarbitrary
fullvideoCPUvsHWthreshold. Roundingexplanationstronger,but noformalconformance
claim;originalexactreferencegateFAIL remainsreportedseparately.

NVENCreadonlyaudit:FFmpegadvertisesnvencwrappers,butDTenginedisabled,no bound
TegraNVENCdriver/nvhostmsenc/videoencoderdevices,andCUDA/NVENCODElibrariesabsent.
Boundedoneframeh264_nvencprobeFAILCannotloadlibcuda.so.1,exit255,nopackets.
Noengineactivation/packageinstall/clock/power/reboot/flash. Firmware available
onhostonly;DTbinding+blobdoesnotprovideencoder.

Startedactualsourceprototype prepare-nvenc-prototype.py:generatesguardedT210
NVENCdraftfromreviewedNVDEC/Falconplumbing,separate build/nvenc-research/host-prototype.
PASScompilewithexactAArch64kernelobjectflags;baselinekernelhashesunchanged.
NVENCfirmware121088bytesvalidFalconv1envelope,boundedsections1280code/512data.
Notboot/ABIproof. Draftnotregistered/installed/nobootimage;probedefaultoff,
legacyopen/submissionEOPNOTSUPP;newUAPI/firewallandNVENCregister/powersequence
needexplicitreview. Inheritedplumbingnotverifiedencoderimplementation. Public
C9B7NVENCheadernotautomaticallyT210compatible. NextsourcegatefirmwarecommandABI,
relocationbounds/firewallandbothHost1xAPIpaths;onlythenkernel/profilebringupplan.
UserspacecoulduseVAAPIencodeorFFmpegTegraencoderwithoutrecreatingCUDA,but
noneimplemented. Full88testsPASS22.175s(includingfirmwaremalformed/boundaryand
prototypeguardtests). NoNVENCencodedframeyet.

Livefinal:decoderkernel,tegra_drmloaded,Nouveaunloaded,Jellyfinmasked-runtime,
zero failedunits,guardsactive,42..45C,root2.7GiBfree,/tmpempty,installeddriver
SHA05dc2863...unchanged. Existingreleaseartifactsunchanged.


## NVENC bootstrap integration — 2026-11-13 (latest)

PASS: host-only prototype now guards both legacy and modern Host1x channel APIs
before PM/resources, with modern submit denied before fence/buffer work. Initial
legacy-only guard was insufficient and is superseded. All 28 Tegra DRM objects
rebuilt and linked into an isolated ARM64 relocatable aggregate; no installable
module/image or live change. Experimental config defaults off, probe defaults
off, NVENC user channels always denied, inherited maximum-clock request removed.
Baseline kernel artifacts preserved. Builder: debian/prepare-nvenc-bootstrap.py.

Identified NVIDIA historical NVENC 5.0 header and vendor T210 generation source.
Native and ARM64/QEMU layout assertions PASS via debian/check-nvenc-abi.py;
512-byte H264 setup, magic d0b70006. Firmware literal agreement is consistency
evidence only; firmware boot/command ABI and encoding remain unverified.

PASS: FAKEROOTDONTTRYCHOWN=1 bash debian/test.sh — 90 tests, 16.786s.
Two new tests exercise generated legacy/modern C open paths and submit ordering.
Initial mock compile failed unused-variable warnings; fixed mock argument use,
then both tests and full suite passed. git diff --check PASS.
Receipts: build/nvenc-research/bootstrap-integration/BUILD.json, ABI-CHECK.json,
regression-bootstrap.log. Details: debian/NVENC_RESEARCH.md.
Next: review Falcon lifecycle and encoder command/address/buffer validation,
then prepare an isolated attended test kit. No hardware encoder output yet.


## NVENC input buffer validation — 2026-11-13 (latest)

Implemented host-only linear NV12 input planner/32-byte descriptor serializer
in debian/shield_build/nvenc_buffers.py. Dimensions, macroblock padding,
256-byte offsets, allocation ranges and shifted-address overflow checked.
No uploader, tiled reconstruction surface, Host1x command or hardware access.
Five new tests PASS. Official NVIDIA C structure and Python bytes agree on
native and ARM64/QEMU via python3 debian/check-nvenc-abi.py: PASS.
Full FAKEROOTDONTTRYCHOWN=1 bash debian/test.sh: 95 tests PASS, 22.188s;
receipt build/nvenc-research/regression-buffer-layout.log. git diff --check PASS.

Bootstrap review: common modern Falcon covers scrub/DMA/IRQ/context/start0,
but T210 NVENC reset/power ownership and readiness remain unresolved. Vendor
L4T explicitly requests poweron_reset. Pinned 2021 NVIDIA directory lacks a
D0B7-specific method header; finding another authoritative source remains open.
No guessed submission commands, kernel activation, device changes or flash.
Next: verified NVENC5 methods, tiled reconstruction and modern reset/power design.
Details and evidence table: debian/NVENC_RESEARCH.md. Still no encoded frame.


## NVENC padded input and reset review — 2026-11-13 (latest)

Implemented host-only pad_nv12(), with edge luma/UV-pair/row replication across
all allocated padding. Added synthetic input fixture builder, refusing overwrite:
python3 debian/prepare-nvenc-input.py. Receipt under
build/nvenc-research/input-fixture/INPUT.json. Three new tests check explicit
padding contents, all active rows and malformed frames. Full suite PASS:
FAKEROOTDONTTRYCHOWN=1 bash debian/test.sh — 98 tests in 22.296s.
Native/ARM64 ABI comparison PASS; git diff --check PASS.

Reset review correction: current PMC generic power-domain callback already
asserts/deasserts reset around MPE power-up and performs Tegra210 MBIST handling.
Missing direct client reset does not establish missing power-on reset. Avoid
duplicate reset ownership; runtime-PM attachment/initial-on state still unproven.
Official cld0b7.h inspected: class ID only, no command definitions. Saved hash
and concrete source review in debian/NVENC_RESEARCH.md. Encoder methods and tiled
reconstruction remain open. No Shield/device changes, firmware boot or encoding.
Regression receipt: build/nvenc-research/regression-input-padding.log.


## Repository migration — 2026-11-13 (latest)

User requested all Debian project files in ~/development/debian-on-shield.
Canonical workspace is now <repo>.
Moved the complete working tree, including shared upstream build dependencies,
build/releases/vendor artifacts, backups and private device-info, by same-filesystem
rename. Destination Git metadata and origin git@github.com:andromeda306/debian-on-shield.git
preserved. No commit or push performed. Original source Git metadata is archived
inside .git/workspace-migration-20261113/source.git; destination's original README
and migration inventory are in the same archive directory. All entries verified.
The earlier workspace path remains an external compatibility symlink
because build commands, absolute symlinks and historical receipts use that path.
Do not remove it until those generated dependencies have been rebuilt/reviewed.
README now identifies the active Debian project and links its instructions.
Private device-info, build, vendor and backups remain ignored by Git.

PASS: full local suite from new canonical directory, 98 tests in 22.330s
(FAKEROOTDONTTRYCHOWN=1 bash debian/test.sh). Receipt:
build/nvenc-research/regression-after-migration.log. Native/ARM64 NVENC ABI checker
PASS from new location; git diff --check PASS. No Shield changes.
Continue NVENC work from this repo; latest encoder state above remains unchanged.


## Debian-only repository cleanup — 2026-11-13 (latest)

Removed legacy desktop installers/patches, distribution-specific package recipe,
old research/benchmark/docs trees, old project notes and unused device-management
scripts/tools from the working tree. Retained only shared hardware support used
by Debian: source fetch, U-Boot/kernel/payload builders, board patches, thermal
runtime and the boot/recovery data helpers. Build helpers now load the Debian
profile by default; legacy desktop user validation and unrelated firmware/rootfs
pins were removed. README, contribution guide and PR template are Debian-only.
Canonical paths in Debian docs now point to ~/development/debian-on-shield.
Original copyright attribution in LICENSE remains intact.

Removed material and pre-cleanup source/docs snapshots are outside the repo at
<archive-dir>/shield-legacy-cleanup-20261113; MANIFEST.json lists
removed entries. Original source Git metadata and destination README from the
migration were moved there too, under removed/.git/workspace-migration-20261113.
The destination origin and existing commits are unchanged; no commit/push made.
Ignored Debian build artifacts/private diagnostics remain in place. Historical
raw build receipts retain original paths; external compatibility link remains.

PASS: full regression suite, 98 tests in 16.583s; receipt
build/debian-tests/clean-repo-final.log. Earlier cleanup pass: 98 tests,22.506s.
Native/ARM64 NVENC ABI check PASS (build/nvenc-research/abi-clean-repo.log).
Shell syntax and git diff --check PASS after removing an extra EOF blank line.
Source/docs brand scan finds only the required LICENSE attribution. No device
changes. Continue NVENC command-method and tiled reconstruction research.


## README project-status summary — 2026-11-13

Added dated, reader-facing README sections for working hardware/server features,
known failures and unconfirmed behavior, and active NVENC/decoder/reliability work.
Separated working server profile from last recorded decoder experiment with
Jellyfin intentionally masked; retained exact-hash decoder failure, absent NVENC
output, VM-only Samba scope and unresolved storage/reboot reliability.
Documentation-only change. README local links and git diff --check PASS.
No new runtime tests or hardware checks; 98-test result cited is the existing
clean-repo-final.log result, not a fresh run.


## NVDEC continuation — 2026-11-14 (latest)

Resumed at 06:07 local time after requested00:40window. Clock checked intermittently;
no tool exposes account quota remaining/reset, so no reliable5%trigger exists.

Implemented compare-decoder-pixels.py: offline bounded raw NV12 SHA256/exact gate
plus per-frame/aggregate Y/U/V signed histograms, MAE/RMSE/PSNR and max errors.
Seven tests cover errors, chroma order, frame boundaries, sizes and FIFO refusal.
Reanalyzed all five old captures; exact failures are not converted to tolerance
or conformance passes. Reports build/decoder-research/pixel-reports-20261114.

Built separate vaapi-image-guarded candidate with patch0004: validates image
format/rectangles/destination bounds, rejects tiled DeriveImage, initializes
NV12 descriptors, corrects12bpp, retires image/buffer handles and checks lookup
bounds/types. ARM64 allocation-only mock validates failure paths and64 repeated
create/destroy cycles without map/channel/engine ioctls. Initial status-constant
compile failure corrected; failed output retained. Full106testsPASS23.629s.
Candidate SHA359e17bf0f72237bd37383b4178a27e733d1015be73c72f33537d3b9d75ffce4.

Authorized existing bounded MPEG2 diagnostic repeated over strict-key SSH on
already-running decoder kernel; temporary candidate in /tmp only,20s/2MiB/75C
limits, no module loading/flash/reboot/clock change. Original8frame128x72 and
four prior fixtures all output byte-identical to previous corrected backend.
Exact CPU gate stillFAIL originalY/U/V2/2/3; gray exact; allI/custom1/1/1;
IPB2/2/2. No new kernel faults; temps<=45C, expected raw sizes. Device temporary
files removed. Installed originalDSO05dc2863... unchanged, thermal/storageguard
active, Jellyfinmasked-runtime,zero failedunits,root2.7GiBfree,/tmpempty.
Receipts under build/decoder-research/image-guards-hardware-20261114 and
image-guards-matrix-20261114; postcheck.log records final live state.

Next: validate slice struct sizes/source ranges, parameter arrays/partial slices,
CreateBuffer arithmetic, surface sizing and general object lifecycle before
broader workloads. Conformance, H264/HEVC and Jellyfin acceleration remain gated.
Readable detail: debian/DECODER_PIXEL_DIAGNOSTIC.md; README status updated.


## NVDEC buffer preflight — 2026-11-14 (latest)

Implemented decoder-buffer-bounds.h and patch0005 in separate buffer-guarded
candidate. CreateBuffer checks wide size/count product and64MiB cap before
handle publication; RenderPicture preflights parameter lengths and slice ranges,
bounds submission size/count, rejects unsupported arrays/partial slices/multiple
slice batches. Begin/Render/End picture readiness guards stop incomplete work
before engine open. Failed GEM map now returns error before memset(nullptr).
This is a deliberately limited supported subset, not full slice handling.

Actual ARM64 mocked entrypoints test malformed/overflow/range cases without
hardware. A valid pair intentionally fails mock mapping cleanly, no engine call.
Native wide-arithmetic range/product oracle PASS. Prior image API/loader tests
PASS on new DSO. Initial patch failed missing upstream EOF newline marker;
corrected, failed output preserved. Full108testsPASS17.940s; log
build/decoder-research/regression-buffer-guards-20261114.log.
DSO b4ae1c3aeb09a268b3089ae75f3567a3eafea55216a31a26bc1c81a3104c7f67.

Repeated only the same five previously reviewed small valid MPEG2 fixtures on
Shield with temporary DSO,20s/2MiB/75C gates. All byte-identical to prior corrected
backend. OriginalexactCPUgateFAIL2/2/3; flatgrayPASS; othermaxima1/2unchanged.
No new kernel fault; peak46.5C. No malformed hardware tests, module activation,
flash/reboot/clock change or persistent driver install. Tempdirs removed;
original05dc2863...DSO unchanged, Jellyfinmasked-runtime, guardsactive,
zero failedunits,root2.7GiBfree,/tmpempty (postcheck.log).
Receipts: build/decoder-research/buffer-guards-hardware-20261114 and
buffer-guards-matrix-20261114. Readable details DECODER_PIXEL_DIAGNOSTIC.md;
README now records108tests and buffer checks. Next: surface sizing and partial
allocation cleanup, general object lifetime, additional slice layouts and
formal MPEG2 correctness. H264/HEVC/Jellyfin acceleration remain gated.


## Surface allocation and cleanup — 2026-11-14 (latest)
Continueddecoderwork;shutdowncyclesremainpaused. Separate surfacecandidate
patch0006/header nowchecksNV12dimension/pitchnarrowing/countandallocationbudgets
64surfaces/64MiBeach/128MiBbatch;validatesattributes;publishesIDsatomicallyper
batch,unwindspartialGEMfailures,actuallydestroysurface/bufferpairs,rejectsduplicate
andstalehandles. ObjectcreationusesRAIIuntilslotpublication. No globalmemoryquota,
slotrecyclingorfullcontext/buffer/thread/exportlifetimesclaim.
DSOe497a8fe15560e63b48a5cc6b4de2606f0b2bc13dfb14a731056156b2d442d8f.
Hostwideoracles+actualARM64mockedAPItestPASS:thirdallocationfailureunwindsprior2,
outputIDsunchanged,128allocate/destroyloopsbalanced,noenginecalls. Allprior
image/buffer/loader/APIchecksPASS. Full110testsPASS17.757swithloopback/ptrace;
initialrestrictedsuitefailed8sockets+1PRootpermission,recordedseparately.
SSHdefaultsocketblocked;authorizednetworkescalationallowedread/checks.
LIVE fivepreviouslyreviewedvalidsmallMPEG2fixtures only,temporaryDSO/tmp,
20s/2MiB/75Cgates. Allhardwareoutputsbyte-identicaltopreviousbufferbackend.
OriginalexactCPUgateFAILY/U/V2/2/3;grayexact,allI/custom1/1/1,IPB2/2/2unchanged.
Nonewkernelfault,peak47.5C,noactivation/reboot/flash/persistentinstall. Tempdirs
removed,originalinstalled05dc2863...unchanged,Jellyfinruntime-masked,guardsactive,
zerofailedunits,root2.7GiBfree. Receipts surface-guards-hardware-20261114 and
surface-guards-matrix-20261114;fulltestlogregression-surface-guards-final-20261114.log.
Next:context/generalbufferlifetimes,objectslotgrowth,exportedreferences and
formalMPEG2correctness. H264/HEVC/Jellyfinaccelerationstillgated. See readable
DECODER_PIXEL_DIAGNOSTIC.md;allmalformedinputtestsremainhostmockonly.


## Context/application-buffer cleanup — 2026-11-14 (latest)
Separate lifetimecandidate patch0007 nowretirescontexts/releasesownedGEMs,
retiresapplicationbuffers/freesstorage,protectsimage/surface-ownedbuffersfrom
wrongAPIdeletion,andtracksmapsagainstprematuredestroy/unmatchedunmap.
CreateContext/Buffer catchhandlepublicationbadalloc. Nogenerationawaretable
reuseyet;concurrent/mappedimage/exportlifetimesremainopen.
ARM64mock512retirementcyclesandallpriorAPIgatesPASS;full111testsPASS23.716s.
DSOce17d1fb88fa32db37c6a2f2e187913a6f2001f9e64842a8b7b47ac678e394ab.
LIVE samefivevalidsmallMPEG2fixtures under20s/2MiB/75Cgates,tempDSOonly:
allbyte-identicaltopriorsurfacecandidate,no newfault,peak46C. ExactCPUgate
originalFAIL2/2/3,grayexact,othersmax1/2unchanged. Noactivation,flash,reboot,
clockchange,persistentinstall;tmpremoved,original05dc2863...unchanged,
guardsactive,Jellyfinruntime-masked,zero failedunits,2.7GiBrootfree.
Receipts lifetime-guards-hardware-20261114,lifetime-guards-matrix-20261114;
regression-lifetime-guards-20261114.log. Next generation-awarehandle-tablegrowth,
mappedimage/exportlifetimeandformalMPEG2correctness. H264/HEVC/Jellyfingated;
shutdowncycleworkremainspaused.
Userrequestedcommits/pushesatcompletedmilestones;checkpointcuratedsource/tests/
handoffonly,neverprivatecaptures,keys,firmwareorimages. Verifyremoteafterpush.


## Bounded handle index milestone — 2026-11-14
Patch0008/headerindexesonlyliveobjects;monotonic32bitIDsneverreused,safelyfails
beforewrap/reservedID,65536liveobjectcap. Peakliveindexmetadatabounded,notglobal
GEMbudget. CreateImagepublicationtransactional,calleroutputpreservedonfailure.
Host200kindexcycles/exhaustion/staleIDs,andARM64capacity+100kretirementsPASS;
all113testsPASS24.687s. DSO2491e9e65db6d198459dee7a4e70bdd51bed90ace47b3a526070715d48f1d50a.
LIVEsamefivevalidfixturesbyte-identicaltopriorlifetimecandidate,no newfault,
peak46.5C. ExactCPUgateunchangedFAILoriginal2/2/3;grayexact. Noactivation,
persistentinstall,flash,rebootorclockchanges. Privatehandle-guards-hardware-
20261114/handle-guards-matrix-20261114 receipts. Nextmappedimageprotection;
codec/conformancepromotionnotclaimed. Shutdowncycleworkremainspaused.


## Mapped ownership and tiled-chroma fix — 2026-11-14
See AGENT/CURRENT_GPU.md for curated lateststate. Patch0009 guardsmappedimage
release/devicewrites;realARM64anonymous-mapshim provesretention/unmap andno
engineIOCTL,all114testsPASS. Existing5validHWfixturesunchanged.
Hostreview3officialFATEsamples CPUstrict8framesPASS;twointerlacedNOTonhardware.
Progressive716x236sample initiallyfaultedSMMU,errors199/138/130despiteFFmpegexit0;
stoppedsubmissions. Fullfailedrecord retainedindependent-progressive-hardware-
20261114. SourceverifiedGOB2planeheight16:chroma120needs128rows,allocation
276480/page278528shortof282624. Patch0010 tiledhelperfixesinternalallocation
only;linearimagesunchanged. Nativefootprintoracle+actualARM64allocationobserver
PASS;all116testsPASS19.199s. DSO b5a40c04417b7eff0bad493de65e723da0323e424c09fad5349f26c85dfc9bf5.
Originalfixtureunchanged,thenoneindependentretry no newfault/messages,errors3/2/1;
otherfourvalidfixturesunchanged. ExactCPUgateFAILremains;notconformancePASS.
Postcheckshealthy,2.7GiBfree,guardsactive,Jellyfinmasked,installedoriginalunchanged,
alltmpremoved,noload/reboot/flash/clocks/persistentinstall. Fullreceiptsunder
tiled-guards-* andindependent-progressive-tiled-20261114;hostsource/samplehashes
underfate-source-review-20261114. Nextfirmwarestatus/errorpropagationandMPEG2
conformance;H264/HEVC/encodinggated. Shutdowncyclespaused.


## Firmware status and reference checkpoint — 2026-11-14
Patches0011/12clear/readstatusperjobafterbothwaitpaths,pin56byteABI,checkMPEG2
macroblockprogressanderrorfields;missing/partial/errorreportsbecomeVAerror.
Validtracesopt-in,notpermanentper-framelogspam. Othercodecexecutionrefused.
HostinjectionsandactualEndPicturebodymockpropagationPASS. Statusnotproven
universalSMMUdetector;kernelmonitorrequired. Patch0013preflightsreference
geometry/storageandboundsH26416entryarray;malformed17/255hostmockonly,noH264HW.
All123testsPASS19.530s. FinalDSOebb60e8773f1a8cc0bdda2b5819f8652c1faf7d1e0d00ff532371718a9b9b57b.
SixvalidMPEG2inputsunchanged,cleanstatus/kernel,originalinstalledDSOunchanged,
guardsactive,Jellyfinmasked,2.7GiBfree,temps43..47.5C,tmpclean,noreboot/flash.
Telemetryrevealed13decodecallsfor8outputsindependentclip;initial8recordassert
failed,correctedreporthonestcounts. Existingexecutiongatesheld;nextpacket-bound
inputbecauseoutput-framecapdoesnotboundsubmissions. Traceparserbudgetpost-run.
DefaultSSHsocketrestricted;authorizednetworkretryworks,devicehealthy.
Receiptsstatus-audit-hardware/status-guards/reference-guards/independent-progressive-
status/reference-20261114. No broadconformance/H264/HEVC/Jellyfinpromotion.


## Packet-bounded fixture and DC controls — 2026-11-14
Userauthorizedcontinueafterstatuscheckpoint,pushed95a9c2c. AddedCPU-onlyregular-
filefixtureprepunderbuild:copylimitedpackets,probewholeinputandstrictCPUdecode,
progressive8bit420 stablegeometry/norepeats/keyframe/counts/raw2MiB gates;
20schild/filelimits,noimplicitGPU/device/network. RealQEMUintegrationPASS;
all126testsPASS26.320s. ShortenedprogressivefixtureSHA
6b17947ebe9aba29fba4c3246215e2708bcaa738e5bf1494518f2c235c5a5dc3:
wholeGPUinput(nooutputcutoff,-xerror)8calls/8outputs,complete675/675,no newfault,
maxpixelerrors3/2/2;deviceCPUequalshostreference. DerivedclipdifferentEOForder
fromold8output/13callrun,notbytecomparisonagainstoldclip. Inputboundnotuniversal
hardwarequota;keepallruntime/posttracegates. Continuedblack/white/red716x236
all-intraDCcontrols:hostuniformYUV16/128/128,235/128/128,81/90/240;allGPUexact
CPUreferences,8calls/statuscomplete,nofault,peak45C. No conformancepromotion;
complexexactgateFAILstill. Sourcecandidateunchangedebb60e...;installedoriginal
unchanged,guardsactive,Jellyfinmasked,zero failedunits,2.7GiBfree,tmpclean,
noactivation/flash/reboot/clocks. Receipts packet-bounded-*,dc-control-fixtures-
20261114,dc-controls-hardware-20261114. NextMPEG2correctness/picturemodecoverage
beforebroaderloads. H264/HEVCremainseparategates,shutdowncycleworkpaused.

Final packet-fixture source validation PASS:126tests20.442s after integer-only budget rejection checks; log regression-packet-fixture-final-20261114.log. Firmware/reference checkpoint95a9c2c pushed; packet/DC milestone ready for source-only commit.


## Independent MPEG2 basis checkpoint — 2026-11-14

PASS: host-only fixed128x80/eight-I-picture generator and mathematical IDCT
reference added; 63 AC positions at +16/-16/+63/-63, explicit mismatch control,
no clipping. Separate60-digit Decimal cosine oracle agrees within1e-11.
Strict full CPU review:8packets/8frames/122880bytes; QEMU/deviceCPU identical.
PASS: bounded live DC and AC runs with existing temporary reference-guarded DSO
(ebb60e...):8decodecalls each,40/40macroblocks each,zero errors/no new kernel
messages,peak44C. DC exact. AC exact FAIL: CPU/ideal max1/1/1 (344/64/88 samples),
GPU/ideal max1/1/1 (1769/385/425),GPU/CPU max1/1/1 (1793/337/433).
This supports rounding for this subset, NOT standards conformance or explanation
of all predicted-video differences. No H264/HEVC/encoding/Jellyfin promotion.
PASS:132tests22.338s; regression-basis-final-20261114.log. Earlier131tests22.520s
before Decimal oracle. No failed build/test in this checkpoint.
Receipts build/decoder-research/basis-host-20261114,basis-hardware-20261114.
Postchecks:installed original driver unchanged,guards active,Jellyfinruntime-
masked,zero failedunits,2.7GiBfree,/tmpclean. No reboot/flash/module/clock change.
Shutdown tests remain paused. Details and reproducible commands:
debian/MPEG2_BASIS.md. Next extend independent coverage to quantization/picture
modes on host, audit remaining shared/exported lifetimes; new hardware scope
requires CPU-valid bounded inputs and all existing gates.


## Picture variants and export guard — 2026-11-14

PASS: five host-generated progressive MPEG2 variants isolate asymmetric matrix,
nonlinear quantization,alternate scan,DCprecision3,intraVLC1. Strict whole CPU
review8packets/8frames/122880bytes each; host/deviceCPU exact. New isolated
export-guarded candidate848c4e9cc83bb6a8ff5b27e4b552b7a2ed6ce1b4d6eb6c4b53ae304ff9dd7fcb
usespatch0014:refusesbad inherited DMA-BUF descriptor (FourCC asmodifier,
uninitializedfields),noFD/outputsideeffects;explicitVICdownload retained.
ActualARM64exportmock andall8priorAPIchecks,loader/lifecyclePASS.
LIVE7boundedvalidruns (priorDC/AC+5variants):8calls/40of40macroblocks each,
zerostatuserrors/no newkernelmessages,peak45C. Baselinepixelsunchanged.
AllACCPU/ideal,GPU/ideal,GPU/CPU maxima1/1/1;exactgatesFAIL,notconformancePASS.
PASS135localtests33.386s,noskips;regression-modes-export-20261114.log.
Receiptsmodes-host-20261114,modes-hardware-20261114,export-build-20261114.log.
InstalledoriginalDSO/releasesunchanged,guardsactive,Jellyfinruntime-masked,
zerofailedunits,2.7GiBfree,/tmpempty. No reboot/flash/module/clockchange.
Shutdowncyclespaused. Nextpriority:borrowedoutput/referenceGEMpointers retained
acrossAPIcalls,earlysurfacedestruction andconcurrency needhostownership tests/fix
beforelargerworkloads;DMA-BUFinteroperabilityremainsdisabled. H264/HEVCgated.
Commands/details:debian/MPEG2_BASIS.md. No malformed hardware inputs.

Final fresh-build regression PASS:135tests27.310s,no skips; build/decoder-research/regression-modes-export-final-20261114.log. Earlier33.386s run retained. Fresh binary byte-identical to hardware-tested848c4e9c... .


## Picture-storage ownership — 2026-11-14

**PASS:** isolated `vaapi-ownership-guarded` candidate, SHA256
`54f1bf932221927c76d3369c84d26c5bdbefbf54241d6ffd31a181823dd6efea`.
Patch0015 retains output/reference GEM storage in17 fixed shared-owner slots per
context; replaces pins on accepted Begin/parameters and releases on teardown.
All47 entrypoints plus initialization serialize complete calls with a recursive
process-local mutex. Mapped parameter buffers are rejected; shared allocations
are constructed before publishing handles. Parent binary/main are verified.

**Reproduced failure:** old export candidate closes the output GEM after surface
handle deletion while the context retains a raw pointer. Host-only counter test
aborted as expected, exit134, before pointer dereference/engine access. Receipt:
`build/decoder-research/ownership-red-20261114.log`; not a hardware crash.

**PASS:** ARM64 allocation-only tests cover replacement/rejection/alias ownership,
16 H264 reference slots (preflight only), cancellation/termination, mapped-input
refusal,2000 threaded buffer cycles,128 reference-retirement races and a paused
allocation proving complete-call serialization. All prior API/loader checks pass.
Full suite **137 tests PASS, no skips,33.944s**; receipt
`build/decoder-research/regression-ownership-20261114.log`.

**HARDWARE regression PASS:** eight previously reviewed valid MPEG2 fixtures,
each8 calls with40/40 or675/675 complete status, no new kernel messages/faults,
peak45C. Every output byte-identical to prior candidate. Exact CPU/conformance
gates unchanged: DC exact, AC variants max1/1/1, independent clip3/2/2.
Receipts: `build/decoder-research/ownership-hardware-20261114`.

Installed original driver and releases unchanged; /tmp clean, guards active,
Jellyfin runtime-masked, zero failedunits,2.7GiB free. No flash/reboot/module/clock
change. Shutdown tests remain paused. See `debian/DECODER_OWNERSHIP.md`.
**PENDING:** aggregate memory/context budgets, faulted-DMA/timeout quarantine,
remaining picture/slice contract validation and formal decoder correctness.
Same-context API sequence coordination remains a caller responsibility. No
cross-process serialization, DMA-BUF export, H264/HEVC or production promotion.


## Aggregate decoder budgets — 2026-11-14

**PASS:** patch0016, `vaapi-budget-guarded`, SHA256
`c6d56bf476044b7833fe8a9195ae7a23ae48b27a49de7d522e5f733c3436016d`.
Process-shared ceilings:256MiB page-rounded GEM requests,64MiB application payloads,
16 contexts. RAII reserves before allocation/publication, follows retained storage,
rolls back failure and keeps charges on uncertain cleanup. Not a system/RSS quota.
Native/actual ARM64 mocks cover two displays, exhaustion/reuse, retained charges,
80k concurrent reservations,100 failed creates, page rounding and failed-close
accounting. **141testsPASS28.629s,noskips**, regression-budget-final-20261114.log.
Initial missing-cerrno build and native test compilation failures corrected;
failed outputs/logs retained. No failure/quota exhaustion submitted to hardware.
**Hardware regression PASS:**8 prior valid MPEG2 fixtures,8 calls each,complete
40/40 or675/675 status,no new kernel messages,peak45C;all pixels byte-identical.
Exact/conformance gates unchanged. Receipt budget-hardware-20261114.
Installed original driver/releases unchanged,guardsactive,Jellyfinmasked,
zero failedunits,2.7GiBfree,/tmpclean;no reset/flash/module/clock action.
Timeout source finding:userspace2s wait is shorter than kernel10s job timeout;
new-submit jobs retain mapping/BO references until release. Closing a userspace
handle does not prove DMA stopped. Next latch failures/refuse further GPU work;
hardware cancellation/recovery stays unproven. See debian/DECODER_RESOURCES.md.


## Stop-on-fault backend policy — 2026-11-14

**PASS:** patch0017, `vaapi-fault-guarded`, SHA256
`e9bf1be6bc5783896e90ed804a78c09b952a52ce544611c8fac3a76ceee4bbd5`.
Sticky first-failure state covers submission IOCTL error, failed syncpoint wait
and invalid post-wait NVDEC status. Refuses later GPU allocation/mapping,
Begin/Render/End,download,sync/status success,engine open/run and submissions;
CPU buffers/cleanup work. One diagnostic, errno preserved, reinitialization does
not reset the loaded-backend state. Allocation rejection alone does not latch.
**PASS145tests29.449s,noskips**: regression-fault-errno-final-20261114.log.
Actual ARM64 mock failures test new wait/new+legacy submit/status latch; native
actual-body tests cover both waits and missing/partial/error firmware reports.
No hardware fault injected. Initial test build include/vector issues corrected;
failed outputs preserved. Native excerpt test permits legacy C-style{0} init.
**Hardware normal-path PASS:**8 prior valid fixtures,64calls total,complete
40/40 or675/675 status,no new kernel messages,peak44C,all prior pixels identical.
Exact/conformance gates unchanged. Receipt fault-errno-hardware-20261114.
Original installed driver/releases unchanged;guardsactive,Jellyfinmasked,
zero failedunits,2.7GiBfree,/tmpclean. No reset/flash/module/clock/shutdown action.
**PENDING:** actual fault cancellation/recovery and cross-process restart policy;
new process can bypass this process-local latch. No automatic recovery claim.
Next host work: supported MPEG2 picture/slice contract, H264 firmware/parameter
translation audit before any new codec execution. See debian/DECODER_FAULTS.md.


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


## Download bottleneck and direct tiled read — 2026-11-14

PASS: patch0021 isolates VIC conversion and the CPU map/unmap interval.
For48 frames:1080p VIC736.6ms / CPU470.7ms;4K VIC2730.2ms / CPU1690.0ms.
Read-only clock sampling confirms vic03 remains19.2MHz under load (34 samples),
nvdec408MHz, EMC800MHz, host1x136MHz. Initial sampling parser hit continuation
lines and recorded nothing; corrected parser requires at least5 fields. No
clock, voltage, runtime-PM, module, boot or kernel setting was changed.
Matching kernel gem.c maps CPU access write-combined, so uncached reads remain
another cost. Matching vic.c requests maximum rate at probe; why the live clock
is19.2MHz remains unresolved. Do not turn this into an unreviewed clock poke.

PASS: patch0022 + decoder-tiled-download.h bypass VIC with an explicit
SHIELD_CPU_DETILE=1 diagnostic. It converts known TegraColor two-GOB layout into
a budgeted normal-memory shadow; default path unchanged. Source layout review:
local Mesa26.2.5 nouveau/nil/copy.rs CopyGOBTegra. Visible dimensions, source
pitch and whole-plane capacities checked before any copy; padding untouched.
Native and actualARM64 tests cover tiny, cropped,1080p/4K, padding and bad bounds.
Eight frames of each real sample are byte-exact to the previous CPU reference;
no NVDEC status or kernel failures.48-frame download benchmark improves
1080p23.9->30.3fps and4K7.3->8.7fps. This is a short test, not sustained
transcoding;4K remains inadequate. Peak45C in these tests. Temporary files removed.
Candidate SHA2566c9f00d94f18e4e9ca0ad93838f45afd69e01b851041cc5e0fc37e059a59d383.
Build: bash debian/build-decoder-download-probe.sh cpu (or profile), preserved
parent required and fresh output only. Existing directories were built with
identical compiler commands before the reusable script was written; receipts
record actual source and binary hashes. Hardware receipt directories:
`download-profile-20261114`, `cpu-detile-hardware-20261114`,
`cpu-detile-benchmark-20261114` under build/decoder-research.
Next useful change is a source-reviewed VIC clock/power-management fix prepared
for a separately approved kernel deployment, or a proper device-resident encode
path. No new image or global decoder installation from this milestone.

Final validation: PASS153 tests40.022s, no skips
(build/decoder-research/regression-download-20261114.log); shell syntax and diff
checks PASS. Live postcheck: Jellyfin HTTP200 Healthy, thermal/storage guards
active, zero failed units,2.7GiB root free,/tmpempty. Installed original decoder
hash remains05dc286372829adbc5a49f265416da390cec29611055335a43e1da5d7646c204.
No ongoing monitor or benchmark remains running.

Packaging correction: patch context-only blank lines triggered Git whitespace
warnings. Regenerated zero-context patches; dry-run application verified. No
compiled source or tested binary changed.


## Faster H264 download checkpoint — 2026-11-14

PASS: widened64-byte NEON reads and optional bounded2/4 CPU workers.
48-frame download results:1worker35.8/10.9fps,2workers38.4/12.5fps,
4workers39.8/13.1fps (1080p/4K). Previous30.3/8.7.128-byte variant had no
meaningful benefit and was discarded. Exact8-frame CPU comparisons pass for
both clips and worker counts, no new decoder/kernel errors, peak46C.4K still
below real time; no encoding/production claim. Prefer2 workers for resource use.
Final8a705db0... build reproduced byte-identically by the updated build script.
Host-only VIC PLL_P-parent patch compiles; no live clock/kernel/boot change.
Full details, receipts and caveats: debian/H264_STATUS.md. Jellyfin HTTP200
Healthy, guards active, zero failed units,2.7GiB root free,/tmpempty.

Final validation: PASS153 tests39.939s, no skips
(regression-download-wide-final-20261114.log). Reproducible final build is
byte-identical to the hardware candidate. Shell syntax/diff checks PASS.
Live server remains HTTP200 Healthy, guard services active, zero failed units,
2.7GiB free,/tmpempty. No image deployment or persistent decoder change.


## Consolidation build in progress — 2026-11-14

PASS initial fresh-image offline checks,1157 decoder/doc payload entries and
ext4/GPT; PASS153 local tests41.388s. Signed ARM64 VM APT update/full-upgrade
reports256 packages and zero updates pending. Console dependencies current;
7.3.3 kernels retained intentionally (7.3.4 available, hardware unvalidated).
Initial staging failed because Samba account configuration attempted unavailable
chroot. Preserved failed output; refreshed existing factory media configuration
offline instead. First refresh VM failed before boot due missing optional PXE
ROM; disabled the unused network ROM and retried in a fresh evidence directory.
Current VM export and exact final-image tests are pending, not yet passed.
No Shield/physical USB writes. New decoder artifacts remain manual-only.


## Consolidated release complete — 2026-11-14

PASS155 local tests41.261s; final archive identity/ownership/log policy and
1157 decoder/doc hashes PASS; ext4 fsck/GPT/full partition SHA PASS. Signed APT
refresh/full-upgrade:256 packages, zero pending Debian/Jellyfin updates.
All3 exact final-image ARM64 QEMU boots PASS: headless/decoder/poweroff,
Jellyfin12.4.0 HTTP200, web200, zero failed units, unique first-boot identities,
three matching module trees, guarded drivers, root-fsck and clean shutdown.
Jellyfin readiness after guest check began132.0/127.6/130.2s respectively;
not Shield timings. Source-image free space~2.8GB. No hardware was written.

Release: build/releases/shield-consolidated-20261114T165745Z
Raw image: usb-disk-consolidated.img (4,311,744,512 bytes)
Image SHA256:3e96e22e7c643c4f15dd0ff9f41929b9090c313524f65950dd79dac2f9d180a6
ZIP: build/releases/shield-consolidated-20261114T165745Z.zip (504,477,622 bytes)
27-file manifest hashes independently verified; ZIP CRC verification PASS.
Windows Downloads ZIP and checksum copied as regular files; full SHA256
readback matches the release. ZIP SHA256:
7eaaf5641a28761c180d280fa1b794e59271e5b78f8b10ffa4b9473c79114ab2. Boot-server.img retains tested7.3.3-shield-poweroff;
7.3.4 and VIC clock proposal deferred. New full image is NOT hardware-boot tested.

Commands: python3 debian/prepare-web-console.py;
DEBIAN_OUTPUT_DIR=$PWD/build/consolidated-20261114 bash debian/build-prepared-image.sh <reviewed decoder kit>;
python3 debian/verify-prepared-vm.py <initial USB image> <package-refresh-final> --refresh-packages;
DEBIAN_OUTPUT_DIR=$PWD/build/consolidated-20261114-final bash debian/finalize-refreshed-image.sh <initial build directory>;
python3 debian/verify-prepared-vm.py <final USB image> <fresh evidence> --profile headless|decoder|poweroff;
python3 debian/prepare-server-release.py build/consolidated-20261114-final --consolidated.
Initial chroot/PXE failures and corrected attempts preserved in build logs.
155 tests include guards refusing host package refresh and out-of-build staging.
# Automatic startup review — 2026-11-14

PASS offline eligibility of consolidated server/headless/decoder wrappers:
size within historical LNX26,738,688 bytes, header v1/page2048, stock kernel/tags
addresses and OS fields, recovery ramdisk address, identical decompressed U-Boot,
embedded /chosen/darcy,system and USB root. Stock boot authenticated SHA matches
known historical LNX prefix evidence. Receipt build/autoboot-review-20261114.
Initial blanket address comparison FAIL: stock normal boot has zero ramdisk
address/size; corrected comparison explicitly retains this hardware uncertainty.
PASS separate six-file review-kit hashes and ZIP CRC. No production image change.
PENDING: cboot normal-slot ramdisk handoff, cold boot, reboot and rollback on
physical Shield. Crash/watchdog still routes to Fastboot by source design.

## Supplied shutdown logs — 2026-11-16

User supplied Windows Downloads logs/{shield-shutdown,shield-bootlogs,journal}.
Latest boot is 7.3.3-shield-decoder, NOT consolidated server/poweroff profile;
command line masks Jellyfin and no Darcy PMIC handler registration is present.
Shutdown starts08:54:06 CET; capture times out08:54:26, stopped08:54:32.
Systemd reaches poweroff target08:54:32, syncs filesystems, sends SIGTERM08:54:36
and journald stops normally. No later root-readonly/PMIC completion evidence.
No root I/O error, USB-reset, panic or OOM found in this boot's kernel journal.
Capture latest.log exists (identical duplicate); script sync -f after rename is
a possible stall location, not established by logs. Do not attribute full5min
hang to the bounded capture timeout. Older archived system/user journal hash
verification FAIL, some other files PASS; keep evidence, do not delete journals.
First verification attempt failed due default temporary directory permissions;
TMPDIR=/tmp retry yields actual hash failures. Private results preserved under
build/shutdown-review-20261116. No device write, kernel change or new image.
Next: use consolidated boot-server.img via separately approved recovery flash,
confirm uname7.3.3-shield-poweroff and PMIC registration before judging that fix.
Normal boot-slot change should wait for this server-profile acceptance.

## Dashboard placement and new server startup — 2026-11-16

User verified on new deployment: uname7.3.3-shield-poweroff, Darcy PMIC handler
registered, zero failed units. Physical shutdown still PENDING; not inferred
from successful startup. User independently confirmed new SSH fingerprint.
Requested next-build UI change implemented locally: terminal immediately after
summary cards, before Network/Services and other detail blocks. Added bottom
spacing. Static unique-terminal/order assertions PASS; no runtime logic changes,
no live deployment or existing release mutation.

## Consolidated image live acceptance — 2026-11-16

PASS actual Shield7.3.3-shield-poweroff, registered PMIC handler, zero failed
units; USB /dev/sda1 ext4 root rw,noatime. Ethernet1000Mbps/full/carrier.
PASS console login/info/journal/kernel HTTP200; Jellyfin12.4.0 /health HTTP200
Healthy and public-info200. Wizard not completed: no actual media-playback claim.
Root~2.7GiB free29%used,inodes10%; /tmp256MiB empty. Journal16MiB/128MiB cap,
SystemKeepFree512MiB, rotation16MiB, runtime32MiB; no duplicate syslog forwarding.
Thermal/storage guards and shutdown capture active; NTP synchronized.
CPU/GPU41.5-45C, PLL39-42.5C, memory42.5-45.5C across samples.
Fan cooling state1/6, hwmon PWM190, reported RPM0: physical rotation/tach support
UNVERIFIED. Heavy stress deferred; do not call zero RPM a confirmed stopped fan.
No actual USB I/O/ext4 errors/panic in collected current boot logs; generic PCI
RW1C config-write warning remains. Boot fsck reports clean root.
Samba inactive by intended missing-media mount guard; no external media UUID
registered. GPU drivers absent as intended; card0 alone is not acceleration.
PASS manual shutdown-capture under12s timeout: exit0,10s,27126bytes,root:root0600.
This writes bounded diagnostic evidence only; no shutdown/reboot/flash performed.
First checks assumed rg/curl installed; both missing. Repeated with grep and
host Python HTTP requests. Existing SSH key correctly absent from fresh image;
new host key matched user's independently supplied fingerprint. Used authenticated
web API/PTYShell for checks, no persistent login key installed. Raw private logs
and known_hosts remain ignored under build/hardware-acceptance-20261116.
Next: attended actual poweroff and next-boot fsck, fan assessment before stress,
media playback/library/SSD/WiFi checks. Normal boot-slot test remains separate.

## Five-minute fan and CPU load test — 2026-11-16

PASS actual7.3.3-shield-poweroff,four CPU workers300.0s,31samples. Automatic
abort70C/inactive guard not triggered. CPU peak67.5C,GPU61.5C,PLL59C,mem58C.
Baseline CPU43C/fan2404RPM; fan reached4017RPM,cooling1->2->3,PWM190->145->125.
Tach IRQ26159->66012 by cooldown.10s after load CPU50.5C,fan2873RPM/state1.
Guard active throughout,workers stopped,zero failed units,Jellyfin HTTP200 after.
No fan/driver/clock/reboot/shutdown changes,no GPU load or long-soak claim.
Source kernel/dts/darcy.dts: invertedPWM ch3/65536ns,GPIOG0falling-edge,two
pulses/rev. Matching pwm-fan.c samples IRQ-based RPM every second. Earlier0RPM
not reproduced; exact cause unknown. No persistent fan/tach failure established.
Private receipt build/hardware-acceptance-20261116/FAN-LOAD-RESULT.json and
load-test-console.log. No ongoing load/monitor remains. Initial post-load host
HTTP attempt hit sandbox network restriction; escalated read-only retry PASS.

## Attended poweroff/restart cycle — 2026-11-16

User reports physical poweroff~15s and startup~30s; actual current kernel remains
7.3.3-shield-poweroff with registered PMIC handler. PASS USB root returned,zero
failed units,guards active,Jellyfin HTTP200 Healthy,~2.6GiB free,CPU43C.
NOT CLEAN-SHUTDOWN PASS: current kernel explicitly reports ext4 recovery required
and recovery complete before mounting root; current journald reports corrupted
system and user journals, rotating. Fsck later says clean AFTER journal replay;
that must not be misreported as no recovery. Previous journal ends at poweroff
request/D-Bus disconnect; stored shutdown capture is still manual09:18 capture,
not this shutdown. No final remount/late hook/PMIC completion log available.
Possible USB durability/shutdown sequencing/lost logging remains unresolved;
do not blame the PMIC callback without evidence (it is registered in late
SYS_OFF_MODE_POWER_OFF). No new shutdown,physical disk write or fix performed.
Private current/previous journal,kernel,info saved in
build/hardware-acceptance-20261116/power-cycle/, terminal transcript alongside.
Normal boot-slot change should wait for clean-cycle diagnosis. User timings
are observations,not instrumented service readiness/cold-boot benchmarks.

## External USB/cache shutdown investigation — 2026-11-16

Live read-only PASS: sda reports cache_type/write_cache write-through,FUA0,
manage_system_start_stop0. Boot reports NO caching mode page; write-through is
a kernel assumption,not independently verified device durability. Root remains
ext4 defaults,noatime; no explicit nobarrier. No shutdown inhibitors, runtime
watchdog1min/reboot10min. Current capture active/success,stop timeout20s.
Source sd.c only syncs SCSI cache at shutdown when WCE is set; current fallback
WCE0 can mask a device's undisclosed cache. This is a hypothesis,not proof.
max77620 callback registered SYS_OFF_MODE_POWER_OFF; no early cut action found
in reviewed patch. USB root itself does not excuse journal replay/corruption.
Do not force cache mode,inject raw SCSI/PMIC commands or move to internal storage
as a speculative fix. Next useful attended comparison: explicit journal sync
and filesystem sync before normal poweroff,retain evidence; ultimately compare
a known-good external drive while keeping identical kernel/root configuration.
No new shutdown or physical disk write performed. Initial terminal query stalled
with systemctl show paging; reran with --no-pager and per-command timeouts,all
requested outputs captured. Private evidence shutdown-diagnosis-no-pager.log.

## Synced-cycle failure and inode alias evidence — 2026-11-16

FAIL clean-cycle gate after user reports back up following explicit sync steps.
Previous journal confirms journalctl --sync request and /usr/bin/sync invocation,
but contains no later poweroff invocation/completion; do NOT assert sync finished
or normal shutdown completed from this evidence alone. Current boot again has
ext4 journal replay and journald system/user corruption rotations.
CRITICAL read-only inode result: shutdown latest.log and bootlogs current-kernel.log
are distinct non-symlink paths on same device2049/inode131081,identical SHA256,
but inode links=1. Shutdown file now has kernel text and root:systemd-journal0640,
not expected shutdown root:root0600. Separate directories have distinct inodes.
This is inconsistent namespace/link metadata; do not overwrite the anomalous
capture or repair mounted root. Preserve raw root backup and run offline fsck
against a COPY before more shutdown/load/GPU tests. Underlying cause remains
unknown: write-loss/flash/metadata damage,not proven PMIC or USB-only cause.
Private exact transcript capture-inode-review.log and synced-cycle-console.log
under build/hardware-acceptance-20261116. Live service failed-unit list still0.
No recovery/repair/physical USB write performed by agent.

User's next-build UI request: removed Recently observed neighbours rendering
and obsolete neighbour hint; active TCP connections/default routes/interface
addresses retained. Source-only; existing release/live console unchanged.
System node unavailable; Playwright bundled Node --check PASS. No added tests
for this small presentation edit.

## VIC candidate and clean deployment image complete — 2026-11-16

PASS full7.3.3-shield-vic-test Image.gz/modules build,1127stagedmodule hashes
and vermagic checks;wrapper12,732,416bytes,SHA256
5f57dae58fb0f3bfe717ad6598d60a112c5b41655fbc6651f17bed658c21f8c9.
Exact DT delta three VIC assigned-clock properties+PMIC system controller marker.
Global CAR table unmodified; board/profile scope supersedes global proposal.
155final local tests PASS47.015s. Fresh clean factory tar base hash7508d521...
verified; no deployment backup used. Rootfs archive owners/identity/log policy/
1157decoderfiles PASS; ext4,GPT and fullpartitionSHA PASS. Archive UI checks:
terminal before Network/Services and neighbour section removed PASS.
Two exact-image QEMU boots VIC+poweroff PASS,HTTP200Jellyfin12.4.0/web200,zero
failedunits,newidentity,inertdrivers,rootread-only at late hook,cleanexit0.
Readiness after guestcheck114.45/120.17s,NOT Shield boot timings.
Free2,737,950,720bytes. Real physicalVICprofile masksJellyfin/manualDRM; generic
VMcommandline verifies userspace,NOT clocks,PMIC,engineperformance or USBdurability.

Release build/releases/shield-vic-test-20261116T091728Z plus ZIP.
Rawusb-disk-vic-test.img 4311744512bytes,SHA256fcd70ef54f590188b6a393e3440655057dfe15208cabb194317116757af766fc.
Contains boot-vic-test.img,unchanged boot-server-rollback.img,matchingmodule
trees,authenticatedstockboot/recovery,manualtestdoc and checksums. ZIPCRC PASS;
physicalUSB/Shield not written. Driveracceleration remains opt-in;HEVC/encode
unproven,4Kdownloadnotrealtime,nofpsmultiplier promised. Packages retainNov14
signedsnapshot;no unrelatedpackageupgrade. Backup/repaircopy evidence preserved.
Commands: bash debian/build-vic-kernel.sh; bash debian/build-boot.sh supported-vic-test;
DEBIAN_BOOT_PROFILE=supported-vic-test bash debian/stage-modules.sh;
python3 debian/check-vic-payload.py; bash debian/build-vic-image.sh;
python3 debian/verify-prepared-vm.py <freshdisk> <evidence> --profile vic|poweroff;
python3 debian/prepare-vic-release.py. HosttoolPATH/LD used for wrapper tools.

Windows Downloads handoff PASS: shield-vic-test-20261116T091728Z.zip,
461,514,635bytes,SHA256
ee716974ac00b14e541bed1882e49fda8b54ee072c82ef275706e6fd9958a6ed.
FullWindowscopy readbackmatches.14releaseartifact sizes/SHA independently PASS.
AllVM/build/test sessions completed; no running monitor/workload remains.

## VIC clock hardware acceptance — 2026-11-16

User deployed reviewed VIC recovery payload and fresh USB image;uname confirmed
7.3.3-shield-vic-test,zero failed units,new host identity independently confirmed.
PublicHTML/JS hashes match newimage;browserrefreshresolvedoldUI. Firstboot ext4
clean,no journal recovery/corruption,PMIC handler registered,guards active.
Manual modprobe --ignore-install tegra_drm succeeded; renderD128 created.
VIC parent clk_m19.2MHz beforeprobe -> PLL_P408MHz afterprobe;89 workload-active
samples across tests confirm408MHz. Idle enable_count0,not permanentlyclocked.
No raw debugfs/registerclock writes,firmware changes,globalinstall or reboot.

Same48-frame compressed clips from earlier benchmarks,driver8a705db0... opt-in
pathalreadyinimage. First8 outputframes CPU vs VIC-download byteexact for both
1080p and4K. Three48-frame timing runs each,medianfps(range):
CPU1080p91.91(91.83-91.92),VIC42.84(42.65-42.89),detile2 38.24(37.63-38.33).
CPU4K26.25(26.07-26.69),VIC12.10(12.05-12.15),detile2 12.51(12.25-12.60).
Historical oldVIC23.9/7.3fps;CPUcontrols~92/26.4consistent. This is comparison
with historical checkpoints,not samebinary/kernel controlledclock-only A/B.
Shortwalltimingsincludeprocessstartup;NOT sustainedplayback/transcoding.
VIC nowbesttested1080pdownloadpath;4KCPUdownloadstillbelowrealtime,and CPUdecode
faster than hardwaredownload. NoHEVC,encode,zerocopy or production claim.
AllNVDECstatuscheckscomplete,errorfree,newkernelmessagesnone duringworkloads;
peak51C,thermalguardactive,tempfilesremoved,tmpfs0after.
Postcheck zero failed units,fan2170RPM,CPU44C,root2.6GiBfree,nojournalcorruption,
VICidleclockgated. Jellyfin remains intentionallymasked/inactive by physical
diagnosticbootargs;manualDRMactivationbootlocal,not addedtopersistentconfig.
Rawprivate scripts/receipts/clocks in build/vic-research/hardware-20261116/,
SUMMARY.json and repeat/RESULT.json. No remaining workload or monitor process.
The isolatedVICclock gate nowhardwarePASS;newimagepowercycle/durability still
requires separate acceptance. OriginalUSBbackup/repaircopy preserved.

## VIC 4K-to-1080p scaling and boot-time investigation — 2026-11-16

PASS isolated scaling prototype: patch0024 and decoder-vic-scale.h permit only
explicit SHIELD_VIC_HALF_TEST=1, full-frame3840x2160 ->1920x1080, separate source/
target capacity checks; mixed CPU-detile flags and other crop/resize rejected.
No advertised general VPP or production installation. Actual ARM64 allocation
mock checks reject invalid calls before map/channel/submit. Signed FFmpeg8.1.3
public headers used to build a small libavcodec/VAAPI client, not new libraries.
Official archive7138d28c... signature verified with release fingerprint
FCF986EA15E6E293A5644F10B4322F04D67658D8 (HTTPS-distributed key; owner trust undefined).
C++ client compiled -Wall -Wextra -Werror; build script reproduced final binary
byte-for-byte. Null-output benchmark retains actual CPU copies via compiler
barrier. All sources/downloads stay under ignored build; no NVIDIA download.

Hardware first8 scaled frames: luma exact to CPU nearest-neighbour, chroma
PSNR55.903/50.476dB, aggregate57.163dB. Not all-plane byte exact or filtered
quality. Bilinear/area references38.166/39.004dB. Three48-frame medians:
CPU decode+scale25.676fps/5.014CPU seconds; fullGPU download+CPUscale11.100fps/
4.101CPU seconds; VIC half-scale+small download20.475fps/1.115CPU seconds.
Last processing-only rate24.814fps excludes setup. No sustained24fps,encoding,
HEVC or Jellyfin integration claim; CPU-only remains faster end-to-end.
All GPU macroblock/status checks passed; no new kernel faults, peak48C, temp
files removed. Postcheck zero failed units,guards active,CPU42C,root2.6GiB free,
/tmp0,installed H264 driver still8a705db0...,VIC idle enable_count0.
Private receipts: build/vic-research/scale-20261116/{hardware,benchmark,SUMMARY.json}.

Boot trace on current physical first boot:4.177s kernel+38.195s userspace.
Critical Samba-account initialization33.664s; kernel-log capture24.048s includes
whole-filesystem sync. First-boot identity/key costs cannot be treated as
recurring delays. Local changes defer Samba setup/start until registered media
and replace diagnostic syncfs with bounded file+directory fsync, retaining
filesystem checks and all guards. Not applied to running Shield.
PASS159 local tests42.351s; fresh boot-optimized image offline validation PASS.
Generic ARM64 VM server profile PASS,HTTP200 services,zero failed units,Samba
startup deferred,root read-only at shutdown. VM26.982s NOT physical timing.
Registered-media SMB integration test in progress; no physical reboot or flash.
See debian/VIC_SCALING.md and BOOT_TIME.md for paths,commands and exact limits.

## Final boot-optimized image — 2026-11-16

PASS 159 local tests (71.913 s), boot-tests-complete.log. PASS fresh image
offline filesystem/ownership/identity/payload checks under
build/vic-research/boot-optimized-final-20261116. Exact-image ARM64 VM passed
Jellyfin 12.4.0/web HTTP 200, zero failed units, 2,739,216,384 free bytes, Samba
deferred until registered media, authenticated 1 MiB transfer/Unicode name,
wrong password refusal, absent-media refusal and mount-first account recreation.
VM startup 24.365 s is not Shield timing. Physical optimized boot PENDING.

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

## Profile/copy/non-IDR-I checkpoint — 2026-11-16

PASS164 local tests35.967s; ARM64 padded-plane/disjoint-copy bounds and narrow
NAL guard tests,explicit SSH opt-in gates. Actual allocation-only API check for
driver-nonidr-final PASS. Eight bilinear downloaded frames serial/copy2 byteexact.
480-frame profile:decode submit12.191s,copy5.440s,VIC1.121s,sync/map negligible;
no-download control33.907fps is not a CPU-download result.
2304-frame copy2 sustained32.321fps,windows31.950–32.646,peak47C. Same-footage
paired480 frames26.675/34.393fps serial/copy2,copy5.347/1.995s.
Three stream-copied original sections near0/40/80s:480 frames each at
33.002/34.514/33.806fps,482 validated NVDEC submissions each,no kernel faults.
First48 full-size frames/section CPU vs GPU streamed hashes exact;597,196,800
bytes/path/section,not stored on root. Private receipts profile-20261116.
FAIL original section40 driver guard after12 submissions;trace identified
non-IDR reference I with frame_num9/three refs. Separate explicit candidate
validated before480-frame runs;default driver still unchanged. Initial pixel
harness timeout caused by per-read systemctl calls;2s sampling fixed it. Missing
C++system_error include caught and corrected before hardware. No encoding,HEVC,
full conformance or image/firmware/kernel change claim. Postcheck zero failed
units,guardsactive,43C,/tmpempty,2.5GiB free,original8a705db0... DSO unchanged.

## FFmpeg integration checkpoint — 2026-11-16

PASS167 local tests36.496s,including real ARM64 libavfilter graph with mocked VA
(pixel/PTS/colour/software-output correctness,flags/vendor/interlace/crop/layout
rejection,balanced lifecycle) and two-frame CPU x264 encode. Fresh isolated
FFmpeg8.1.3 static-internal build plus signed matching Debian x264-dev headers.
Actual FFmpegGPU8frame raw output SHA95c48e77... matches earlierVIC baseline.
Real96frame Matroska H2641920x1080,24000/1001fps,6071326bytes independently
decoded with installedffprobe. Hybrid31.321fps shortfiletest,not hardwareencode.
Matched480frames:GPUTegra scale/download37.889fps;hybridCPUx264ultrafastCRF23
37.121fps/31.473CPU seconds;software20.852fps/88.114CPU seconds. Bench usesnull
muxer,source~20s,not movie/IO/network guarantee.482correctNVDECsubmissions per
GPUrun,no new faults,peak56C. Postcheck44C,guardsactive,zero failedunits,2.5GiB
free,/tmpempty,VICidle,original8a705db0... DSOunchanged.
Initial local failures:declaration ordering,hwframe-source init order,missing
wrapped_avframe decoder;corrected before final hardware. Initial CPUcontrol
loader FAIL absentlibva path;corrected CPUenvironment (HWdisabled/testflags
cleared),fresh complete comparison PASS. Private evidence ffmpeg-20261116.
Jellyfin/globalFFmpeg unchanged;NVENC not available in this kernel.

## Standard VPP and CPU-image checkpoint — 2026-11-16

PASS168 local tests46.068s. Actual ARM64 API mocks cover VPPcaps,unsupported
requests before GPU work,linear output state,caller-rectangle lifetime,CPU-image
creation with zero GEM allocations and mapped-image destruction refusal. Memory
copy tests cover padded destination planes and worker/buffer bounds. Legacy
GetImage rejection check PASS on initial VPP candidate. Generated source and
recorded build hashes unchanged/reproducible.
Installed FFmpeg standard scale_vaapi first8frames exact prior95c48e77... baseline.
InitialGPU-image readback hybrid25.803fps;shadow-only attempt25.134fps,no gain.
FinalCPU-backed VAImage path first8still exact;96frame realH2641920x1080 output
independently decoded completely.480-frame control GPUraw33.293fps,hybridCPUx264
ultrafastCRF23 31.234fps,CPU21.045fps.482validatedNVDEC and481CPUimage markers
perGPUrun,no faults,peak56.5C. Bounded subset only,not production/conformance.
Postcheck43.5C,zero failedunits,guardsactive,/tmpempty,2.5GiB free,VICidle gated,
installed8a DSOunchanged. No workload left;no global configuration or boot change.
Private vpp-20261116/SUMMARY.json and VAAPI_VPP.md identify receipts/artifacts.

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

## Bounded sessions and seek — 2026-11-16

PASS separate long-userspace build9c5098a253f54c05... with compile-time plus
runtime opt-in. Defaults2304VPP/2400NVDEC remain;long7168/7200 remain finite.
Native flag tests and actual ARM64 API mocks reach/refuse both VPP boundaries;
fresh default/long builds PASS. Hardware96-frame regression PASS with long flag
OFF. RepeatedMP4 2880frames PASS31.352fps,2886correctdecode statuses,2881CPU-image
markers,55Cpeak. RSS settles~148MiB afterwarmup;44samples,minimumMemAvailable
~2.23GiB. One5sseek PASS:two full-resolution CPU/GPU frames byte-exact,then96
encoded1080pframes independently decoded. Not movie-length or client seeking.
Rawloop attempt FAIL inputdemuxer;fixed fixturetype,not codec guards. Firstseek
FAIL monitor race at process exit;fixed /proc handling,driverunchanged.
Near-five-minute repeated-input test is still PENDING until its receipt passes.
No global/device/production Jellyfin changes. See debian/VIC_SESSION_TESTS.md.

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

## Full original H264 sample — 2026-11-16

PASS unlooped full source toEOF:2878inputframes=2878packets=2878outputframes,
2878correct/zeroerrorNVDEC submissions and2878CPU-image VPP downloads.
90.962s/31.640fps,44.5Csampledpeak,156460KiBpeakRSS. Long9cdriver,installed
FFmpeg unchanged.140MiB fixture stagedinRAM viaSCP,fullSHAverifiedonShield;
frontend cleanup receiptPASS. Null-muxerCPUx264,not fullsavedmovie quality.
SourceSHA7820d7adec27f8dc9bb6aade82f41a2b8112722d328c4d53aaaf8e64b3d86a8b.
Private build/full-h264-20261116/full-eof/RESULT.json.173localtestsPASS44.848s.
Jellyfin sessions firstattemptFAIL at disallowedStartTimeTicks onHLSsegments;
initialstart/stopand520correctdecoderstatusesPASS. Harness correctedtochoose
segmentindices;actualseekcommand+active-cancel gates remaininprogress.
HEVC hostABIcheckPASS native/ARM64 agreement andsharedH264field offsets against
workingdriver;officialNVIDIAheadercommit2ef75cf8d6cc6311625c772171834c465e0319d0,
SHA6211a3cf07e381374d81cee0b7745ebcbad8b6ef7e8fed8d903945a0a8878a73.
HEVCsize276bytes,unversionedprefix220bytes. NoHEVCfirmwareexecutionorABIclaim.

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

## 2026-11-17 — resumed checklist acceptance

PASS: `FAKEROOTDONTTRYCHOWN=1 bash debian/test.sh`: 181 tests, 43.317 s,
no skips. Retained image fallback preserves the full GPT/partition checks.
PASS: HEVC tiny Main/Main10 CPU decode and private Jellyfin static/range delivery,
byte-exact reference checks; readiness now requires actual H264 stream metadata.
PASS: quiet-proof driver ef8b84e1a6bf020a8daf7dde8efbed31a3cc0615074783bb0fa2ca8c05b41b6c,
96-frame trace-on/off decoded hashes identical, 20,771 versus 80 stderr bytes.
Only positive proof logging is gated; failure checks remain unconditional.
PASS: `test-vpp-profile-ssh.py --run-on-shield` with the guarded optional archive:
1 GiB tmpfs refused before driver load; 256 MiB transcodes/32 MiB logs accepted;
96 H264 1080p frames independently decoded, no new dmesg, cleanup true,
36.5 C sampled peak. Private mount namespaces, no global installation.
Receipts: build/quiet-vpp-20261117/{local-tests-profile.log,trace-on,trace-off,
profile-namespace}; build/hevc-20261116/live-cpu-delivery-ready/RESULT.json.
HEVC layout checks remain host/compiler evidence only. No HEVC GPU jobs,
reboots, physical writes, firmware changes or production service activation.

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

PASS full local regression: 185 tests in 42.752 s, no skips;
build/hevc-priority-20261117/local-tests.log.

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

PASS local regression: 187 tests in 59.648 s, no skips;
build/hevc-priority-20261117/local-tests-hardware-proof.log.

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

PASS full local regression after reference-state work: 187 tests in 66.196 s,
no skips; local-tests-reference-sequence.log.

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

PASS full local regression with Main10: 187 tests in72.941s, no skips;
build/hevc-priority-20261117/local-tests-main10.log.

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

PASS full local regression including fresh4K/VIC preparation:188tests in98.947s,
no skips; build/hevc-priority-20261117/local-tests-4k-vic.log.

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

PASS local regression after live routing/service update: 196 tests in101.043s,
no skips. Command: FAKEROOTDONTTRYCHOWN=1 bash debian/test.sh. Receipt:
build/live-jellyfin-20261117/local-tests.log. LAN public API HTTP200, startup
wizard complete. No reboot, flash or physical disk writes.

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

Final VM PASS: build/hevc-delivery-20261117/vm/VM-CHECK.json. Kernel7.3.3-shield-vic-test,
Jellyfin12.4 HTTP200/web200, zero failed units, free2730762240 bytes, unique SSH/
machine identity generated in disposable snapshot, clean shutdown/exit0. No
Tegra/cboot/PMIC hardware emulation. Private backup final also preserves/checks
numeric owners and modes, including directories; SQLite integrity PASS.

## 2026-11-17 — complete unlooped Main8/Main10 hardware acceptance

PASS full120.036583s/2878-frame Main8 NVDEC/VIC/CPUx264:99.420s/28.948fps,
280.86MiB peak cgroup,45C monitor peak, kernel unchanged. PASS full Main10
hardware decode:307.825s/9.349fps,373.40MiB peak,43.5C; memory median373.15MiB
(first10 after warmup) vs372.64MiB (last10). No real-time Main10 scaling claim.
24 first Main10 frames and24 mid/end frames for each depth equal CPU pixels;
Main10 low bits exercised. Input is full unlooped original H264 footage locally
re-encoded with SAO/WPP/B2/ref2/open GOP; Main10 is SDR8-bit-source conversion.
Four-reference Main10 fix remains within124723200B five-surface/128MiB budget,
unchanged256MiB GEM limit. Initial24-frame attempt failed at POC5/three frames;
fixed run PASS. Six-surface pool refuses locally. Full suite199 PASS/106.623s.
Receipts: build/hevc-long-20261117/{MAIN8_SUMMARY,MAIN10_SUMMARY,MAIN10_PIXELS,
SEEK_PIXELS,INPUTS}.json; source code and artifact hashes in product/BUILD.json.

## 2026-11-17 — compatibility/concurrency/final candidate

PASS live HLS with AAC stereo48kHz,21.3ms initial timestamp delta, externalSRT/VTT,
24s/8s/restart seeks independently decoded; zero test workers/clean kernel.
Initial run silently delegated because Jellyfin chose libfdk_aac; narrow bitrate-
only LC mapping to nativeAAC corrected it and preserved GPU/VIC routing.
PASS mixed load: one GPU-assisted transcode plus two LAN Direct Play range
clients,323601004 exact bytes/88 requests/47.94s; max API114ms/web34ms/SSH414ms.
Not a Gigabit saturation, human Android TV lip-sync or multi-transcode claim.
PASS final image offline fsck/1157 payload owners+hashes/blank identities;
ARM64 VM normal and registered-media cases HTTP200, zero failed units/clean
shutdown;1MiB SMB upload/download exact, wrong password denied and missing drive
share unavailable. Not physical GPU/power/SSD acceptance. Local suite203 PASS
in113.159s. Monitor3 unit tests and two live samples PASS; soak_acceptance=false.
Rootfs live fsck unit ConditionResult=yes/Result=success; no mounted-root fsck or
physical power changes. Media absent=>Samba inactive, Wi-Fi not associated.
Android TV session not connected at inspection; bounded32MiB Shield Validation
library prepared on live server, never baked into reusable image. No24/72h soak
started before attended final deployment. Receipts build/hevc-long-20261117/.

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

## Main10 GPU scaling — 2026-11-17

PASS: isolated identity/half-size VIC luma/chroma byte-plane probes using
TRM-documented formats. PASS:8 consecutive moving Main10 frames minimum52.956dB
Y/57.483dB UV vs CPU highbyte+area reference. PASS:24 frames after4.004s seek
exactly match continuous scaled frame hashes. PASS:Main8 prior scaled hash.
PASS:full2878-frame NVDEC/VIC28.066fps; fullNVDEC/VIC/CPUx26435.712fps,
444551168 peak cgroup bytes,46.5C, zero health errors/unchanged kernel/RAM cleanup.
PASS:209 local tests/108.799s;13 adapter tests after final package routing.
Candidate optional package7b4b6ab74762c9afc3217c93095e8834216cd0db0724aef9158292d933fb99a0
installed atomically; previousbcc5ad482862 preserved. No service restart/kernel/
clock/firmware/reboot/device write. API test initially timed out creating its
library; stale test-only entry removed, ownership-before-mutation and60s library
request timeout implemented. Repeated actual API and new exact image VM pending
at this checkpoint. Receipts:build/main10-performance-20261117/.

Final Main10 live compatibility PASS after disabling test-only image fetchers:
Direct Play byte-identical; actual HLS Main10 NVDEC/VIC1080p+AAC48k stereo,
21.333ms initial A/V offset, SRT->WebVTT,24s/8s/restart and independent segment
video/audio decode. Zero workers afterward, test library/media removed, user
Shield Validation preserved; private volatile token revoked/deleted afterward.
Image builder/offline PASS; exact new-image normal VM and virtual-media VM PASS
with zero failed units, HTTP200, unique identities, SMB1MiB byte-exact transfer,
wrong-password rejection and missing-drive share/root-fallback protection.
New release prepared under build/releases/shield-main10-vic-20261117T171417Z.
This new image has NOT booted on Shield; only its GPU userspace has live evidence.

Final mixed Main10 load PASS:1 GPU transcode+2 LAN clients,268919831 byte-exact
bytes/73 range requests/71.738s, zero workers/unchanged kernel, audio/subtitle/
seek checks retained. Worst API9.546s (responsiveness follow-up), web0.0301s,
SSH0.4365s. Token revoked/deleted, test library/media removed, real validation
library retained. Final shared-helper operator probe rebuilt and2 tests PASS.
Release rehashed/read back after docs and new concurrency evidence were copied.

## Thumbnail contention fix and initial HDR smoke — 2026-11-17

PASS real image generation with Main10 GPU HLS/AAC/SRT/seeks and2 LAN clients:
302576333 exact bytes/82requests/57.196s, sampled memory965304320 bytes, no new
memory.high events/OOM kills, LAN API max0.250629s, loopback API0.049962s,
web0.027408s/SSH0.382374s. Zero workers/kernel delta; test library/media cleaned,
real validation library retained. Token revoked/deleted. Current live logging
policy true, private rollback in /run/shield-thumbnail-policy/logging-before.json.
PASS local210-test suite before final case-preservation/HDR tests;7 resource,
13 adapter and2 HDR fixture/explicit-opt-in tests separately PASS. Final suite
running. PASS fresh regular-file image offline/config inspection and ARM64 VM.
CPU HDR neutral fixture192x192: zscale/Hable PASS [0,23,60,142,230,255], neutralUV128.
FAIL tonemapxBT2390 smoke [0,28,73,179,255,177], peak10 and100 same output; no GPU
used, kernel unchanged. No real HDR/color/metadata/performance conformance claim.
Receipts:build/reliability-20261117/.

Final full local regression PASS:213 tests/109.841s (including new resource
case-preservation and HDR fixture/explicit-opt-in tests). All new image resource
checks PASS; negative tonemapx smoke is intentionally retained as FAIL and does
not enable any HDR path. No physical USB, boot partition or firmware changes.

## Completion design audit — 2026-11-17

PASS read-only source review of stage-runtime, build-vic-image, build-rootfs,
make-usb-image, config, stage-hevc-runtime and install-hevc-runtime-ssh paths.
Confirmed single darcy-root layout, overlay/addon staging, pinned dated factory
input and HEVC versioned-symlink activation; no OS-wide transaction exists.
PASS documentation diff/link review. Docs only: no new runtime test, updater,
A/B partition, installed OS change or hardware verification is implied.
Primary RAUC basic/integration and systemd-sysupdate docs reviewed for design.

## Appliance package foundation — 2026-11-17

PASS4 behavioral package tests: byte-identical archives under differing umasks,
ARM64/root ownership/no known identity payload, path/version/duplicate rejection,
correct /usr relocation with mutable /etc mount configuration, real disposable
dpkg changed-conffile upgrade/reinstall/removal preserving operator state.
Empty-root dpkg tests deliberately bypass dependencies; separate ARM64 VM uses
real dependency enforcement. VM PASS: both packages installed/reinstalled,
16 exact legacy units adopted only in snapshot, vendor FragmentPath, packaged
storage guard runs, Jellyfin restart HTTP200, unchanged host keys/machine ID/test
state, zero failed units and clean shutdown. Not physical Shield acceptance.
Dashboard identity2 tests PASS and full Chromium Ghostty/PTY/mobile/journal/
release-card/reconnect/logout regression PASS (7 cards, no JS errors).
217-test full suite PASS/114.784s before final identity UI additions; final suite
running. No host package database, live Shield, physical USB or boot payload write.

Final full suite219 PASS/112.903s after package and identity UI changes. Cached
Playwright Node JS syntax check PASS; Chromium explicitly checks the OS profile
value against API metadata in addition to7-card/mobile/terminal/log/session gates.

## Four-package/state prototype — 2026-11-17

PASS226 full local tests/127.229s before C3 addition. PASS5 C3 state tests:
private capped state, SQLite/WAL normalized backup, exact version incompatibility,
corruption, symlink rejection, source/target preservation. Receipts under
build/appliance-20261117/{full-component-tests,state-tests-final}.log.
PASS vm-full-setup/VM-CHECK.json: all four actual ARM64 debs, real dependencies,
reinstall,17 known legacy override adoptions, credential/identity preservation,
console and Jellyfin HTTP200, zero failed units, clean QEMU shutdown.
Host RAUC signed dummy fixtures PASS valid authentication; wrong key/corruption
rejected. First native RAUC service attempt FAIL boot-slot detection because
QEMU boots vda1 rather than a loop slot; lab now explicitly supplies slotA.
First clean bootstrap FAIL after root assembly; full exception drain added and
retry running. Neither failed result is image or hardware acceptance.

Full repository entry point `bash debian/test.sh` PASS233/132.117s, including
new factory archive corruption/identity tests. Direct unittest invocation omitted
the required fixture/dependency PYTHONPATH (artifact fixture FAIL); sandbox-only
run additionally lacked fakeroot permissions. Those are retained as failed
invocations, not a passing full framework result. Signed-repository retries use
network-enabled disposable VMs; RAUC service package/D-Bus policy added after
observed service startup failure. Clean bootstrap and RAUC final VM pending.

## 2026-11-17 — RAUC VM and strict state policy

PASS build/appliance-20261117/vm-rauc-service/VM-CHECK.json, RAUC1.13 native
ARM64 QEMU: wrong key/corrupt/wrong board rejected without slot writes; valid
signed bundle installs into inactive loop-backed ext4, activeA and state marker
unchanged, candidate contents checked, next-primaryB/currentA verified. Clean VM
exit. Debian needs rauc-service for D-Bus ownership policy; reload policy before
starting the custom lab service. QEMU boot-slotA is explicitly overridden because
actual root is vda1, not a lab slot. No actual slot boot, rollback, interruption,
Shield selector or application DB transaction proof. No RAUC in appliance image.
PASS6 state tests after adding independent whitelist validation: forged snapshot
inventory cannot smuggle passwd/shadow or another unapproved path into staging.
The initial full implementation checkpoint c3621bd was pushed to main.

## 2026-11-17 — clean-root integration corrections

Confirmed native bootstrap failure: mmdebstrap restores/removes its temporary
policy-rc.d, so later unconditional unlink failed. Explicitly recreate the build
policy after mmdebstrap for chroot application installs, and safely remove it at
export. Reviewed retry running in bootstrap-reviewed using bootstrap-input-reviewed.
Factory resource review also found vendor apt/dpkg/accounting/Jellyfin transforms
must be applied to the clean root. Bootstrap kit now hashes and supplies existing
reviewed factory-only transforms and apt/dpkg policies; configure-resources uses
correct /usr vendor timer link for packaged roots. PASS8 resource tests including
vendor timer activation and existing rotation/ownership/custom-setting behavior.
C3 whitelist expanded to selected Jellyfin/Samba/iwd/SSH configuration and media
mount unit. PASS6 state tests with those paths preserved in staging. No active
restore, app account/DB migration, physical USB write or Shield changes.

## 2026-11-17 — offline account/configuration staging

PASS10 state tests: selected administrator/password-aging metadata is saved only
in private STATE.json, whole passwd/shadow/group and user private keys excluded;
selected authorized public keys captured. Different target UID/GID/name/group
mapping refuses before staging. No password/group/ownership application occurs.
Package file inventories supply old/new default hashes for conservative three-way
configuration selection: new untouched defaults retained; operator-only changes
preserved; concurrent changes require explicit merge and publish nothing. Target
root remains unchanged. C3 activation/persistent mounts/database migrations remain
pending. Receipt:build/appliance-20261117/state-merge-tests.log.

## 2026-11-17 — clean packaged factory image passes first boot

PASS bootstrap-reviewed/VM-CHECK.json: entirely fresh native mmdebstrap Debian13
ARM64 root,260 signed-repository packages, explicit hardware inputs, no factory
clone; export succeeds and VM powers off cleanly. PASS image/OFFLINE-CHECK.json:
284 package file hashes/modes/owners, fresh identity/database exclusion, ext4 fsck.
`make-usb-image.sh rootfs usb-disk-appliance` PASS GPT+whole partition hash.
PASS vm-clean-firstboot/VM-CHECK.json: exact new image boots with only paired
7.3.3-shield-vic-test modules; native FFmpeg/console dependencies pass, selected
/usr media ExecStart, unique machine ID/host keys, SSH active, web/Jellyfin200,
zero failed units,2882191360 root bytes free, clean exit. Generic QEMU only.
PASS full239 tests/127.343s (framework-state-merge.log). Server recovery payload
recheck PASS SHA230ba547c10dba55f0301180ea33e313f6474bf612b7a176a381e93f72389d9e,
unchanged kernel/firmware/hardware tree; no new device write authorization.
A separate fresh-image Samba VM now adds image/script SHA receipts and disposable
media transfer/absence checks; final private candidate packaging pending.

## 2026-11-17 — fresh-image Samba failure and correction

FAIL vm-clean-media: registration reached the separate ext4 media fixture but
could not create /etc/systemd/system/smbd.service.d/30-media-mount.conf. The old
overlay supplied the directory; package-owned vendor units do not. Fixed
shield-configure-media to create its mutable drop-in parent. Behavioral temp-/etc
registration test PASS (fake media provider/systemctl, fakeroot; no real mounts).
Full package version advanced to0.2.0~dev3; packages-dev3 rebuilt with locked
inputs. Base archive is the uninitialized mmdebstrap factory produced this turn,
not a live backup; optional explicit --factory-base validates identity/database/
package/kernel gates and records its hash plus original bootstrap receipt hash.
Native refresh/extract/dpkg/security update/sanitize/export runs in a separate
root inside QEMU. Source bootstrap remains the default, requiring no dated cache.
Bootstrap-dev3 prototype was superseded before export to correct provenance
wording and include full signed security upgrades; final run bootstrap-dev3-reviewed.
Dev2 image is not the final candidate; corrected-image Samba check pending.

## 2026-11-18 — corrected dev3 candidate complete

PASS240 local tests/134.368s (framework-dev3.log). Native verified-factory refresh
bootstrap-dev3-reviewed PASS with signed APT/no outstanding upgrades and explicit
parent factory/bootstrap hashes. image-dev3 archive284 package files, identity/
DB absence, ext4 fsck, canonical GPT and full partition hash PASS.
vm-dev3-media PASS: exact image/script SHA receipts, native runtime checks,
console/Jellyfin200, SSH, unique identity, zero failed units,2918436864 root bytes
free, one paired kernel tree; real1MiB Unicode SMB transfer hash matches, wrong
password refused, mounted-media account creation/order and absent-share/root
fallback checks PASS. Clean QEMU exit0. Generic VM only, no Tegra proof.
`prepare-appliance-release.py --image build/appliance-20261117/image-dev3 --vm
build/appliance-20261117/vm-dev3-media --bootstrap build/appliance-20261117/bootstrap-dev3-reviewed
--packages build/appliance-20261117/packages-dev3 --tests build/appliance-20261117/framework-dev3.log`
PASS: build/releases/shield-appliance-20261117T225250Z,20 artifact hashes/readback,
Windows-compatible names and archived deb hashes checked. Physical image SHA256
b3a1bc2a70eafb77cdb2661153aa18833b5b171d40b8bd1bf44ec51b797354bb.
No physical disk writes, device flashing or Shield reboot. Boot payload unchanged.
This is a fresh bring-up factory candidate; state restore activation, A/B updater,
HDR tone mapping, NVENC, source distribution and attended hardware gates remain.

## 2026-11-18 — dev3 physical root-mount failure: empty GPT arrays

User boot dump shows USB sda but no sda1. Read-only Windows inspection evidence
under Downloads/shield-usb-inspection-dev3 (private, not committed) inspected on
host. CONFIRMED primary and physical-end backup partition-entry arrays are both
entirely zero; headers/array CRCs are valid. This is an empty GPT, not evidence
that the expected root partition exists. At original image backup position an
older darcy-root entry remains (same bounds/type/name, differing partition GUID).
USB ext4 root first65536 bytes at offset1048576 match the dev3 image exactly,
including filesystem UUID. This supports intact root prefix, not whole-filesystem
health. Cause/timing of metadata replacement unverified. Old single-header fix
cannot restore empty entries. Next repair must reconstruct entries and consistent
primary/physical-end headers, with backups/dry-run/explicit physical-write approval;
alternatively rewrite verified whole image then inspect before Shield boot.
No physical writes or Shield commands performed by agent.

## 2026-11-18 — evidence-bound empty-GPT restoration prepared

User reports Etcher completed; metadata replacement timing/cause remain unknown.
Prepared build/usb-gpt-restore-dev3-reviewed from saved inspection and known dev3
image SHA. New tool Restore-UsbGpt.ps1 defaults to read-only; exact four-range
allowlist totals33792 bytes: backup entries/header then primary entries/header.
Preserves protective MBR and root, saves original metadata to native Windows
backup directory, requires full4GiB root SHA match to original image before any
write, rereads metadata, verifies every write. Known before/after states permit
safe retry; unknown/partial hashes refuse. No physical-disk commands run by agent.
PASS2 synthetic GPT tests: independent sfdisk validates both reconstructed tables,
MBR/root sentinels preserved; CRC/nonempty/root/geometry mismatches refuse.
PASS actual PowerShell7.7 Linux regular-file fixture (NOT Windows/USB): syntax,
dry-run no writes, apply33792 bytes verified by sfdisk, no-op repeat, interrupted
range resume, changed root refuses without writes, full root SHA preserved.
Receipts/logs private build/usb-gpt-restore-dev3-reviewed/TEST-CHECK.json.
Portable official runtime downloaded/checksummed under build only; startup needed
invariant globalization and build-local XDG cache/config/data, no system install.
Windows PowerShell5.1 execution/physical dry-run pending. Actual USB writes remain
explicitly gated; next user action is read-only dry-run, not -Apply.

## 2026-11-18 — user authorizes complete external USB replacement

Physical Restore-UsbGpt dry-run refused because actual4GiB root SHA differs from
factory despite matching first64KiB. No GPT write performed. Whole hash includes
unused filesystem blocks; corruption is not proven. Adapted read-only backup
helper with optional GeometryImage for captured entirely empty GPT, exact source
prefix/size gates and before/after metadata/prefix consistency. Actual PowerShell
regular-file test PASS backing up a deliberately differing4GiB root/readback;
no source writes. User then explicitly authorized overwriting USB contents, so
backup/preservation branch is no longer required before replacement.
Prepared build/usb-rewrite-dev3/write.json against known source image SHA and
31GB inspected target; full image data copied without sparse skipping, physical-
end backup GPT made consistent and MBR/primary committed last. New source image
bytes/partition geometry unchanged; only protective MBR/header adjusted to actual
disk size. Expected readback hash accounts for that normalization. No internal
Shield/Fastboot commands. Source validated before target opening; guarded USB
name/size/system/prefix checks; default dry-run, explicit -Apply for replacement.
PASS actual Linux PowerShell7.7 regular-file full rewrite: dry-run no writes,
complete normalized-image readback, independent sfdisk both GPT copies, entire
root SHA identical to source. Receipt build/usb-rewrite-dev3/TEST-CHECK.json.
Physical Windows run remains pending and belongs to user. User approval already
covers full external USB replacement; do not ask again for that same action.
After write: safely eject/reconnect and inspect BEFORE Shield boot to establish
metadata persistence. Root prefix/readback difference source-first64 hash is
expected after GPT normalization; current entries should match image and label
must be darcy-root. No agent physical disk writes occurred.

## 2026-11-18 — physical full rewrite reaches GPT readback failure

User ran authorized Write-UsbImage -Apply. Source SHA passed, data replacement
completed, complete normalized image-prefix SHA readback passed (otherwise earlier
line80 would throw), but subsequent per-GPT-range verification failed. Which
range/current physical bytes remain unknown with old generic error. No further
write advised. Next independent read-only Inspect-UsbImage uses its separate512-
byte-buffer handle to capture primary and physical-backup metadata while still
connected; distinguish actual changed sectors from writer readback behavior.
Do not infer drive failure/Windows interference yet or blindly repeat -Apply.
Writer error now reports range name/offset/expected/actual hash for future runs;
no new agent device operation. Current image on physical USB not accepted.

## 2026-11-18 — independent GPT read matches every planned byte

User independent Inspect-UsbImage after full rewrite: primary GPT CRC/array CRC
valid, entries exactly match dev3 image, label darcy-root, physical-backup header
CRC valid, root magic present. Agent inspected saved sectors and independently
hashed all3 planned regions: backup entries, backup header, primary prefix all
exactly match write.json. Expected normalized first64KiB hash9c364132... also
matches. Earlier generic writer GPT readback failure is NOT reproduced with the
independent512-byte-buffer handle; cause unproven, large sequential-buffer/raw
USB EOF behavior a lead, not confirmed drive failure. No further write advised.
User next: safely eject/reconnect then same read-only inspection; if same valid
entries/name/CRCs persist, boot USB via existing server recovery payload.
False first64k_matches_image is expected because headers/PMBR were intentionally
normalized to physical disk size. Local writer final checks now close data
handle and reopen a fresh read-only512-byte-buffer metadata handle. No agent
physical device command, no additional flash or format.

## 2026-11-18 — new packaged image physically booted; SSH login PASS

User requests login to running new version. Strict old host trust correctly
rejected changed first-boot identity. Authenticated bring-up web console read
only the public host key/build versions; offered SSH fingerprint matched that
public key. Separate ignored build/live-dev3-20261118/known_hosts established;
password login over strict SSH succeeded using FD input (not command arguments).
No authorized_keys edits, private key copying or reusable-image identity changes.
READ-ONLY HARDWARE PASS: kernel7.3.3-shield-vic-test; all four packages0.2.0~dev3;
root/dev/sda1 ext4 rw/noatime; root3.9G/950M used/2.8G available; zero failed units;
SSH/Jellyfin/web-console/thermal-guard active; wired routable address and Wi-Fi
interface down. Thermals CPU42.5C,GPU42C,PLL39.5C,memory42.5C at observed idle.
sudo-n available. Private full output/host trust under build/live-dev3-20261118.
This verifies first physical packaged-image USB/Ethernet/service boot, not GPU
workloads, real media disappearance, repeat power/storage durability or soak.
No OS setting change, device reboot, physical write or kernel flash by agent.

## 2026-11-18 — latest installed-build physical acceptance run

PASS read-only package audit/intentional SSH conffile difference, USB-root GPT
hashes/CRCs on Shield, root startup fsck Result=success; Ethernet1000full with
zero observed RX/TX errors/drops. Physical startup19.256s (kernel12.793+userspace
6.462), not controlled cboot benchmark. Current services healthy/no restarts.
PASS physical Chromium Ghostty/PTY, package identity, client panel/mobile,
current/previous/early log downloads and reconnect/logout; private screenshots.
PASS Main8 NVDEC/VIC288frames28.616fps/44C; Main10288frames26.257fps/44C.
PASS Main10 full2878frames NVDEC/VIC1080p +CPUx26434.246fps/84.039s,
peak448421888 cgroup bytes/55C; unchanged kernel, temp removed.24 seek hashes
exactly match prior accepted hardware output. Runtime/usr/lib/shield-hevc.
PASS live Jellyfin Main8/Main10 direct-byte/HLS1080p/AAC/SRT/poster/24-8-0s seek/
independent decode/cancel/cleanup; zero memory.high/OOM/HTTP failures. Main10
peak1066590208 bytes, worst loopback API58ms. Initial startup POST/User404 fixed
by required GET/Startup/FirstUser initialization before updating approved fresh
shield/shield user. No existing-account reset, no DB baked into factory.
Primary source: https://raw.githubusercontent.com/jellyfin/jellyfin/master/Jellyfin.Api/Controllers/StartupController.cs
PASS mixed Main10 HLS +2LAN Direct Play:313973332 exact bytes/85 range requests;
worst API77ms/web27ms/SSH800ms,16 health samples; zero remaining workers.
PASS bounded CPU fallback (H264, non-admitted small HEVC, unsupported hflip),
each2frames, not broad conformance. Actual service32MiB logs/256MiB transcodes
mount limits and8MiB x3 logging verified; logrotate debug parses. Physical absent
media guard/closed445 and unwriteable root underlay PASS; real SSD still pending.
PASS2-sample monitor smoke only; no24/72h claim. Android TV32MB two-clip SDR/AAC/
SRT validation library prepared with image fetchers disabled; human check pending.
Known PARTIALs: Wi-Fi scan2networks but generic NVRAM MAC, no association test;
network-based IWD randomization uses permanent MAC+SSID so is NOT a per-device
identity fix when that MAC is generic. Primary source:
https://kernel.googlesource.com/pub/scm/network/wireless/iwd/+/master/src/iwd.config.rst
Missing optionalRTL8168g firmware staged for futurebootstrap (firmware-realtek,
~19MiB installed; simulation only, not installed live or in immutable dev3 image).
One older8MiB corrupt .journal~ verified/preserved hash-matched on host; active
journals verify, remote old evidence not deleted, recurrence/power test pending.
regulator_ignore_unused intentionally explains console message; no rail changes.
Final observed rootfree2780815360,journals26206208,temps30–34C,zero failed units,
no test workers; only retained test library is Shield Validation. Latest source
regression242 PASS/126.243s. Private evidence build/live-dev3-20261118.
No reboot/flash/physical write; attended client/power/SSD/Wi-Fi/soak still open.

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

## 2026-11-18 — approved shutdown before optional HDMI deployment

User explicitly approved one shutdown. Saved current logs and canary checksum
to private build/live-dev3-20261118/bootfb-before-poweroff.log. Explicit bounded
shutdown capture and journal sync passed; `sudo -n systemctl poweroff` returned0.
Command receipt:bootfb-poweroff-command.json. Physical LED-off and next boot
checks pending. No Fastboot, flash, USB write or second shutdown executed.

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

## 2026-11-18 — documentation consolidation

Current status/acceptance rewritten as concise current-state references; prior
chronological snapshots retained under AGENT/archive with adjusted links.
README, Debian entry point, RUNBOOK, NEXT, roadmap, GPU/validation and recovery
context now distinguish deployed dev3+bootfb/live chmod from staged future image.
No new image or runtime/hardware change. Latest actual full regression remains
243tests122.021s; docs-only checks do not constitute a new software/hardware test.

## 2026-11-18 — dev4 deployment bundle built and verified

User requested a new USB-deployable bundle. Advanced full manifest to0.2.0~dev4.
Built all4 packages with unchanged hash-locked console/media/license inputs;
actual package extraction confirms capture+late-hook0755. Prepared matching
modules/firmware bootstrap kit and ran clean native ARM64 mmdebstrap (no factory
reuse) inside disposable QEMU. Signed repositories,261 installed packages,
firmware-realtek20250410-2,Jellyfin12.4+deb13/systemd257.13-1~deb13u1; sanitized
factory archive exported, clean VM exit0.
PASS284 package-file/identity/ownership checks; NIC rtl8168g-2.fw present; ext4
fsck and GPT+full partition hash. PASS243tests136.977s(local-tests.log).
PASS exact-image vm-media: Jellyfin/web200, fresh identity, zero failed units,
2862362624bytes free, one paired module tree;1MiB Unicode SMB transfer hash,
wrong-password rejection, mount/account ordering and absent-media protection.
Late shutdown marker ran with root read-only; QEMU exited0. Generic VM only.
Release:build/releases/shield-appliance-20261118T131301Z. Includes accepted
HDMI boot-hevc-server.img, matching stock recovery, scripts/packages/checks.
USB4311744512bytes,SHA3a697666087ddbda48e978924d234b91da093d5448c5c4dff8db08b327c25c5e.
ZIP459871911bytes,SHA6dc4d23ec8dd0516d04f638185bd63bcc9023fd9b63f9484c6f34057f3c43554.
Portable PowerShell initially could not start (missing ICU/cache permissions);
required runtime env/invariant globalization and normal cache access fixed host
launch, then all bundle hashes PASS. ZIP CRC PASS; Windows Downloads ZIP copy
SHA readback PASS. No physical USB writes or live Shield changes/shutdown.
New factory image does not contain current Jellyfin DB/media/login keys; back up
before replacement. Kernel/boot matches already running HDMI payload, so no
additional flash needed there. Shutdown write durability remains explicitly OPEN.
Private receipts:build/appliance-20261118/BUILD_PLAN.json,RELEASE.json,logs and
bootstrap-native/vm-media; current live root stays dev3. No full atomic updates.

## 2026-11-18 — main README quick-start guide

Added hardware/host/recovery requirements and four-step bundle/source setup,
external USB imaging, guarded recovery-only payload installation and first-login
Jellyfin/Samba/verification guidance. Distinguishes fresh factory replacement
from state migration, existing matching payload from unnecessary reflashing,
inspection from full readback, and attended boot from automatic Linux startup.
No actual install/flash/disk write executed. README relative links and git diff
whitespace checks PASS; documentation-only, full test suite not repeated.

## 2026-11-18 — GitHub Actions CI foundation

User requested build/verify workflows and final-image artifact publication;
selected private GitHub release for reviewed external inputs. Added source CI
(PR/main/manual/reusable) and trusted-main image workflow. Actions pinned to
official immutable checkout/upload v7 commits, read-only token permissions,
no PR secrets/self-hosted runner, success-only image allowlist; failure phase
reports exclude SDK/raw VM logs. Dependabot tracks Actions updates.
Prepared private build/ci-inputs/shield-ci-inputs.tar.gz (1162 files), SHA256
279a80a3248208b29282f891b98d89ec7a7fe4608bbe8745413e15d222a3aee1.
Committed lock pins data hashes and hardware/component source fingerprints;
hydration rejects links/traversal/extras/missing/hash mismatch. Kit contains
paired kernel/modules/boot/firmware, six locked components and sanitized factory
VM builder; no stock recovery/live device backup. OS/packages rebuilt in CI,
hardware/media binaries imported explicitly, not a source-only claim.
PASS actionlint1.7.12 and shellcheck;9 new boundary/workflow tests. Existing
full-cache suite252tests143.003s PASS. Clean-cache probe initially failed missing
public VA headers, then HTTP test depended on cached Ghostty WASM. Declared VA
headers in CI installer and made HTTP unit fixture explicitly minimal valid
WASM (real Ghostty remains separate browser/VM acceptance). First pipeline also
leaked DEBIAN_OUTPUT_DIR into temporary fixture roots; fixed per-phase env.
Clean checkout250tests22.607s PASS,63 documented optional skips. Matching kernel
config, package build and bootstrap kit PASS; clean QEMU bootstrap IN PROGRESS
under build/ci-integration. No live Shield/USB/Fastboot action.
GitHub image activation still requires owner settings documented in debian/CI.md:
SHIELD_CI_INPUTS_REPOSITORY,SHIELD_CI_INPUTS_TAG,SHIELD_CI_INPUTS_TOKEN. No token
requested in chat or committed. Remote CI and full integration pending.

## 2026-11-20 — GitHub Actions continuation

PASS local isolated dev4 pipeline through publication staging, ext4 fsck and
exact-image ARM64 VM checks (image SHA256
dd1455c860d5d19fc9c0b79f9557968e891b7a2fa063786d982de25db0f45219).
`sha256sum -c SHA256SUMS` passed for all nine staged files. `actionlint`,
three workflow unit tests with PyYAML, and `git diff --check` passed.
Pushed `f953552` to origin/main. Unauthenticated Actions API returned HTTP 404.
Hosted source result, private release/tag setup and hosted image upload pending.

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

## 2026-11-23 — HDR and encoder research

- PASS ARM64 QEMU: all 877 nominal limited-range PQ codes stayed monotonic
  with zscale and tonemapx Hable. FAIL tonemapx BT.2390 at tested peaks 10
  and 100 in full and limited range. PASS live Hable neutral-patch smoke.
- PASS bounded CPU HDR10 output format on 90 frames: 1080p x264, limited-range
  BT.709. FAIL real-time 4K60 screen at 11.52 fps. Synthetic filter-only
  measurement 38.24 fps. Source published SHA256 verified.
- FAIL physical NVDEC admission on the original clip (scaling lists enabled).
  PASS physical decode-only on the single-slice, no-matrix 4K PQ re-encode.
  24/24 planar 10-bit frame hashes matched CPU, NVDEC time positive, VIC zero,
  unchanged kernel log. No global Jellyfin toggle or media-library changes.
- PASS host inspection of L4T 32.7.6 encoder dependencies using dpkg-deb,
  readelf and strings. Vendor stack requires legacy `/dev/nvhost-msenc`.
  Hardware encoding remains pending. Private receipts under
  `build/hdr-investigation/` and `build/nvenc-research/vendor-32.7.6/`.

## HDR decoder and scaling candidate

- PASS 24/24 unscaled 4K HDR10 frames matching CPU with default scaling lists.
- PASS scalar/ARM64 NEON tiled P010 2×2 average and partitioned readback. Physical
  exact 1080p 10-bit downscale passed 24/24 independent frame hashes.
- PASS both-byte VIC native-size synthetic identity and at most three codes
  error on synthetic 4K downscale. Eight real HDR frames max error Y/U/V
  3/2/2, no kernel changes. PASS 24+24 SDR VIC frames matched installed output.
- PASS bounded pipeline output format at 21.78 fps. FAIL real-time 24 fps on the
  tested 4K60 source. Actual Jellyfin HDR and hardware encode pending.

PASS optional pinned Jellyfin tone-map patch recipe and tagged add-on.
Physical 300-frame retimed 4K PQ24 with AAC: MP4 26.73 fps and HLS 26.57 fps,
1080p24 limited BT.709, relative VPTS within 0.1 ms. Independent decode of
seven HLS MPEG-TS segments PASS, kernel unchanged.

## 2026-11-24 — NVENC native attempt and output bounds

PASS native and ARM64 QEMU ABI reconstruction checks,
vendor/staged firmware byte equality and 256×256 core buffer planning.
FAIL live NVENC availability, native channel returned ENODEV and installed
FFmpeg reported missing libcuda.so.1. NVDEC channel open/close control passed.
No engine commands, kernel changes or encoded frame were produced.

PASS host tiled input/padding and fixed-IDR setup range checks. Readiness-only
DRM aggregate compiled and linked with DMA and channel guard checks.

## 2026-11-24 — NVENC Falcon readiness bundle

- PASS native and QEMU ARM64 C ABI checks for colocated motion record size,
  static picture mode and slice index bit positions. PASS 21 focused tests
  with the final generated DRM source. Tests cover full picture coverage,
  one-slice completion, selector bounds and disjoint DMA cleanup paths.
- PASS build `readiness-kernel-final`, including 28-object DRM aggregate
  compile/link, AArch64 kernel build and built-in parameter checks.
- PASS `boot-nvenc-readiness.img` 12,791,808 bytes, SHA256
  `64c7e34c1c1044252d1b99d3b4e3f01860423c20e2a09be83ad80a72f5a27b7c`.
  Verified DT model and node state, firmware bytes, exact FIT extraction
  and reused U-Boot wrapper. PowerShell manifest verification passed for
  all six listed artifacts.
- PASS generic ARM64 QEMU diskless boot of the exact packaged kernel and
  cpio. The init reached its terminal incomplete result as expected without
  an NVENC device. Receipts under `build/nvenc-research/readiness-vm-final`.
- PASS regression suite, 255 tests with six skips, using the final bootstrap
  and optional HDR build. See `build/nvenc-research/readiness-final-suite.log`.
- PENDING physical recovery boot, HDMI output, Falcon idle and PM suspend.
  PENDING native H.264 output. No Shield or physical storage was changed.

### Shield hardware result

PASS user-supplied HDMI photo of the RAM-only readiness diagnostic:
`NVENC Falcon startup and idle observed`, `NVENC runtime PM suspend after
check: 0`, and the final PASS marker. NVENC joined IOMMU group 1. The XUSB
firmware and wireless regulatory database were absent from the diagnostic
initramfs. No encoder submission or Debian rollback is shown in the capture.

PASS post-rollback network check, with a matching pinned SSH host key and
HTTP 200 from Jellyfin `/System/Info/Public`. The user confirmed boot.
PENDING kernel, root mount and failed-unit checks because SSH rejected
the available login identity.

### First IDR preparation

PASS SHA256-pinned R32.7.6 Unicorn replay of all four creation-default
records, inter-frame predictor handle rotation, and initial IDR method
0x1cb. The recorded vendor allocator requests 16,384 and 3,584 bytes at
256×256 and 130×74. Two runs were byte-identical, and unpinned input was
rejected before creating output. PASS native/AArch64 C ABI and 21 focused
NVENC tests. Evidence under `build/nvenc-research/first-idr-dma-final`.
PENDING feed-time contents and physical DMA. No encoder job was submitted.

### First IDR feed replay and acceptance preparation

- PASS pinned vendor ARM64 replay of the feed-time tables and 14 method
  arguments. Byte-identical receipts on repeat. QP 27 changes only the
  expected slice byte compared with QP 28. All ten relocations match the
  host IOVA plan, including shared UV and disjoint reconstruction.
- PASS native/ARM64 ABI probe and 21 focused NVENC tests. PASS independent
  software decode of one x264 fixture at QP 28 with simulated completion.
  Wrong dimensions, duplicate IDR, truncation and error completion rejected.
  Separate SPS/PPS decoded to the same hash, and only the device bytes
  counted toward the completion range.
  Receipts under `build/nvenc-research/idr-output-check`.
- PASS regression suite, 255 tests with six skips. See
  `build/nvenc-research/idr-feed-suite.log`.
- PARTIAL dev3 soak. Retained `samples.jsonl` has 340 samples over 5 h 39 min
  with one boot, HTTP 200 throughout, no alerts and no reported GPU faults.
  The evidence does not cover a complete 24-hour or 72-hour run.
- PENDING physical encoder job, DMA direction confirmation and readback.

### First IDR picture and rate-control setup

- PASS byte-identical repeat of the pinned ARM64 initialization, feed and
  constant-QP command replay. At QP 27 the three picture QPs and slice QP
  change as expected relative to QP 28. Full setup SHA256
  `b3c64bd216d277464e67c163cce149bdb72128f0b244c3a5609e72573eec05c5`.
- PASS 4:2:0 capacity replay on three sizes across the 32 KiB floor.
  PASS native and QEMU ARM64 header/RC ABI and 22 focused NVENC tests,
  including rejected conflicting surface, SPS/PPS, reference and QP state.
  Receipts under `build/nvenc-research/idr-cqp-final`.
- PENDING driver-owned submission, physical DMA and actual output. The
  running Shield was left untouched.
- PASS independent vendor graphics method-packer replay. All 42 method
  body words, ten relocation slots, offsets and shifts matched using mock
  IOVAs. PASS software IDR control still decodes with the corrected limit.
- PASS regression suite, 256 tests with six skips. Receipt
  `build/nvenc-research/idr-cqp-falcon-suite.log`.

## 2026-11-24 — Internal eMMC migration

- PASS inventory and boot inputs. Saved a04 Linux evidence shows 33 eMMC
  partitions and 12,195,347,968 bytes of Android UDA. The candidate enables
  the Tegra MMC controller and builds in MMC, GPT and ext4. The isolated
  FIT DTB edit changed only the root argument. Authenticated stock 9.2.4
  LNX matched the retained partition prefix.
- PASS capacity and QEMU ARM64 checks. The dev4 root was resized to the UDA
  geometry, passed read-only fsck, and mounted as virtual UDA ext4 using
  `7.3.3-shield-vic-test`. Zero failed units, Jellyfin and web console
  HTTP 200, 10,239,205,376 bytes free, read-only root observed during late
  shutdown, and QEMU exit 0. Receipts under
  `build/internal-storage-review/vm/`.
- PENDING Shield eMMC root boot, cboot normal-slot and Android rollback
  tests, and repeated poweroff durability on physical eMMC.

## Local eMMC candidate packaging

PASS `dumpimage` and `unpack_bootimg` round-trip comparison in
`build/internal-storage-review/emmc-candidate/`. The compressed kernel,
initramfs and U-Boot match the USB reference and its header fields agree.
The only semantic DT difference is the root argument. PASS read-only
`e2fsck`, `debugfs` fstab check, byte comparison against the booted
QEMU fixture and `sha256sum -c SHA256SUMS`. The repeat VM run with a
dedicated filesystem UUID used the same kernel and initramfs bytes as
the FIT, reached both HTTP endpoints and powered off cleanly. Receipt
under `build/internal-storage-review/uuid-vm/`. PENDING physical boot.

## GitHub Actions pause verification

PASS byte comparison of both paused YAML files against the active
definitions before the move, explicit `actionlint` validation, and three
workflow trust tests using the local PyYAML dependency.

## Internal deployment transport and device preflight

- PASS read-only SSH inventory. P2894-0050-a04, UDA p33 exactly
  12,195,347,968 bytes at LBA 6,958,272, 512-byte logical sectors, no
  mounts/holders, and root on USB. eMMC life-time estimates `0x01 0x01`,
  pre-EOL `0x01`. Rescue tools present, including Python `lzma` in place
  of the absent standalone `xz` command.
- PASS candidate checksums and read-only fsck. Unpacked both boot wrappers
  and confirmed their separate GPT root labels and enabled eMMC.
- PASS compressed regular-file rehearsal, complete SHA-256 readback and
  read-only fsck. The transport includes 3,584 zero bytes past the ext4
  image boundary. The Python LZMA stream gave the same full UDA digest.
  PASS the manifest verifier in portable PowerShell. Receipts are in
  `build/internal-storage-review/deployment-kit/`.
- PENDING physical LNX/SOS/UDA trials and power-cycle durability.

## Attended normal LNX boot

PASS Windows bundle verification and read-only Fastboot checks. Boot and
recovery each report `0x1980000`, userdata `0x2d6e63e00`, and maximum
download `0x02000000`. The user flashed the same verified USB payload
to normal boot twice, both successful. PASS booted USB root `8:1` ext4
read-write with no failed units. SOS and UDA were untouched in this step.

## SOS observation during the attended eMMC migration

The supplied photos show Debian reaching tty1 with 1 Gbps full-duplex
Ethernet, systemd early userspace, and a separate RAM-only NVENC readiness
diagnostic that passes the Falcon idle/runtime suspend check. The photos
do not identify the menu selection for each boot. Read-only SSH to the
last known address returned no route, so the current SOS partition
contents were not independently read. SOS-to-USB acceptance is pending.

## Attended SOS USB recovery

PASS Step 3 reports matching kernel, `darcy-root` on ext4 USB `8:1`,
and zero failed units. Read-only SSH hashed the 12,732,416-byte LNX
and SOS prefixes, both matching `boot-usb-rescue.img`. The current SOS
does not match the RAM-only encoder diagnostic. UDA remains idle at
the expected start and size. No writes were performed.

## Attended eMMC write and verification

PASS compressed archive checksum on the Shield before the write. The
user ran the approved guarded writer from USB Debian. It wrote exactly
12,195,347,968 bytes. Full UDA SHA-256
`208bfc834f6d2a12b5839e92cf4cd432116b598b469ef9cafdf9ae8c39e478bc` matched
the transport receipt. PASS `e2fsck -f -n`, all five passes. Physical boot
from UDA remains pending.

## Attended internal root through recovery

PASS verified eMMC trial payload flashed to SOS on native Windows
Fastboot. On the first physical eMMC boot, the user reported matching
`findmnt` and `lsblk` device number `259:1` for UDA, ext4 `rw,noatime`,
zero failed units and 9.6 GiB available. PENDING HTTP checks and
normal-slot eMMC boot. The eMMC trial did not change LNX.

## Physical eMMC service readiness

PASS user-reported wired IPv4, `systemctl is-active ssh jellyfin`, and
loopback checks for Jellyfin `/System/Info/Public` and dashboard HTTP 200.
Jellyfin 12.4.0 reported the first-start wizard incomplete, as expected
on a clean deployment. Normal eMMC startup and durability remain pending.

## USB rescue after the physical eMMC trial

PASS approved SOS restoration. The recovery boot mounted USB
`darcy-root` read-write and left UDA unmounted. Zero failed units.
Read-only SHA-256 of the image-sized LNX and SOS prefixes matched
`boot-usb-rescue.img`.

## Normal eMMC startup after promotion

PASS attended normal boot with USB disconnected following LNX approval.
`findmnt` and `lsblk` confirmed writable ext4 on UDA `259:1`.
`systemctl --failed` had zero entries. SSH and Jellyfin were active,
and the Jellyfin public API returned a healthy response in first-run
state. PENDING repeat reboot, cold starts and filesystem persistence.

## Controlled eMMC reboot

PASS user-approved ordinary reboot with a different boot ID,
`/dev/mmcblk0p33` mounted as ext4 `rw,noatime`, zero failed units, and
active SSH and Jellyfin. The baseline and post-reboot kernel log
queries returned no matching ext4 recovery, MMC or I/O errors.
An ordinary reboot does not exercise physical poweroff.

## eMMC canary and subsequent startup

PASS matching synced canary checksum, a changed boot identity, writable
UDA ext4 root and no filtered ext4/MMC/I/O kernel errors in the
reported boot. PENDING confirmation that the LED went out on its own
and the user manually powered the unit back on. This evidence alone
does not distinguish a cold start from an ordinary reboot.

## Confirmed first cold poweroff on eMMC

PASS user-confirmed green LED went out by itself before manual
power-on. New eMMC boot ID, ext4 read-write, matching canary and clean
targeted storage log were already reported. This is one cold cycle.

## Repeat eMMC cold cycle — poweroff requested

PASS authenticated web-terminal preflight and systemd acceptance of
one `systemctl --no-block poweroff`. The dashboard timed out afterward.
Physical poweroff and post-start persistence need attended evidence.

## Repeat eMMC startup after web-console poweroff

PASS authenticated terminal showed a new boot identity and ext4
`rw,noatime` on UDA, with no USB disk, exact canary match, no failed
units, and Jellyfin API HTTP 200. Current boot log had no matching
storage or journald corruption messages. Previous shutdown capture
service stopped successfully. PASS all three journal files, including
the archived system journal, under `journalctl --verify`. The second
physical LED-off observation remains pending.

## Physical eMMC durability checkpoint

PASS the second autonomous LED-off observation. Together with the
post-start canary and journal verification and the earlier manual
cycle, this completes the attended two-cycle cold-start check.

## eMMC soak startup

PASS authenticated console check for UDA ext4 and Jellyfin status.
PASS the pinned SSH monitor smoke run with two samples and zero
alerts. STARTED 24-hour read-only baseline on internal eMMC. First
sample healthy. Full-duration receipt and workload coverage pending.

## NVENC Host1x gather and mapping contract

PASS two byte-identical vendor replays and comparison against all 44
mock-IOVA gather words. PASS 24 focused NVENC tests with the final
readiness source fixture. Guard admission rejects wrong permissions,
alignment, geometry, reserved syncpoint and adjacent guard overlap.
PASS 268 tests in the full local suite with the hash-matched HEVC and
NVENC fixtures. PENDING physical DMA permissions, completion/timeout and hardware output.

## NVENC Falcon reset probe

PASS 25 focused NVENC checks and 269 full local tests. The generated
reset helper preserves reset ownership on acquire failure, pulse
failure and success in the mock. PASS ARM64 kernel build, FIT component
round trip, a04 reset binding, disabled eMMC and PowerShell manifest.
Default readiness packaging still omits the reset flag.
Extracted kernel/initramfs ran under QEMU virt and correctly reported
INCOMPLETE in the absence of NVENC. No Shield test ran.
PASS synthetic selector propagation from NvMedia through TVMR in both
H.264 wrappers. The real application selector is unverified.

## Attended reset probe preparation

PASS checksums on the Windows copy of the complete reset bundle and
live read-only comparison of the LNX and SOS image prefixes against
the eMMC and USB rescue artifacts respectively. No reboot or flash.

## Extended soak monitor storage checks

PASS four focused tests for storage messages, root changes, partial
service failures and explicit SSH access. PASS two read-only samples
on the live eMMC root, `mmcblk0p33` writable, zero storage messages,
Jellyfin HTTP 200 and zero alerts. PASS 270 full local tests. This smoke check ran alongside the
original 24-hour monitor and did not restart or replace it.

## NVENC first-frame capture controls

PASS four single-frame checker regressions. Independent FFmpeg software
decode of the CPU control passed the validated window within the
100,864-byte synthetic raw allocation. The raw, trimmed and
separate-SPS/PPS decode hashes matched. PASS 274 full local tests.
PASS rejection of out-of-bounds completion and swapped
chroma. Software-control Y/U/V PSNR 47.154/56.408/56.258 dB. Hardware
output remains pending. Private fixtures and receipts:
`build/nvenc-research/first-frame-test/`.

## NVENC first-frame guarded DMA

- PASS ARM64 Tegra DRM compile and link, and complete ARM64 `Image.gz` build.
  PASS the `boot-nvenc-dma.img` bundle and its FIT/wrapper component checks.
  Image is 12,793,856 bytes and SHA256
  `8f10d234e6cc8077d1524690ea23689f9aba47cf8ecfb191fb1ce930cdcfe01a`.
- PASS compiled host tests for eight simultaneous windows, both guards,
  matching replay lengths and permissions, wrong domain, IOVA exhaustion,
  map rollback and short unmap retaining its backing allocation. PASS all
  276 local suite tests. Receipts under `build/nvenc-research/guarded-dma-*`.
- PASS ARM64 QEMU negative control. The exact packaged initramfs boots
  and reports INCOMPLETE on `virt` without an NVENC device.
- PENDING Shield Falcon reset, IOMMU translation/guard checks, completion
  selector timing, DMA submission and first native encoded bitstream.

## Fixed IDR command preparation

- PASS 31 focused NVENC tests, including all 44 command words compared
  against the vendor replay, selector/syncpoint bounds and cleanup when
  a fixed input is unavailable.
- PASS full ARM64 kernel build and exact fixture/FIT/wrapper verification
  for `boot-nvenc-idr-prepare.img`, 12,806,144 bytes, SHA256
  `4587b97e013690194216e5a6e4e7c6d4b616422cd8252b31c623009d71a37cc2`.
- PENDING Shield preflight and encoding. Preparation issues no Host1x job.

Windows copy of `shield-nvenc-idr-prepare` verified with
`Verify-Session.ps1 -Directory` and the pinned diagnostic hash.
Read-only live SSH confirmed `7.3.3-shield-vic-test`, writable UDA
root, zero failed units, Host1x runtime active, and disabled NVENC.
PENDING exact SOS test and restore approvals after the eMMC soak.

## Surround audio candidate

- PASS 15 HEVC adapter/launcher tests, including exact channel/bitrate
  preservation and fallback for selected unsupported audio decoders.
- PASS QEMU ARM64 HLS AAC 5.1/7.1 and AC-3 5.1 from AC-3 and E-AC-3.
  Independent PCM decode and per-channel tones verified channel order,
  including 60 Hz on LFE. Receipts under `build/surround-audio-check/`.
- PASS dev5 package assembly and readback of both adapter sources,
  with the exact dev4 HEVC FFmpeg binary preserved.
- PENDING Android TV receiver and passthrough acceptance. No deploy.

## Canonical dev5 surround staging

PASS 15 adapter tests, three appliance component tests and default full
package assembly. All four canonical dev5 packages match the reviewed
surround candidate byte for byte. PASS bootstrap kit input hash readback
under `build/surround-next-image/bootstrap-input/`. Hosted SDK validation
fails on existing source inventory drift. The local build used the
package recipe's component hashes and bootstrap kernel/module/firmware
checks. No disk image or Shield deployment was performed.

## Dashboard media upload

PASS 12 web console tests including authenticated streaming above the
JSON request limit, exact bytes, duplicate names, traversal, symlink and
unavailable or changed drive. PASS Chromium selecting a destination and
uploading two files in sequence. PASS three package component tests and
dev6 bootstrap kit hash readback. Local receipts are under
`build/dashboard-upload/`. Physical media SSD check pending deployment.

## HDR10 Jellyfin route

PASS 16 adapter tests and selection from the real retimed HDR10 FFprobe
metadata. PASS exact Hable filter on two frames in ARM64 QEMU, 1080p
limited-range BT.709. QEMU exercised the CPU filter with software-scaled
input. Earlier physical CLI HLS processed 300 frames at 26.57 fps on
one nominal 24 fps fixture. PASS final dev7 package and bootstrap hash
checks. PENDING Jellyfin HLS and actual Android TV playback.

## Nested dashboard destinations

PASS all 12 web console tests, including nested folder creation and
upload, duplicate names, and traversal and symlink rejection. PASS
Chromium creating two folders, going up, reopening a child, and
uploading two byte-verified files. PASS hash readback of the standard
dev8 and optional HDR dev9 bootstrap inputs. Receipts under
`build/nested-media/`. Physical SSD acceptance remains pending.

## RAUC durable trial selection

PASS four host tests including interruption immediately before and after
atomic metadata replacement, stale confirmation and invalidated slot
selection. PASS signed RAUC inactive loop slot install in ARM64 QEMU
with wrong-key, wrong-board and corrupt bundle rejection. PASS simulated
boot identity turnover, rollback, confirmation and persistent marker
preservation. QEMU exited 0. Private receipts under
`build/atomic-updates/`. PENDING actual A/B root boot, physical power-loss
durability and application database rollback.

## A/B cold boots and SQLite isolation

PASS kernel boot IDs and actual root block identities for A/B/A/B/B.
PASS schema 1/2/1/2/2, original DB hash and both root image hashes.
The host killed QEMU on the first B attempt. The next guest replayed
the state disk's ext4 journal. Read-only fsck passed after the completed
run. Receipts under `build/atomic-updates/root-boot-isolated/`.
The databases were synthetic and the roots were minimal fixtures.

## HDMI boot console validation

- PASS `debian/prepare-boot-console.py` generated both local Android/FIT
  payloads. It compared the root selector, complete FIT content, non-bootargs
  DTB properties, Android headers, U-Boot, kernel and initramfs. Digests and
  resulting boot arguments are in `build/boot-console/reviewed-payloads/BOOT-CHECK.json`.
- PASS ARM64 QEMU serial boot with the same console arguments. The guest reached
  login, reported kernel console threshold 5, retained the Linux version
  diagnostic in dmesg, printed ANSI green systemd status using unit descriptions,
  and powered off. The host normalized serial carriage returns before checking
  the saved log. This run did not emulate the Shield HDMI framebuffer.
- PASS Debian trixie PSF2 inspection. `console-setup-linux` provides the
  Lat2 Terminus PSF with width 12, height 24 and 256 glyphs. `fonts-terminus`
  supplies the companion font family.
- PENDING Shield visual acceptance and deployment. The only live check was a
  read-only framebuffer query during the ongoing eMMC soak.
- PASS all 9 appliance component, ownership and image fixture tests. The full
  host suite ran 273 tests with 8 skips and 2 errors in the existing HEVC
  addon packaging and NVENC IOMMU-detach fixtures. See
  `build/boot-console/local-tests-host.log`.
- PASS deterministic restaging. Both boot payloads and the JSON receipt were
  byte-identical on an independent repeat.
- PASS native ARM64 dev10 factory refresh with 268 packages and a clean QEMU
  exit. The exported root contains the enabled console-setup unit, the exact
  cached 12×24 Terminus font and the vendor tty1 drop-in ordered after
  console-setup. See `build/boot-console/final-factory/FONT-CHECK.json`.

## Integrated signed update rehearsal

- PASS `build/atomic-updates/appliance-run-4/APPLIANCE-UPDATE-CHECK.json`.
  One network-isolated ARM64 QEMU process booted full dev4 and dev10 appliance
  roots across five kernel boot IDs. Jellyfin 12.4.0 passed `/health`,
  `/System/Info/Public` and SQLite quick checks on healthy boots. The first B
  trial returned connection refused, A's original database hashes matched
  before restoration, and RAUC mark-good persisted through the final B reboot.
- PASS A's raw image stayed byte-identical, B matched the signed payload
  digest, and `e2fsck -fn` passed on the shared state image after shutdown.
- PASS four RAUC boot-store unit tests and the bare/prefixed serial receipt
  check. The full `debian/test.sh` run completed 284 tests with five skips
  and the two existing HEVC packaging and NVENC IOMMU-detach fixture errors.
  See `build/atomic-updates/appliance-project-tests.log`.
- PENDING actual Jellyfin version migration, watchdog reset, interruption
  while writing a slot and Shield acceptance.

## Dashboard summary layout

- PASS Chromium with the local console backend and current static assets. All
  seven cards had the same top edge and equal widths within rounding at 1280,
  1024 and 751 px. At 390 px the cards used two columns without page overflow.
  Ghostty, the real shell, boot log downloads, reconnect and sign-out passed.
- PASS dev10 ARM64 appliance component assembly. The packaged console stylesheet
  was compared byte for byte with the source using `dpkg-deb`, `tar` and `cmp`.
- The full `debian/test.sh` run completed 284 tests with five skips and
  the two existing HEVC packaging and NVENC IOMMU-detach fixture errors.
  See `build/web-console/card-layout-project-tests.log`.

## Dashboard theme verification

- PASS Chromium sign-in, green keyboard focus, green Ghostty cursor and a
  real shell command. The terminal fitted desktop and phone viewports and
  the seven-card desktop and two-column phone layouts still passed.
- PASS palette contrast calculations. Body text on panels was 15.25:1,
  muted labels were 8.11:1, and dark text on green buttons was 12.38:1.
  See `build/web-console/green-theme/contrast.log`.
- PASS dev10 ARM64 assembly. Both packaged static assets matched source.
- The full `debian/test.sh` run completed 284 tests with five skips and
  the two existing HEVC packaging and NVENC IOMMU-detach fixture errors.
  See `build/web-console/green-theme-project-tests.log`.

## Refreshed codec fixtures

- PASS rebuilt the ARM64 HEVC FFmpeg parser and runtime together with
  `build-ffmpeg-hevc.py --vic-main10 --no-promote`. The generated addon passed
  source, artifact, archive and member hash checks. QEMU user mode decoded one
  192×192 Main8 frame (55,296 bytes) and Main10 frame (110,592 bytes) in software.
  Both frames were byte-identical to the previous FFmpeg build's software output.
- PASS regenerated NVENC with `prepare-nvenc-bootstrap.py`. It compiled and
  linked 28 objects, and all five bootstrap checks passed. The teardown test
  covers allocation guards and all release paths before IOMMU detach.
- PASS the full `FAKEROOTDONTTRYCHOWN=1 bash debian/test.sh` run with the
  refreshed default fixtures. See `build/codec-fixture-refresh/project-tests.log`.

## Codec build refactor verification

- PASS fresh ARM64 HEVC builds in `build/codec-refactor/full`, `reuse`
  and `hdr`. Generated decoder files and the compiled runtime matched the
  previous SDR build. Runtime-only mode preserved the FFmpeg binary.
- PASS deterministic addon archives at umask 022 and 077, legacy receipt and
  payload compatibility, two exact ARM64 software decode frame comparisons
  and one ARM64 software HDR-to-SDR frame through the optional tonemapx filter.
- PASS `build/codec-refactor/nvenc-final` compiled and linked 28 objects. The
  generated patch matched the previous integration, all five bootstrap
  checks passed and a malformed saved output path was rejected before compile.
- PASS full `debian/test.sh` with the rebuilt fixtures, 286 tests and three
  skips. See `build/codec-refactor/project-tests.log`.

## Refactored codec hardware validation

- PASS `build/shield-hardware-validation-20261125/HARDWARE-CHECK.json`.
  Ran `benchmark-hevc-ssh.py` against `build/codec-refactor/full` for one
  4K Main8 and one 4K Main10 frame in each of decode and VIC modes. Both
  full-size frame hashes matched their software references. Telemetry
  recorded NVDEC in all runs and VIC in both 1080p runs.
- PASS 24- and 120-frame HDR runs with `build/codec-refactor/hdr`.
  Hardware NVDEC and VIC were active, with CPU tonemapx and x264 producing
  limited-range 1080p BT.709 H.264 plus AAC. Video frame timestamps matched
  the source. The 120-frame run completed in 4.827 s (24.86 fps), and the
  hottest sensor read 47.0 C immediately afterward.
- PASS same eMMC boot and healthy Jellyfin afterward, unchanged boot and
  rescue prefixes, and no current-boot block or ext4 errors detected.
  Verified the staged Windows NVENC diagnostic and rollback files.
- PENDING physical NVENC reset, guarded IOMMU mapping and IDR preparation
  in the approved recovery slot. The preflight diagnostic submits no frame.

## Attended NVENC IDR preparation

- PASS operator reported the expected final diagnostic line. This covers
  reset, guarded DMA mapping, gather preparation, cleanup and runtime
  suspend. Per-buffer HDMI lines and gather CRC32 were not supplied.
- PASS SSH readback of reviewed LNX and restored SOS prefixes. Normal boot
  mounted eMMC and showed zero failed units. The operator initially saw
  Jellyfin HTTP 503. The journal recorded startup completion at about
  20 seconds and the operator and SSH both confirmed healthy afterward.
  See `build/shield-hardware-validation-20261125/nvenc-attended-postflight.log`.
- PASS 24-hour eMMC service soak with 1,440 samples and no alerts. The
  previously recorded bounded codec tests overlapped the soak.


## NVENC one-frame submission staging — 2026-11-25

- PASS all 31 focused NVENC regression tests.
- PASS 286 tests in the full local suite with loopback sockets and PRoot
  available. The sandboxed first run blocked those operations. See
  `build/nvenc-first-submit/tests-local-sockets.log`.
- PASS ARM64 experimental kernel build and verified FIT/Android wrapper for
  `build/releases/shield-nvenc-idr-submit/boot-nvenc-idr-submit.img`.
  SHA-256 `82af0f0424d9cc32d680c01bb7cddc51a2ab73a2b143554330bef08e67e989ca`.
- PASS export file I/O control for exact 128-byte status and a maximum-size
  frame. The harness rejected short status, empty/oversize frame and an
  existing output file. It used ordinary local files.
- PASS diskless generic ARM64 QEMU boot extracted from the actual bundle.
  With no Tegra engine the init printed INCOMPLETE and skipped USB export.
- PASS independent software H.264 control decoded the fixture and measured
  47.154/56.408/56.258 dB for Y/U/V. This fixture was encoded in software.
- PENDING physical Host1x completion, FAT32 export on the Shield and
  independent decode of the returned hardware capture.


## NVENC LAN transport — 2026-11-25

- PASS ARM64 build and release manifest for `boot-nvenc-idr-submit-lan.img`,
  SHA-256 `16a8d5b4435cea2bdc797ea3f3d5d992972ee907362528db02813e3b8b279337`.
- PASS packaged initramfs booted with DHCP in a diskless ARM64 QEMU guest.
  It reported no hardware capture and never opened the download server.
- PASS loopback file matched its source, unrelated path was rejected and
  the one-shot server exited. Independent software decoder passed after
  the 128-byte status header was split from the software-control frame.
- PENDING Shield DHCP, one hardware encode and actual capture download.


## First NVENC one-frame LAN hardware attempt

Operator verified and flashed `boot-nvenc-idr-submit-lan.img` to recovery.
HDMI reported the 44-word gather with CRC32 `b5806727` and syncpoint 1
starting at 0. Host1x CDMA timed out with hardware count 0 and target 1.
The job reported `target=1 observed=0 cancelled=1 result=-11`.
Runtime PM suspend returned 0. The diagnostic stopped before publishing
any capture. The console's DMA preflight error is the outer submission
error and does not identify an IOMMU mapping failure. DHCP and LAN export
were not confirmed by the supplied photo.

The operator reported a successful return to Debian. Pinned SSH verified
`7.3.3-shield-vic-test`, writable ext4 on `/dev/mmcblk0p33`, zero failed
units, and Jellyfin `/health` HTTP 200. The first 12,732,416 bytes of SOS,
read with `head -c` and hashed with `sha256sum`, exactly matched the
bundled `boot-vic-bootfb-rollback.img`.


## NVENC Host1x transport retry

PASS local ARM64 kernel and LAN bundle build using
`bash debian/build-nvenc-readiness-kernel.sh build/nvenc-transport-retry/kernel`
and `bash debian/build-nvenc-readiness-bundle.sh build/nvenc-transport-retry/kernel build/releases/shield-nvenc-transport-retry idr-submit-lan`.
The diagnostic SHA-256 is
`bee387eca17c203b72cde3f17de1364d386e64adc2e81db335b43fe80fe1cf20`.
PASS 31 focused NVENC regressions and mocked submission sequencing.
A failed transport job skipped IDR, cancellation skipped capture and
quarantine held the channel. The successful mock published once.
PASS generic ARM64 VM acquired DHCP and withheld the capture endpoint
without hardware completion.

PASS physical Host1x immediate-increment transport on the NVENC channel.
FAIL physical encode. On the operator's HDMI photo the IDR started at 1
and reported `target=2 observed=1 actual=1 cancelled=1 result=-11`.
Runtime PM suspend returned 0. The diagnostic withheld the capture.
The control establishes command delivery with the Host1x class. The
photo does not isolate encoder class selection, Falcon methods, DMA
execution, or completion signaling.

PASS second SOS restore. Read-only pinned SSH confirmed the reviewed
USB rescue image hash over the first 12,732,416 bytes of SOS, normal
writable eMMC root, zero failed units and Jellyfin `/health` HTTP 200.


## NVENC class control and timeout snapshot — 2026-11-26

PASS `bash debian/build-nvenc-readiness-kernel.sh build/nvenc-class-retry/kernel`
and `bash debian/build-nvenc-readiness-bundle.sh build/nvenc-class-retry/kernel build/releases/shield-nvenc-class-retry idr-submit-lan`.
Diagnostic SHA-256
`72f371b128ea059e062cee1fb71e4bc7529196d6ba9329c0b36c9cc2003f5141`.
PASS all 31 NVENC regressions, mocked class and IDR gating and timeout
snapshot sequencing, and generic diskless ARM64 DHCP/negative-export boot.
The first mock failed before exercising the driver because its logging stub
did not evaluate read arguments. Corrected the stub and reran successfully.
Operator verified the class-retry image hash and flashed SOS successfully.
The Shield reached the diagnostic's final INCOMPLETE banner. The supplied
photo shows only the tail of the console. It omits the class-control and
IDR counters and the Falcon snapshot, so the failing stage is unknown.
No capture was reported. A recording from the start of recovery boot
can preserve the earlier lines with the same image.

PASS rescue restore after the class retry. The first SSH attempt timed
out. After the operator reported normal boot, pinned SSH confirmed writable
ext4 on `/dev/mmcblk0p33`, zero failed systemd units, Jellyfin health
HTTP 200 and an exact hash match over the reviewed USB rescue image
length in SOS.


## NVENC failed-run LAN capture — 2026-11-26

Built `build/releases/shield-nvenc-log-retry` in `idr-submit-lan` mode
with the unchanged class-retry kernel and updated initramfs. Image SHA-256
`c5095a186d51cf98d746202a9b7128eeaa8e99f9df832c167984e1dd3602ef4d`.
The diagnostic keeps a 16 KiB selected log in RAM, offers it by LAN on
incomplete hardware runs, and reprints the collected syncpoint/Falcon
summary after transfer or timeout. The success path still exports a frame.

PASS 31 NVENC regressions, USB init cross-build, LAN bundle verification,
and diskless ARM64 VM DHCP and one-shot failure-log download. The VM
refused the frame URL and the downloaded log contained both IP configuration
and the INCOMPLETE message.

PASS physical DHCP and one-shot failure-log download. Retrieved 2,642 bytes
via HTTP from the HDMI address and kept the log in the ignored
`build/nvenc-log-retry/hardware/nvenc-idr.log`. The Host1x control reached
1 and the NVENC class control reached 2 without cancellation. The IDR
needed 3, stayed at 2, and was cancelled with result -11. Falcon before
reset reported idle 0, CPUCTL 0x20, ITFEN 0x3, and DEBUGINFO 0.
After reset, the guarded status buffer contained picture index 1,
errors 0x2, and bits 53032. Runtime suspend returned 0.
The nonzero status proves firmware wrote the picture status. The
meaning of 0x2 and the expected completion signaling remain open.
No frame passed validation or was exported.

PASS rescue restore after the physical log retry. The initial SSH attempt
timed out during startup. The follow-up pinned SSH check found writable
ext4 on `/dev/mmcblk0p33`, zero failed units, and an exact match over the
first 12,732,416 bytes of SOS. Jellyfin returned HTTP 503 during startup
and HTTP 200 on the readiness follow-up.


## Vendor OP_DONE completion retry — 2026-11-26

The R32.7.6 NvRmStreamFlush zero-flag branch emits a condition-1 syncpoint
increment after the encoder command body. Bounded ARM64 replay verified
the two words for three syncpoint IDs. The H.264 vendor result reader at
0x320f8 checks the upper 30 status bits as microcode errors. Low status
2 was observed on hardware with a zero value in that field. The precise
low-status label is unresolved. The retry appends OP_DONE, requires an
exact one-step physical counter before and after reset, and permits
only status words 0 and 2 with all IDR range checks intact.

PASS 31 focused tests, mocked submission suffix and quarantine, and
independent software control. The host checker rejected low status 2 by
default and decoded the same control with the explicit Tegra210 option.
PASS ARM64 kernel and LAN payload under
`build/releases/shield-nvenc-opdone-retry` with image SHA-256
`b54bbb34a6ee2cd62eee4ccdad535ae7eb2b2af86f74b4722739163fa19c0018`.
The initial packaging poll expired just before the kernel finished.
Repackaging against the completed reviewed kernel passed. PASS diskless
ARM64 QEMU DHCP and failure-log download. PENDING physical completion
and independent decode of the Shield output.


## OP_DONE retry on Shield hardware — 2026-12-13

User flashed `boot-nvenc-idr-submit-lan.img` (SHA-256 `b54bbb34…0018`) to
recovery from native Windows Fastboot and booted it with Ethernet. The agent
downloaded the 2,387-byte `nvenc-idr.log` from `http://<shield-ip>:8081`
into the ignored `build/nvenc-opdone-retry/hardware/` (SHA-256 `0f4b83cf0c4c5a77cc436092bb092c85765b2763279056ca384ec0ca92a0cb9d`).

PASS Host1x control (syncpoint 1 to 1) and NVENC class control (2 to 2).
PASS fixed IDR with OP_DONE: target 3, observed 3, actual 3, not cancelled,
result 0. The firmware completion reported index 1, status 0x2, 53032 bits,
type 3, slices 28 and byte range 0..6629. FAIL capture: the kernel check
required slices == 1 and returned -EIO, so no frame was exported. Every other
completion bound passed. Runtime suspend returned 0. The picture setup
requests one static slice over all 256 macroblocks, so the meaning of the
word read as a slice count is unresolved.

PASS rescue restore. The user flashed `boot-vic-bootfb-rollback.img` to
recovery and booted normally. Pinned-host-key SSH (bring-up password) found
kernel 7.3.3-shield-vic-test, writable ext4 on `/dev/mmcblk0p33`, system
running, zero failed units, Jellyfin health HTTP 200, no ext4/MMC/I/O kernel
errors, and SOS's first 12,732,416 bytes hashing to the rollback image
(`97411737…0145`).

Slice-field retry: the kernel now admits 1..256 in that word, logs it, and
keeps every other bound. `h264_bitstream_window` takes `max_slice_field`
(default 1). `check-nvenc-idr.py --allow-t210-slice-field` opts into 256
and still requires exactly one IDR slice NAL plus a software decode. PASS 32
focused NVENC tests.
and still requires exactly one IDR slice NAL plus a software decode. PASS 32
focused NVENC tests.

Slice-retry build: the first attempt stopped because `rg` is no longer
installed. `debian/build-nvenc-readiness-kernel.sh` now uses `grep -qx` for
the same exact-line Kconfig checks. PASS `bash debian/build-nvenc-readiness-kernel.sh
build/nvenc-slice-retry/kernel2` and `bash debian/build-nvenc-readiness-bundle.sh
build/nvenc-slice-retry/kernel2 build/releases/shield-nvenc-slice-retry idr-submit-lan`.
Diagnostic image SHA-256
`a7b1519b8663e8bfaddc1a31f47074fa86cdc807919c0c6e18bdfba613006f33`; rollback
identical to the previous bundle. The kernel source contains the 1..256
bound. The initramfs (SHA-256 `a7b005d7…c188`) is identical to the VM-tested
OP_DONE payload. SKIPPED ARM64 QEMU boot: qemu-system-aarch64 is not
installed on this host. PENDING physical run.

## First hardware H.264 frame from NVENC — 2026-12-13

The user flashed the slice-retry `boot-nvenc-idr-submit-lan.img` (SHA-256
`a7b1519b…6f33`) to recovery and booted it with Ethernet. The agent
downloaded the 6,758-byte `nvenc-idr.bin` from `http://<shield-ip>:8081`
(SHA-256 `2ecce5ae…aeb3`) into the ignored `build/nvenc-slice-retry/hardware/`.
Split into the 128-byte `STATUS.BIN` and the 6,630-byte `FRAME.264`
(SHA-256 `c31f484f…fad5`).

Completion: index 1, status 0x2, 53032 bits, type 3, num_slices 28,
bytes 0..6629. The vendor header names offset 18 `num_slices`. The
bitstream holds exactly 28 IDR slice NAL units (about 240 bytes each)
and no SPS/PPS. Slicing differs from the requested single static slice.
The cause is not yet established.

`debian/make-nvenc-parameter-sets.py` writes the 21-byte SPS/PPS implied
by setup words 0x14011542 (Baseline, level 2.1, 4:2:0, POC type 0,
log2_max_frame_num 4, log2_max_poc_lsb 8, frame_mbs_only) and 0/0x40
(CAVLC, zero offsets, deblocking control present). Max reference frames 1
and direct_8x8_inference 1 are assumed and do not affect IDR slice parsing.

The checker now accepts N IDR slice NAL units under `--allow-t210-slice-field`,
where N is the reported num_slices.
PASS `python3 debian/check-nvenc-idr.py FRAME.264 --status STATUS.BIN
--picture-index 1 --allow-t210-status-2 --allow-t210-slice-field
--parameter-sets params.264 --ffmpeg build/nvenc-research/idr-software-decoder-native/ffmpeg
--reference-nv12 build/nvenc-research/first-frame-test/input-tight.nv12 --min-plane-psnr 30`:
strict (`-xerror -err_detect explode`) software decode of one progressive
256×256 frame. Y/U/V PSNR 41.852/50.630/50.409 dB versus CPU x264
47.154/56.408/56.258 dB. Swapped-chroma comparison gives 11.40 dB. Decoded
SHA-256 `ddbfee4c…1004`. The default options still reject this
completion. PASS 32 focused NVENC tests.

Scope: one fixed 256×256 constant-QP IDR from a RAM-only diagnostic
kernel. This is not sustained encoding, P frames, other resolutions,
userspace API, FFmpeg/Jellyfin integration or production use.

PASS rescue restore after the first-frame run. The first SSH attempt
found no route while the Shield was still booting. Once port 22 opened,
pinned-host-key SSH found kernel 7.3.3-shield-vic-test, writable ext4 on
`/dev/mmcblk0p33`, system running, zero failed units, Jellyfin health
HTTP 200, zero ext4/MMC/I/O kernel errors, and SOS's first 12,732,416
bytes matching the rollback image (`97411737…0145`).

## Repeated fixed IDR round — 2026-12-13

`debian/nvenc-idr-submit.c` now encodes the fixed IDR eight times on one
channel without a reset between frames. It poisons the bitstream and status
buffers with 0xA5 before frames 2–8 and validates each completion after its
OP_DONE fence retires, before the next submit. Each frame is appended to the
debugfs blob `nvenc-idr-repeat` as a record: `NVR1`, frame number, elapsed
microseconds and size, then the 128-byte completion and the bitstream. The
LAN init serves it as `nvenc-repeat.bin`. The new `debian/check-nvenc-repeat.py`
checks every record with the single-frame rules and reports identical
bitstreams and timing. The host mock `debian/tests/nvenc-repeat-mock.c`
compiles the real kernel source against stubs; it caught a retirement
callback deleted while editing. PASS 38 NVENC tests. PASS the repeat checker
on a synthetic eight-record capture built from the 13 Dec hardware frame.
PASS kernel and bundle `build/releases/shield-nvenc-repeat`, image SHA-256
`c1dbff52089b62f1ea7f4b6d0d5a906c36f8012daf3ed30d0da3e1c95d5b8601`.
PENDING physical run.

PASS repeated fixed IDR on Shield hardware (13 Dec). The agent downloaded
the 54,192-byte `nvenc-repeat.bin` (SHA-256 `78eeb0c2…27b5`) into the
ignored `build/nvenc-repeat/hardware/`. `check-nvenc-repeat.py` passed all
eight records. Each record had status 0x2, 53032 bits, 28 slices and the
reported range 0..6629. Each passed the strict software decode at Y/U/V
41.852/50.630/50.409 dB, and all eight decoded pictures were identical.
Encode times (submit to retired fence) were 444, 447, 430, 425, 421, 419,
420 and 421 µs: median 423 µs, roughly 2,300 such frames per second at
this 256×256 size. Syncpoints stepped exactly once per frame.

Frames 2–8 are byte-identical to each other. Frame 1 differs only at
offset 6629, which held 0x00 there and the 0xA5 poison in frames 2–8. The
encoder does not write that byte. 53032 bits is exactly 6629 bytes, so the
vendor `last_valid_byte_offset` points one past the data on this firmware.
The emitted bitstream is therefore deterministic. Next: size output from
the bit count (`ceil(bits/8)`, at most `last + 1`) instead of `last + 1`.

PASS rescue restore after the repeat run: pinned SSH found writable ext4 on
`/dev/mmcblk0p33`, zero failed units, Jellyfin HTTP 200, zero storage kernel
errors and the SOS prefix matching `boot-vic-bootfb-rollback.img`.

PASS rescue restore after the repeat run: pinned SSH found writable ext4 on
`/dev/mmcblk0p33`, zero failed units, Jellyfin HTTP 200, zero storage kernel
errors and the SOS prefix matching `boot-vic-bootfb-rollback.img`.

## Consolidated NVENC session with first P frames — 2026-12-13

The 28 slices are explained. The vendor setup sets `pic_control.max_slice_size`
(offset 368) to 256 bytes. The firmware inserts a slice at that size: 6630 bytes
across 28 slices is about 237 bytes each. The proven setup is byte-identical to
the vendor feed output.

P-frame path from R32.7.6 `libnvtvmr.so` disassembly (0x2e4a8–0x2e9b8,
0x2fab0, 0x2f534, 0x30294). The feed writes `pic_type = vendor kind − 1`,
so P is kind 1. Inter pictures (kind ≤ 2) add the ME predictor pair 0x1ce/0x1cf
from `session+10704`, toggling `session+9788` each frame. For each reference
list entry, Tegra210 (chip 6) emits one relocation at method 0x100 + DPB slot,
the luma base; chroma follows from the layout, as with 0x1cc. NVIDIA's
`clc9b7.h` names 0x730/0x74c `SET_OUT_REF_PIC_LUMA/CHROMA` and has no separate
reference-input method below 0x780, which is consistent. The control word
(0x1903) does not depend on picture type. Feed inputs for P: `l0` from
`session+12372` (slot × 2 + field), the DPB at `session+12672` (0x70 bytes per
entry, used flag at +4, POC at +32), the current POC at `*(session+14856)+40`,
`frame_num` from +10888 and POC lsb from +10904. The non-reference flag comes
from settings +3698.

`debian/prepare-nvenc-session.py` replays the feed with the whole code segment
mapped. It refuses any imported call or any write outside the setup and the
stack. It reproduces the strict IDR replay byte for byte. It generates QP
20/28/36 IDR setups, a whole-buffer slice-limit variant and two non-reference P
setups. Those differ from the IDR only in l0, temporal distance,
dist_scale_factor, frame_num, POC and flags (0x20). Re-tiling input 0
reproduces the hardware-tested input.

The kernel now runs an eight-frame session plan with five inputs, eight
setups, two reconstruction and motion slots and the predictor pair. Frame 0's
gather is word-for-word the hardware-tested IDR gather. Frames are sized from
the completion bit count. Anomalies are flagged without stopping. Records and
the log are always published and served as `nvenc-session.bin`.
`debian/check-nvenc-session.py` decodes the IDRs alone and the P chain after
its IDR, and compares each frame with its source. PASS 40 NVENC tests,
including a mock of the real loop (clean, anomaly, stale, cancelled and hung
sessions) and the gather test. PASS the init `-Werror` host compile.
PASS `bash debian/build-nvenc-readiness-kernel.sh build/nvenc-session/kernel`
and `bash debian/build-nvenc-readiness-bundle.sh build/nvenc-session/kernel
build/releases/shield-nvenc-session idr-submit-lan`. Diagnostic image
SHA-256 `234b792bdce4b1bdd7cd0cbbe614322ac3f60081f800f186e6f5e3498eb94091`.
PENDING physical run.
