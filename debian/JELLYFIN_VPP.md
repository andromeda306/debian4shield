# Isolated Jellyfin VPP integration

The standard FFmpeg pipeline has passed bounded Shield tests. Jellyfin-generated
HLS playback is a separate acceptance gate; do not enable VAAPI globally on that
basis alone. The current production service remains masked by the diagnostic
boot profile, and its configuration/database must remain unchanged during this
experiment.

The test uses a temporary Jellyfin instance, a separate fresh database, an
unprivileged service account, and a private network namespace. Its HTTP port is
reachable only through the test controller inside that namespace. A short,
video-only MP4 fixture is a stream copy from the user's 4K H264 sample; this does
not cover audio, subtitles, HDR, HEVC, or arbitrary library playback.

Resource limits include a 240-second service deadline, 1400 MiB memory ceiling,
no swap, 256 tasks, 350% CPU quota and no core files. File-size limits belong only to FFmpeg;
a service-wide 64 MiB limit coincided with .NET migration allocation failures.
The controller checks temperature below 70 C, root free space, and temporary
file size while exercising the API. It stops the transient unit and removes
its private files on completion or failure. Production thermal/storage guards
must already be active. No reboot, firmware, kernel, boot-slot or physical disk
write is part of this test.

Experimental VAAPI library paths belong to the FFmpeg child only. The first GPU lab
attempt failed during fresh migration, but the same failure recurred after
removing its experimental library environment from .NET. The library environment
is therefore not established as the cause. A service-wide file-size limit
remains a separate suspect, including its effect on JIT backing files.
The revised design uses a private FFmpeg launcher around the installed binary;
it does not replace the installed FFmpeg or change the production unit.

Readiness requires HTTP 200 from the startup configuration API, not merely the
public server-information endpoint. The public endpoint answered while startup
configuration was still HTTP 503 during migrations. Authentication also needs a
complete MediaBrowser authorization header containing the temporary token;
a token-free Authorization header shadowed X-Emby-Token in an early test.
The test credentials and response logs remain in ignored private build output.

Acceptance must require all of the following:

- Complete isolated setup, authenticated library scan, and a forced transcode.
- Inspect the actual generated FFmpeg command: hardware decode, VIC scaling,
  and CPU x264 must be distinguished from direct play or CPU scaling.
- Receive HLS segments and independently decode/probe the resulting video.
- Verify NVDEC status and CPU-backed VPP download markers where expected.
- Check temperature, kernel faults, installed-driver identity, production
  configuration isolation, and cleanup after the run.

H264/NVDEC and VPP retain diagnostic per-context job limits. Even successful
short HLS playback will not establish movie-length support, seeking, concurrent
sessions, client compatibility, fault recovery, or production readiness.

## Reproduction

Prepare a video-only MP4 of at most 32 MiB in the ignored build directory. Use
an authenticated host key and explicit invocation:

```bash
python3 debian/test-jellyfin-vpp-ssh.py --run-on-shield \
  --host shield@<verified-address> --identity <local-key> \
  --known-hosts <authenticated-known-hosts> \
  --driver build/vic-research/vpp-20261116/driver-config-query/tegra_drv_video.so \
  --clip build/jellyfin-vpp-20261116/sample.mp4 \
  --output build/<fresh-hls-receipt>
```

The input is staged under a regular movie filename rather than `sample.mp4`,
which may be excluded by library sample filtering. Library paths are explicit
and the returned virtual-folder locations are recorded. A missing library item
is a failed setup gate, not evidence of a decoder failure. The controller ships
only bounded build files, refuses a running production Jellyfin service, and
never changes its configuration. Raw API/FFmpeg logs stay in ignored output.
PASS additionally requires two independently decoded H264 1920x1080 segments,
NVDEC and CPU-image VPP markers, successful child exit, and cleanup.

## Command compatibility finding

The first authenticated HLS attempt reached NVDEC as the Jellyfin account, but
requested 1280x720 before the library item had complete stream metadata. The
prototype correctly rejected that geometry. The controller independently probes the fixture as Jellyfin and requires
3840x2160 H264. The client requests explicit 1920x1080 dimensions.
API stream fields can initially be incomplete; they are not the source gate.

The generated command also uses `scale_vaapi` without an explicit scaling mode,
followed by `hwmap`. This differs from the proven command-line pipeline. The
private `vpp-launcher.py` accepts only the exact reviewed 1080p filter chain,
adds `mode=fast`, and makes the mapping read-only (`hwmap=mode=read`). FFmpeg's
VAAPI map fallback can then use the CPU-backed VAImage download, without a
writable-map upload on unmap. Other VAAPI geometries/filter chains fail closed;
other arguments, bitrate, timestamps, encoder and HLS output remain unchanged.
This adapter is an explicit diagnostic integration workaround, not evidence
that an unmodified Jellyfin command works with the driver. It is never installed
into the normal service by this test harness.

Local tests check that the adapter rejects other dimensions/additional filters,
preserves unrelated arguments and refuses hardware access without opt-in.

## Hardware result — 2026-11-16

PASS bounded isolated Jellyfin-generated HLS through the private adapter, with
installed FFmpeg and the config-query candidate
`cfa801e8319a94db24402c66789f928c0337d7a3b2b9ad1d62508f9809b15d6c`.
The first two video segments independently decoded as H264 1920x1080, 96 frames
each (6,208,136 and 3,182,088 bytes). The captured FFmpeg log tail contains 111
CPU-image VPP download markers and 105 NVDEC statuses, all correct/zero-error.
The tail is not full-stream submission accounting. CPU x264 performs encoding.

A later explicit rescan produced complete source metadata after initial scans
had exposed only the containing folder. The client requests this isolated
rescan after ten seconds and uses path-based discovery with varied query limits.
The original 6 Mbps request selected 720p despite dimension parameters. A
20 Mbps request selected 1080p; Jellyfin capped the actual maxrate at the source
video bitrate, 10,625,332 bps. Do not describe this as fixed 20 Mbps output or
assume arbitrary bitrate/size negotiation works with this narrow prototype.

Postcheck PASS: no new kernel messages, zero failed units, thermal/storage
guards active, CPU 45 C, root 2.5 GiB free, installed 8a705db0 driver unchanged,
VIC enable count zero, and all lab units/directories removed. Production
Jellyfin remains inactive. Shared /tmp contained only 676 KiB; no lab staging
files remained. Initial read-only clock lookup used the wrong name `vic`;
the correct debugfs directory is `vic03`.

Private receipts: `build/jellyfin-vpp-20261116/isolated-hls-1080/RESULT.json`,
`SUMMARY.json`, kernel-log before/after files and `postcheck.log`.
This is a video-only, local-namespace, two-segment integration result. It does
not prove complete movie playback, network client behavior, audio/subtitle/HDR
support, HEVC, hardware encoding, concurrency, seeking or fault recovery.
