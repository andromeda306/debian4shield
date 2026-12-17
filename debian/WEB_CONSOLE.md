# Shield web console

The page combines basic system information with a real PTY terminal, rendered by
ghostty-web 0.4.0 (Ghostty-derived WebAssembly parser) with privately bundled aiohttp3.14.5. This is a browser port,
not a native desktop libghostty application. Rendering runs on the client; the
Shield needs no GUI, GPU acceleration, Node.js, npm or build toolchain at runtime.
All JS/WASM assets are served locally; no browser CDN/internet requirement.

Open **http://<Shield-IP>:8080** once Debian networking is working. New bring-up
images use **shield / shield** by default, consistent with console/SSH bring-up.
The web password is separate from the Linux account after configuration: changing
passwd does not change it. A manual add-on install prompts for its own password.
Shells run as the configured non-root admin, with the usual sudo access. There
are no embedded SSH keys. This HTTP interface is for the trusted LAN; do not
port-forward it. It is not a pre-network or early-kernel debugging channel.

## Features

- Host/kernel/architecture, uptime, load, memory and free root storage.
- Available thermal readings (explicitly unavailable if none), interfaces/IPs,
  SSH/networkd/thermal guard/Jellyfin active state. Status is not health proof.
- Ghostty terminal with resize, colors, interactive tools and Ctrl-C.
- Reconnect starts a fresh shell; sign-out closes the active session's sockets.
- Download the current boot's last 1500 journal entries. Full journals and pstore
  should still be preserved separately for boot-failure diagnosis.

Authentication uses salted scrypt hashes, expiring HttpOnly/SameSite sessions,
same-origin POST/WebSocket checks and a login rate limit. Service runs as the
admin with journal-read group membership. No root web daemon or arbitrary-command
HTTP endpoint. A terminal is intentionally a full admin-user shell, not a sandbox.

## Build integration

```
python3 debian/prepare-web-console.py
# Then follow the existing native ARM64 bootstrap workflow:
bash debian/build-rootfs.sh --build --native-root
```

The preparer verifies the pinned npm tarball against a fixed SHA512 integrity
value and includes its MIT license/provenance. Downloaded dependency files live
under build/, not tracked source. The rootfs builder installs Debian's supported Python3.13 from signed repositories and bundles current hash-locked
ARM64 runtime wheels privately (no target pip); stage-web-console.sh adds files and enables
the unit. Existing rootfs outputs are not overwritten by the build command.

DEBIAN_WEB_CONSOLE defaults yes for bringup and no for key-only mode. To enable
it with key-only SSH, explicitly configure DEBIAN_WEB_CONSOLE=yes and a separate
DEBIAN_WEB_PASSWORD in ignored debian/config.local.sh. Missing password fails
closed; no SSH public/private keys are used by this service.

## Add-on for an existing running Debian system

The portable build/web-console/shield-web-console-addon.tar.gz contains assets,
backend, unit template and manual installer. Copy/extract it on Debian, then:

```
sudo bash ./install-web-console.sh --install
```

This installs Python using APT, validates the bundled runtime and prompts for the web password on first
install; it preserves existing credentials on upgrade and restarts the service.
It changes no boot image or partition. Agent hardware deployment remains pending;
the existing USB and recovery image have not been changed by this feature work.
Do not modify the only USB copy before preserving its boot-failure evidence.

Config: /etc/shield/web-console.env (root:root 0600). Unit:
shield-web-console.service. To stop/disable: sudo systemctl disable --now
shield-web-console. To change the password, stop the service, remove that config
and rerun the installer (which prompts again). Default binding is IPv4 0.0.0.0
on 8080; adjust SHIELD_WEB_BIND/SHIELD_WEB_PORT in the config and restart.
Custom DNS names must be listed in comma-separated SHIELD_WEB_HOSTNAMES; local
private IPs, the configured hostname/hostname.local and localhost are accepted.
No reverse-proxy forwarding headers are trusted; TLS proxy deployment needs
deliberate same-origin configuration and is not included in this bring-up setup.

## Local checks

Backend tests are debian/tests/test_web_console.py (python3-aiohttp needed).
Browser test: debian/web-console/browser-test.py with Python Playwright/Chromium.
It starts a loopback-only disposable test console unless CONSOLE_TEST_URL is set.
CONSOLE_TEST_USER/PASSWORD select VM credentials. Screenshot and test receipts
go under build/web-console/. No test contacts the Shield automatically.

The QEMU smoke VM forwards host 127.0.0.1:18080 to guest 8080. Test real ARM64
systemd startup, browser PTY output, log download and service restart separately
from physical Shield validation. prepare-web-console-layer.sh can export an
APT-generated offline dependency layer from that VM after /tmp/web-before.tsv
was captured; it is not a physical-disk updater.

## Prepared artifacts and verified scope (2026-11-07)

- build/web-console/shield-web-console-addon.tar.gz: portable manual installer;
  only the Python interpreter is installed through APT; runtime wheels are bundled.
- build/web-console/layer-export/: offline ARM64 dependency-complete layer and
  exact before/after package manifests, exported from the disposable VM.
- build/debian/rootfs-web-console.tar: merged candidate filesystem archive;
  original rootfs.tar/rootfs.img/usb-disk.img remain unchanged. This archive is
  not a whole-disk image and must not be written directly with an image writer.
- build/debian/rootfs-web-console.json: base/layer/output hashes and scope.

To reproduce the archive from the verified exported layer:

```
python3 debian/apply-web-console-layer.py build/web-console/layer-export
```

The merger refuses overwrites, a mismatched package base, removed packages,
unsafe archive paths and copied machine/SSH identity/log data. Existing output
must first be archived deliberately before repeating. Credentials are the
documented bring-up web password, stored only as a salted hash in root-owned
0600 config. No SSH identity is added.

Historical initial validation: 28 tests including real HTTP/WebSocket/PTY behavior, authentication/origin
checks, Ctrl-C, terminal resize/reaping, package-layer mismatch/identity rejection.
Chromium desktop/mobile Ghostty rendering, real commands, reconnect/logout and
actual boot-journal download passed against the target-kernel ARM64 VM. Service
ran as shield, no automatic restarts; free root space remained above 2 GiB.
Neither this console nor the merged archive has been tested on physical Shield.

## Update review supersedes the initial package policy

See [MAINTENANCE.md](MAINTENANCE.md) for the supported Debian security/update
channels, exact dependency lock, proposal/checker tools, native symbol stripping
and kernel EOL gate. The first archive/layer listed above is historical; reviewed
artifacts and final receipts live under build/update-review/. Runtime wheels
are included in the add-on and validated by FILES-SHA256.json plus ABI/version
checks; no system aiohttp package is needed. Native libs shrink by 7.73MiB while
original wheels remain available for debugging. Code updates use a clean tree
and keep one previous version, preventing stale modules from surviving updates.
Install through SSH/local terminal because it restarts the web service.

## Refactored dashboard (2026-11-08)

The authenticated dashboard now shows IPv4/IPv6 addresses, MAC, negotiated link
speed/duplex, default IPv4 routes, and bounded lists of inbound SSH/SMB/Jellyfin/
console TCP connections. Neighbours are labelled as recently observed devices,
not confirmed clients. TCP connections do not establish user authentication.
Console authenticated-session and open-terminal counts are separate. Jellyfin's
diagnostic boot mask is shown explicitly instead of an unexplained inactive state.

System information, network inventory and bounded process handling are separate
modules. All browsers share one five-second snapshot; command/file output is
capped at 2 MiB, children are reaped on timeout/cancellation, and the existing
four-terminal/session limits remain. No privileged socket inventory, network
scan, reverse DNS lookup or Jellyfin API key is used.

## Media upload

Sign in and use **Destination** to open folders within the media library.
The displayed path shows where the files will go. Use **Up one level** to
go back, or enter a name and click **New folder** to create and open a
subfolder. Drop files on **Media upload** or choose them with the file picker. The queue
uploads one file at a time and shows progress. A duplicate filename is
reported before replacing any file. If an upload is interrupted, select
that file again to retry from the start.

The dashboard uses the registered ext4 media drive and disables uploads
when that drive is unavailable. Files appear in the library once fully
written. The console account uses its existing Linux media group access.
