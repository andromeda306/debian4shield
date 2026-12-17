# Resource budgets for the 3 GiB Shield

The policy preserves access and evidence during media-server problems. It does
not promise that an administrator or an arbitrary application cannot fill a
filesystem. The periodic guard provides headroom, not a filesystem quota.

| Resource | Policy |
|---|---|
| Persistent journal | 128 MiB configured budget, 16 MiB files, 512 MiB keep-free; active files can add overhead |
| Runtime journal | 32 MiB; rate limiting and no duplicate text-log daemon |
| Early kernel snapshots | Current/previous, at most 2 MiB each |
| Jellyfin transcodes | Service-private tmpfs child, at most 256 MiB |
| Persistent Jellyfin cache | 256 MiB monitored budget; guard stops media processing if exceeded |
| Jellyfin file/FFmpeg logs | Service-private tmpfs, at most 32 MiB; normal stdout remains in persistent journal |
| Jellyfin temporary paths | Private `/tmp` and `/var/tmp`, at most 64 MiB each |
| Web console and terminal children | 256 MiB pressure threshold, 512 MiB hard cgroup limit, no swap, 128 tasks |
| Jellyfin memory | 1400 MiB pressure threshold, 1800 MiB hard cgroup limit, no swap, 256 tasks |
| Root headroom | Jellyfin startup needs 2 GiB free; a 30-second guard stops it below 768 MiB |
| General `/tmp` | 256 MiB tmpfs on the next mount; no live remount during deployment |
| APT/dpkg text logs | Daily rotation or 1 MiB maximum at a rotation run, four compressed archives per log |
| Core dumps | Disabled by service/manager/PAM policy; future coredump daemon configured for no storage |

Jellyfin's database, configuration and metadata stay persistent. The guard never
deletes them or media and never restarts a stopped server automatically. After
freeing space, inspect the cause before starting Jellyfin. Other services,
SSH and thermal protection remain available. The guard is intentionally small:
a timer/oneshot, not an additional continuously running daemon.

Disposable Jellyfin file logs/transcodes disappear when the service stops. Its
console logs persist in the bounded journal. This is a Direct Play bring-up
policy: a large transcode can hit ENOSPC rather than consume the root disk.
For sustained transcoding or a large metadata library, deliberately move those
paths onto a verified SSD and review the budgets; merely increasing tmpfs
limits consumes the Shield's scarce memory. Optional HEVC NVDEC/VIC with CPU encoding has bounded live evidence; long-run
transcoding and hardware encoding remain separate acceptance gates.

Jellyfin has lower CPU/I/O weight than essential services, not a fixed CPU
quota. Idle governor, fan/thermal thresholds, clocks and global huge-page policy
are unchanged. The journald-specific THP launcher retains the measured reduction
in small-log write amplification.

`configure-resources.sh` enables the guard timer in staged roots and adjusts
only file-sink retention within Jellyfin's existing JSON. Package logrotate
files are replaced by matching names, avoiding duplicate definitions. Normal
tmpfiles cleanup handles disposable `/tmp` and `/var/tmp`; no database, media or
application metadata is selected for deletion.

Jellyfin requires at least 2 GiB free on its cache filesystem. A VM test caught
and rejected the earlier 256 MiB cache mount. The corrected policy keeps the
cache parent on persistent storage and mounts only its explicit transcodes child.
Persistent cache and metadata rely on monitored budgets, not hard quotas.

These controls require systemd mount namespaces and cgroup memory support.
The running Shield passed a small isolated namespace/cgroup/core-limit probe.
Sustained playback, OOM recovery, low-space races and post-reboot policy remain
separate hardware acceptance tests. A 30-second poll cannot stop all possible
writers before exhaustion; do not describe it as an absolute disk-space guarantee.

References: [systemd resource control](https://manpages.debian.org/trixie/systemd/systemd.resource-control.5.en.html),
[execution namespaces](https://manpages.debian.org/trixie/systemd/systemd.exec.5.en.html),
[Jellyfin logging](https://jellyfin.org/docs/general/administration/troubleshooting/).

Text-log rotation runs hourly, with up to five minutes randomized delay. This
reduces overshoot of APT/dpkg size triggers; it is still not a hard quota.
Legacy wtmp/btmp accounting in Debian's main logrotate configuration also has a
1 MiB size trigger and two archives. The staging helper edits those existing
stanzas to avoid conflicting duplicate definitions. Journal retention and
application databases remain governed by their separate policies above.

Live audit on 2026-11-13 confirmed 2.7 GiB root free, 16.9 MiB journals,
active storage guard and actual Jellyfin namespace tmpfs limits. Package login
accounting stanzas can live in logrotate.d rather than the main file; staging
now handles both. alternatives.log/wtmp/btmp use 1 MiB triggers, two archives;
wtmp.db uses 8 MiB and two archives, preserving its vendor rotation method.
A final zz-shield-no-forward.conf overrides Debian's later-sorting syslog.conf
so a subsequently added syslog receiver does not receive duplicate forwarding.
These changes apply on the next build; no live configuration was modified.

## Main10 playback versus library image extraction

Observed on2026-11-17: a CPU FFmpeg library image-extraction job used about700MiB
anonymous memory while a Main10 NVDEC/VIC transcode used about360MiB anonymous
plus145MiB DRM shared memory. Together with Jellyfin they crossed the existing
1400MiB MemoryHigh limit, causing heavy reclaim/IO stalls and HLS startup timeout.
No OOM kill occurred. This is a separate background CPU job, not a GPU fault.
Chapter/trickplay extraction disabled alone did not disable primary image fetching.

For this3GiB server, disable Screen Grabber/Embedded Image Extractor for libraries
used during transcoding, use supplied poster artwork, or finish scans before
playback. Keep one transcode at a time and retain current memory caps; raising
caps would reduce protection against global memory exhaustion. The temporary
API acceptance library explicitly disables image fetchers and primary/backdrop/
thumb image limits. Other user libraries are not silently changed. Broader
scan/playback scheduling or bounded thumbnail acceleration remains future work.

### Implemented lower-memory image extraction

The default now sets `FFmpeg:imgExtractPerfTradeoff=true` in Jellyfin's reloadable
logging.json application configuration. This is an upstream setting, not a
custom filter rewrite: it avoids24-frame thumbnail selection and requests
keyframe decoding where supported. Posters may use a less representative frame.
Explicit operator overrides, including case-insensitive/flat .NET option keys,
are preserved. Existing playback, artwork and memory limits stay intact.

Source: https://github.com/jellyfin/jellyfin/blob/master/MediaBrowser.MediaEncoding/Encoder/MediaEncoder.cs
Configuration loading: https://github.com/jellyfin/jellyfin/blob/master/Jellyfin.Server/Program.cs

Live test with Screen Grabber ENABLED plus Main10 GPU HLS and two LAN clients:
poster generated,302576333 exact bytes/82requests, AAC/SRT/seeks PASS, sampled
peak965304320 bytes,0 new memory.high events/OOM kills, LAN API max0.251s,
loopback API max0.050s, zero remaining workers/kernel delta. This bounded result
improves the earlier9.546s API spike; sustained scan/playback stress remains a
separate acceptance gate. No user-library image providers were changed globally.
