# Boot-time checkpoint — 2026-11-16

Actual first boot of the deployed VIC profile: kernel 4.177 s, userspace
38.195 s, total 42.372 s reported by systemd-analyze. This excludes time spent
in the NVIDIA/Fastboot menus and does not measure first HTTP readiness.
Jellyfin is masked in this diagnostic profile.

Critical path: shield-samba-account.service took 33.664 s. Other first-boot
jobs included machine-ID commit 25.659 s, kernel-log capture 24.048 s, SSH key
creation 8.437 s and a 10.041 s wait-online job. Parallel durations must not be
added. Account/identity/key generation normally happens once, so a 34-second
recurring improvement is not promised.

## Changes prepared for the next build

- Initialize the Samba SID/account only when registered media needs the share.
  The media mount already pulls smbd, which requires account setup. Factory
  images without a media UUID no longer enable smbd/account setup globally.
  Existing registered media still retains its mount/startup route and guards.
- Replace diagnostic sync -f (syncfs of the entire root filesystem) with fsync
  of the bounded snapshots and their directory. Kernel logs/boot IDs and atomic
  renames remain durably flushed; unrelated writers are no longer pulled into
  each diagnostic flush. Shutdown itself still performs systemd's full sync.

Filesystem checks, unique host keys, machine identity, thermal/storage guards,
normal network configuration and missing-media share protections are retained.
No production service was disabled on the running Shield during this work.
This is not a fix or certification for the earlier USB metadata corruption.

## Verification

PASS 159 host tests, including actual ARM64 scale API guards and evidence fsync
safety (symlinks, hardlinks, FIFO, oversized files and missing previous snapshots).
PASS offline ext4/identity/owners/payload/GPT checks on a fresh image under
build/vic-research/boot-optimized-final-20261116. PASS exact-image ARM64 VM: Samba jobs
deferred, Jellyfin/web HTTP 200, zero failed units, unique identity and shutdown
with root read-only. The initial VM reported 26.982 s startup; it does NOT predict the Shield.

An initial disposable-media VM passed authenticated 1 MiB upload/download,
Unicode filenames, wrong-password rejection and missing-media write refusal.
PASS final-image mount-first account initialization, Jellyfin/web HTTP 200 and
zero failed units. VM startup 24.365 s is not physical Shield timing.
Actual optimized Shield boot timing remains PENDING.
Rebuild using a fresh local output, without writing any physical disk:

```bash
DEBIAN_OUTPUT_DIR="$PWD/build/vic-research/<fresh-output>" \
  FAKEROOTDONTTRYCHOWN=1 bash debian/build-vic-image.sh
```

Compare first boot and subsequent boot separately using systemd-analyze time,
critical-chain and actual SSH/web readiness. Do not skip fsck or change the
watchdog/poweroff policy for a better number. Keep the original USB backup.
