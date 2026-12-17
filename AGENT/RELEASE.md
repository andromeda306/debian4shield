# Current experimental release

## Current reviewed release — 2026-11-07

`<repo>/build/releases/shield-samba-20261107T162833Z.zip`

Latest image: usb-disk-samba-final.img.xz (~267MiB compressed). Adds authenticated
Samba, protected UUID-registered media mount, physical drive panel and bounded
previous-boot logs. No media disk registration is baked in; the share is closed
until configured. Read debian/SAMBA.md.39local/18native ARM64 tests plus actual
partition-backed SMB/Jellyfin read, missing-drive reboot, browser and previous-
boot marker checks pass. Evidence: build/samba-test/VERIFICATION.json.
Compressed disk SHA256:
e8e14cf455d360f88d0e346f27875171de68b8956e1945b80bea9d091e02dcac.
The boot payload is unchanged from the prior reviewed release. The intermediate
rootfs-samba/usb-disk-samba images lack the final partition-ancestry correction;
use samba-final. Earlier shield-reviewed-20261107T123224Z.zip remains immutable.

This supersedes earlier boot-only/debug bundles for new deployment preparation.
Contains the compressed whole-disk USB image, separate supported7.3.3 diagnostic
recovery candidate, authenticated stock9.2.4 recovery-only rollback, current web
console and Samba add-ons, Windows read-only verifier, manifest and test/maintenance docs.
No physical deployment authorized by integrity verification. Original USB logs
must be preserved first; new recovery write/USB rewrite need explicit approval.

Current marker: build/debian/current-reviewed-release.txt. The older
current-hardware-session.txt points to a historical baseline package. Use this
reviewed release instead.30 local +9 native tests, exact-image7.3.3 VM/browser/
Jellyfin HTTP/software encode pass. Actual Shield boot/fan/network behavior still
unverified. Both module sets retained; baseline7.2 is EOL/comparison only.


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


Directory: `build/releases/shield-debian13-bringup-20261106/`.
Compressed copy: `build/releases/shield-debian13-bringup-20261106.tar.zst`.

From Windows Explorer in this WSL Debian environment:

`\\wsl.localhost\Debian\<repo>\build\releases`

Includes the 4 GiB ext4 filesystem image, diagnostic/system boot images,
artifact report, checksums, deployment checklist, live-debug guide, GPU roadmap,
upstream audit and optional GPU inventory script. No installer/flash helper.
The reusable tar stays at build/debian/rootfs.tar rather than being duplicated.

**Experimental, host-validated only.** Boot payload targets a08; actual board
reports a04. Matching Android 9.2.4 restoration remains unresolved. Do not unlock
or flash based on the existence of this bundle. Read debian/DEPLOYMENT.md.

Default login shield/shield, CLI-only, SSH and Jellyfin. No baked-in SSH login
keys; generated machine/host identities are absent from delivered artifacts.
Verify files with sha256sum -c SHA256SUMS from inside the release directory.

## Whole-disk USB image (new)

`build/debian/usb-disk.img` contains GPT plus the tested ext4 root.
`build/debian/usb-disk.img.xz` is its compressed copy. Use this whole-disk
image for a Windows image writer, not rootfs.img. Separate checksums provided.
See `debian/USB_PREPARATION.md`. User identified Windows removable drive F:,
about 28.91 GB free before writing. User now reports the image written to USB;
writer read-back verification is pending confirmation. No agent wrote a drive.

## Current boot-only a04 hardware-session package

`build/hardware-sessions/shield-a04-924-20261106T203418Z.zip`

Use this bundle's a04 probe/system images, not the a08 boot files in the earlier
release. Existing USB rootfs is unchanged. Includes authenticated 9.2.4 stock
restore images, manifest, Verify-Session.ps1 and staged manual instructions.
Fastboot writing remains untested and requires explicit unlock/flash approval.
The PowerShell verifier was source-reviewed, not executed on Windows here.

Windows folder: `\\wsl.localhost\Debian\<repo>\build\hardware-sessions`.

## Console diagnostic (not yet hardware-tested)

`build/hardware-sessions/shield-debug-a04-924-20261106T222249Z.zip`

Includes `debian-a04-debug.img`, DEBUG_BOOT.md, base/restore images, receipts and
fixed verifier. Twenty local tests and ZIP/manifest checks pass. The USB image
is unchanged. This distinct debug image has not yet been approved for writing
or flashed. Prior normal system image remains the last reported recovery write.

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
