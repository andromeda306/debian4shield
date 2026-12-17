Current state is summarized in [STATUS.md](STATUS.md); older assumptions below
are historical. Newest upstream kernel is not automatically the safest deployable
Shield kernel: consolidated image retains7.3.3 while7.3.4 validation is pending.

# Assumption review (2026-11-06)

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


| Assumption | Evidence / correction |
|---|---|
| USB root avoids all device changes | False: unlock resets Android data, and the inherited boot route writes boot/recovery. No such action is authorized. |
| The board is the project's a08 revision | **Refuted by native Windows Fastboot:** dtbname is `tegra210-darcy-p2894-0050-a04-00.dtb`. Investigate differences before using the a08 payload. |
| Configured image size limits match this device | Confirmed read-only: boot and recovery 0x1980000; max download 0x02000000. |
| 9.2.1 is an easy recovery substitute | Unverified. No NVIDIA confirmation of this exact downgrade was found. Downgrading is itself a firmware operation, not a prerequisite workaround. |
| Generic ARM64 VM proves Shield boot | False. Generic tests prove userspace; the later actual-target-kernel QEMU test proves that kernel/userland pairing on virt, still not Tegra hardware/cboot. |
| A 1.5 GiB filesystem is enough | Refuted: Jellyfin requires 2 GiB free at startup. Corrected to minimum 4 GiB plus headroom. |
| Wired-only/key-only is appropriate for first bring-up | User corrected this: initial image should allow easy console/SSH password access and support Wi-Fi; production key-only remains optional. |
| Generic BCM4354 firmware is sufficient | Debian supplies firmware/CLM, but no Darcy-specific NVRAM in the inspected package. Do not substitute Jetson calibration. The inspected official 9.2.1 reference supplied Darcy NVRAM/firmware/CLM with hashes; radio and MAC remain unverified. ADB is unavailable while in Fastboot. |
| Watchdog means unattended recovery works | False: inherited U-Boot can stop in Fastboot after panic/watchdog. Production policy remains a gate. |
| FFmpeg's accelerator list proves acceleration | False. Encoding config explicitly reported `none`; dummy-virt MPP warnings were nonfatal. No Shield hardware decoding assumption. |
| Authenticated APT means bit-reproducible builds | False. Versions are recorded, but repositories move; preserve artifacts/manifests and re-test future builds. Snapshot pinning may be added for strict reproducibility. |
| WSL can write/read the final USB SSD | Not established. Native Linux/live media is a fallback for storage preparation; Windows Fastboot already works. |

Direction remains: reuse hardware code, separate Debian userland, verify locally,
and hold device writes. Corrections: board revision assessment, roomy rootfs,
initial access policy, Wi-Fi preparation, and an explicit production recovery gate.

Additional review: NVK excludes Tegra by default in pinned Mesa, despite modern
Tegra-specific experimental code. Mainline has a T210 NVDEC driver but no
validated player/Jellyfin pipeline here. Legacy L4T libraries require vendor
kernel interfaces; containers cannot supply those missing interfaces. See
debian/GPU_ROADMAP.md and UPSTREAM_AUDIT.md.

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

Samba/media review: lsblk JSON does not supply partition ancestry when selecting
PATH without NAME unless --tree is explicit. Whole-filesystem virtual disk tests
would miss this; added regression and actual GPT-partitioned virtual disk check.
A different physical SSD is optional; a separate ext4 partition may share the
OS drive, but a directory/bind of root is unsafe and rejected. Physical hotplug/
Ethernet behavior is not established by QEMU. Missing media intentionally keeps
Samba unavailable while Debian/SSH/web/Jellyfin boot; this is expected behavior.

2026-11-16 CORRECTED: an H264 I-slice need not be an IDR NAL. Original section
near40s includes non-IDR reference-I,frame_num9 with prior short references.
Guard rejection was a diagnostic coverage limit,not evidence that the file is
broken. A separate explicit candidate passed first48-frame CPU equality for
three sections. This does not validate all non-IDR/long-reference/field cases.

## 2026-11-17 — Main10 VIC is not an established extension of Main8

User-provided X1 TRM sec15.3.12/Table51 and pixel-format register table list8-bit
YUV and packed10-bit RGB; no P010/P016 entry found in the reviewed VIC chapter.
Current wrapper supports NV12/ARGB only. Treat direct P010 VIC as unproven;
profile existing9.349fps path and investigate a documented conversion bridge or
bounded CPU-download optimization. Full-stream decode correctness does not
establish real-time Main10 scaling, HDR or hardware encoding. See MAIN10_SCALING.

## 2026-11-18 — deployed QA boundaries

Actual deployed dev3 kernel/package paths are verified on hardware, not inferred
from VM success. Main10 SDR scaling works; HDR/encoding and broad conformance do
not follow. Generic Broadcom NVRAM MAC is confirmed, so radio enumeration/scan
is not proof of production-ready Wi-Fi. Do not use IWD network randomization as
an assumed uniqueness fix: its documented derivation includes permanent MAC.
One corrupt old journal is evidence to retain, not silently vacuum away; current
journal validity does not prove power-loss durability. Kernel's not-disabling-
regulators message follows explicit regulator_ignore_unused and is not itself a
shutdown fault; changing rail policy needs separate hardware review.

## 2026-11-18 — restart and display caveats

Fsck clean after ext4 journal replay establishes recovered filesystem status,
not a clean previous unmount. User-observed autonomous LED-off establishes one
physical poweroff only. Online fsync/direct-read success cannot prove power-loss
durability. SOR clock reparent can disturb inherited display even with DCs
disabled; optional SOR-disabled candidate is a hypothesis test, not an accepted
HDMI fix or native hotplug implementation.
