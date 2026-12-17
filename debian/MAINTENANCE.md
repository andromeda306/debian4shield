# Supported updates, lean builds and promotion policy

The media share uses Debian's signed Samba packages (`--no-install-recommends`),
not a private SMB server dependency. After Samba/systemd/util-linux updates,
repeat partition-backed drive detection, authenticated transfer, Jellyfin read,
unmount-stop and missing-drive boot tests. Check `testparm -s` and effective
`systemctl cat smbd` ordering. Preserve the UUID registration and protected root
underlay; never regenerate an image from a live SID/passdb or test-drive UUID.
The host-only SMB test client is not installed on the target. Logging/storage
behavior and add-on commands are documented in [SAMBA.md](SAMBA.md).

Review date: 2026-11-07. The objective is current supported software on Debian 13,
with a separately testable Shield kernel. A numerically newer testing/unstable
distribution is not a substitute for signed security updates and hardware proof.

## Findings and corrections

The earlier rootfs had only trixie enabled. It missed trixie-updates and
trixie-security. Both are now enabled in bootstrap inputs and the signed deb822
overlay; duplicate bootstrap lines are cleared. An ARM64 VM full-upgrade found
13 updates, including OpenSSL, APT, compression/XML/image libraries and timezone
data. It finished with no removals or pending upgrades. This was a material
configuration error, not simply a cosmetic version refresh.

The original Linux 7.2.11 branch is EOL. Keep it only as the known bring-up
comparison, never describe it as a supported production kernel. A separate
7.3.3-shield-candidate build uses a kernel.org developer-signed tarball; verified
Greg KH fingerprint 647F28654894E3BD457199BE38DBBDC86092693E. All seven Shield
patches apply without fuzz after one explicit context adaptation for upstream's
vma_get_page_prot() rename. Image/modules compile and critical built-ins pass.
Check the final test receipts for VM boot status. Physical Shield validation and
an approved recovery-only candidate payload remain separate gates. Baseline
boot images/internal Android firmware have not been replaced by this review.

## Component policy

| Component | Update source and rule |
|---|---|
| Debian/Python/systemd/OpenSSL | Signed trixie, trixie-updates, trixie-security; CPython stays at Debian's supported 3.13 ABI |
| Jellyfin/FFmpeg | Official signed Jellyfin APT repository; record installed versions and test HTTP/API readiness after migrations |
| aiohttp and its closure | Current stable 3.14.5, nine private ARM64 CPython3.13 wheels, every original wheel SHA256 pinned |
| Ghostty browser parser | ghostty-web 0.4.0, pinned npm SHA512; JS/WASM/license served locally |
| Shield Linux | Developer signature, supported branch, reviewed patch port, matching modules, compile + VM + hardware gates |
| U-Boot/board firmware | Reviewed board-specific pins; no automatic replacement of low-level firmware or recovery |

The current PyPI/npm version report found every console pin current. This is
not a claim of zero vulnerabilities: review upstream advisories and Debian's
security tracker before promotion. No pip/npm or resolver runs on the Shield.
ABI/version drift fails startup clearly instead of falling back silently to
unreviewed global modules. Wheel metadata/licenses are retained for auditing.

The private runtime is deliberately newer than Debian's aiohttp3.11 package;
it therefore needs our explicit lock-update discipline. It lives only under
/usr/local/lib/shield-web-console/python and never changes system Python's
packages. Shells do not inherit that PYTHONPATH or credential environment.

## Reductions with measured scope

- Twelve concurrent info requests share one five-second snapshot. A service
  query is batched: two subprocesses per refresh rather than five per client.
  No background polling occurs without a client; hidden tabs pause their polls.
- Native wheel debug symbols are stripped with AArch64 binutils: private runtime
  falls from about 13 MiB to 5 MiB, saving 7.73 MiB of native libraries. Original
  wheels remain cached; installed RECORD hashes and a transform receipt record
  the change. Native imports/behavior must be tested after stripping.
- WebSocket compression is off, static files revalidate through ETags, and
  sign-out disposes terminal/observer state. No Node, pip, desktop or dev stack
  is added to the target. Recommends/Suggests and APT translations default off.
- Keep manpages, recovery diagnostics, Wi-Fi firmware, fan/thermal/watchdog and
  both intended kernel module sets. Blind package/firmware deletion is not an
  optimization. The original doc tree is about 21 MiB and locale data about 3 MiB;
  removing those is low value compared with their debugging utility.

## Repeatable update workflow

```
python3 debian/check-updates.py
python3 debian/check-updates.py --fail-on-outdated
# A separately reviewed source can be checked without changing baseline:
python3 debian/check-updates.py --kernel-source build/update-review/kernel/linux-7.3.3 --fail-on-outdated
python3 debian/propose-console-update.py --aiohttp 3.14.5 --ghostty 0.4.0
```

The checker is read-only and performs no upgrades. Baseline's EOL kernel makes
the strict check fail intentionally. The proposer writes only a build/ proposal
and wheels. Preserve an existing proposal before rerunning, review its dependency
diff/licenses/advisories, then deliberately copy the reviewed lock into source.
Rebuild with prepare-web-console.py, run debian/test.sh, native ARM64 tests and
Chromium desktop/mobile/PTY/reconnect/logout/journal-download checks.

Use the manual add-on installer from SSH or a local terminal, not from the web
shell it restarts. It validates ABI/versions before changing code, replaces the
private code tree cleanly, preserves credentials, and retains one previous tree.
It attempts rollback if systemctl restart fails; that is not a substitute for
HTTP/browser verification and observing later startup failures.

For OS changes use a fresh signed bootstrap for production. The reviewed local
VM-layer experiment hashes archive/package/deletion metadata, rejects package
base mismatches and copied identities, removes recorded obsolete files, and
preserves generated certificate/loader-cache state. It is not a universally
complete exporter for arbitrary package postinst state or user databases.
Always boot-test the resulting archive/image before promotion.

Bring-up has no automatic package upgrades/reboots or kernel activation. After
hardware stability, configure a deliberate security-maintenance window and
rehearsed rollback; a silent kernel update must never strand unmatched modules.
Original USB logs must be preserved before deploying a new filesystem image.

## References

- https://www.debian.org/releases/
- https://security-tracker.debian.org/tracker/source-package/python-aiohttp
- https://www.kernel.org/releases.json
- https://www.kernel.org/signature.html
- https://pypi.org/project/aiohttp/
- https://github.com/coder/ghostty-web

## Refactored validation (2026-11-08)

The default profile is now supported-poweroff-test; supported-headless remains
the original fallback. The current server payload starts root read-only for fsck. Run `bash debian/verify.sh
--payloads`; use a new `DEBIAN_OUTPUT_DIR` under build/ for artifacts. See
ARCHITECTURE.md and RESOURCE_POLICY.md. Cold signed-APT rebuilding caught a
missing console-addon VM input and an invalid small Jellyfin cache mount; both
were corrected. The final clean image was booted under the actual candidate
kernel in ARM64 QEMU and checked through Jellyfin's real HTTP API and Chromium.
The comparison image with the rejected cache policy is not a deployable result.
Repeat first-start API checks after Jellyfin updates: active state alone does
not establish readiness, and initial migrations can return HTTP 503 for a while.
See MEDIA_PERFORMANCE.md for actual Shield CPU/network measurements and limits.
